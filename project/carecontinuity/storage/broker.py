"""Explicit broker tables, transactional intent/outcome checkpoints and append-only evidence."""

import json


class BrokerStore:
    def __init__(self, repository):
        self.repository = repository
        self.connection = repository._connection
        with repository._transaction():
            self.connection.execute("CREATE TABLE IF NOT EXISTS broker_plans (plan_id TEXT, revision INTEGER, plan_hash TEXT NOT NULL, record TEXT NOT NULL, PRIMARY KEY(plan_id,revision))")
            self.connection.execute("CREATE TABLE IF NOT EXISTS broker_runs (run_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
            self.connection.execute("CREATE TABLE IF NOT EXISTS broker_journal (sequence INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, action_id TEXT NOT NULL, record TEXT NOT NULL)")
            self.connection.execute("CREATE TRIGGER IF NOT EXISTS broker_journal_no_update BEFORE UPDATE ON broker_journal BEGIN SELECT RAISE(ABORT,'broker journal is append-only'); END")
            self.connection.execute("CREATE TRIGGER IF NOT EXISTS broker_journal_no_delete BEFORE DELETE ON broker_journal BEGIN SELECT RAISE(ABORT,'broker journal is append-only'); END")

    def check_revision(self, request):
        plan = request.plan
        row = self.connection.execute("SELECT revision,plan_hash FROM broker_plans WHERE plan_id=? ORDER BY revision DESC LIMIT 1", (str(plan.plan_id),)).fetchone()
        if row and (plan.plan_revision < row[0] or (plan.plan_revision == row[0] and plan.plan_hash != row[1])):
            raise RuntimeError("stale_or_conflicting_plan_revision")

    def register(self, request):
        with self.repository._transaction():
            self.check_revision(request)
            self.connection.execute("INSERT OR IGNORE INTO broker_plans VALUES (?,?,?,?)",
                (str(request.plan.plan_id), request.plan.plan_revision, request.plan.plan_hash, request.model_dump_json()))

    def run(self, identifier):
        row = self.connection.execute("SELECT record FROM broker_runs WHERE run_id=?", (identifier,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, run, entry=None):
        with self.repository._transaction():
            if entry is not None:
                self.connection.execute("INSERT INTO broker_journal(run_id,action_id,record) VALUES (?,?,?)",
                    (run["run_id"], entry["journal"]["action_id"], json.dumps(entry)))
            self.connection.execute("INSERT INTO broker_runs VALUES (?,?) ON CONFLICT(run_id) DO UPDATE SET record=excluded.record",
                                    (run["run_id"], json.dumps(run)))

    def journal(self, identifier):
        return [{"sequence": row[0], **json.loads(row[1])} for row in self.connection.execute(
            "SELECT sequence,record FROM broker_journal WHERE run_id=? ORDER BY sequence", (identifier,))]
