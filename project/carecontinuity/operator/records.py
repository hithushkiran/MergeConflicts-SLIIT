"""Explicit SQLite extension for jobs, a global mutation lease and polling events."""
import json
from contextlib import contextmanager
from uuid import uuid4
from carecontinuity.models.ledger import Ledger
from carecontinuity.domain.contracts import utc_now
from .contracts import ApiFault


TERMINAL = {"succeeded", "rejected", "cancelled", "escalated", "budget_exhausted"}


class Records(Ledger):
    def __init__(self, path):
        super().__init__(path)
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS operator_runs (run_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, status TEXT NOT NULL, record TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS operator_mutation_lease (singleton INTEGER PRIMARY KEY CHECK(singleton=1), owner TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS operator_events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, case_id TEXT NOT NULL, record TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS operator_events_case_sequence ON operator_events(case_id,sequence)")
            for verb in ("UPDATE", "DELETE"):
                db.execute(f"CREATE TRIGGER IF NOT EXISTS operator_events_no_{verb.lower()} BEFORE {verb} ON operator_events BEGIN SELECT RAISE(ABORT,'operator events are append-only'); END")

    def _event(self, db, record, kind, **data):
        value = {"event_id": str(uuid4()), "run_id": record["run_id"], "case_id": record["case_id"],
                 "created_at": utc_now().isoformat(), "kind": kind, **data}
        db.execute("INSERT INTO operator_events(run_id,case_id,record) VALUES (?,?,?)",
                   (record["run_id"], record["case_id"], json.dumps(value)))

    def _claim(self, db, owner):
        row = db.execute("SELECT owner FROM operator_mutation_lease WHERE singleton=1").fetchone()
        if row and row[0] != owner:
            raise ApiFault("mutation_conflict")
        db.execute("INSERT OR IGNORE INTO operator_mutation_lease VALUES (1,?)", (owner,))

    def create(self, request):
        now = utc_now().isoformat()
        record = {**request, "run_id": str(uuid4()), "status": "queued", "phase": "queued", "created_at": now,
                  "updated_at": now, "state": {}, "error": None, "model_mode": "offline"}
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._claim(db, record["run_id"])
            db.execute("INSERT INTO operator_runs VALUES (?,?,?,?)", (record["run_id"], record["case_id"], "queued", json.dumps(record)))
            self._event(db, record, "queued", status="queued")
        return record

    def get(self, run_id):
        with self.connection() as db:
            row = db.execute("SELECT record FROM operator_runs WHERE run_id=?", (str(run_id),)).fetchone()
        if not row:
            raise ApiFault("run_not_found", 404)
        return json.loads(row[0])

    def active(self):
        with self.connection() as db:
            row = db.execute("SELECT owner FROM operator_mutation_lease WHERE singleton=1").fetchone()
            run = db.execute("SELECT record FROM operator_runs WHERE run_id=?", (row[0],)).fetchone() if row else None
        return bool(row), json.loads(run[0]) if run else None

    def update(self, run_id, *, release=False, kind="status", preserve_terminal=False, preserve_cancellation=False, **fields):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT record FROM operator_runs WHERE run_id=?", (run_id,)).fetchone()
            if not row:
                raise ApiFault("run_not_found", 404)
            if preserve_terminal and json.loads(row[0])["status"] in TERMINAL:
                return json.loads(row[0])
            if preserve_cancellation and json.loads(row[0])["status"] == "cancelling":
                return json.loads(row[0])
            record = {**json.loads(row[0]), **fields, "updated_at": utc_now().isoformat()}
            db.execute("UPDATE operator_runs SET status=?,record=? WHERE run_id=?", (record["status"], json.dumps(record), run_id))
            self._event(db, record, kind, status=record["status"], phase=record["phase"], error=record.get("error"))
            if release:
                db.execute("DELETE FROM operator_mutation_lease WHERE owner=?", (run_id,))
        return record

    def claim_run(self, run_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._claim(db, run_id)

    @contextmanager
    def manual(self):
        owner = "manual:" + str(uuid4())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self._claim(db, owner)
        try:
            yield
        finally:
            with self.connection() as db:
                db.execute("DELETE FROM operator_mutation_lease WHERE owner=?", (owner,))

    def recover(self):
        with self.connection() as db:
            rows = db.execute("SELECT run_id FROM operator_runs WHERE status IN ('queued','running','cancelling')").fetchall()
        for (run_id,) in rows:
            self.update(run_id, status="interrupted", phase="interrupted", error="process_interrupted", kind="recovered")

    def events(self, case_id, after, limit):
        with self.connection() as db:
            rows = db.execute("SELECT sequence,record FROM operator_events WHERE case_id=? AND sequence>? ORDER BY sequence LIMIT ?", (str(case_id), after, limit)).fetchall()
        values = [{**json.loads(row[1]), "sequence": row[0]} for row in rows]
        return {"events": values, "next_cursor": values[-1]["sequence"] if values else after}
