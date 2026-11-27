"""Workflow extension migration 1, sharing the application SQLite transaction code."""

import hashlib
import json
from pathlib import Path

from carecontinuity.storage.repository import Repository
from carecontinuity.hospital.contracts import Order, timestamp

MIGRATION = (
    "CREATE TABLE workflow_orders (order_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE, record TEXT NOT NULL)",
    "CREATE TABLE workflow_lab_messages (order_id TEXT NOT NULL, message_sequence INTEGER NOT NULL, record TEXT NOT NULL, PRIMARY KEY(order_id, message_sequence))",
    "CREATE TABLE workflow_traces (sequence INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL, record TEXT NOT NULL)",
    "CREATE TRIGGER workflow_traces_no_update BEFORE UPDATE ON workflow_traces BEGIN SELECT RAISE(ABORT, 'workflow traces are append-only'); END",
    "CREATE TRIGGER workflow_traces_no_delete BEFORE DELETE ON workflow_traces BEGIN SELECT RAISE(ABORT, 'workflow traces are append-only'); END",
)


class WorkflowStore(Repository):
    def __init__(self, path: Path):
        super().__init__(path)
        try:
            with self._transaction():
                self._connection.execute("CREATE TABLE IF NOT EXISTS workflow_schema (version INTEGER PRIMARY KEY)")
                row = self._connection.execute("SELECT version FROM workflow_schema").fetchone()
                if row is None:
                    for statement in MIGRATION:
                        self._connection.execute(statement)
                    self._connection.execute("INSERT INTO workflow_schema VALUES (1)")
                elif row[0] != 1:
                    raise RuntimeError("Unsupported workflow schema version")
        except BaseException:
            self.close()
            raise

    def order(self, order_id: str) -> Order | None:
        row = self._connection.execute("SELECT record FROM workflow_orders WHERE order_id=?", (order_id,)).fetchone()
        return Order.model_validate_json(row[0]) if row else None

    def save(self, order: Order) -> None:
        # Call under _transaction; the idempotency key cannot be reassigned.
        self._connection.execute(
            "INSERT INTO workflow_orders VALUES (?, ?, ?) ON CONFLICT(order_id) DO UPDATE SET record=excluded.record",
            (order.order_id, str(order.idempotency_key), order.model_dump_json()),
        )

    def order_for_key(self, key: str) -> Order | None:
        row = self._connection.execute("SELECT record FROM workflow_orders WHERE idempotency_key=?", (key,)).fetchone()
        return Order.model_validate_json(row[0]) if row else None

    def identity_environment(self, order_id: str, environment: str) -> str:
        exists = self._connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='prepared_orders'").fetchone()
        row = self._connection.execute("SELECT source_environment FROM prepared_orders WHERE order_id=?", (order_id,)).fetchone() if exists else None
        return row[0] if row else environment

    def trace(self, order_id: str, cid: str, operation: str, **details) -> None:
        event = {"timestamp": timestamp(), "correlation_id": cid, "operation": operation, **details}
        self._connection.execute("INSERT INTO workflow_traces(order_id,record) VALUES (?,?)", (order_id, json.dumps(event)))

    def traces(self, order_id: str) -> list[dict]:
        return [json.loads(row[0]) for row in self._connection.execute(
            "SELECT record FROM workflow_traces WHERE order_id=? ORDER BY sequence", (order_id,))]

    def lab_message(self, order_id: str, sequence: int) -> dict | None:
        row = self._connection.execute("SELECT record FROM workflow_lab_messages WHERE order_id=? AND message_sequence=?",
                                       (order_id, sequence)).fetchone()
        return json.loads(row[0]) if row else None

    def save_lab_message(self, order_id: str, sequence: int, record: dict) -> None:
        self._connection.execute(
            "INSERT INTO workflow_lab_messages VALUES (?,?,?) ON CONFLICT(order_id,message_sequence) DO UPDATE SET record=excluded.record",
            (order_id, sequence, json.dumps(record)),
        )

    def lab_messages(self, order_id: str) -> list[dict]:
        return [json.loads(row[0]) for row in self._connection.execute(
            "SELECT record FROM workflow_lab_messages WHERE order_id=? ORDER BY message_sequence", (order_id,))]

    def state(self) -> dict:
        result = {}
        for table in ("workflow_orders", "workflow_lab_messages", "workflow_traces"):
            records = [row[0] for row in self._connection.execute(f"SELECT record FROM {table} ORDER BY record")]
            result[table] = {"count": len(records), "sha256": hashlib.sha256(json.dumps(records).encode()).hexdigest()}
        return result
