"""Minimal versioned records shared by later CareContinuity blocks."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


UtcTimestamp = Annotated[
    AwareDatetime, AfterValidator(lambda value: value.astimezone(timezone.utc))
]
Revision = Annotated[int, Field(strict=True, ge=0)]
Version = Annotated[int, Field(strict=True, ge=1)]
Text = Annotated[str, Field(min_length=1, max_length=2000)]
PlanHash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    created_at: UtcTimestamp = Field(default_factory=utc_now)


class EnvironmentState(Record):
    environment_id: UUID = Field(default_factory=uuid4)
    name: Text
    revision: Revision = 0
    policy_version: Version = 1
    status: Literal["ready", "unavailable"] = "ready"
    updated_at: UtcTimestamp = Field(default_factory=utc_now)


class CaseStatus(StrEnum):
    CREATED = "created"
    INVESTIGATING = "investigating"
    PLANNING = "planning"
    VALIDATING = "validating"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    ESCALATED = "escalated"
    INTERRUPTED = "interrupted"


CASE_TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.CREATED: frozenset({CaseStatus.INVESTIGATING, CaseStatus.ESCALATED}),
    CaseStatus.INVESTIGATING: frozenset({CaseStatus.PLANNING, CaseStatus.ESCALATED, CaseStatus.INTERRUPTED}),
    CaseStatus.PLANNING: frozenset({CaseStatus.VALIDATING, CaseStatus.ESCALATED, CaseStatus.INTERRUPTED}),
    CaseStatus.VALIDATING: frozenset({CaseStatus.PLANNING, CaseStatus.AWAITING_APPROVAL, CaseStatus.ESCALATED, CaseStatus.INTERRUPTED}),
    CaseStatus.AWAITING_APPROVAL: frozenset({CaseStatus.PLANNING, CaseStatus.EXECUTING, CaseStatus.ESCALATED}),
    CaseStatus.EXECUTING: frozenset({CaseStatus.VERIFYING, CaseStatus.ESCALATED, CaseStatus.INTERRUPTED}),
    CaseStatus.VERIFYING: frozenset({CaseStatus.COMPLETED, CaseStatus.ESCALATED, CaseStatus.INTERRUPTED}),
    CaseStatus.INTERRUPTED: frozenset({CaseStatus.INVESTIGATING, CaseStatus.ESCALATED}),
    CaseStatus.COMPLETED: frozenset(),
    CaseStatus.ESCALATED: frozenset(),
}


class Case(Record):
    case_id: UUID = Field(default_factory=uuid4)
    environment_id: UUID
    correlation_id: UUID
    title: Text
    revision: Revision = 0
    snapshot_revision: Revision
    policy_version: Version
    status: CaseStatus = CaseStatus.CREATED
    updated_at: UtcTimestamp = Field(default_factory=utc_now)


class CaseRecord(Record):
    case_id: UUID
    environment_id: UUID
    correlation_id: UUID
    source_revision: Revision
    policy_version: Version


class Evidence(CaseRecord):
    evidence_id: UUID = Field(default_factory=uuid4)
    source: Text
    summary: Text
    status: Literal["observed", "unavailable"]


class Finding(CaseRecord):
    finding_id: UUID = Field(default_factory=uuid4)
    summary: Text
    evidence_ids: list[UUID] = Field(min_length=1)
    status: Literal["supported", "uncertain", "refuted"]


AgentRole = Literal["security", "workflow", "planner", "verifier", "coordinator"]


class AgentMessage(CaseRecord):
    message_id: UUID = Field(default_factory=uuid4)
    sender: AgentRole
    recipient: AgentRole
    content: Text
    evidence_ids: list[UUID] = Field(default_factory=list)
    status: Literal["request", "finding", "revision_request", "error"]


class Action(CaseRecord):
    action_id: UUID = Field(default_factory=uuid4)
    operation: Text
    target: Text
    preconditions: list[Text] = Field(default_factory=list)
    expected_effect: Text
    evidence_ids: list[UUID] = Field(default_factory=list)
    status: Literal["proposed", "validated", "rejected"] = "proposed"


class PlanReference(CaseRecord):
    plan_id: UUID
    plan_revision: Version
    plan_hash: PlanHash


class Plan(PlanReference):
    action_ids: list[UUID] = Field(min_length=1)
    evidence_ids: list[UUID] = Field(default_factory=list)
    status: Literal["draft", "validating", "validated", "rejected", "superseded"] = "draft"


class ValidationResult(PlanReference):
    validation_id: UUID = Field(default_factory=uuid4)
    status: Literal["passed", "failed", "inconclusive"]
    summary: Text
    evidence_ids: list[UUID] = Field(default_factory=list)


class Approval(PlanReference):
    approval_id: UUID = Field(default_factory=uuid4)
    validation_id: UUID
    operator_id: Text
    status: Literal["approved", "rejected", "invalidated"]


class ExecutionJournal(PlanReference):
    journal_id: UUID = Field(default_factory=uuid4)
    action_id: UUID
    idempotency_key: UUID
    status: Literal["pending", "running", "succeeded", "failed", "interrupted"]
    summary: Text
    evidence_ids: list[UUID] = Field(default_factory=list)


class Event(Record):
    event_id: UUID = Field(default_factory=uuid4)
    sequence: Annotated[int, Field(strict=True, ge=1)]
    environment_id: UUID
    case_id: UUID | None = None
    correlation_id: UUID
    source_revision: Revision
    case_revision: Revision | None = None
    policy_version: Version
    kind: Literal["environment_created", "case_created", "case_transitioned", "configuration_changed", "workload_changed"]
    status: Literal["recorded"] = "recorded"
    summary: Text
    evidence_ids: list[UUID] = Field(default_factory=list)


class ErrorCode(StrEnum):
    NOT_FOUND = "not_found"
    INVALID_TRANSITION = "invalid_transition"
    REVISION_CONFLICT = "revision_conflict"
    INVALID_INPUT = "invalid_input"


class ErrorResponse(Record):
    code: ErrorCode
    message: Text
    correlation_id: UUID


class RepositoryError(Exception):
    def __init__(self, code: ErrorCode, message: str, correlation_id: UUID):
        self.error = ErrorResponse(code=code, message=message, correlation_id=correlation_id)
        super().__init__(message)
