from datetime import datetime, timezone
import hashlib
from typing import Annotated, Literal
from uuid import UUID, NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field

from carecontinuity.fhir.routes import ID_PATTERN

Identifier = Annotated[str, Field(pattern="^" + ID_PATTERN + "$")]
Sequence = Annotated[int, Field(strict=True, ge=1, le=1_000_000)]
TEST_CODE = "CC-SYNTH-HGB"
UNIT = "g/dL"


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SubmitOrder(Input):
    patient_id: Identifier
    idempotency_key: UUID
    test_code: Literal["CC-SYNTH-HGB"] = TEST_CODE


class ProcessOrder(Input):
    message_sequence: Sequence | None = None
    expected_message_id: Identifier | None = None


class LabJob(SubmitOrder):
    order_id: Identifier
    result_id: Identifier
    message_sequence: Sequence


class ResultMessage(LabJob):
    message_id: Identifier
    value: float = Field(allow_inf_nan=False)
    unit: Literal["g/dL"] = UNIT
    generated_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


class Order(SubmitOrder):
    scenario_owner: UUID | None = None
    order_id: Identifier
    result_id: Identifier
    report_id: Identifier
    status: Literal["pending", "processing", "failed", "completed"] = "pending"
    latest_sequence: int = 0
    accepted_sequence: int = 0
    requested_sequence: int = 0
    accepted_result: ResultMessage | None = None
    pending_result: ResultMessage | None = None
    attempts: int = 0
    last_error: str | None = None
    created_at: str
    updated_at: str


def stable_ids(environment: str, key: UUID) -> dict[str, str]:
    suffix = uuid5(NAMESPACE_URL, f"carecontinuity:{environment}:{key}").hex
    return {"order_id": f"cc-order-{suffix}", "result_id": f"cc-result-{suffix}", "report_id": f"cc-report-{suffix}"}


def deterministic_result(environment: str, job: LabJob) -> ResultMessage:
    expected = stable_ids(environment, job.idempotency_key)
    if job.order_id != expected["order_id"] or job.result_id != expected["result_id"]:
        raise ValueError("Job business identifiers do not match idempotency key")
    base = int(hashlib.sha256((job.order_id + job.test_code).encode()).hexdigest()[:8], 16) % 60
    value = round(10 + base / 10 + (job.message_sequence % 10) / 100, 2)
    message_id = "cc-msg-" + uuid5(NAMESPACE_URL, f"{job.order_id}:{job.message_sequence}").hex
    return ResultMessage(**job.model_dump(), message_id=message_id, value=value, generated_at=timestamp())


def message_id(order_id: str, sequence: int) -> str:
    return "cc-msg-" + uuid5(NAMESPACE_URL, f"{order_id}:{sequence}").hex
