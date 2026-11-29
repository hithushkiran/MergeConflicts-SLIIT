"""Persisted integration dispatch, lab outbox and sequenced FHIR publication."""

from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from urllib.error import HTTPError
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from carecontinuity.fhir.client import FhirClient, FhirError, FhirValidationError, logical
from carecontinuity.hospital.contracts import (
    LabJob, Order, ProcessOrder, ResultMessage, SubmitOrder, TEST_CODE, UNIT,
    deterministic_result, message_id, stable_ids, timestamp,
)
from carecontinuity.http import request_json
from carecontinuity.storage.workflow import WorkflowStore
from carecontinuity.broker.controls import read_controls
from carecontinuity.scenarios.mutation import operator_capability

SYSTEM = "https://carecontinuity.local/workflow"
TAG = {"system": SYSTEM, "code": "lab-v1"}


def workflow_logical(resource: dict, order: Order) -> dict:
    value = logical(resource)
    if order.scenario_owner:
        tags = value.get("meta", {}).get("tag", [])
        # HAPI retains tags across deletion/recreation of stable IDs. Require the
        # current owner, but do not treat old owner tags or tag order as clinical
        # changes. Other metadata and all business fields still compare exactly.
        value["meta"]["tag"] = sorted([tag for tag in tags if
            tag.get("system") != "https://carecontinuity.local/scenario-owner" or tag.get("code") == str(order.scenario_owner)],
            key=lambda tag: json.dumps(tag, sort_keys=True))
    return value


class WorkflowError(Exception):
    def __init__(self, status: int, reason: str):
        self.status, self.reason = status, reason
        super().__init__(reason)


class GatewayClient:
    def __init__(self, environment: str, credential: str, cid: str | None = None):
        if environment not in ("demo", "candidate"):
            raise ValueError("Unknown environment")
        self.environment, self._credential, self.cid = environment, credential, cid or str(uuid4())

    def call(self, path: str, *, payload: dict | None = None) -> dict:
        from carecontinuity.hospital.routes import gateway_route
        route = gateway_route(path)
        method = "POST" if payload is not None else "GET"
        if route is None or route.method != method:
            raise WorkflowError(400, "unknown_workflow_operation")
        try:
            return request_json(f"http://{self.environment}-gateway:8000{path}", method=method, payload=payload,
                                timeout=240, headers={"Authorization": f"Bearer {self._credential}", "X-Correlation-ID": self.cid,
                                                      "X-Operator-Mutation": operator_capability.get()}).body
        except HTTPError as error:
            raise WorkflowError(error.code, f"gateway_http_{error.code}") from None
        except (OSError, ValueError):
            raise WorkflowError(503, "gateway_unavailable_or_timed_out") from None


def changed(order: Order, **updates) -> Order:
    return Order.model_validate({**order.model_dump(), "updated_at": timestamp(), **updates})


def resource_documents(order: Order, result: ResultMessage | None = None) -> list[dict]:
    def base(kind: str, identifier: str) -> dict:
        tags = [deepcopy(TAG)]
        if order.scenario_owner:
            tags.append({"system": "https://carecontinuity.local/scenario-owner", "code": str(order.scenario_owner)})
        return {"resourceType": kind, "id": identifier, "meta": {"tag": tags},
                "identifier": [{"system": SYSTEM, "value": order.order_id}],
                "code": {"coding": [{"system": "https://carecontinuity.local/lab-codes", "code": TEST_CODE}]},
                "subject": {"reference": "Patient/" + order.patient_id}}
    request = {**base("ServiceRequest", order.order_id), "status": "completed" if result else "active",
               "intent": "order", "authoredOn": order.created_at}
    if result is None:
        return [request]
    shared = {"status": "final", "basedOn": [{"reference": "ServiceRequest/" + order.order_id}],
              "effectiveDateTime": result.generated_at,
              "extension": [{"url": SYSTEM + "/message-sequence", "valueInteger": result.message_sequence}]}
    observation = {**base("Observation", order.result_id), **shared,
                   "valueQuantity": {"value": result.value, "unit": result.unit,
                                     "system": "http://unitsofmeasure.org", "code": result.unit}}
    report = {**base("DiagnosticReport", order.report_id), **shared, "issued": result.generated_at,
              "result": [{"reference": "Observation/" + order.result_id}]}
    return [request, observation, report]


