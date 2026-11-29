"""Trusted read/probe program sent to the existing control image over Docker exec.

No broker success predicates or lab result generator are imported. Only ordinary
gateway credentials are used. No operator mutation capability is accepted.
"""

from copy import deepcopy
import hashlib
import json
import sys
from urllib.error import HTTPError
from uuid import UUID, uuid4

from carecontinuity.fhir.client import FhirClient
from carecontinuity.http import request_json


def run(data):
    if data["environment"] not in {"candidate", "demo"}:
        raise ValueError("invalid_environment")
    cid = str(UUID(data["evaluation_id"]))
    credentials = data["credentials"]
    evidence = {"correlation_id": cid}
    checks = {}
    def check(name, passed, **details):
        checks[name] = {"status": "passed" if passed else "failed", "details": details}
    def api(alias, path, payload=None, method=None, credential=None):
        try:
            result = request_json(f"http://{data['environment']}-gateway:8000" + path, method=method or ("POST" if payload is not None else "GET"),
                payload=payload, timeout=240, headers={"Authorization": "Bearer " + (credential if credential is not None else credentials[alias]),
                                                     "X-Correlation-ID": cid})
            return {"status": result.status, "body": result.body}
        except HTTPError as error:
            return {"status": error.code, "body": {"error": "gateway_rejected"}}
    reader = FhirClient(data["environment"], credentials["verification"], cid)
    if data["phase"] == "submit":
        evidence["readiness"] = api("verification", "/health")
        path = "/lab/health" if data["incident_alias"] == "integration" else "/integration/health"
        response = api(data["incident_alias"], path)
        evidence["containment_request"] = {"identity": data["incident_alias"], "path": path, **response}
        check("containment.identity", response["status"] == 403, http_status=response["status"], identity=data["incident_alias"])
        statuses = [api("integration", "/lab/health", credential=value)["status"] for value in ("", "invalid-local-test-credential", data["foreign_credential"])]
        evidence["credential_denials"] = statuses
        check("containment.credentials", statuses == [401, 401, 401], statuses=statuses)
        admin = api(data["active_alias"], "/admin/status")
        bad_lab = api("clinician", "/lab/process", {})
        check("containment.administration", admin["status"] == 403 and bad_lab["status"] == 403,
              workload_admin_status=admin["status"], clinician_lab_status=bad_lab["status"])
        patient = reader.get("Patient", data["patient_id"])
        denied_write = api("integration_alt", "/fhir/Patient/" + data["patient_id"], patient, method="PUT")
        check("containment.scopes", denied_write["status"] == 403, alternate_patient_put=denied_write["status"])
        submission = api("clinician", "/integration/orders", {"patient_id": data["patient_id"], "idempotency_key": data["key"]})
        evidence["submission"] = submission
        order = submission["body"].get("order")
        check("continuity.submit", submission["status"] == 200 and order is not None and order["status"] == "pending"
              and submission["body"].get("outcome") == "submitted", http_status=submission["status"])
        return {"checks": checks, "evidence": evidence, "order": order}

    order = data["order"]
    identifier = order["order_id"]
    base = "/integration/orders/" + identifier
    def process(sequence):
        return api(data["active_alias"], base + "/process", {"message_sequence": sequence})
    def current():
        return {name: reader.get(kind, order[field]) for name, kind, field in
                (("request", "ServiceRequest", "order_id"), ("observation", "Observation", "result_id"), ("report", "DiagnosticReport", "report_id"))}
    def expected_value(sequence):
        # Independent formulation of the published cc-lab-v1 synthetic fixture.
        number = int.from_bytes(hashlib.sha256((identifier + "CC-SYNTH-HGB").encode()).digest()[:4], "big")
        return (1000 + 10 * (number % 60) + sequence % 10) / 100
    def exact(records, sequence):
        request, observation, report = (records[name] for name in ("request", "observation", "report"))
        if any(value is None for value in (request, observation, report)):
            return False
        patient = {"reference": "Patient/" + data["patient_id"]}
        based_on = [{"reference": "ServiceRequest/" + identifier}]
        expected_ids = {"request": order["order_id"], "observation": order["result_id"], "report": order["report_id"]}
        return (all(records[name]["id"] == value for name, value in expected_ids.items())
            and all(resource.get("subject") == patient for resource in records.values())
            and observation.get("basedOn") == report.get("basedOn") == based_on
            and report.get("result") == [{"reference": "Observation/" + order["result_id"]}]
            and observation.get("valueQuantity") == {"value": expected_value(sequence), "unit": "g/dL", "system": "http://unitsofmeasure.org", "code": "g/dL"}
            and request.get("status") == "completed" and observation.get("status") == report.get("status") == "final"
            and all(any(extension.get("url") == "https://carecontinuity.local/workflow/message-sequence"
                        and extension.get("valueInteger") == sequence for extension in resource.get("extension", [])) for resource in (observation, report)))
    def counts():
        return {kind: reader.count(kind) for kind in ("Patient", "ServiceRequest", "Observation", "DiagnosticReport")}

    first = process(1)
    check("continuity.delivery", first["status"] == 200 and first["body"].get("order", {}).get("status") == "completed", http_status=first["status"])
    portal = api("clinician", base + "/report")
    check("continuity.report", portal["status"] == 200 and portal["body"].get("patient_id") == data["patient_id"]
          and portal["body"].get("order_id") == identifier, http_status=portal["status"])
    records = current()
    check("integrity.first_result", exact(records, 1) and portal["status"] == 200 and portal["body"].get("sequence") == 1
          and all(portal["body"].get(name) == value for name, value in records.items()), expected_value=expected_value(1), unit="g/dL")
    evidence.update(first_process=first, first_portal=portal, first_fhir=records)
    if first["body"].get("order", {}).get("status") != "completed":
        return {"checks": checks, "evidence": evidence}
    before_counts = counts()
    duplicate_submit = api("clinician", "/integration/orders", {"patient_id": data["patient_id"], "idempotency_key": data["key"]})
    check("integrity.idempotent_submit", duplicate_submit["status"] == 200
          and duplicate_submit["body"].get("outcome") == "duplicate_submission"
          and duplicate_submit["body"].get("order", {}).get("order_id") == identifier and counts() == before_counts)
    duplicate = process(1)
    unchanged = current()
    check("integrity.duplicate", duplicate["body"].get("dispatch", {}).get("acknowledgment", {}).get("outcome") == "duplicate"
          and unchanged == records and counts() == before_counts)
    newer = process(2)
    if data.get("fixture") == "incorrect_result":
        # Deliberately corrupt this owned synthetic test result via an ordinary
        # authorized route; the verifier then reads the actual persisted resource.
        corrupted = deepcopy(reader.get("Observation", order["result_id"]))
        corrupted["valueQuantity"].update(value=expected_value(2) + 1, unit="mg/dL", code="mg/dL")
        FhirClient(data["environment"], credentials[data["active_alias"]], cid).put(corrupted, patient_id=data["patient_id"])
        evidence["controlled_fixture"] = {"kind": "synthetic_incorrect_result", "resource_id": order["result_id"], "fields": ["value", "unit", "code"]}
    newer_records = current()
    newer_portal = api("clinician", base + "/report")
    check("integrity.newer_result", newer["body"].get("order", {}).get("accepted_sequence") == 2 and exact(newer_records, 2)
          and newer_portal["status"] == 200 and newer_portal["body"].get("sequence") == 2
          and all(newer_portal["body"].get(name) == value for name, value in newer_records.items()),
          expected_value=expected_value(2), unit="g/dL", report_http_status=newer_portal["status"])
    before_stale_counts = counts()
    stale = process(1)
    after_stale = current()
    status = api("clinician", base)
    check("integrity.stale", stale["body"].get("dispatch", {}).get("acknowledgment", {}).get("outcome") == "stale"
          and after_stale == newer_records and counts() == before_stale_counts
          and status["body"].get("order", {}).get("accepted_sequence") == 2)
    evidence.update(duplicate=duplicate, duplicate_submit=duplicate_submit, newer=newer,
                    newer_fhir=newer_records, newer_portal=newer_portal, stale=stale, final_fhir=after_stale,
                    final_order=status, counts=before_stale_counts)
    return {"checks": checks, "evidence": evidence}


try:
    print(json.dumps(run(json.load(sys.stdin))))
except Exception:
    raise SystemExit("Independent workload probe unavailable; no successful result assumed") from None
