import json
import time
from uuid import UUID

from carecontinuity.investigation.store import Store
from carecontinuity.models.contracts import ModelFault
from carecontinuity.scenarios.snapshot_contract import digest


class FlowStore(Store):
    def __init__(self, path):
        super().__init__(path)
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS orchestration_runs (run_id TEXT PRIMARY KEY, case_id TEXT UNIQUE NOT NULL, record TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS orchestration_results (run_id TEXT, node_key TEXT, record TEXT NOT NULL, PRIMARY KEY(run_id,node_key))")
            for table in ("orchestration_runs", "orchestration_results"):
                for verb in ("UPDATE", "DELETE"):
                    db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'orchestration binding/result is immutable'); END")
            db.execute("CREATE TABLE IF NOT EXISTS orchestration_world (run_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, record TEXT NOT NULL)")

    def create(self, shared, run_id, limits, fixture="normal", *, snapshot_id=None, backend="offline-simulation"):
        run_id = str(UUID(str(run_id)))
        self.register(shared)
        record = {"run_id": run_id, "case_id": str(shared.case.case_id), "evidence_hash": shared.content_hash(),
                  "evidence_revision": shared.evidence_revision, "limits": limits.model_dump(exclude_none=True), "fixture": fixture,
                  "max_plan_attempts": 3, "mode": "offline-simulation"}
        if snapshot_id is not None:
            record.update(snapshot_id=str(UUID(str(snapshot_id))), backend=backend)
        with self.connection() as db:
            binding = db.execute("SELECT run_id FROM orchestration_runs WHERE case_id=?", (record["case_id"],)).fetchone()
            if binding and binding[0] != run_id:
                raise ModelFault("case_already_bound_to_graph_run")
            old = db.execute("SELECT record FROM orchestration_runs WHERE run_id=?", (run_id,)).fetchone()
            if old and json.loads(old[0]) != record:
                raise ModelFault("run_binding_conflict")
            db.execute("INSERT OR IGNORE INTO orchestration_runs VALUES (?,?,?)", (run_id, record["case_id"], json.dumps(record)))
        self.start(shared.case.case_id, limits)
        return record

    def run(self, run_id):
        with self.connection() as db:
            row = db.execute("SELECT record FROM orchestration_runs WHERE run_id=?", (str(UUID(str(run_id))),)).fetchone()
        if not row:
            raise ModelFault("orchestration_run_not_found")
        return json.loads(row[0])

    def cached(self, run_id, key):
        with self.connection() as db:
            row = db.execute("SELECT record FROM orchestration_results WHERE run_id=? AND node_key=?", (run_id,key)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, run_id, key, value):
        with self.connection() as db:
            db.execute("INSERT OR IGNORE INTO orchestration_results VALUES (?,?,?)", (run_id,key,json.dumps(value)))
        if self.cached(run_id, key) != value:
            raise ModelFault("orchestration_result_conflict")

    def binding(self, state):
        return digest({key: state[key] for key in ("run_id", "case_id", "evidence_hash", "attempt")})

    def check_cancellation(self, run_id):
        record = self.run(run_id)
        with self.connection() as db:
            row = db.execute("SELECT cancelled FROM model_case_budgets WHERE case_id=?", (record["case_id"],)).fetchone()
        if not row:
            raise ModelFault("case_budget_not_started")
        if row[0]:
            raise ModelFault("case_cancelled")
        return record

    def pause_for_approval(self, run_id):
        self.check_cancellation(run_id)
        if not self.cached(run_id, "approval_wait"):
            if not self.cached(run_id, "review"):
                raise ModelFault("completed_review_required")
            remaining = self.remaining(self.run(run_id)["case_id"])
            self.save(run_id, "approval_wait", {"paused_at": time.time(), "planning_seconds_remaining": remaining})

    def begin_execution(self, run_id, approval_id):
        record = self.check_cancellation(run_id)
        if not self.cached(run_id, "approval_wait"):
            raise ModelFault("completed_review_required")
        old = self.cached(run_id, "execution_phase")
        if old:
            if old["approval_id"] != approval_id:
                raise ModelFault("execution_phase_approval_conflict")
        else:
            started = time.time()
            self.save(run_id, "execution_phase", {"approval_id": approval_id, "started_at": started,
                "deadline": started + record["limits"]["case_timeout_seconds"]})
        self.remaining_for_run(run_id)

    def remaining_for_run(self, run_id):
        record = self.check_cancellation(run_id)
        phase = self.cached(run_id, "execution_phase")
        if phase:
            remaining = phase["deadline"] - time.time()
            if remaining <= 0:
                raise ModelFault("execution_deadline_exhausted")
            return remaining
        return self.remaining(record["case_id"])