def ensure_resource(client: FhirClient, order: Order, resource: dict) -> dict:
    current = client.get(resource["resourceType"], resource["id"])
    if current is not None:
        if TAG not in current.get("meta", {}).get("tag", []) or {"system": SYSTEM, "value": order.order_id} not in current.get("identifier", []):
            raise WorkflowError(409, "resource_ownership_conflict")
        if workflow_logical(current, order) == workflow_logical(resource, order):
            return current
    return client.put(resource, patient_id=order.patient_id)


def install_services(app, role: str, environment: str, config: dict, path: Path) -> None:
    def credential() -> str:
        controls = read_controls(path)
        if controls.active_connector == "integration_alt":
            if not controls.replacement_active or not config.get("replacement"):
                raise WorkflowError(503, "replacement_not_configured")
            return config["replacement"]
        return config["workload"]

    def client(cid: str) -> FhirClient:
        return FhirClient(environment, credential(), cid)

    def get_order(store: WorkflowStore, identifier: str) -> Order:
        order = store.order(identifier)
        if order is None:
            raise WorkflowError(404, "order_not_found")
        return order

    @app.exception_handler(WorkflowError)
    async def workflow_error(request: Request, error: WorkflowError):
        return JSONResponse({"error": error.reason}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def input_error(request: Request, error: RequestValidationError):
        return JSONResponse({"error": "invalid_workflow_input"}, status_code=422)

    @app.exception_handler(sqlite3.OperationalError)
    async def busy_error(request: Request, error: sqlite3.OperationalError):
        return JSONResponse({"error": "workflow_storage_unavailable_retry"}, status_code=503)

    @app.exception_handler(FhirError)
    async def fhir_error(request: Request, error: FhirError):
        return JSONResponse({"error": "fhir_unavailable", "upstream_status": error.status}, status_code=503)

    @app.exception_handler(FhirValidationError)
    async def reference_error(request: Request, error: FhirValidationError):
        return JSONResponse({"error": "invalid_workflow_reference"}, status_code=422)

    @app.get("/service/state")
    def state():
        with WorkflowStore(path) as store:
            return store.state()

    if role == "lab":
        @app.get("/service/orders/{order_id}")
        def lab_status(order_id: str):
            with WorkflowStore(path) as store:
                return {"messages": store.lab_messages(order_id), "traces": store.traces(order_id)}

        @app.post("/service/process")
        def lab_process(job: LabJob, request: Request):
            cid = request.state.correlation_id
            with WorkflowStore(path) as store:
                with store._transaction():
                    cached = store.lab_message(job.order_id, job.message_sequence)
                    if cached:
                        message = ResultMessage.model_validate(cached["message"])
                        if any(getattr(message, key) != value for key, value in job.model_dump().items()):
                            raise WorkflowError(409, "lab_idempotency_conflict")
                    else:
                        try:
                            message = deterministic_result(store.identity_environment(job.order_id, environment), job)
                        except ValueError:
                            raise WorkflowError(409, "lab_business_id_mismatch") from None
                        cached = {"message": message.model_dump(mode="json"), "status": "pending", "last_error": None}
                        store.save_lab_message(job.order_id, job.message_sequence, cached)
                    store.trace(job.order_id, cid, "lab_cached" if cached["status"] == "delivered" else "lab_generated_or_pending",
                                message_id=message.message_id, sequence=message.message_sequence)
                try:
                    acknowledgment = GatewayClient(environment, config["workload"], cid).call(
                        "/integration/results", payload=message.model_dump(mode="json"))
                except WorkflowError as error:
                    with store._transaction():
                        cached.update(status="pending", last_error=error.reason)
                        store.save_lab_message(job.order_id, job.message_sequence, cached)
                        store.trace(job.order_id, cid, "lab_delivery_failed", reason=error.reason)
                    raise WorkflowError(503, "result_delivery_pending") from None
                with store._transaction():
                    cached.update(status="delivered", last_error=None)
                    store.save_lab_message(job.order_id, job.message_sequence, cached)
                    store.trace(job.order_id, cid, "lab_delivery_acknowledged", outcome=acknowledgment["outcome"])
                return {"message": message.model_dump(mode="json"), "acknowledgment": acknowledgment}
        return

    @app.post("/service/orders")
    def submit(data: SubmitOrder, request: Request):
        cid = request.state.correlation_id
        if client(cid).get("Patient", data.patient_id) is None:
            raise WorkflowError(422, "patient_not_found")
        identifiers = stable_ids(environment, data.idempotency_key)
        with WorkflowStore(path) as store, store._transaction():
            existing = store.order_for_key(str(data.idempotency_key))
            if existing:
                if any(getattr(existing, key) != value for key, value in data.model_dump().items()):
                    raise WorkflowError(409, "order_idempotency_conflict")
                return {"order": existing.model_dump(mode="json"), "outcome": "duplicate_submission"}
            now = timestamp()
            order = Order(**data.model_dump(), **identifiers, created_at=now, updated_at=now)
            store.save(order)
            store.trace(order.order_id, cid, "order_submitted", status="pending")
            return {"order": order.model_dump(mode="json"), "outcome": "submitted"}

    @app.get("/service/orders/{order_id}")
    def status(order_id: str):
        with WorkflowStore(path) as store:
            return {"order": get_order(store, order_id).model_dump(mode="json"), "traces": store.traces(order_id)}

    @app.post("/service/orders/{order_id}/process")
    def process(order_id: str, data: ProcessOrder, request: Request):
        cid = request.state.correlation_id
        with WorkflowStore(path) as store:
            with store._transaction():
                order = get_order(store, order_id)
                sequence = data.message_sequence or max(1, order.requested_sequence)
                if data.expected_message_id is not None:
                    if (read_controls(path).retry_mode != "selected_pending_once" or order.pending_result is None
                            or order.pending_result.message_id != data.expected_message_id
                            or order.pending_result.message_sequence != sequence):
                        raise WorkflowError(409, "selected_pending_message_precondition_failed")
                order = changed(order, attempts=order.attempts + 1, requested_sequence=max(sequence, order.requested_sequence),
                                status="processing" if sequence > order.accepted_sequence else order.status)
                store.save(order)
                store.trace(order_id, cid, "processing_requested", sequence=sequence)
            try:
                if sequence > order.accepted_sequence and client(cid).get("ServiceRequest", order_id) is None:
                    ensure_resource(client(cid), order, resource_documents(order)[0])
                job = LabJob(**{key: getattr(order, key) for key in ("patient_id", "idempotency_key", "test_code", "order_id", "result_id")},
                             message_sequence=sequence)
                dispatched = GatewayClient(environment, credential(), cid).call("/lab/process", payload=job.model_dump(mode="json"))
                return {"order": get_order(store, order_id).model_dump(mode="json"), "dispatch": dispatched}
            except (FhirError, FhirValidationError, WorkflowError) as error:
                with store._transaction():
                    current = get_order(store, order_id)
                    if sequence > current.accepted_sequence:
                        reason = current.last_error or (f"fhir_http_{error.status}" if isinstance(error, FhirError) else
                                                         error.reason if isinstance(error, WorkflowError) else "fhir_reference_invalid")
                        current = changed(current, status="failed", last_error=reason)
                        store.save(current)
                    store.trace(order_id, cid, "processing_failed", reason=current.last_error)
                return {"order": current.model_dump(mode="json"), "dispatch_error": "processing_failed_retry_available"}

    @app.post("/service/results")
    def receive(message: ResultMessage, request: Request):
        cid = request.state.correlation_id
        with WorkflowStore(path) as store:
            # Commit the sequence barrier BEFORE any external write, including a write that may partially fail.
            with store._transaction():
                order = get_order(store, message.order_id)
                for key in ("patient_id", "idempotency_key", "test_code", "result_id"):
                    if getattr(message, key) != getattr(order, key):
                        raise WorkflowError(409, "result_business_identity_mismatch")
                if message.message_id != message_id(order.order_id, message.message_sequence):
                    raise WorkflowError(409, "result_message_identity_mismatch")
                sequence = message.message_sequence
                if sequence < order.latest_sequence:
                    store.trace(order.order_id, cid, "stale_delivery_ignored", sequence=sequence)
                    return {"outcome": "stale", "accepted_sequence": order.accepted_sequence}
                if sequence == order.latest_sequence:
                    prior = order.pending_result or order.accepted_result
                    if prior != message:
                        raise WorkflowError(409, "conflicting_duplicate_result")
                    if sequence == order.accepted_sequence:
                        store.trace(order.order_id, cid, "duplicate_delivery_ignored", sequence=sequence)
                        return {"outcome": "duplicate", "accepted_sequence": sequence}
                order = changed(order, latest_sequence=sequence, pending_result=message, status="processing", last_error=None)
                store.save(order)
                store.trace(order.order_id, cid, "result_received", sequence=sequence, message_id=message.message_id)
            try:
                # Serialize FHIR publication against other deliveries; pending sequence survives rollback/restart.
                with store._transaction():
                    order = get_order(store, message.order_id)
                    if sequence < order.latest_sequence:
                        return {"outcome": "stale", "accepted_sequence": order.accepted_sequence}
                    if sequence == order.accepted_sequence:
                        store.trace(order.order_id, cid, "duplicate_delivery_ignored", sequence=sequence)
                        return {"outcome": "duplicate", "accepted_sequence": sequence}
                    documents = resource_documents(order, message)
                    for resource in [*documents[1:], documents[0]]:
                        ensure_resource(client(cid), order, resource)
                    order = changed(order, accepted_sequence=sequence, accepted_result=message, pending_result=None,
                                    status="completed", last_error=None)
                    store.save(order)
                    store.trace(order.order_id, cid, "result_persisted", sequence=sequence, value=message.value, unit=message.unit,
                                result_id=order.result_id, report_id=order.report_id)
                return {"outcome": "accepted", "accepted_sequence": sequence}
            except (FhirError, FhirValidationError, WorkflowError) as error:
                with store._transaction():
                    order = get_order(store, message.order_id)
                    if order.latest_sequence == sequence and order.accepted_sequence < sequence:
                        reason = f"fhir_http_{error.status}" if isinstance(error, FhirError) else "result_persistence_failed"
                        order = changed(order, status="failed", last_error=reason)
                        store.save(order)
                        store.trace(order.order_id, cid, "result_persistence_failed", reason=reason, sequence=sequence)
                raise WorkflowError(503, "result_persistence_pending") from None

    @app.get("/service/orders/{order_id}/report")
    def report(order_id: str, request: Request):
        with WorkflowStore(path) as store, store._transaction():
            order = get_order(store, order_id)
            if order.status != "completed" or order.latest_sequence != order.accepted_sequence or not order.accepted_result:
                raise WorkflowError(409, "report_not_ready")
            expected = resource_documents(order, order.accepted_result)
            actual = [client(request.state.correlation_id).get(resource["resourceType"], resource["id"]) for resource in expected]
            if any(value is None or workflow_logical(value, order) != workflow_logical(document, order)
                   for value, document in zip(actual, expected)):
                raise WorkflowError(409, "saved_result_integrity_mismatch")
            return {"order_id": order_id, "patient_id": order.patient_id, "sequence": order.accepted_sequence,
                    "request": actual[0], "observation": actual[1], "report": actual[2]}
