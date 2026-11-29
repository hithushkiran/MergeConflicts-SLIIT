"""Fixed mandatory checks and revision-bound validation evidence."""

from typing import Literal
from uuid import UUID, uuid4
from pydantic import Field

from carecontinuity.domain.contracts import ValidationResult, Revision, PlanHash
from carecontinuity.hospital.contracts import Input

MANDATORY = {
    "containment.identity": "containment",
    "containment.credentials": "containment",
    "containment.administration": "containment",
    "containment.scopes": "containment",
    "continuity.submit": "continuity",
    "continuity.delivery": "continuity",
    "continuity.report": "continuity",
    "integrity.plan": "integrity",
    "integrity.first_result": "integrity",
    "integrity.idempotent_submit": "integrity",
    "integrity.duplicate": "integrity",
    "integrity.newer_result": "integrity",
    "integrity.stale": "integrity",
    "integrity.audit": "integrity",
    "integrity.stable_evaluation": "integrity",
}


class Check(Input):
    status: Literal["passed", "failed", "inconclusive", "unchecked"]
    mandatory: Literal[True] = True
    evidence_id: UUID = Field(default_factory=uuid4)
    details: dict = Field(default_factory=dict)


def certifiable(checks: dict[str, Check]) -> bool:
    return set(checks) == set(MANDATORY) and all(check.status == "passed" and check.mandatory for check in checks.values())


class Certificate(ValidationResult):
    schema_version: Literal[1] = 1
    status: Literal["passed"] = "passed"
    evaluation_id: UUID
    snapshot_id: UUID
    snapshot_hash: PlanHash
    source_runtime_revision: Revision
    preparation_id: UUID
    broker_plan_id: UUID
    broker_plan_hash: PlanHash
    broker_run_id: UUID
    evaluated_environment_id: UUID
    evaluated_candidate_revision: Revision
    evaluated_runtime_revision: Revision
    policy_hash: PlanHash
    candidate_state_hash: PlanHash
    checks_hash: PlanHash
    required_pathway: Literal["CC-SYNTH-HGB"] = "CC-SYNTH-HGB"
