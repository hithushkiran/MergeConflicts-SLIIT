"""One Linux gateway-volume guard for workload writes and operator maintenance."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
import secrets
from uuid import UUID

operator_capability = ContextVar("operator_mutation_capability", default="")


def authorized_lease(token: str, cid: str, path: str, method: str, environment: str, payload: dict | None = None) -> bool:
    if environment not in {"demo", "candidate"} or len(token) != 43:
        return False
    try:
        with sqlite3.connect(database(), timeout=5) as connection:
            row = connection.execute("SELECT token_hash,owner_pid,scope FROM broker_guard_lease WHERE id=1").fetchone()
        if row is None or not hmac.compare_digest(row[0], hashlib.sha256(token.encode()).hexdigest()):
            return False
        os.kill(row[1], 0)
        scope = json.loads(row[2])
        if cid != scope["correlation_id"]:
            return False
        if method == "POST":
            if not payload or payload.get("message_sequence") != scope["message_sequence"]:
                return False
            if path == f"/integration/orders/{scope['order_id']}/process":
                return payload.get("expected_message_id") == scope["message_id"]
            return (path in {"/lab/process", "/integration/results"} and payload.get("order_id") == scope["order_id"]
                    and payload.get("result_id") == scope["result_id"] and
                    (path != "/integration/results" or payload.get("message_id") == scope["message_id"]))
        if method == "PUT":
            return path in {f"/fhir/ServiceRequest/{scope['order_id']}", f"/fhir/Observation/{scope['result_id']}",
                            f"/fhir/DiagnosticReport/{scope['report_id']}"}
        return False
    except (OSError, ValueError, sqlite3.Error, KeyError):
        return False


def database() -> Path:
    return Path(os.environ["CARECONTINUITY_DB_PATH"])


def revision(*, advance: bool = False) -> int:
    with sqlite3.connect(database(), timeout=5) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS mutation_revision (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL)")
        connection.execute("INSERT OR IGNORE INTO mutation_revision VALUES (1,0)")
        if advance:
            connection.execute("UPDATE mutation_revision SET revision=revision+1 WHERE id=1")
        return connection.execute("SELECT revision FROM mutation_revision WHERE id=1").fetchone()[0]


@contextmanager
def guard(*, exclusive: bool, advance: bool = False):
    # All callers run on the same Linux gateway volume; no cross-OS file locks.
    import fcntl
    with database().with_suffix(".mutation.lock").open("a") as stream:
        try:
            fcntl.flock(stream, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("environment_mutation_conflict") from None
        try:
            yield revision(advance=advance)
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def main() -> None:
    from carecontinuity.security import load_credentials, matches
    try:
        data = json.loads(sys.stdin.readline())
        env = os.environ["CARECONTINUITY_ENVIRONMENT"]
        if (os.environ["CARECONTINUITY_ROLE"] != "gateway" or data["environment"] != env or
                not matches(data["administrator"], load_credentials("gateway", env)["administrator"])):
            raise RuntimeError("administrative_credentials_required")
        # Closing the host pipe releases the kernel lock. A hard upper bound also
        # prevents a disconnected operator from indefinitely freezing the demo.
        watchdog = threading.Timer(600, lambda: os._exit(1))
        watchdog.daemon = True
        watchdog.start()
        with guard(exclusive=data.get("exclusive", True), advance=data.get("advance", False)) as current:
            scope = data.get("broker_scope")
            capability = ""
            if data.get("exclusive", True):
                with sqlite3.connect(database(), timeout=5) as connection:
                    connection.execute("CREATE TABLE IF NOT EXISTS broker_guard_lease (id INTEGER PRIMARY KEY CHECK(id=1), token_hash TEXT, owner_pid INTEGER, scope TEXT)")
                    connection.execute("DELETE FROM broker_guard_lease")
                    if scope:
                        from carecontinuity.hospital.contracts import Identifier
                        from pydantic import TypeAdapter
                        if str(UUID(scope["correlation_id"])) != scope["correlation_id"]:
                            raise ValueError()
                        if env == "demo":
                            # Only the trusted host approval executor requests this
                            # administrator-authenticated, short-lived lease.
                            UUID(scope["approval_id"])
                        for key in ("order_id", "result_id", "report_id"):
                            TypeAdapter(Identifier).validate_python(scope[key])
                        capability = secrets.token_urlsafe(32)
                        connection.execute("INSERT INTO broker_guard_lease VALUES (1,?,?,?)",
                            (hashlib.sha256(capability.encode()).hexdigest(), os.getpid(), json.dumps(scope)))
            try:
                print(json.dumps({"status": "held", "revision": current, "capability": capability}), flush=True)
                sys.stdin.readline()
            finally:
                if capability:
                    with sqlite3.connect(database(), timeout=5) as connection:
                        connection.execute("DELETE FROM broker_guard_lease WHERE owner_pid=?", (os.getpid(),))
        watchdog.cancel()
    except Exception:
        print(json.dumps({"status": "conflict", "error": "environment_mutation_conflict_or_invalid_administrator"}), flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
