"""Docker-exec transport for the authenticated host operator, never a workload API."""

import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from uuid import UUID

from carecontinuity.fhir.client import FhirClient
from carecontinuity.fhir.smoke import snapshot
from carecontinuity.hospital.contracts import stable_ids
from carecontinuity.hospital.routes import gateway_route
from carecontinuity.hospital.service import SYSTEM, TAG
from carecontinuity.http import request_json
from carecontinuity.security import load_credentials, matches, ROUTES
from carecontinuity.storage.workflow import WorkflowStore

OWNER_SYSTEM = "https://carecontinuity.local/scenario-owner"


def run(data: dict) -> dict:
    role = os.environ.get("CARECONTINUITY_ROLE", "control")
    action = data["action"]
    env = data["environment"]
    if env not in {"demo", "candidate"}:
        raise ValueError("Unknown environment")
    if action in {"request", "snapshot", "preflight"}:
        if role != "control":
            raise ValueError("Control transport required")
        if action == "snapshot":
            return snapshot(FhirClient(env, data["credential"]))
        if action == "preflight":
            client = FhirClient(env, data["credential"])
            ids = stable_ids(env, UUID(data["key"]))
            return {"patient_exists": client.get("Patient", data["patient_id"]) is not None,
                    "resources_absent": all(client.get(kind, ids[field]) is None for kind, field in
                        (("ServiceRequest", "order_id"), ("Observation", "result_id"), ("DiagnosticReport", "report_id")))}
        path, method = data["path"], data.get("method", "GET")
        route = gateway_route(path)
        if not ((route and route.method == method) or
                (method == "GET" and path in {*ROUTES, "/health", "/admin/status"})):
            raise ValueError("Unknown operation")
        try:
            result = request_json(f"http://{env}-gateway:8000{path}", method=method,
                                  payload=data.get("payload"), timeout=240,
                                  headers={"Authorization": "Bearer " + data["credential"],
                                           "X-Correlation-ID": str(UUID(data["correlation_id"])),
                                           "X-Operator-Mutation": data.get("capability", "")})
            return {"status": result.status, "body": result.body}
        except HTTPError as error:
            # Only server-owned safe codes; never copy request headers or exception text.
            return {"status": error.code, "body": {"error": "gateway_request_rejected"}}

    if os.environ["CARECONTINUITY_ENVIRONMENT"] != env:
        raise ValueError("Environment mismatch")
    owner, key = str(UUID(data["owner"])), UUID(data["key"])
    ids = stable_ids(env, key)
    order_id = ids["order_id"]
    if action == "fhir-reset":
        if role != "gateway" or not matches(data["administrator"], load_credentials(role, env)["administrator"]):
            raise ValueError("Administrative credentials required")
        # Internal administrative cleanup, not an application FHIR path. No DELETE
        # permission is added to the workload gateway. Check all ownership first.
        owned = []
        for kind, identifier in (("DiagnosticReport", ids["report_id"]), ("Observation", ids["result_id"]),
                                 ("ServiceRequest", order_id)):
            url = f"http://{env}-fhir:8080/fhir/{kind}/{identifier}"
            try:
                body = request_json(url, timeout=30).body
            except HTTPError as error:
                if error.code in {404, 410}:
                    continue
                raise
            tags = body.get("meta", {}).get("tag", [])
            if (TAG not in tags or {"system": OWNER_SYSTEM, "code": owner} not in tags or
                    {"system": SYSTEM, "value": order_id} not in body.get("identifier", [])):
                raise ValueError("Refusing unowned FHIR record")
            owned.append(url)
        for url in owned:
            request_json(url, method="DELETE", timeout=30)
        return {"deleted": len(owned)}

    if role not in {"integration", "lab"} or action not in {"register", "reset", "data-state"}:
        raise ValueError("Unknown maintenance operation")
    with WorkflowStore(Path(os.environ["CARECONTINUITY_DB_PATH"])) as store, store._transaction():
        if action == "data-state":
            return {k: v for k, v in store.state().items() if k != "workflow_traces"}
        store._connection.execute("CREATE TABLE IF NOT EXISTS scenario_owned_orders "
                                  "(order_id TEXT PRIMARY KEY, owner TEXT NOT NULL, idempotency_key TEXT NOT NULL)")
        registered = store._connection.execute("SELECT owner,idempotency_key FROM scenario_owned_orders WHERE order_id=?",
                                               (order_id,)).fetchone()
        if registered and registered != (owner, str(key)):
            raise ValueError("Ownership conflict")
        order = store.order(order_id)
        messages = store.lab_messages(order_id)
        if action == "register":
            if registered:
                return {"registered": True}
            if messages or (role == "integration" and (order is None or order.attempts or
                    order.status != "pending" or order.idempotency_key != key or order.scenario_owner is not None)):
                raise ValueError("Refusing existing work")
            if role == "integration":
                store.save(order.model_copy(update={"scenario_owner": UUID(owner)}))
            store._connection.execute("INSERT INTO scenario_owned_orders VALUES (?,?,?)", (order_id, owner, str(key)))
            store.trace(order_id, data["correlation_id"], "local_ownership_registered")
        else:
            interrupted_submission = bool(role == "integration" and not registered and order and
                order.scenario_owner is None and order.idempotency_key == key and order.status == "pending" and
                order.attempts == 0 and not messages and any(t["operation"] == "order_submitted" and
                    t["correlation_id"] in data.get("submission_correlation_ids", []) for t in store.traces(order_id)))
            if not registered and (order or messages) and not interrupted_submission:
                raise ValueError("Refusing unowned work")
            if order and not interrupted_submission and (str(order.scenario_owner) != owner or order.idempotency_key != key):
                raise ValueError("Order ownership mismatch")
            for message in messages:
                # Schema is the persisted lab outbox record, validated at registration
                # by an empty outbox and protected by the private ownership table.
                if message["message"]["idempotency_key"] != str(key):
                    raise ValueError("Outbox ownership mismatch")
            store._connection.execute("DELETE FROM workflow_orders WHERE order_id=?", (order_id,))
            store._connection.execute("DELETE FROM workflow_lab_messages WHERE order_id=?", (order_id,))
            store._connection.execute("DELETE FROM scenario_owned_orders WHERE order_id=? AND owner=?", (order_id, owner))
            store.trace(order_id, data["correlation_id"], "local_owned_state_reset")
    return {action: True}


def main() -> None:
    try:
        result = run(json.load(sys.stdin))
    except Exception:
        # No parser bodies, headers, credential values, or SQL exception details.
        raise SystemExit("Local scenario operation failed; inspect safe operator state") from None
    print(json.dumps(result))


if __name__ == "__main__":
    main()
