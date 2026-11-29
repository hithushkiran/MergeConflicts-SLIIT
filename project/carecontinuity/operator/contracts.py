from typing import Literal, get_args
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Start(Strict):
    case_id: UUID
    source_revision: int = Field(strict=True, ge=0)
    environment: Literal["demo"] = "demo"
    model_mode: Literal["offline"] = "offline"


class Resume(Strict):
    approval_id: UUID | None = None


class Scenario(Strict):
    fixture: Literal["dev01", "dev02", "dev03"]


class Decision(Strict):
    review_id: UUID
    plan_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    plan_revision: int = Field(strict=True, ge=1, le=3)


class Order(Strict):
    patient_id: str = Field(pattern=r"^[A-Za-z0-9.-]{1,64}$")
    idempotency_key: UUID


class Process(Strict):
    message_sequence: int = Field(strict=True, ge=1, le=1000)


ErrorCode = Literal[
    "operator_credentials_required", "operator_credentials_not_configured", "operation_not_enabled",
    "operator_operation_unavailable", "mutation_conflict", "run_not_found", "case_not_found",
    "checkpoint_required", "checkpoint_binding_mismatch", "candidate_outcome_uncertain_requires_review",
    "server_side_approval_required", "operator_rejected_execution", "approval_stale_state",
    "approval_binding_mismatch", "stored_approval_binding_invalid", "review_binding_mismatch",
    "completed_review_required", "run_terminal", "run_not_resumable", "case_cancelled",
    "case_deadline_exhausted", "execution_deadline_exhausted", "model_budget_exhausted", "tool_budget_exhausted",
    "source_case_revision_mismatch", "pending_synthetic_order_required", "offline_fixture_unavailable",
    "scenario_reset_required", "offline_workflow_unavailable", "operator_host_backend_unavailable",
    "operator_catalog_unavailable", "workflow_request_rejected", "invalid_request", "invalid_order_id",
    "route_not_found", "method_not_allowed", "request_failed", "case_limits_cannot_be_reset",
    "operator_decision_is_final", "case_already_bound_to_graph_run",
]


class ErrorBody(Strict):
    error: ErrorCode
    correlation_id: UUID


class ApiFault(Exception):
    def __init__(self, code, status=409):
        self.code = code if code in get_args(ErrorCode) else "operator_operation_unavailable"
        self.status = status
        super().__init__(self.code)
