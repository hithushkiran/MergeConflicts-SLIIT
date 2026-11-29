from typing import Literal
from uuid import UUID
from pydantic import Field

from carecontinuity.broker.contracts import ManualPlan
from carecontinuity.domain.contracts import Text, PlanHash
from carecontinuity.models.contracts import Strict
from carecontinuity.verification.contracts import Check
from carecontinuity.scenarios.snapshot_contract import digest


class Recovery(Strict):
    operation: Literal["retain_restrictions_and_escalate"]
    max_revisions: Literal[1, 2]
    requires_operator_review: Literal[True]


class Proposal(Strict):
    manual: ManualPlan
    uncertainty: list[Text] = Field(min_length=1, max_length=4)
    recovery: Recovery
    previous_plan_hash: PlanHash | None
    addressed_objections: list[UUID] = Field(max_length=15)

    def content_hash(self):
        return digest(self.model_dump(mode="json"))


class TestArgs(Strict):
    plan_hash: PlanHash
    plan_revision: int = Field(strict=True, ge=1, le=3)
    optional_checks: list[Literal["broker_journal"]] = Field(max_length=1)


class Measurement(Strict):
    mode: Literal["offline-simulation", "stack"]
    evaluation_id: UUID
    plan_hash: PlanHash
    plan_revision: int
    checks: dict[str, Check]
    broker_status: Literal["succeeded", "failed", "partial"]
    optional_checks: dict[str, bool]
    # Agent output cannot create or carry approval/certification authority.
    certificate: None = None


class Objection(Strict):
    objection_id: UUID
    check: str
    evidence_id: UUID
    expected: Literal["passed"]
    observed: Literal["failed", "inconclusive", "unchecked"]
    reason: Literal["mandatory_check_not_passed"]
    plan_hash: PlanHash
    plan_revision: int


class Interpretation(Strict):
    decision: Literal["passed", "revise", "escalate"]
    objection_ids: list[UUID] = Field(max_length=15)
    uncertainty: list[Text] = Field(min_length=1, max_length=4)


class Attempt(Strict):
    proposal: Proposal
    measurement: Measurement
    objections: list[Objection]
    interpretation: Interpretation
    status: Literal["passed", "revise", "escalate"]
