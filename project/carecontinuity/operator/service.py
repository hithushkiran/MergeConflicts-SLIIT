"""One executor thread; durable admission precedes scheduling. Reads stay available."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Lock
from uuid import UUID

from carecontinuity.models.contracts import ModelFault
from .contracts import ApiFault
from .records import Records, TERMINAL
from .redaction import redact


class Service:
    def __init__(self, folder, backend):
        self.folder, self.backend = folder, backend
        self.records = Records(folder / "api.sqlite3")
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="carecontinuity-operator")
        self.gate = Lock()
        self.worker_lock = None

    def startup(self):
        from carecontinuity.orchestration.graph import run_lock
        self.worker_lock = run_lock(self.folder / "api-worker.lock")
        self.worker_lock.__enter__()  # A second API worker cannot reconcile a live worker's jobs.
        self.records.recover()

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=True)
        if self.worker_lock:
            self.worker_lock.__exit__(None, None, None)
            self.worker_lock = None

    @contextmanager
    def admission(self):
        if not self.gate.acquire(blocking=False):
            raise ApiFault("mutation_conflict")
        try:
            yield
        finally:
            self.gate.release()

    def start(self, request):
        with self.admission():
            record = self.records.create(request)
            self.executor.submit(self._work, record, None)
            return self.public(record)

    def _work(self, record, resume):
        identifier = record["run_id"]
        if self.records.get(identifier)["status"] == "cancelling":
            self.records.update(identifier, status="cancelled", release=True)
            return
        current = self.records.update(identifier, status="running", phase="initializing", preserve_cancellation=True)
        if current["status"] == "cancelling":
            self.records.update(identifier, status="cancelled", phase="cancelled", release=True)
            return
        try:
            def progress(node, status):
                # Cancellation can arrive before the graph ledger is initialized.
                if self.records.get(identifier)["status"] == "cancelling":
                    self.backend.cancel(record)
                    raise ModelFault("case_cancelled")
                self.records.update(identifier, phase=node, kind="node")
            state = self.backend.run(record, resume, progress)
            # LangGraph's runtime Interrupt wrapper is not an application record;
            # the actual pause remains in the SQLite checkpoint.
            state = {key: value for key, value in state.items() if key != "__interrupt__"}
            status = state.get("status", "escalated")
            if self.records.get(identifier)["status"] == "cancelling":
                self.backend.cancel(record)
                status = "cancelled"
            uncertain = self.backend.uncertain(record)
            self.records.update(identifier, status="interrupted" if uncertain else status,
                phase="reconciliation_required" if uncertain else status, state=state,
                error="candidate_outcome_uncertain_requires_review" if uncertain else state.get("error"),
                release=status in TERMINAL and not uncertain)
        except Exception as error:
            code = safe_error(error)
            uncertain = self.backend.uncertain(record)
            cancelled = self.records.get(identifier)["status"] == "cancelling"
            status = "interrupted" if uncertain else "cancelled" if cancelled else "escalated"
            self.records.update(identifier, status=status, phase=status, error=code,
                                release=not uncertain)

    def public(self, record):
        return redact({key: record.get(key) for key in ("run_id", "case_id", "environment", "source_revision", "model_mode", "status", "phase", "created_at", "updated_at", "error")}
                      | {"backend_mode": self.backend.mode})

    def status(self, identifier):
        return self.public(self.records.get(str(identifier)))

    def overview(self):
        busy, active = self.records.active()
        return {"status": "ok", "access": "operator", "backend_mode": self.backend.mode,
                "model_mode": "offline", "mutation_busy": busy,
                "active_run": self.public(active) if active else None}

    def cancel(self, identifier):
        with self.admission():
            record = self.records.get(str(identifier))
            if record["status"] in TERMINAL:
                return self.public(record)
            self.backend.cancel(record)
            uncertain = self.backend.uncertain(record)
            active = record["status"] in {"running", "queued", "cancelling"}
            return self.public(self.records.update(record["run_id"],
                status="cancelling" if active else "interrupted" if uncertain else "cancelled",
                phase="cancelling" if active else "reconciliation_required" if uncertain else "cancelled",
                release=not active and not uncertain, kind="cancel_requested", preserve_terminal=True))

    def decide(self, identifier, decision, binding):
        with self.admission():
            record = self.records.get(str(identifier))
            if record["status"] not in {"awaiting_approval", "interrupted"}:
                raise ApiFault("completed_review_required")
            state = self.backend.state(record).values
            plan = state.get("proposal", {}).get("manual", {}).get("plan", {})
            if (str(binding["review_id"]) != state.get("review", {}).get("review_id")
                    or binding["plan_hash"] != plan.get("plan_hash") or binding["plan_revision"] != plan.get("plan_revision")):
                raise ApiFault("review_binding_mismatch")
            result = self.backend.decide(record, decision)
            self.records.update(record["run_id"], kind="decision", phase=decision,
                                status="rejected" if decision == "rejected" else "awaiting_approval",
                                release=decision == "rejected")
            return redact(result)

    def resume(self, identifier, approval_id):
        with self.admission():
            record = self.records.get(str(identifier))
            if record["status"] not in {"awaiting_approval", "interrupted", "succeeded"}:
                raise ApiFault("run_not_resumable")
            state = self.backend.resume_check(record, approval_id)
            if record["status"] == "succeeded":
                return self.public(record)  # Already completed; no scheduling or effects.
            self.records.claim_run(record["run_id"])
            record = self.records.update(record["run_id"], status="queued", phase="resume_queued", kind="resume_requested", recovering=True)
            self.executor.submit(self._work, record, {"approval_id": str(approval_id)} if approval_id else None)
            return self.public(record)

    def mutate(self, operation, environment, data, identifier=None):
        with self.admission(), self.records.manual():
            return redact(self.backend.mutate(operation, environment, data, identifier))

    def views(self, identifier):
        record = self.records.get(str(identifier))
        state = self.backend.inspect(record)
        proposal = state.get("proposal", {})
        review = state.get("review", {})
        diff = review.get("plan_diff")
        if diff is None and proposal and self.backend.mode == "offline-simulation":
            import json, sys
            from .backend import ROOT
            sys.path.insert(0, str(ROOT / "infra")) if str(ROOT / "infra") not in sys.path else None
            import broker
            from carecontinuity.broker.contracts import ManualPlan
            with self.backend.flow.connection() as db:
                row = db.execute("SELECT record FROM orchestration_world WHERE run_id=?", (record["run_id"],)).fetchone()
            if row and not state.get("execution"):
                diff = broker.preview_actions(ManualPlan.model_validate(proposal["manual"]), json.loads(row[0]))
        try:
            shared = self.backend.flow.shared(UUID(record["case_id"]), 1).model_dump(mode="json")
            evidence = shared["evidence"]
        except ModelFault:
            evidence = []
        return redact({"run": self.public(record), "findings": {role: state.get(role) for role in ("security", "workflow")},
            "plan": proposal, "diff": diff, "validation": state.get("attempt", {}).get("measurement"),
            "review": review, "evidence": evidence, "execution": state.get("execution"), "post_checks": state.get("post_checks"),
            "journal": self.backend.journal(record, state), "decision": self.backend.decision(record, state)})


def safe_error(error):
    # Codes from known boundaries only; never echo arbitrary exception messages.
    allowed = {"case_cancelled", "case_deadline_exhausted", "execution_deadline_exhausted", "model_budget_exhausted",
        "tool_budget_exhausted", "source_case_revision_mismatch", "pending_synthetic_order_required", "checkpoint_required",
        "server_side_approval_required", "operator_rejected_execution", "approval_stale_state", "approval_binding_mismatch",
        "candidate_outcome_uncertain_requires_review", "operator_host_backend_unavailable", "completed_review_required",
        "run_terminal", "checkpoint_binding_mismatch", "case_limits_cannot_be_reset", "operator_decision_is_final"}
    allowed.add("case_already_bound_to_graph_run")
    code = str(error)
    return code if isinstance(error, (ModelFault, ApiFault)) and code in allowed else "operator_operation_unavailable"
