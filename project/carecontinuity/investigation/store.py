import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from carecontinuity.domain.contracts import EnvironmentState, utc_now
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.ledger import Ledger
from carecontinuity.storage.repository import Repository


class Store(Ledger):
    def __init__(self, path: Path):
        with Repository(path):
            pass
        super().__init__(path)
        with self.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS investigation_cases (case_id TEXT, evidence_revision INTEGER, evidence_hash TEXT NOT NULL, record TEXT NOT NULL, PRIMARY KEY(case_id,evidence_revision))")
            db.execute("CREATE TABLE IF NOT EXISTS investigation_runs (run_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS investigation_outcomes (sequence INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, role TEXT NOT NULL, kind TEXT NOT NULL, record TEXT NOT NULL)")
            for table in ("investigation_cases", "investigation_outcomes"):
                for verb in ("UPDATE", "DELETE"):
                    db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'investigation evidence is immutable'); END")

    def register(self, shared):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT evidence_hash FROM investigation_cases WHERE case_id=? AND evidence_revision=?",
                             (str(shared.case.case_id), shared.evidence_revision)).fetchone()
            if row and row[0] != shared.content_hash():
                raise ModelFault("conflicting_shared_case_revision")
            previous = db.execute("SELECT record FROM cases WHERE case_id=?", (str(shared.case.case_id),)).fetchone()
            if previous and json.loads(previous[0]) != shared.case.model_dump(mode="json"):
                raise ModelFault("shared_case_record_changed")
            env = EnvironmentState(environment_id=shared.case.environment_id, name="captured-synthetic",
                                   revision=shared.source_revision, policy_version=shared.case.policy_version)
            db.execute("INSERT OR IGNORE INTO environments VALUES (?,?)", (str(env.environment_id), env.model_dump_json()))
            db.execute("INSERT OR IGNORE INTO cases VALUES (?,?,?)", (str(shared.case.case_id), str(env.environment_id), shared.case.model_dump_json()))
            db.execute("INSERT OR IGNORE INTO investigation_cases VALUES (?,?,?,?)", (str(shared.case.case_id), shared.evidence_revision, shared.content_hash(), shared.model_dump_json()))

    def shared(self, case_id, revision):
        with self.connection() as db:
            row = db.execute("SELECT record FROM investigation_cases WHERE case_id=? AND evidence_revision=?", (str(case_id), revision)).fetchone()
        if not row:
            raise ModelFault("shared_case_not_found")
        return SharedCase.model_validate_json(row[0])

    def begin(self, shared, model_id, mode):
        record = {"run_id": str(uuid4()), "case_id": str(shared.case.case_id), "case_revision": shared.case.revision,
                  "evidence_revision": shared.evidence_revision, "evidence_hash": shared.content_hash(),
                  "model_id": model_id, "mode": mode, "status": "running", "role": "security", "started_at": utc_now().isoformat()}
        self.save_run(record)
        return record

    def save_run(self, record):
        with self.connection() as db:
            db.execute("INSERT INTO investigation_runs VALUES (?,?) ON CONFLICT(run_id) DO UPDATE SET record=excluded.record",
                       (record["run_id"], json.dumps(record)))

    def append(self, run_id, role, kind, record):
        with self.connection() as db:
            db.execute("INSERT INTO investigation_outcomes(run_id,role,kind,record) VALUES (?,?,?,?)",
                       (run_id, role, kind, json.dumps(record)))

    def outcomes(self, run_id):
        with self.connection() as db:
            rows = db.execute("SELECT role,kind,record FROM investigation_outcomes WHERE run_id=? ORDER BY sequence", (run_id,)).fetchall()
        return [{"role": row[0], "kind": row[1], "record": json.loads(row[2])} for row in rows]
