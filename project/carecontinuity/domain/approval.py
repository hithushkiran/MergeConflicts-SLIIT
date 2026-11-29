"""Server-owned decision bindings for the manual operator workflow."""

from uuid import UUID
from carecontinuity.domain.contracts import Approval, PlanHash, Revision


class BoundApproval(Approval):
    review_id: UUID
    snapshot_id: UUID
    snapshot_hash: PlanHash
    demo_runtime_revision: Revision
    demo_state_hash: PlanHash
    case_revision: Revision
    certificate_hash: PlanHash

