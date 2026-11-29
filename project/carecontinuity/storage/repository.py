"""Transactional application repository. No raw SQL surface is exposed to agents."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator, Literal
from uuid import UUID, uuid4

from carecontinuity.domain.contracts import (
    CASE_TRANSITIONS, Case, CaseStatus, EnvironmentState, ErrorCode, Event,
    RepositoryError, utc_now,
)


# Migration 1: application records only. A future checkpoint store is independent.
MIGRATION_1 = (
    "CREATE TABLE environments (environment_id TEXT PRIMARY KEY, record TEXT NOT NULL)",
    "CREATE TABLE cases (case_id TEXT PRIMARY KEY, environment_id TEXT NOT NULL REFERENCES environments(environment_id), record TEXT NOT NULL)",
    "CREATE TABLE events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE, environment_id TEXT NOT NULL REFERENCES environments(environment_id), case_id TEXT REFERENCES cases(case_id), record TEXT NOT NULL)",
    "CREATE INDEX events_case_sequence ON events(case_id, sequence)",
    "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
    "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END",
)


class Repository:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path, isolation_level=None, timeout=5)
        self._connection.execute("PRAGMA foreign_keys = ON")
        try:
            with self._transaction():
                version = self._connection.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    for statement in MIGRATION_1:
                        self._connection.execute(statement)
                    self._connection.execute("PRAGMA user_version = 1")
                elif version != 1:
                    raise RuntimeError(f"Unsupported application schema version: {version}")
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "Repository":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            self._connection.execute("COMMIT")
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise

    def get_environment(self, environment_id: UUID) -> EnvironmentState:
        row = self._connection.execute(
            "SELECT record FROM environments WHERE environment_id = ?", (str(environment_id),)
        ).fetchone()
        if row is None:
            raise RepositoryError(ErrorCode.NOT_FOUND, "Environment not found", uuid4())
        return EnvironmentState.model_validate_json(row[0])

    def get_case(self, case_id: UUID) -> Case:
        row = self._connection.execute(
            "SELECT record FROM cases WHERE case_id = ?", (str(case_id),)
        ).fetchone()
        if row is None:
            raise RepositoryError(ErrorCode.NOT_FOUND, "Case not found", uuid4())
        return Case.model_validate_json(row[0])

    def _append_event(self, **fields: object) -> Event:
        # Allocate the sequence and validate before insertion, under BEGIN IMMEDIATE.
        sequence = self._connection.execute("SELECT COALESCE(MAX(sequence), 0) + 1 FROM events").fetchone()[0]
        event = Event(sequence=sequence, **fields)
        self._connection.execute(
            "INSERT INTO events(sequence, event_id, environment_id, case_id, record) VALUES (?, ?, ?, ?, ?)",
            (sequence, str(event.event_id), str(event.environment_id),
             str(event.case_id) if event.case_id else None, event.model_dump_json()),
        )
        return event

    def create_environment(self, name: str) -> EnvironmentState:
        environment = EnvironmentState(name=name)
        with self._transaction():
            self._connection.execute(
                "INSERT INTO environments VALUES (?, ?)",
                (str(environment.environment_id), environment.model_dump_json()),
            )
            self._append_event(
                environment_id=environment.environment_id, correlation_id=uuid4(),
                source_revision=0, policy_version=environment.policy_version,
                kind="environment_created", summary="Environment created",
            )
        return environment

    def create_case(self, environment_id: UUID, title: str) -> Case:
        with self._transaction():
            environment = self.get_environment(environment_id)
            case = Case(
                environment_id=environment_id, correlation_id=uuid4(), title=title,
                snapshot_revision=environment.revision, policy_version=environment.policy_version,
            )
            self._connection.execute(
                "INSERT INTO cases VALUES (?, ?, ?)",
                (str(case.case_id), str(environment_id), case.model_dump_json()),
            )
            self._append_event(
                environment_id=environment_id, case_id=case.case_id,
                correlation_id=case.correlation_id, source_revision=environment.revision,
                case_revision=0, policy_version=environment.policy_version,
                kind="case_created", summary="Case created",
            )
        return case

    def transition_case(self, case_id: UUID, status: CaseStatus, *, expected_revision: int) -> Case:
        try:
            status = CaseStatus(status)
        except ValueError as error:
            raise RepositoryError(ErrorCode.INVALID_INPUT, "Unknown case status", uuid4()) from error
        with self._transaction():
            case = self.get_case(case_id)
            if case.revision != expected_revision:
                raise RepositoryError(ErrorCode.REVISION_CONFLICT, "Case revision has changed", case.correlation_id)
            if status not in CASE_TRANSITIONS[case.status]:
                raise RepositoryError(
                    ErrorCode.INVALID_TRANSITION, f"Cannot transition {case.status} to {status}", case.correlation_id,
                )
            updated = Case.model_validate({
                **case.model_dump(), "status": status, "revision": case.revision + 1, "updated_at": utc_now(),
            })
            self._connection.execute(
                "UPDATE cases SET record = ? WHERE case_id = ?", (updated.model_dump_json(), str(case_id)),
            )
            environment = self.get_environment(case.environment_id)
            self._append_event(
                environment_id=case.environment_id, case_id=case_id, correlation_id=case.correlation_id,
                source_revision=environment.revision, case_revision=updated.revision,
                policy_version=environment.policy_version, kind="case_transitioned",
                summary=f"Case transitioned from {case.status} to {status}",
            )
        return updated

    def record_environment_mutation(
        self, environment_id: UUID, kind: Literal["configuration_changed", "workload_changed"],
        summary: str, *, expected_revision: int, correlation_id: UUID, case_id: UUID | None = None,
        policy_version: int | None = None,
    ) -> EnvironmentState:
        """Record a relevant mutation; no hospital operation is performed here."""
        if kind not in ("configuration_changed", "workload_changed"):
            raise RepositoryError(ErrorCode.INVALID_INPUT, "Unknown environment mutation kind", correlation_id)
        with self._transaction():
            environment = self.get_environment(environment_id)
            if environment.revision != expected_revision:
                raise RepositoryError(ErrorCode.REVISION_CONFLICT, "Environment revision has changed", correlation_id)
            case = self.get_case(case_id) if case_id else None
            if case and case.environment_id != environment_id:
                raise RepositoryError(ErrorCode.INVALID_INPUT, "Case belongs to another environment", correlation_id)
            next_policy = environment.policy_version if policy_version is None else policy_version
            if next_policy < environment.policy_version or (kind == "workload_changed" and next_policy != environment.policy_version):
                raise RepositoryError(ErrorCode.INVALID_INPUT, "Invalid policy version change", correlation_id)
            updated = EnvironmentState.model_validate({
                **environment.model_dump(), "revision": environment.revision + 1,
                "policy_version": next_policy, "updated_at": utc_now(),
            })
            self._connection.execute(
                "UPDATE environments SET record = ? WHERE environment_id = ?",
                (updated.model_dump_json(), str(environment_id)),
            )
            self._append_event(
                environment_id=environment_id, case_id=case_id, correlation_id=correlation_id,
                source_revision=updated.revision, case_revision=case.revision if case else None,
                policy_version=updated.policy_version, kind=kind, summary=summary,
            )
        return updated

    def list_events(self, *, case_id: UUID | None = None) -> list[Event]:
        if case_id is None:
            rows = self._connection.execute("SELECT record FROM events ORDER BY sequence")
        else:
            rows = self._connection.execute(
                "SELECT record FROM events WHERE case_id = ? ORDER BY sequence", (str(case_id),),
            )
        return [Event.model_validate_json(row[0]) for row in rows]
