# Shared contracts and SQLite repository — Block 02

Contracts: `project/carecontinuity/domain/contracts.py`. Persistence: `project/carecontinuity/storage/repository.py`. Both use the existing Pydantic dependency and Python standard library; no dependencies were added.

## Conventions

Identifiers are UUIDs. Every record has `created_at`; cases/environments also have `updated_at`. Supplied timestamps must be timezone-aware and normalize to UTC. Unknown fields, invalid statuses/roles/UUIDs, naive timestamps, and negative revisions are rejected by Pydantic. Revisions are strict integers starting at zero; policy versions and plan revisions start at one. Required text is nonempty, at most 2,000 characters; plan hashes are 64 lowercase hexadecimal characters.

Case-associated records share `case_id`, `environment_id`, `correlation_id`, `source_revision`, and `policy_version`. Correlation IDs connect related operations; case creation generates one, case transition events retain it, and environment mutation callers supply one. Evidence references are UUID lists named `evidence_ids`. Findings require at least one reference. Shape validation does not establish reference existence, ownership, or truth.

## Records

| Contract | Fields beyond common context/timestamps | Status values |
| --- | --- | --- |
| EnvironmentState | environment_id, name, revision, policy_version, updated_at | ready, unavailable |
| Case | case_id, environment_id, correlation_id, title, revision, snapshot_revision, policy_version, updated_at | See transition table |
| Evidence | evidence_id, source, summary | observed, unavailable |
| Finding | finding_id, summary, evidence_ids | supported, uncertain, refuted |
| AgentMessage | message_id, sender, recipient, content, evidence_ids | request, finding, revision_request, error |
| Action | action_id, operation, target, preconditions, expected_effect, evidence_ids | proposed, validated, rejected |
| Plan | plan_id, plan_revision, plan_hash, ordered action_ids, evidence_ids | draft, validating, validated, rejected, superseded |
| ValidationResult | validation_id, plan identity/revision/hash, summary, evidence_ids | passed, failed, inconclusive |
| Approval | approval_id, plan identity/revision/hash, validation_id, operator_id | approved, rejected, invalidated |
| ExecutionJournal | journal_id, plan identity/revision/hash, action_id, idempotency_key, summary, evidence_ids | pending, running, succeeded, failed, interrupted |
| Event | event_id, global sequence, environment_id, optional case_id/case_revision, correlation_id, source_revision, policy_version, kind, summary, evidence_ids | recorded |

Message roles: security, workflow, planner, verifier, coordinator. `PlanReference` supplies the required plan identity/revision/hash to plan-related records. Their `source_revision` identifies the environment snapshot they apply to. Approval therefore carries the case, environment, snapshot revision, policy version, plan revision/hash, and validation reference. Computing hashes, verifying matching references, authenticating approvals, action allowlists, and idempotent execution are later-block responsibilities. Environment `ready` denotes a registered application record, not hospital readiness.

## Revisions and case transitions

`Case.revision` starts at zero and advances once per legal transition. Its `snapshot_revision` and `policy_version` capture the environment at creation and remain unchanged by lifecycle/environment updates. Environment revision starts at zero and advances once per recorded configuration or workload mutation. Configuration mutations may retain or increase policy version; workload mutations must retain it. Reads, case creation, and case transitions do not advance environment revision.

| Current status | Allowed next statuses |
| --- | --- |
| created | investigating, escalated |
| investigating | planning, escalated, interrupted |
| planning | validating, escalated, interrupted |
| validating | planning, awaiting_approval, escalated, interrupted |
| awaiting_approval | planning, executing, escalated |
| executing | verifying, escalated, interrupted |
| verifying | completed, escalated, interrupted |
| interrupted | investigating, escalated |
| completed, escalated | none (terminal) |

Self-transitions and unlisted transitions are rejected. Interrupted work returns to investigation rather than silently resuming execution. These are lifecycle rules only; evidence, approval, and execution preconditions come later. No case HTTP endpoints are exposed yet.

`RepositoryError.error` is a typed `ErrorResponse`: code, message, correlation_id, created_at. Codes: `not_found`, `invalid_transition`, `revision_conflict`, `invalid_input`. Schema violations raise Pydantic `ValidationError` with field errors. Unsupported schema versions and SQLite operational failures remain explicit runtime errors. HTTP error mapping is deferred until case endpoints exist.

## Persistence rules

`Repository(Path(...))` applies explicit migration 1 under `BEGIN IMMEDIATE`. SQLite `PRAGMA user_version = 1` records the schema version; reopening version 1 preserves tables. Unknown versions fail closed. Foreign keys are enabled on every repository connection. Three tables store validated JSON plus relational IDs: environments, cases, events. No ORM or checkpoint tables are introduced.

- `create_environment(name)`: insert environment and `environment_created` event atomically.
- `create_case(environment_id, title)`: capture the environment snapshot, insert case and `case_created` event atomically.
- `get_case(case_id)` / `get_environment(environment_id)`: retrieve validated records; absent IDs raise `not_found`.
- `transition_case(case_id, status, expected_revision=...)`: reject stale/illegal changes, update only that case, append `case_transitioned` atomically.
- `record_environment_mutation(environment_id, kind, summary, expected_revision=..., correlation_id=..., case_id=None, policy_version=None)`: reject stale revisions and mismatched case/environment links, increment environment revision, append the event atomically. Kinds: `configuration_changed`, `workload_changed`. This records a declared mutation; it performs no hospital operation.
- `list_events(case_id=None)`: read events in global sequence order, optionally restricted to one case. Event `source_revision` records the environment revision at the operation; mutation events use the resulting revision. Optional `case_revision` records the associated case revision.

Writes use short `BEGIN IMMEDIATE` transactions, commit/rollback, and a five-second busy timeout. Revision checks run inside transactions. Failed validation, transitions, or inserts roll back the entire operation. Use one connection per thread/process. Every repository-created persisted mutation has an event; no public independent append/update/delete event operation exists. SQL triggers also reject event UPDATE and DELETE. This is application append-only behaviour, not tamper-proof storage against the machine owner.

Only environments, cases, and events persist in Block 02. Other models are contracts for later blocks. Application records remain independent of future LangGraph checkpoints; checkpoints must not become the authoritative case/event store. `/health` remains independent of the repository and opens no database.

## Smoke check

From the repository root in Windows Git Bash:

```bash
source .venv/Scripts/activate
python project/smoke_repository.py
```

Each run creates a fresh UUID-named `runtime/block02-smoke-*.sqlite3` and prints its path, preserving existing databases. Git ignores runtime/ and SQLite files. The script verifies persistence, transitions, case isolation, revision/event coupling, rollback, append-only guards, environment-link rejection, and message validation. Executed commands and outcomes are recorded in BUILD_PROGRESS.md.
