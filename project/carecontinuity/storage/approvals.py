"""Small explicit SQLite extension: immutable reviews/decisions and durable runs."""

import json


class ApprovalStore:
    def __init__(self, repository):
        self.repository = repository
        self.connection = repository._connection
        with repository._transaction():
            self.connection.execute("CREATE TABLE IF NOT EXISTS operator_reviews (review_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
            self.connection.execute("CREATE TABLE IF NOT EXISTS operator_approvals (approval_id TEXT PRIMARY KEY, review_id TEXT UNIQUE NOT NULL, record TEXT NOT NULL)")
            self.connection.execute("CREATE TABLE IF NOT EXISTS demo_executions (approval_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
            for table in ("operator_reviews", "operator_approvals"):
                for verb in ("UPDATE", "DELETE"):
                    self.connection.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'operator decisions are immutable'); END")

    def review(self, identifier):
        return self._get("operator_reviews", "review_id", identifier)

    def approval(self, identifier):
        return self._get("operator_approvals", "approval_id", identifier)

    def decision(self, identifier):
        return self._get("operator_approvals", "review_id", identifier)

    def execution(self, identifier):
        return self._get("demo_executions", "approval_id", identifier)

    def _get(self, table, column, identifier):
        row = self.connection.execute(f"SELECT record FROM {table} WHERE {column}=?", (str(identifier),)).fetchone()
        return json.loads(row[0]) if row else None

    def save_review(self, value):
        with self.repository._transaction():
            self.connection.execute("INSERT INTO operator_reviews VALUES (?,?)", (value["review_id"], json.dumps(value)))

    def save_decision(self, value):
        with self.repository._transaction():
            self.connection.execute("INSERT INTO operator_approvals VALUES (?,?,?)", (value["approval_id"], value["review_id"], json.dumps(value)))

    def save_execution(self, value):
        with self.repository._transaction():
            current = self.execution(value["approval_id"])
            if current and current["status"] in {"succeeded", "escalated"}:
                raise RuntimeError("completed_demo_execution_is_immutable")
            self.connection.execute("INSERT INTO demo_executions VALUES (?,?) ON CONFLICT(approval_id) DO UPDATE SET record=excluded.record",
                                    (value["approval_id"], json.dumps(value)))
