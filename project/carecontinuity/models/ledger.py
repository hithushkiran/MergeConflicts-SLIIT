"""Atomic, shared per-case reservations; failed/in-flight attempts are not refunded."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

from carecontinuity.domain.contracts import utc_now
from carecontinuity.models.contracts import ModelFault, Usage


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS model_case_budgets (case_id TEXT PRIMARY KEY, limits TEXT NOT NULL, deadline REAL NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0, model_calls INTEGER NOT NULL DEFAULT 0, tool_calls INTEGER NOT NULL DEFAULT 0)")
            db.execute("CREATE TABLE IF NOT EXISTS model_call_metrics (call_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, kind TEXT NOT NULL, model_id TEXT NOT NULL, started_at TEXT NOT NULL, duration_ms REAL, status TEXT NOT NULL, usage TEXT, cost_usd REAL)")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def start(self, case_id, limits):
        serialized = limits.model_dump_json(exclude_none=True)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT OR IGNORE INTO model_case_budgets(case_id,limits,deadline) VALUES (?,?,?)",
                       (str(case_id), serialized, time.time() + limits.case_timeout_seconds))
            if db.execute("SELECT limits FROM model_case_budgets WHERE case_id=?", (str(case_id),)).fetchone()[0] != serialized:
                raise ModelFault("case_limits_cannot_be_reset")

    def remaining(self, case_id):
        with self.connection() as db:
            row = db.execute("SELECT deadline,cancelled FROM model_case_budgets WHERE case_id=?", (str(case_id),)).fetchone()
        if not row:
            raise ModelFault("case_budget_not_started")
        if row[1]:
            raise ModelFault("case_cancelled")
        remaining = row[0] - time.time()
        if remaining <= 0:
            raise ModelFault("case_deadline_exhausted")
        return remaining

    def reserve(self, case_id, kind, model_id):
        if kind not in {"model", "tool"}:
            raise ModelFault("unknown_call_kind")
        column = kind + "_calls"
        identifier = str(uuid4())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT limits,deadline,cancelled,model_calls,tool_calls FROM model_case_budgets WHERE case_id=?", (str(case_id),)).fetchone()
            if row is None:
                raise ModelFault("case_budget_not_started")
            if row[2]:
                raise ModelFault("case_cancelled")
            if row[1] <= time.time():
                raise ModelFault("case_deadline_exhausted")
            count = row[3 if kind == "model" else 4]
            if count >= json.loads(row[0])[column]:
                raise ModelFault(kind + "_budget_exhausted")
            db.execute(f"UPDATE model_case_budgets SET {column}={column}+1 WHERE case_id=?", (str(case_id),))
            db.execute("INSERT INTO model_call_metrics VALUES (?,?,?,?,?,NULL,'running',NULL,NULL)",
                       (identifier, str(case_id), kind, model_id, utc_now().isoformat()))
        return identifier

    def finish(self, identifier, duration_ms, status, usage=None):
        with self.connection() as db:
            db.execute("UPDATE model_call_metrics SET duration_ms=?,status=?,usage=? WHERE call_id=? AND status='running'",
                       (duration_ms, status, (usage or Usage()).model_dump_json(), identifier))

    def cancel(self, case_id):
        with self.connection() as db:
            db.execute("UPDATE model_case_budgets SET cancelled=1 WHERE case_id=?", (str(case_id),))

    def report(self, case_id):
        with self.connection() as db:
            row = db.execute("SELECT model_calls,tool_calls,cancelled FROM model_case_budgets WHERE case_id=?", (str(case_id),)).fetchone()
            rows = db.execute("SELECT call_id,kind,model_id,started_at,duration_ms,status,usage,cost_usd FROM model_call_metrics WHERE case_id=? ORDER BY rowid", (str(case_id),)).fetchall()
        names = ("call_id", "kind", "model_id", "started_at", "duration_ms", "status", "usage", "cost_usd")
        calls = [dict(zip(names, record)) for record in rows]
        for call in calls:
            call["usage"] = json.loads(call["usage"]) if call["usage"] else Usage().model_dump()
        model = [call for call in calls if call["kind"] == "model"]
        totals = {name: sum(call["usage"][name] for call in model) if model and all(call["usage"][name] is not None for call in model) else None
                  for name in Usage.model_fields}
        return {"case_id": str(case_id), "model_calls": row[0], "tool_calls": row[1], "cancelled": bool(row[2]),
                "usage": totals, "cost_usd": None, "calls": calls}
