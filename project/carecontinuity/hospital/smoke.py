"""New-order service-level checks. Host controls the fault and restart phases."""

from copy import deepcopy
import json
import sys
from uuid import uuid4

from carecontinuity.fhir.client import FhirClient
from carecontinuity.fhir.seed import seed
from carecontinuity.fhir.smoke import snapshot
from carecontinuity.hospital.service import GatewayClient, WorkflowError


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run(phase: str, environment: str, credentials: dict, state: dict, arguments: dict) -> dict:
    other = "candidate" if environment == "demo" else "demo"
    def api(alias: str, path: str, payload: dict | None = None, env: str = environment):
        return GatewayClient(env, credentials[env][alias]).call(path, payload=payload)
    def fhir(env=environment):
        return FhirClient(env, credentials[env]["verification"])
    def submit():
        data = {"patient_id": "cc-b05-patient-1", "idempotency_key": str(uuid4())}
        response = api("clinician", "/integration/orders", data)
        return data, response["order"]
    def process(order: dict, sequence: int | None = None):
        return api("integration", f"/integration/orders/{order['order_id']}/process",
                   {} if sequence is None else {"message_sequence": sequence})
    def readback(order: dict):
        portal = api("clinician", f"/integration/orders/{order['order_id']}/report")
        current = api("clinician", f"/integration/orders/{order['order_id']}")["order"]
        message = current["accepted_result"]
        require(portal["patient_id"] == order["patient_id"] and portal["sequence"] == message["message_sequence"], "Portal patient/sequence mismatch")
        require(portal["request"]["id"] == order["order_id"], "Order identity changed")
        for name, kind, identifier in (("request", "ServiceRequest", order["order_id"]),
                                       ("observation", "Observation", order["result_id"]), ("report", "DiagnosticReport", order["report_id"])):
            resource = portal[name]
            require(resource == fhir().get(kind, identifier), "Authorized API differs from live FHIR read-back")
            require(resource["subject"]["reference"] == "Patient/" + order["patient_id"], "FHIR patient changed")
        observation = portal["observation"]
        require(observation["basedOn"] == [{"reference": "ServiceRequest/" + order["order_id"]}], "Observation order link changed")
        require(observation["valueQuantity"] == {"value": message["value"], "unit": message["unit"],
                                                   "system": "http://unitsofmeasure.org", "code": message["unit"]}, "Saved value/unit changed")
        require(portal["report"]["result"] == [{"reference": "Observation/" + order["result_id"]}]
                and portal["report"]["basedOn"] == observation["basedOn"], "Report links changed")
        return portal
    def other_snapshot():
        return {"fhir": snapshot(fhir(other)),
                "integration": api("verification", "/integration/state", env=other),
                "lab": api("verification", "/lab/state", env=other)}

    if phase in {"submit", "process", "status", "report"}:
        if phase == "submit":
            return api("clinician", "/integration/orders", {"patient_id": arguments["patient_id"], "idempotency_key": arguments["idempotency_key"]})
        order_id = arguments["order_id"]
        if phase == "process":
            return api("integration", f"/integration/orders/{order_id}/process",
                       {} if arguments.get("sequence") is None else {"message_sequence": arguments["sequence"]})
        return api("clinician", f"/integration/orders/{order_id}" + ("/report" if phase == "report" else ""))

    if phase == "complete":
        seed(FhirClient(environment, credentials[environment]["integration"]))
        state = {"environment": environment, "other_environment": other, "other_before": other_snapshot(),
                 "baseline_counts": {kind: fhir().count(kind) for kind in ("Patient", "ServiceRequest", "Observation", "DiagnosticReport")}}
        data, order = submit()
        require(order["status"] == "pending", "Submitted order was not persisted as pending")
        require(api("clinician", "/integration/orders", data)["order"]["order_id"] == order["order_id"], "Submission idempotency failed")
        completed = process(order)
        require(completed["order"]["status"] == "completed", "Fresh order did not complete")
        require(completed["dispatch"]["acknowledgment"]["outcome"] == "accepted", "No actual accepted lab delivery")
        first = readback(order)
        counts = {kind: fhir().count(kind) for kind in state["baseline_counts"]}
        duplicate = process(order, 1)
        require(duplicate["dispatch"]["acknowledgment"]["outcome"] == "duplicate", "Duplicate was not acknowledged")
        require(readback(order) == first and counts == {kind: fhir().count(kind) for kind in counts}, "Duplicate changed versions or record counts")
        newer = process(order, 2)
        require(newer["order"]["accepted_sequence"] == 2, "Newer sequence not accepted")
        newer_fhir = readback(order)
        stale = process(order, 1)
        require(stale["dispatch"]["acknowledgment"]["outcome"] == "stale", "Older lab delivery was not rejected as stale")
        require(readback(order) == newer_fhir, "Stale delivery overwrote a newer result")
        try:
            api("clinician", "/lab/process", completed["dispatch"]["message"])
        except WorkflowError as error:
            require(error.status == 403, "Clinician lab processing was not denied")
        else:
            raise AssertionError("Clinician used integration-only lab operation")
        state.update(normal_order=order, initial_readback=first, newer_readback=newer_fhir,
                     duplicate_outcome="duplicate", stale_outcome="stale", after_normal_counts=counts)
        _, fault = submit()
        state["fault_order"] = fault
        return state
    if phase == "blocked":
        response = process(state["fault_order"])
        order = response["order"]
        require(order["status"] == "failed" and order["last_error"] == "fhir_http_403", "Denied write not persisted as a visible failure")
        require(order["accepted_sequence"] == 0 and order["pending_result"]["message_sequence"] == 1, "Denied delivery was lost")
        require(fhir().get("Observation", order["result_id"]) is None and fhir().get("DiagnosticReport", order["report_id"]) is None,
                "Denied write still published a result")
        lab = api("verification", f"/lab/orders/{order['order_id']}")
        require(lab["messages"][0]["status"] == "pending", "Lab did not retain pending delivery")
        state.update(blocked_order=order, blocked_lab=lab)
        return state
    if phase == "recover":
        recovered = process(state["fault_order"])["order"]
        require(recovered["status"] == "completed" and recovered["accepted_result"] == state["blocked_order"]["pending_result"],
                "Retry did not preserve the original pending result")
        state["recovery_readback"] = readback(recovered)
        _, pending = submit()
        state["pending_before_restart"] = api("clinician", f"/integration/orders/{pending['order_id']}")
        try:
            api("clinician", f"/integration/orders/{pending['order_id']}/report")
        except WorkflowError as error:
            require(error.status == 409, "Pending report should be unavailable")
        else:
            raise AssertionError("Pending order exposed a report")
        return state
    if phase == "restart":
        pending = state["pending_before_restart"]["order"]
        after = api("clinician", f"/integration/orders/{pending['order_id']}")
        require(after == state["pending_before_restart"], "Pending order/traces changed or disappeared across restart")
        completed = process(pending)["order"]
        require(completed["status"] == "completed", "Restarted pending order could not complete")
        state["restart_readback"] = readback(completed)
        require(other_snapshot() == state["other_before"], "Candidate FHIR or workflow state changed")
        state["candidate_unchanged"] = True
        state["final_counts"] = {kind: fhir().count(kind) for kind in state["baseline_counts"]}
        require(state["final_counts"] == {kind: count + (0 if kind == "Patient" else 3) for kind, count in state["baseline_counts"].items()},
                "Three fresh orders did not produce exactly three logical reports")
        state["orders"] = {}
        for order in (state["normal_order"], state["fault_order"], pending):
            state["orders"][order["order_id"]] = {
                "integration": api("verification", f"/integration/orders/{order['order_id']}"),
                "lab": api("verification", f"/lab/orders/{order['order_id']}")}
        state["checks"] = ["new order complete", "idempotent submission", "duplicate delivery", "newer then stale delivery",
                           "value/unit/patient/order preserved", "integration write denied HTTP 403", "pending lab delivery retained",
                           "permission restored and retry completed", "pending order survives integration restart",
                           "candidate FHIR and workflow state unchanged", "clinician cannot dispatch lab"]
        return state
    raise ValueError("Unknown workflow command")


if __name__ == "__main__":
    phase, environment = sys.argv[1:]
    payload = json.load(sys.stdin)
    print(json.dumps(run(phase, environment, payload["credentials"], payload.get("state", {}), payload.get("arguments", {}))))
