"""Bounded portable business snapshot, without credentials or evaluator truth."""

import hashlib
import json
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from carecontinuity.fhir.client import FhirClient, logical
from carecontinuity.fhir.routes import OWNER_SYSTEM, OWNER_CODE
from carecontinuity.hospital.contracts import Input, Order, ResultMessage, stable_ids
from carecontinuity.hospital.service import SYSTEM, TAG, resource_documents, workflow_logical

SCENARIO_SYSTEM = "https://carecontinuity.local/scenario-owner"


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def canonical_resource(resource: dict) -> dict:
    value = logical(resource)
    if "tag" in value.get("meta", {}):
        value["meta"]["tag"] = sorted(value["meta"]["tag"], key=lambda tag: json.dumps(tag, sort_keys=True))
    return value


def permissions() -> dict:
    from carecontinuity.security import PERMISSIONS
    from carecontinuity.fhir.routes import permitted
    from carecontinuity.hospital.routes import gateway_route
    result = {}
    for alias, routes in sorted(PERMISSIONS.items()):
        grants = [{"method": method, "path": path} for method, path in sorted(routes)]
        effective = "integration" if alias == "integration_alt" else alias
        for method in ("GET", "PUT"):
            if permitted(effective, method, "cc-example"):
                if alias == "integration_alt" and method == "PUT":
                    from carecontinuity.broker.controls import SCOPES
                    grants.extend({"method": "PUT", "path": path, "condition": "preapproved_grant_required"} for path in SCOPES)
                else:
                    grants.append({"method": method, "path": "/fhir/{Patient|ServiceRequest|Observation|DiagnosticReport}/{id}"})
        if permitted(effective, "GET", None):
            grants.append({"method": "GET", "path": "/fhir/{type}?_summary=count[&fixture_tag]"})
        identifier = "cc-order-" + "0" * 32
        for path in ("/integration/orders", "/integration/results", "/lab/process", "/integration/state", "/lab/state",
                     f"/integration/orders/{identifier}", f"/integration/orders/{identifier}/process",
                     f"/integration/orders/{identifier}/report", f"/lab/orders/{identifier}"):
            route = gateway_route(path)
            if effective in route.aliases:
                grants.append({"method": route.method, "path": path.replace(identifier, "{order_id}")})
        result[alias] = sorted(grants, key=lambda grant: (grant["path"], grant["method"]))
    return result


class FaultSettings(Input):
    version: Literal[1]
    restricted_aliases: list[Literal["workstation", "integration"]]
    deny_integration_fhir_put: list[Literal["Patient", "ServiceRequest", "Observation", "DiagnosticReport"]]
    unavailable_aliases: list[Literal["integration_alt"]]


class LegacySettings(Input):
    enabled: bool
    deny_integration_fhir_put: list[Literal["Patient", "ServiceRequest", "Observation", "DiagnosticReport"]]


class Outbox(Input):
    message: ResultMessage
    status: Literal["pending", "delivered"]
    last_error: str | None


class WorkloadPosition(Input):
    mode: Literal["manual"]
    submitted: Literal[True]
    processing_requests: int = Field(ge=0)
    message_sequence: int = Field(ge=1)
    incident_requests_completed: int = Field(ge=0, le=3)


