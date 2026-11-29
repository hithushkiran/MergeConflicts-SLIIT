"""Trusted bounded snapshot I/O. Invoked only by the local authenticated operator."""

import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError
from uuid import UUID

from carecontinuity.fhir.client import FhirClient, logical
from carecontinuity.fhir.routes import OWNER_SYSTEM, OWNER_CODE
from carecontinuity.hospital.contracts import Order, stable_ids
from carecontinuity.hospital.service import SYSTEM, TAG
from carecontinuity.http import request_json
from carecontinuity.scenarios.snapshot_contract import Snapshot, permissions, SCENARIO_SYSTEM, canonical_resource
from carecontinuity.security import load_credentials, matches
from carecontinuity.storage.workflow import WorkflowStore
from carecontinuity.broker.controls import Controls, save_controls


def run(data: dict) -> dict:
    action, env = data["action"], data["environment"]
    role = os.environ.get("CARECONTINUITY_ROLE", "control")
    if env not in {"demo", "candidate"}:
        raise ValueError("unknown_environment")
    if action == "fhir-read":
        if role != "control":
            raise ValueError("control_required")
        order = Order.model_validate(data["order"])
        reader = FhirClient(env, data["credential"])
        return {kind + "/" + identifier: canonical_resource(resource) if (resource := reader.get(kind, identifier)) else None
                for kind, identifier in (("Patient", order.patient_id), ("ServiceRequest", order.order_id),
                                         ("Observation", order.result_id), ("DiagnosticReport", order.report_id))}
    if os.environ["CARECONTINUITY_ENVIRONMENT"] != env:
        raise ValueError("environment_mismatch")
    if role == "gateway":
        config = load_credentials(role, env)
        if not matches(data["administrator"], config["administrator"]):
            raise ValueError("administrator_required")
        if action == "inventory":
            return {"identity_permissions": permissions(), "aliases": sorted(config["workloads"])}
        if action != "fhir-prepare" or env != "candidate":
            raise ValueError("candidate_preparation_required")
        snapshot = Snapshot.model_validate(data["manifest"])
        # A previous manifest is cleanup ownership context, not authority to grant
        # historical permissions. Validate its business scope using today's ceiling.
        previous = Snapshot.model_validate({**data["previous"], "identity_permissions": permissions()}) if data.get("previous") else None
        # Preflight every exact destination before any deletion. A prior prepared
        # scope may be removed; unowned collisions are never adopted.
        scopes = [snapshot] + ([previous] if previous else [])
        paths = {path for scope in scopes for path in scope.resources}
        current = {}
        for path in sorted(paths):
            try:
                current[path] = request_json(f"http://candidate-fhir:8080/fhir/{path}", timeout=30).body
            except HTTPError as error:
                if error.code not in {404, 410}:
                    raise
                current[path] = None
            resource = current[path]
            if resource is None:
                continue
            tags = resource.get("meta", {}).get("tag", [])
            if path.startswith("Patient/"):
                if {"system": OWNER_SYSTEM, "code": OWNER_CODE} not in tags:
                    raise ValueError("unowned_patient_collision")
            elif not any(TAG in tags and {"system": SCENARIO_SYSTEM, "code": str(scope.source_case_id)} in tags and
                    {"system": SYSTEM, "value": scope.order.order_id} in resource.get("identifier", [])
                    and path in scope.resources for scope in scopes):
                raise ValueError("unowned_lab_collision")
        for kind in ("DiagnosticReport", "Observation", "ServiceRequest"):
            for path, resource in current.items():
                if path.startswith(kind + "/") and resource:
                    request_json(f"http://candidate-fhir:8080/fhir/{path}", method="DELETE", timeout=30)
        for kind in ("Patient", "ServiceRequest", "Observation", "DiagnosticReport"):
            for path, resource in snapshot.resources.items():
                if path.startswith(kind + "/") and resource is not None:
                    request_json(f"http://candidate-fhir:8080/fhir/{path}", method="PUT", payload=resource, timeout=30)
        return {"restored_resource_count": sum(resource is not None for resource in snapshot.resources.values())}

    if role not in {"integration", "lab"}:
        raise ValueError("hospital_role_required")
    with WorkflowStore(Path(os.environ["CARECONTINUITY_DB_PATH"])) as store, store._transaction():
        if action == "business-read":
            order_id, owner, key = data["order_id"], str(UUID(data["owner"])), str(UUID(data["key"]))
            row = store._connection.execute("SELECT owner,idempotency_key FROM scenario_owned_orders WHERE order_id=?", (order_id,)).fetchone()
            if row != (owner, key):
                raise ValueError("ownership_manifest_missing")
            order = store.order(order_id)
            return {"order": order.model_dump(mode="json") if order else None, "outbox": store.lab_messages(order_id)}
        if action != "business-prepare" or env != "candidate":
            raise ValueError("candidate_preparation_required")
        snapshot = Snapshot.model_validate(data["manifest"])
        previous = Snapshot.model_validate({**data["previous"], "identity_permissions": permissions()}) if data.get("previous") else None
        store._connection.execute("CREATE TABLE IF NOT EXISTS prepared_orders (order_id TEXT PRIMARY KEY, source_environment TEXT NOT NULL, snapshot_id TEXT NOT NULL)")
        store._connection.execute("CREATE TABLE IF NOT EXISTS scenario_owned_orders (order_id TEXT PRIMARY KEY, owner TEXT NOT NULL, idempotency_key TEXT NOT NULL)")
        scopes = [snapshot] + ([previous] if previous else [])
        # Validate all SQL collisions, including a conflicting key under another ID.
        for scope in scopes:
            order = scope.order
            registered = store._connection.execute("SELECT owner,idempotency_key FROM scenario_owned_orders WHERE order_id=?", (order.order_id,)).fetchone()
            prepared = store._connection.execute("SELECT source_environment,snapshot_id FROM prepared_orders WHERE order_id=?", (order.order_id,)).fetchone()
            by_key = store.order_for_key(str(order.idempotency_key))
            if by_key and by_key.order_id != order.order_id:
                raise ValueError("candidate_key_collision")
            # Re-loading a fixed fixture uses the same logical IDs with a new
            # case owner. Existing rows must belong to ONE known preparation
            # scope, not simultaneously to both the old and new case owners.
            owned = any(known.order.order_id == order.order_id
                        and registered == (str(known.source_case_id), str(known.order.idempotency_key))
                        and prepared == (known.source_environment, str(known.snapshot_id)) for known in scopes)
            if (store.order(order.order_id) or store.lab_messages(order.order_id) or registered) and not owned:
                raise ValueError("unowned_candidate_sql_collision")
        for scope in scopes:
            identifier = scope.order.order_id
            store._connection.execute("DELETE FROM workflow_orders WHERE order_id=?", (identifier,))
            store._connection.execute("DELETE FROM workflow_lab_messages WHERE order_id=?", (identifier,))
            store._connection.execute("DELETE FROM scenario_owned_orders WHERE order_id=?", (identifier,))
            store._connection.execute("DELETE FROM prepared_orders WHERE order_id=?", (identifier,))
        order = snapshot.order
        store._connection.execute("INSERT INTO scenario_owned_orders VALUES (?,?,?)",
                                  (order.order_id, str(snapshot.source_case_id), str(order.idempotency_key)))
        store._connection.execute("INSERT INTO prepared_orders VALUES (?,?,?)",
                                  (order.order_id, snapshot.source_environment, str(snapshot.snapshot_id)))
        if role == "integration":
            save_controls(store._connection, Controls())
            store.save(order)
        else:
            for entry in snapshot.outbox:
                store.save_lab_message(order.order_id, entry.message.message_sequence, entry.model_dump(mode="json"))
        store.trace(order.order_id, data["correlation_id"], "candidate_baseline_prepared", snapshot_id=str(snapshot.snapshot_id))
        return {"order_count": int(role == "integration"), "outbox_count": len(snapshot.outbox) if role == "lab" else 0}


def main() -> None:
    try:
        result = run(json.load(sys.stdin))
    except Exception:
        raise SystemExit("Snapshot operation rejected: incomplete state, ownership conflict, or unavailable service") from None
    print(json.dumps(result))


if __name__ == "__main__":
    main()
