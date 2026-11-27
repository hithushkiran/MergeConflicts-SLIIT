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

## Block 05 bounded FHIR R4 records

`carecontinuity.fhir.client.FhirClient` reads/upserts Patient, ServiceRequest, Observation and DiagnosticReport dictionaries through a fixed environment gateway. It is not a full FHIR-schema model library. The client checks supported type/application ID, expected patient, reference shape/existence, and chain consistency using live gateway reads. HAPI remains explicitly R4 (4.0.1); no new Python dependency was added.

Application IDs match `cc-[a-z0-9-]{1,60}`. All fixture references are relative `Patient/<id>`, `ServiceRequest/<id>` or `Observation/<id>`; absolute, missing, wrong-type, or dangling references fail. Non-Patient writes require an explicit expected patient ID. ServiceRequest.subject must match an existing Patient. Observation.subject must match that Patient and its single basedOn ServiceRequest. DiagnosticReport.subject/basedOn/result must match an existing Patient, request and observation; the observation must belong to the same patient and request.

`FhirValidationError` rejects invalid links before PUT. `FhirError.status` carries a sanitized gateway HTTP status, with 404 represented as absence by `get`; it exposes no credential or upstream response content. This is adapter validation, not independent clinical-reference enforcement inside HAPI or every possible trusted integration client. Block 06 service endpoints use this adapter with the originating correlation ID.

`data/fixture_manifest.json` is the explicit five-resource ownership manifest. The seed requires both the fixture meta.tag and identifier before accepting an existing record, compares all fixture content except server-owned meta.versionId/lastUpdated/source, and refuses conflicting content rather than overwriting it. It skips identical records, preserving their versions. No DELETE/reset operation or broad FHIR transaction endpoint is exposed. See data/PROVENANCE.md and the README for license, hashes and seed/smoke commands.

## Block 06 workflow contract and persistence

`hospital/contracts.py` defines strict-field Pydantic inputs: SubmitOrder (patient_id, UUID idempotency_key, fixed test_code), ProcessOrder (optional positive message_sequence), LabJob (business IDs, patient/key/test/sequence), and ResultMessage (job plus stable message_id, finite value, g/dL unit and UTC generated_at). Unknown fields and malformed inputs return a generic 422 without echoing submitted input. One local test code, `CC-SYNTH-HGB`, is supported. Sequence numbers range from 1 to 1,000,000. Synthetic values are deterministic from order/test/sequence and are not clinical advice.

Order and result/report IDs derive from environment plus idempotency UUID using UUID5, with `cc-order-`, `cc-result-` and `cc-report-` prefixes. Message IDs derive from order plus sequence. Reusing a submission key with a different patient/test returns 409. Matching repeats return the existing order. Lab caches each (order_id, sequence) message with its original generation timestamp; retries resend that exact message. It rejects changed job identity for a cached message.

The persisted Order holds status (pending, processing, failed, completed), requested/latest/accepted sequence, accepted and pending ResultMessage, attempts, last_error, business IDs and UTC timestamps. These are workflow statuses, separate from the incident Case lifecycle. A submitted order is durable before dispatch. Failed work retains explicit error/status and can be processed again manually. Startup changes interrupted processing to pending with `interrupted_retry_required`; already-pending submissions remain unchanged.

`storage/workflow.py` reuses Repository's connection/transaction implementation in each integration/lab service's existing application DB. Explicit workflow extension migration 1 adds workflow_orders, workflow_lab_messages and append-only workflow_traces, with its own workflow_schema version table. Core PRAGMA user_version remains 1 and original cases/events remain intact. No LangGraph/checkpoint store or generic broker is introduced. Each request uses its own SQLite connection; no transaction is held during integration-to-lab dispatch.

Result intake first validates patient, key, test, order/result/message IDs, then commits a monotonic latest-sequence barrier and the pending payload. A second SQLite write transaction serializes publication. Older messages are acknowledged stale, identical accepted messages duplicate, and conflicting same-sequence bodies return 409. The barrier survives publication failure or process restart, including partial FHIR writes. Accepted sequence advances only after Observation, DiagnosticReport and completed ServiceRequest are saved through the adapter. Stable PUT IDs and content comparison permit replay without duplicate logical records. FHIR and SQLite are not a distributed atomic transaction; retries repair partial publication.

