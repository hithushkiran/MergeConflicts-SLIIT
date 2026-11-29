"""Fixed, locally authored synthetic smoke evidence, not evaluator expectations."""

from uuid import uuid4
from carecontinuity.models.contracts import SyntheticEvidence, Observation
from carecontinuity.models.tools import Registry, SyntheticEvidenceReader, ToolContext
from carecontinuity.storage.repository import Repository


def smoke_case(database):
    with Repository(database) as repository:
        environment = repository.create_environment("block12-synthetic-smoke")
        case = repository.create_case(environment.environment_id, "Synthetic model tool smoke")
    evidence = SyntheticEvidence(case_id=case.case_id, environment_id=case.environment_id,
        correlation_id=case.correlation_id, source_revision=environment.revision, policy_version=case.policy_version,
        source="local-synthetic-smoke", summary="Locally authored synthetic observations; no hospital data or evaluator answers.",
        status="observed", case_revision=case.revision, observations=[
            Observation(kind="gateway_decision", identity_alias="workstation", status="denied", correlation_id=uuid4()),
            Observation(kind="pending_order", identity_alias="integration", status="pending", correlation_id=uuid4())])
    context = ToolContext(case.case_id, case.revision, frozenset({Registry.permission}))
    return context, Registry(SyntheticEvidenceReader(database, evidence))