class Snapshot(Input):
    schema_version: Literal[1]
    snapshot_id: UUID
    source_environment: Literal["demo"]
    source_case_id: UUID
    source_revision: int = Field(ge=0)
    runtime_revision: int = Field(ge=0)
    captured_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
    order: Order
    outbox: list[Outbox] = Field(max_length=20)
    resources: dict[str, dict | None]
    identity_permissions: dict[str, list[dict[str, str]]]
    availability: dict
    faults: FaultSettings
    legacy_faults: LegacySettings
    workload: WorkloadPosition

    @model_validator(mode="after")
    def complete(self):
        order = self.order
        ids = stable_ids(self.source_environment, order.idempotency_key)
        if (order.scenario_owner != self.source_case_id or any(getattr(order, k) != v for k, v in ids.items())
                or order.status == "processing" or not 0 <= order.accepted_sequence <= order.latest_sequence <= order.requested_sequence
                or order.latest_sequence > 20 or self.workload.processing_requests != order.attempts
                or self.workload.message_sequence != max(1, order.requested_sequence)):
            raise ValueError("incomplete_workflow_state")
        expected_paths = {"Patient/" + order.patient_id, "ServiceRequest/" + order.order_id,
                          "Observation/" + order.result_id, "DiagnosticReport/" + order.report_id}
        if set(self.resources) != expected_paths or self.identity_permissions != permissions():
            raise ValueError("incomplete_resources_or_permissions")
        patient = self.resources["Patient/" + order.patient_id]
        if patient is None or {"system": OWNER_SYSTEM, "code": OWNER_CODE} not in patient.get("meta", {}).get("tag", []):
            raise ValueError("unowned_patient")
        # Reuse the adapter's reference validation against this finite local map.
        class CapturedClient(FhirClient):
            def get(client, resource_type, identifier):
                return self.resources.get(resource_type + "/" + identifier)
        client = CapturedClient("demo", "snapshot-validation")
        for path, resource in self.resources.items():
            if resource is None:
                continue
            if path != resource.get("resourceType", "") + "/" + resource.get("id", "") or logical(resource) != resource:
                raise ValueError("invalid_resource_identity_or_server_metadata")
            client.validate(resource, patient_id=order.patient_id)
            if resource["resourceType"] != "Patient":
                tags = resource.get("meta", {}).get("tag", [])
                if (TAG not in tags or {"system": SCENARIO_SYSTEM, "code": str(self.source_case_id)} not in tags
                        or {"system": SYSTEM, "value": order.order_id} not in resource.get("identifier", [])):
                    raise ValueError("unowned_lab_record")
                # Pending partial publications can contain either the accepted or
                # pending sequence. All content must match one captured message.
                candidates = [doc for result in (None, order.accepted_result, order.pending_result)
                              for doc in resource_documents(order, result) if doc["resourceType"] == resource["resourceType"]]
                if workflow_logical(resource, order) not in [workflow_logical(candidate, order) for candidate in candidates]:
                    raise ValueError("inconsistent_lab_record")
        if order.requested_sequence and self.resources["ServiceRequest/" + order.order_id] is None:
            raise ValueError("missing_request")
        sequences = [entry.message.message_sequence for entry in self.outbox]
        if len(sequences) != len(set(sequences)) or sequences != sorted(sequences):
            raise ValueError("invalid_outbox_sequences")
        for entry in self.outbox:
            message = entry.message
            if any(getattr(message, key) != getattr(order, key) for key in ("order_id", "result_id", "patient_id", "idempotency_key", "test_code")):
                raise ValueError("outbox_business_identity_mismatch")
        if order.pending_result and not any(entry.message == order.pending_result and entry.status == "pending" for entry in self.outbox):
            raise ValueError("missing_pending_delivery")
        if order.accepted_result and not any(entry.message == order.accepted_result and entry.status == "delivered" for entry in self.outbox):
            raise ValueError("missing_accepted_delivery")
        if order.accepted_result and order.status == "completed":
            if any(self.resources[doc["resourceType"] + "/" + doc["id"]] is None or
                   workflow_logical(self.resources[doc["resourceType"] + "/" + doc["id"]], order) != workflow_logical(doc, order)
                   for doc in resource_documents(order, order.accepted_result)):
                raise ValueError("incomplete_completed_records")
        if (set(self.availability) != {"physical_status", "targets", "identity_status"}
                or self.availability["physical_status"] != 200
                or set(self.availability["targets"]) != {"integration", "lab", "fhir"}
                or any(target.get("status") != "ok" for target in self.availability["targets"].values())
                or self.availability["targets"]["fhir"].get("fhirVersion") != "4.0.1"
                or set(self.availability["identity_status"]) != {"workstation", "integration_alt"}):
            raise ValueError("services_not_ready")
        return self


class SnapshotFile(Input):
    manifest: Snapshot
    sha256: str = Field(pattern="^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def hash_matches(self):
        if digest(self.manifest.model_dump(mode="json")) != self.sha256:
            raise ValueError("snapshot_hash_mismatch")
        return self