The report API reads actual FHIR resources while serialized against publication and compares complete logical content (excluding server-owned metadata) with the accepted message. It returns 409 while pending/failed or if stored content is inconsistent. Patient, order/result references, value, unit and sequence therefore must match before report retrieval succeeds. Manual privileged writes outside this service can break invariants; the report route detects mismatches rather than claiming independent HAPI enforcement.

Limits: one API worker per service, short local workloads, per-hop workflow HTTP timeout 240 seconds, FHIR HTTP timeout 30 seconds, SQLite busy timeout five seconds. Publication holds a SQLite writer transaction over bounded FHIR calls, so concurrent operations can return a retryable storage 503. No automatic polling/retry loop or multi-worker scaling guarantee. This block verifies sequential service-level deliveries/restarts, not a concurrency benchmark.

Trace records are append-only and include UTC time, correlation ID, server-owned operation, sequence/message IDs and safe outcome details. The workflow smoke evidence retains these records plus gateway decisions and complete synthetic FHIR read-backs under ignored runtime storage. It does not contain credentials or authorization headers.

## Block 07 scenario and evidence contracts

The host-only Pydantic fixture schema (`infra/scenario_controller.py`) has `schema_version: 1` and three neutral operator selectors. Each fixture separates `initial_observable_state` (fixed synthetic patient), `fault_injection` (bounded alias restrictions, Observation-write suspension and alternate-identity availability), `workload_schedule` (UUID idempotency key, incident identity, at most three denied administrative probes and sequence 1), and `evaluator_only` (private assertions/feasibility). Unknown fields are rejected. No fixture object is sent to a container or copied into evidence. Source fixtures are under `evaluation/development/`, outside the Docker build allowlist.

Order adds nullable `scenario_owner: UUID`, defaulting to null for ordinary orders. SubmitOrder does not accept this field: the trusted Docker-exec registration command assigns it only to a newly submitted, unprocessed pending order. Per-service `scenario_owned_orders(order_id PRIMARY KEY, owner, idempotency_key)` binds exact ownership before processing. Matching lab FHIR documents add `meta.tag` with system `https://carecontinuity.local/scenario-owner` and the neutral case UUID as code. Neither fixture selector nor evaluator label appears in the record.

The ignored host SQLite database uses existing application case/environment/event migrations plus an explicit `scenario_sessions(environment PRIMARY KEY, record)` table. Private sessions retain ownership, the exact saved policy text, lifecycle phase and issued correlation IDs. Load-start/load-complete and every successful reset append environment mutation events and increment the selected environment revision; even an already-reset invocation advances it. Failed/partial loads retain enough ownership context for a guarded reset retry. Reset does not delete cases or events. These are local development lifecycle records, not incident remediation transitions or future graph checkpoints.

Evidence schema version 1 projects only neutral case/environment/revision/phase, UTC capture time, active nonsecret policy facts, declared dependencies, observed allowed communications, safe gateway decisions, current-load workflow traces, service/identity probe status, bounded request observations, Order and lab outbox records. Every network observation or trace carries a correlation UUID. Declared dependency edges and observed traffic have separate fields. Availability controls apply to an authenticated workload identity at the gateway; actual physical readiness remains a distinct observation. Safe projection checks reject evaluator selectors/labels, expectation/feasibility fields, credential values and authorization-header strings before output. The outer verification report is operator-only; its nested `evidence` objects are the public projection.

Reset validates UUID/key ownership in SQLite and both workflow and scenario tags plus the order identifier in FHIR before deleting anything of those types. It deletes only the three exact lab resource IDs, an exact order and its outbox. No patient cleanup, broad search-delete, volume removal or workload DELETE permission exists. Gateway-internal administrative cleanup uses a separate environment-admin credential. Append-only traces and FHIR tombstone/history versions remain; replay evidence filters by new correlation IDs. The adapter now treats HTTP 410 as absence, alongside 404, permitting safe re-creation of the same logical IDs after reset. This does not purge HAPI history or promise distributed rollback.
