"""Trusted operator adapter to existing approval/broker/post-check boundaries.

Not registered by the offline graph CLI. Requires an authenticated Controller.
"""
import approval
from carecontinuity.models.contracts import ModelFault
from carecontinuity.verification.contracts import Check, certifiable


class StackEffects:
    def __init__(self, source, *, before_action=None):
        self.source = source
        self.before_action = before_action
    def review(self, state):
        value = approval.review(self.source, state["attempt"]["measurement"]["evaluation_id"])
        if value["manual_plan"]["plan"]["plan_hash"] != state["proposal"]["manual"]["plan"]["plan_hash"]:
            raise ModelFault("approval_plan_binding_mismatch")
        return value
    def _bound(self, state, approval_id):
        try:
            store, decision, review, manual = approval.approved_context(self.source, approval_id)
        except RuntimeError as error:
            code = str(error)
            raise ModelFault(code if code in {"server_side_approval_required", "operator_rejected_execution"}
                             else "stored_approval_binding_invalid") from None
        if (str(decision.case_id) != state["case_id"] or decision.plan_hash != state["proposal"]["manual"]["plan"]["plan_hash"]
                or review["review_id"] != state["review"]["review_id"]):
            raise ModelFault("approval_binding_mismatch")
        return store, decision, review
    def authorize(self, state, approval_id):
        _, decision, review = self._bound(state, approval_id)
        with self.source.mutation_guard():
            try:
                approval.check_bindings(self.source, review)
            except RuntimeError:
                raise ModelFault("approval_stale_state") from None
        return decision.model_dump(mode="json")
    def execute(self, state, approval_id, *, after_commit=None):
        # Existing execute rechecks bindings under the demo guard and owns
        # intent/outcome journals, partial recovery and mandatory post-checks.
        store, _, _ = self._bound(state, approval_id)
        previous = store.execution(approval_id)
        if not previous or previous["status"] not in {"succeeded", "escalated"}:
            self.authorize(state, approval_id)
        if self.before_action is not None:
            return approval.execute(self.source, approval_id, _before_action=self.before_action)
        return approval.execute(self.source, approval_id)
    def post_check(self, state):
        receipt = state["execution"]
        checks = {key: Check.model_validate(value) for key,value in receipt.get("post_checks",{}).get("checks",{}).items()}
        return {"mode": "stack", "passed": receipt["status"] == "succeeded" and certifiable(checks),
                "checks": {key:value.model_dump(mode="json") for key,value in checks.items()},
                "restrictions_retained": receipt.get("restrictions_retained")}
