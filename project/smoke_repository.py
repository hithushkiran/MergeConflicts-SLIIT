"""Run Block 02 checks: python project/smoke_repository.py (repository root)."""

from datetime import timedelta
from pathlib import Path
import sqlite3
from uuid import uuid4

from pydantic import ValidationError

from carecontinuity.domain.contracts import (
    AgentMessage, CaseStatus, ErrorCode, RepositoryError,
)
from carecontinuity.storage.repository import Repository


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def main() -> None:
    path = Path(__file__).resolve().parents[1] / "runtime" / f"block02-smoke-{uuid4().hex}.sqlite3"
    with Repository(path) as repository:
        environment = repository.create_environment("Block 02 synthetic environment")
        case_a = repository.create_case(environment.environment_id, "Synthetic case A")
        case_b = repository.create_case(environment.environment_id, "Synthetic case B")
        check(repository.get_case(case_a.case_id) == case_a, "case creation and retrieval")
        check(len(repository.list_events()) == 3, "creation appends environment and case events")

    with Repository(path) as repository:
        check(repository.get_case(case_a.case_id) == case_a, "case survives database close and reopen")
        initial_events = repository.list_events()
        try:
            repository.transition_case(case_a.case_id, CaseStatus.COMPLETED, expected_revision=0)
        except RepositoryError as error:
            check(error.error.code == ErrorCode.INVALID_TRANSITION, "illegal transition returns typed invalid_transition")
        else:
            raise AssertionError("Illegal transition was accepted")
        check(repository.get_case(case_a.case_id) == case_a and repository.list_events() == initial_events,
              "illegal transition leaves case and events untouched")

        updated_a = repository.transition_case(case_a.case_id, CaseStatus.INVESTIGATING, expected_revision=0)
        check(updated_a.revision == 1 and updated_a.status == CaseStatus.INVESTIGATING,
              "legal transition advances case revision")
        check(repository.get_case(case_b.case_id) == case_b, "case A change leaves case B untouched")
        check(len(repository.list_events(case_id=case_a.case_id)) == 2 and
              len(repository.list_events(case_id=case_b.case_id)) == 1,
              "transition appends a case-scoped event")
        check(repository.get_environment(environment.environment_id).revision == 0,
              "case lifecycle changes do not mutate environment revision")

        try:
            repository.transition_case(case_a.case_id, CaseStatus.PLANNING, expected_revision=0)
        except RepositoryError as error:
            check(error.error.code == ErrorCode.REVISION_CONFLICT, "stale case write rejected")
        else:
            raise AssertionError("Stale case write was accepted")

        for revision, kind in enumerate(("configuration_changed", "workload_changed")):
            updated_environment = repository.record_environment_mutation(
                environment.environment_id, kind, f"Synthetic {kind}",
                expected_revision=revision, correlation_id=case_a.correlation_id, case_id=case_a.case_id,
                policy_version=2,
            )
            check(updated_environment.revision == revision + 1, f"{kind} advances environment revision")
        check(updated_environment.policy_version == 2, "configuration policy version is retained by workload mutation")
        check(repository.get_case(case_a.case_id) == updated_a and repository.get_case(case_b.case_id) == case_b,
              "environment mutations preserve both case snapshots")
        events = repository.list_events()
        check([event.kind for event in events[-2:]] == ["configuration_changed", "workload_changed"] and
              [event.source_revision for event in events[-2:]] == [1, 2],
              "mutations append events with resulting environment revisions")
        check([event.sequence for event in events] == list(range(1, 7)), "events have increasing global sequence")

        try:
            repository.record_environment_mutation(
                environment.environment_id, "workload_changed", "Stale write",
                expected_revision=0, correlation_id=uuid4(),
            )
        except RepositoryError as error:
            check(error.error.code == ErrorCode.REVISION_CONFLICT, "stale environment write rejected")
        else:
            raise AssertionError("Stale environment write was accepted")

        # Invalid event data fails after the environment UPDATE, exercising rollback.
        try:
            repository.record_environment_mutation(
                environment.environment_id, "workload_changed", "",
                expected_revision=2, correlation_id=uuid4(),
            )
        except ValidationError:
            check(repository.get_environment(environment.environment_id) == updated_environment and
                  repository.list_events() == events, "failed event validation rolls back mutation and event together")
        else:
            raise AssertionError("Invalid event summary was accepted")

        other = repository.create_environment("Other synthetic environment")
        try:
            repository.record_environment_mutation(
                other.environment_id, "workload_changed", "Wrong case environment",
                expected_revision=0, correlation_id=uuid4(), case_id=case_a.case_id,
            )
        except RepositoryError as error:
            check(error.error.code == ErrorCode.INVALID_INPUT and
                  repository.get_environment(other.environment_id).revision == 0,
                  "cross-environment case mutation rejected")
        else:
            raise AssertionError("Cross-environment case mutation was accepted")

    with sqlite3.connect(path) as connection:
        for statement in ("UPDATE events SET record = record", "DELETE FROM events"):
            try:
                connection.execute(statement)
            except sqlite3.IntegrityError as error:
                check("append-only" in str(error), f"append-only trigger rejects {statement.split()[0]}")
                connection.rollback()
            else:
                raise AssertionError("Event modification was accepted")

    with Repository(path) as repository:
        check(repository.get_environment(environment.environment_id).revision == 2 and
              repository.get_case(case_a.case_id) == updated_a and len(repository.list_events()) == 7,
              "cases, environment revisions and events persist after second reopen")

    message_fields = dict(
        case_id=case_a.case_id, environment_id=environment.environment_id,
        correlation_id=case_a.correlation_id, source_revision=0, policy_version=1,
        sender="security", recipient="planner", content="Synthetic observation", status="finding",
    )
    message = AgentMessage(**message_fields, created_at="2026-11-27T16:00:00+05:30")
    check(message.created_at.utcoffset() == timedelta(0), "aware timestamps normalize to UTC")
    for invalid in ({"sender": "unknown"}, {"created_at": "2026-11-27T16:00:00"},
                    {"source_revision": -1}, {"unexpected": "field"}):
        try:
            AgentMessage.model_validate({**message_fields, **invalid})
        except ValidationError as error:
            check(bool(error.errors()), f"invalid message rejected: {next(iter(invalid))}")
        else:
            raise AssertionError(f"Invalid message accepted: {invalid}")
    print(f"Smoke database (ignored): {path}")


if __name__ == "__main__":
    main()
