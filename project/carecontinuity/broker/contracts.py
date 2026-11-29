"""Typed allowlist around the shared Action/Plan records; no arbitrary arguments."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator
from carecontinuity.domain.contracts import Action, Plan, Revision, PlanHash
from carecontinuity.hospital.contracts import Input, Identifier, Sequence
from carecontinuity.scenarios.snapshot_contract import digest


class Empty(Input):
    pass


class Restrict(Action):
    operation: Literal["restrict_identity"]
    target: Literal["workstation", "integration"]
    arguments: Empty


class Activate(Action):
    operation: Literal["activate_connector"]
    target: Literal["integration_alt"]
    arguments: Empty


class SwitchArgs(Input):
    connector: Literal["integration_alt"]


class Switch(Action):
    operation: Literal["switch_connector"]
    target: Literal["integration"]
    arguments: SwitchArgs


class ScopeArgs(Input):
    method: Literal["PUT"]
    path: Literal["/fhir/ServiceRequest/{id}", "/fhir/Observation/{id}", "/fhir/DiagnosticReport/{id}"]


class Grant(Action):
    operation: Literal["grant_scope"]
    target: Literal["integration_alt"]
    arguments: ScopeArgs


class RetryArgs(Input):
    mode: Literal["selected_pending_once"]


class Retry(Action):
    operation: Literal["configure_retry"]
    target: Literal["integration"]
    arguments: RetryArgs


class ReplayArgs(Input):
    message_id: Identifier
    message_sequence: Sequence


class Replay(Action):
    operation: Literal["replay_pending"]
    target: Identifier
    arguments: ReplayArgs


BrokerAction = Annotated[Restrict | Activate | Switch | Grant | Retry | Replay, Field(discriminator="operation")]


class BrokerPlan(Input):
    schema_version: Literal[1]
    target_environment: Literal["candidate"]
    snapshot_id: UUID
    preparation_id: UUID
    candidate_revision: Revision
    candidate_runtime_revision: Revision
    candidate_state_hash: PlanHash
    plan: Plan
    actions: list[BrokerAction] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def ordered_context(self):
        if self.plan.action_ids != [action.action_id for action in self.actions] or len(set(self.plan.action_ids)) != len(self.actions):
            raise ValueError("action_order_or_duplicates_invalid")
        for action in self.actions:
            if any(getattr(action, key) != getattr(self.plan, key) for key in
                   ("case_id", "environment_id", "source_revision", "policy_version")):
                raise ValueError("action_plan_context_mismatch")
            if action.status == "rejected" or set(action.preconditions) - {"candidate_prepared", "message_pending", "replacement_active"}:
                raise ValueError("unsupported_precondition_or_rejected_action")
            if "candidate_prepared" not in action.preconditions:
                raise ValueError("candidate_prepared_precondition_required")
        if self.plan.status not in {"draft", "validated"} or sum(action.operation == "replay_pending" for action in self.actions) > 1:
            raise ValueError("plan_status_or_replay_count_invalid")
        return self

    def content_hash(self) -> str:
        value = self.model_dump(mode="json")
        value["plan"].pop("plan_hash")
        return digest(value)


class ManualPlan(Input):
    """Portable candidate intent shared by operator and agent validation."""
    schema_version: Literal[1]
    target_environment: Literal["candidate"]
    snapshot_id: UUID
    plan: Plan
    actions: list[BrokerAction] = Field(min_length=1, max_length=10)

    def content_hash(self):
        value = self.model_dump(mode="json")
        value["plan"].pop("plan_hash")
        return digest(value)

    @model_validator(mode="after")
    def shape_and_hash(self):
        BrokerPlan(schema_version=1, target_environment="candidate", snapshot_id=self.snapshot_id,
            preparation_id=UUID(int=0), candidate_revision=0, candidate_runtime_revision=0, candidate_state_hash="0" * 64,
            plan=self.plan, actions=self.actions)
        if self.plan.plan_hash != self.content_hash():
            raise ValueError("manual_plan_hash_mismatch")
        return self
