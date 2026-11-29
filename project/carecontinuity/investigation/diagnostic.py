"""Explicit single-use diagnostic budget, bound to an unchanged recorded case."""

from uuid import UUID

from carecontinuity.investigation.reuse import revalidate_security
from carecontinuity.investigation.store import Store
from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.ledger import Ledger
from carecontinuity.scenarios.snapshot_contract import digest


class DiagnosticStore(Store):
    def __init__(self, path, identifier, shared, source_run, model_id, mode, limits):
        super().__init__(path)
        try:
            self.diagnostic_id = UUID(str(identifier))
        except Exception:
            raise ModelFault("invalid_diagnostic_attempt_id") from None
        self.source_case_id = shared.case.case_id
        if (self.diagnostic_id == self.source_case_id or limits.model_calls != 2 or limits.tool_calls != 1
                or limits.request_timeout_seconds > 30 or limits.case_timeout_seconds > 180):
            raise ModelFault("invalid_diagnostic_budget")
        self._source_not_cancelled()
        revalidate_security(self, shared, source_run, model_id, mode)
        record = digest({"case_id": str(shared.case.case_id), "evidence_hash": shared.content_hash(),
                        "source_run": source_run, "model_id": model_id, "mode": mode, "limits": limits.model_dump(exclude_none=True)})
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS investigation_diagnostic_budgets (diagnostic_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, source_run TEXT NOT NULL, binding_hash TEXT NOT NULL, claimed INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE TRIGGER IF NOT EXISTS diagnostic_binding_immutable BEFORE UPDATE OF case_id,source_run,binding_hash ON investigation_diagnostic_budgets BEGIN SELECT RAISE(ABORT,'diagnostic binding is immutable'); END")
            db.execute("CREATE TRIGGER IF NOT EXISTS diagnostic_no_delete BEFORE DELETE ON investigation_diagnostic_budgets BEGIN SELECT RAISE(ABORT,'diagnostic budget is immutable'); END")
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT binding_hash FROM investigation_diagnostic_budgets WHERE diagnostic_id=?", (str(self.diagnostic_id),)).fetchone()
            if previous and previous[0] != record:
                raise ModelFault("diagnostic_binding_mismatch")
            if not previous and db.execute("SELECT 1 FROM model_case_budgets WHERE case_id=?", (str(self.diagnostic_id),)).fetchone():
                raise ModelFault("diagnostic_budget_id_conflict")
            db.execute("INSERT OR IGNORE INTO investigation_diagnostic_budgets(diagnostic_id,case_id,source_run,binding_hash) VALUES (?,?,?,?)",
                       (str(self.diagnostic_id), str(shared.case.case_id), source_run, record))

    def _source_not_cancelled(self):
        with self.connection() as db:
            row = db.execute("SELECT cancelled FROM model_case_budgets WHERE case_id=?", (str(self.source_case_id),)).fetchone()
        if not row or row[0]:
            raise ModelFault("case_cancelled")

    def _scope(self, case_id):
        if case_id != self.source_case_id:
            raise ModelFault("diagnostic_case_scope_mismatch")

    def start(self, case_id, limits):
        self._scope(case_id)
        Ledger.start(self, self.diagnostic_id, limits)

    def remaining(self, case_id):
        self._scope(case_id)
        self._source_not_cancelled()
        return Ledger.remaining(self, self.diagnostic_id)

    def reserve(self, case_id, kind, model_id):
        self.remaining(case_id)
        return Ledger.reserve(self, self.diagnostic_id, kind, model_id)

    def cancel(self, case_id):
        self._scope(case_id)
        Ledger.cancel(self, self.diagnostic_id)

    def report(self, case_id):
        self._scope(case_id)
        return {**Ledger.report(self, self.diagnostic_id), "case_id": str(case_id),
                "diagnostic_attempt_id": str(self.diagnostic_id), "budget_scope": "authorized_diagnostic"}

    def begin(self, shared, model_id, mode):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE investigation_diagnostic_budgets SET claimed=1 WHERE diagnostic_id=? AND claimed=0", (str(self.diagnostic_id),)).rowcount != 1:
                raise ModelFault("diagnostic_attempt_already_used")
        run = super().begin(shared, model_id, mode)
        run["diagnostic_attempt_id"] = str(self.diagnostic_id)
        return run
