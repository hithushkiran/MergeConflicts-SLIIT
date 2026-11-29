from typing import Annotated, Literal
from uuid import UUID, uuid5

from pydantic import Field, model_validator
from carecontinuity.domain.contracts import Case, Evidence, Finding, AgentMessage, Revision, Text, UtcTimestamp
from carecontinuity.models.contracts import Strict
from carecontinuity.scenarios.snapshot_contract import digest

Role = Literal["security", "workflow"]
Alias = Literal["clinician", "integration", "integration_alt", "lab", "workstation", "verification"]
Service = Literal["gateway", "integration", "lab", "fhir", "none"]
Operation = Annotated[str, Field(min_length=1, max_length=120)]


class Access(Strict):
    kind: Literal["access"] = "access"
    identity_alias: Alias
    operation: Operation
    target: Service
    decision: Literal["allow", "deny"]
    reason: Annotated[str, Field(min_length=1, max_length=120)]
    correlation_id: UUID


class Dependency(Strict):
    kind: Literal["declared_dependency", "observed_dependency"]
    identity_alias: Alias
    target: Service
    operation: Operation
    correlation_id: UUID | None = None
    outcome: Literal["declared", "observed", "failed"]

    @model_validator(mode="after")
    def separate_observed(self):
        if self.kind == "declared_dependency":
            if self.correlation_id is not None or self.outcome != "declared":
                raise ValueError("declared_is_not_observed")
        elif self.correlation_id is None or self.outcome == "declared":
            raise ValueError("observation_requires_correlation")
        return self


class Trace(Strict):
    kind: Literal["trace"] = "trace"
    service: Literal["integration", "lab"]
    operation: Operation
    correlation_id: UUID
    sequence: int | None = Field(default=None, strict=True, ge=1)


class Pending(Strict):
    kind: Literal["pending_work"] = "pending_work"
    order_id: Annotated[str, Field(pattern=r"^cc-order-[a-f0-9]{32}$")]
    message_id: Annotated[str, Field(pattern=r"^cc-msg-[a-f0-9]{32}$")]
    sequence: int = Field(strict=True, ge=1)
    status: Literal["pending", "failed"]


class Priority(Strict):
    kind: Literal["priority"] = "priority"
    pathway: Literal["CC-SYNTH-HGB"]
    required_operation: Operation


class Inventory(Strict):
    kind: Literal["inventory"] = "inventory"
    aliases: list[Alias] = Field(min_length=1, max_length=6)
    services: list[Service] = Field(min_length=1, max_length=4)


class Document(Strict):
    kind: Literal["document"] = "document"
    text: Annotated[str, Field(min_length=1, max_length=1000)]


Fact = Annotated[Access | Dependency | Trace | Pending | Priority | Inventory | Document, Field(discriminator="kind")]


def evidence_id(case_id, revision, fact):
    return uuid5(case_id, f"investigation:{revision}:" + digest(fact.model_dump(mode="json")))


class Item(Evidence):
    source: Literal["captured-gateway", "captured-trace", "declared-inventory", "operator-priority", "untrusted-document"]
    case_revision: Revision
    fact: Fact

    @model_validator(mode="after")
    def projection(self):
        origins = {"access": "captured-gateway", "observed_dependency": "captured-gateway",
                   "declared_dependency": "declared-inventory", "inventory": "declared-inventory",
                   "trace": "captured-trace", "pending_work": "captured-trace", "priority": "operator-priority", "document": "untrusted-document"}
        if self.source != origins[self.fact.kind] or self.summary != self.fact.kind + " record":
            raise ValueError("unprojected_evidence_prose")
        return self


class SharedCase(Strict):
    schema_version: Literal[1]
    synthetic: Literal[True]
    case: Case
    evidence_revision: Revision
    source_revision: Revision
    captured_at: UtcTimestamp
    evidence: list[Item] = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def bind(self):
        ids = [item.evidence_id for item in self.evidence]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate_evidence")
        for item in self.evidence:
            if (item.case_id != self.case.case_id or item.environment_id != self.case.environment_id
                    or item.case_revision != self.case.revision or item.source_revision != self.source_revision
                    or item.policy_version != self.case.policy_version
                    or item.evidence_id != evidence_id(self.case.case_id, self.evidence_revision, item.fact)):
                raise ValueError("evidence_context_or_content_mismatch")
        return self

    def content_hash(self):
        return digest(self.model_dump(mode="json"))


class View(Strict):
    case_id: UUID
    case_revision: Revision
    evidence_revision: Revision
    evidence_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    role: Role
    evidence: list[Item]


class Claim(Strict):
    evidence_id: UUID
    fact: Fact
    certainty: Literal["supported", "uncertain"]


class Restriction(Strict):
    identity_alias: Alias
    evidence_ids: list[UUID] = Field(min_length=1, max_length=8)


class DependencyProposal(Strict):
    identity_alias: Alias
    target: Service
    operation: Operation
    basis: Literal["declared_dependency", "observed_dependency"]
    evidence_ids: list[UUID] = Field(min_length=1, max_length=8)


class Risk(Strict):
    identity_alias: Alias
    target: Service
    operation: Operation = Field(description="Copy the observed_dependency operation exactly, including its method; it must also equal priority.required_operation.")
    evidence_ids: list[UUID] = Field(min_length=1, max_length=8, description=(
        "This risk's own retrieved evidence IDs must include all four: an observed_dependency matching identity_alias, target and operation; "
        "a priority with required_operation equal to operation; pending_work; and a trace whose correlation_id matches that observed_dependency. "
        "Citations in claims or messages do not substitute. Declared dependencies do not establish observed traffic. "
        "If this proof is incomplete, omit the risk and explain uncertainty and missing_information instead."))


class MessageDraft(Strict):
    recipient: Literal["planner", "security", "workflow"]
    evidence_ids: list[UUID] = Field(min_length=1, max_length=16)


class Draft(Strict):
    role: Role
    claims: list[Claim] = Field(min_length=1, max_length=20)
    uncertainty: list[Text] = Field(min_length=1, max_length=5)
    missing_information: list[Text] = Field(max_length=5)
    proposed_restrictions: list[Restriction] = Field(max_length=4)
    dependencies: list[DependencyProposal] = Field(max_length=8)
    operations_at_risk: list[Risk] = Field(max_length=4)
    messages: list[MessageDraft] = Field(min_length=1, max_length=3)


class InvestigatorFinding(Finding):
    role: Role
    evidence_revision: Revision
    evidence_hash: str
    claims: list[Claim]
    uncertainty: list[Text]
    missing_information: list[Text]
    proposed_restrictions: list[Restriction]
    dependencies: list[DependencyProposal]
    operations_at_risk: list[Risk]


class Outcome(Strict):
    finding: InvestigatorFinding
    messages: list[AgentMessage]
