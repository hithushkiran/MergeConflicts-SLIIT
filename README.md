# CareContinuity

Multi-agent containment and recovery planning for hospital pathology systems.

**Status: Blocks 01–17 implemented to the documented development scope. The dashboard uses the operator API; offline graph checks pass. Real candidate/demo completion and Block 13 live model verification remain pending.**

Selected domain: **Cybersecurity**, applied to healthcare operational continuity.

## Problem and proposed solution

Restricting a suspected system or account during a hospital IT incident can also interrupt authorised pathology orders and results. CareContinuity will investigate security evidence and workflow dependencies, propose a bounded response, test it in a separate environment, and request human approval before changing the demonstration environment.

The planned agent team comprises a security investigator, clinical workflow analyst, response planner, and verification agent. The verification loop will test both containment and correct completion of authorised workflows. Clinical priorities will be supplied by humans.

## Proposal and supporting documents

- [Project proposal](docs/Proposal.docx)
- [Workflow](docs/Workflow.md)
- [Project details and AI disclosure](docs/PROJECT_DETAILS.md)
- [Architecture diagram](docs/architecture.png)
- [Submission checklist](SUBMISSION_STEPS.md)

## Implementation plan

The MVP will use a React interface, a Python API and agent coordinator, local pathology and integration services, a HAPI FHIR server, synthetic records, an isolated test stack, and a restricted action broker. The API/frontend shell, contracts/storage, isolated stacks, gateway permissions, FHIR adapter/fixtures, and one durable synthetic lab service flow are implemented. Backend dependencies are pinned in `project/requirements.txt`; frontend dependencies are locked in `frontend/package-lock.json`. The model adapter is configurable; the operator API and dashboard currently select offline model responses. Block 13 live investigator verification remains pending.

The supplied plan is [CareContinuity_Implementation_Plan.md](docs/CareContinuity_Implementation_Plan.md); `docs/IMPLEMENTATION_PLAN.md` was absent. See [architecture](docs/ARCHITECTURE.md), [contracts and repository smoke command](docs/CONTRACTS.md), [Codex workflow](docs/CODEX_WORKFLOW.md), and [build evidence](docs/BUILD_PROGRESS.md).

The planned comparisons are a conventional playbook, a capable single AI agent, the multi-agent system, and documented human performance. Metrics cover containment, workflow continuity, data integrity, response time, operating cost, and safe escalation.

## Windows Git Bash setup

Use the existing **Python 3.13.7, Node 22.19.0, and npm 10.9.3** installations. Python 3.12 in the plan is a preference superseded for this block. Docker is needed only for the Block 03 hospital stack below; local API/frontend development needs no Docker or model credentials. Open **Git Bash**, then run:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT
py -3.13 --version
node --version
npm --version
py -3.13 -m venv .venv
source .venv/Scripts/activate
python --version
python -m pip install -r project/requirements-orchestration.txt
cd frontend
npm ci
cd ..
python infra/setup_credentials.py
```

Create `.venv` once; activate it in each new backend terminal. `.env.example` documents the fixed local addresses; no `.env` is needed or loaded in this block. Keep local secrets and runtime state out of Git.

## Start the services

Terminal 1, **Git Bash from the repository root**:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT
source .venv/Scripts/activate
export CARECONTINUITY_OPERATOR_API=1
export CARECONTINUITY_OPERATOR_BACKEND=offline
export CARECONTINUITY_API_PORT=8001
python project/main.py
```

Terminal 2, **Git Bash**:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT/frontend
npm run dev
```

Open [the UI](http://127.0.0.1:5173). It starts in **checking**, then shows **reachable** only after `/api/health` returns the expected JSON, or **unavailable** on HTTP, network, timeout, or malformed-response failure. Use **Refresh run & API health** while connected, or reload the page after stopping or restarting the backend. Each check has a five-second timeout; this is a point-in-time result, not continuous monitoring. Both services bind to loopback; stop each with `Ctrl+C`. If a port is occupied, stop its existing owner before starting another instance.

The host API exposes [health](http://127.0.0.1:8001/health) and [OpenAPI docs](http://127.0.0.1:8001/docs). Vite forwards `/api/*` to `http://127.0.0.1:8001/*`; no permissive CORS configuration is needed. Choose the local operator-only `runtime/credentials/control.json` in the login view. See Block 17 below for the dashboard workflow and real-stack mode.

## Docker runtime (Blocks 03–04)

Docker Desktop must be running with Linux containers. Reuse the existing Python environment; the lifecycle helper uses only the standard library. Compose publishes control on 8000; run the host operator API on 8001 to avoid a port conflict. Keep Vite in its separate terminal.

From the repository root in Windows Git Bash, generate the local credentials once before the first Block 04 startup:

```bash
python infra/setup_credentials.py
```

This writes only ignored `runtime/credentials/` files and prints no values. Existing values are preserved on rerun. `infra/credentials.example.json` shows placeholders only. Compose mounts each service's own credential file read-only; never copy these files into source or paste their values into logs/chats. No `.env` or credential editing over HTTP is required.

Then start with **one command**:

```bash
python infra/stack.py up
```

This validates Compose, builds the shared Python image, and waits up to 300 seconds for service readiness after container creation (initial downloads/builds take additional time). The helper bounds each Docker subprocess at 600 seconds. It starts nine services: control plus demo/candidate gateway, integration, lab, and HAPI FHIR. Only control publishes `127.0.0.1:8000`; The dashboard calls the host operator API on 8001 through the existing `/api` development proxy; Docker control remains on 8000.

Check readiness and run the benign runtime checks:

```bash
python infra/stack.py status
python infra/stack.py verify-auth
python infra/stack.py verify
```

`status` shows Compose health and checks control and both gateways; gateway health checks its local integration/lab and FHIR R4 metadata. `verify` checks exact networks/volumes/port mappings, intended and blocked routes by DNS and inspected IP, both R4 CapabilityStatements, then synthetic application-owned SQLite state before/after restarting all four demo services. Each verification adds uniquely named synthetic cases to the two integration databases; it preserves previous records. No clinical resources or gateway policies are changed.

`verify-auth` tests environment-specific workload scopes, spoofed identity labels, invalid/missing credentials, operator/admin separation, target forwarding authentication, correlated decision logs, and secret redaction. The trusted verifier passes credentials over stdin rather than command arguments and reports only check counts/statuses. See the [Block 04 policy and trust boundary](docs/ARCHITECTURE.md#block-04-local-identity-and-gateway-policy).

Safe check results and matched decision records are saved in ignored `runtime/block04-auth-verification.json`, preserving verification evidence after shutdown. Live request decisions remain available through `docker compose logs` while containers exist.

For a focused restart/persistence rerun, use `python infra/stack.py verify-state`.

## Block 05 FHIR fixtures

With the existing credentials generated and stack running, from the repository root in Windows Git Bash:

```bash
python infra/stack.py seed-fhir --environment demo
python infra/stack.py verify-fhir --environment demo
```

Use `--environment candidate` to explicitly select that copy instead. Every application FHIR call passes through the selected gateway using the existing local workload credentials; the helper passes them over stdin, never command arguments. No HAPI host port is needed.

The fixed fixture contains **two Synthea Patients and one locally authored synthetic ServiceRequest/Observation/DiagnosticReport chain**. IDs and ownership markers are listed in `data/fixture_manifest.json`. Source revision, Synthea version/seeds, CC0 data license, transformations and SHA-256 hashes are in [data provenance](data/PROVENANCE.md). No download is required on subsequent starts; the small fixed fixture ships in the shared image.

`seed-fhir` creates missing fixture records in dependency order and skips identical owned records. It refuses unowned ID collisions or changed owned records; it does not reset local changes. There is no delete/cleanup operation. Run seeding sequentially as local setup, without concurrent writers. `verify-fhir` seeds the selected environment twice, verifies counts/content/version stability, reads and validates all links, rejects seven invalid reference cases, checks read-only permissions, and compares the other environment's resource counts and manifest IDs before/after. Safe results are written to ignored `runtime/block05-fhir-<environment>-verify.json`.

The new gateway permissions are limited to GET/PUT by application resource ID for Patient, ServiceRequest, Observation and DiagnosticReport, plus two exact count-query shapes. Only integration may write; verification is read-only, and clinician/lab scopes are unchanged. Reference validation is in the adapter; this is not the Block 06 order-to-result service flow.

## Block 06 lab workflow

Run the credential setup once again after upgrading from Block 05; it preserves existing credential values and creates disabled local permission-fault files. From the repository root with the existing `.venv` active:

```bash
python infra/setup_credentials.py
python infra/stack.py up
python infra/stack.py seed-fhir --environment demo
python infra/stack.py verify-workflow --environment demo
```

The verification submits fresh orders over real authenticated HTTP; it does not reuse the fixture's pre-existing order/report. It checks duplicate submission/delivery, newer then stale messages, an actual denied Observation write and recovery, pending work across an integration-service restart, and candidate isolation. It adds three synthetic orders and retains them. Safe evidence, including service traces, gateway decisions and actual FHIR read-backs, is written to ignored `runtime/block06-workflow-demo.json`. The temporary demo permission fault is restored in a `finally` block.

For manual submission, reuse an idempotency UUID when retrying the same intended order:

```bash
python infra/stack.py submit-order --environment demo --patient-id cc-b05-patient-1 --idempotency-key 11111111-1111-4111-8111-111111111111
```

Copy the returned `order.order_id` into `ORDER_ID`, then process and retrieve it:

```bash
ORDER_ID="paste-returned-order-id-here"
python infra/stack.py get-order --environment demo --order-id "$ORDER_ID"
python infra/stack.py process-order --environment demo --order-id "$ORDER_ID"
python infra/stack.py get-report --environment demo --order-id "$ORDER_ID"
```

`get-order` shows pending/processing/failed/completed status, attempts, sequence state, retained result and traces. Retry `process-order` after resolving a failure; it defaults to the last requested sequence. `--sequence 2` explicitly requests a new synthetic result revision. The one supported local test is `CC-SYNTH-HGB`, with a deterministic illustrative value in g/dL; it has no diagnostic interpretation.

The authorized report API is gateway `GET /integration/orders/{order_id}/report` with clinician credentials, served by integration using real gateway-mediated FHIR reads. The helper runs from the trusted control container and passes credentials over stdin. Gateway ports stay private; the published control API and Vite shell are unchanged. There is no dashboard or background scheduler in this block.

Pending work and lab messages persist in each service's existing SQLite volume. Duplicate deliveries reuse one report ID; older sequences cannot overwrite a newer result. Partial publication is retried with stable IDs, and the report route refuses pending or inconsistent data. See [workflow contracts](docs/CONTRACTS.md#block-06-workflow-contract-and-persistence) for limits. Stop with `python infra/stack.py down` to retain all volumes and local configuration.

Stop the stack **preserving named volumes**:

```bash
python infra/stack.py down
```

The helper runs `docker compose down` without `--volumes`. Do not add `-v` when retaining data. Local credential files also remain in ignored runtime storage. See [runtime architecture and limitations](docs/ARCHITECTURE.md) and [observed checks](docs/BUILD_PROGRESS.md). The stack supports the single synthetic lab pathway and local development scenarios described here; broader clinical routing remains deferred.

## Block 07 local development scenarios

From the repository root in Windows Git Bash, with Docker Desktop running:

```bash
source .venv/Scripts/activate
python infra/setup_credentials.py
python infra/stack.py up
python infra/stack.py seed-fhir --environment demo
python infra/stack.py scenario-load --environment demo --fixture dev01
python infra/stack.py scenario-status --environment demo
python infra/stack.py scenario-evidence --environment demo
python infra/stack.py scenario-reset --environment demo
```

Use `dev02` or `dev03` after resetting the previous case. These operator selectors are absent from evidence output. `dev01` restricts a separate workstation credential while the lab workflow completes. `dev02` suspends the shared integration identity's Observation write scope, leaving a legitimate delivery failed/pending. `dev03` adds an unavailable alternate workload identity. The alternate is a reserved local credential using the existing integration service, with controlled gateway 503 responses; it is not a separately deployed replacement service. No replacement, remediation or escalation is executed.

The helper authenticates the local operator against control before load/status/reset/evidence. Workload tokens cannot invoke scenario operations; no scenario HTTP API, arbitrary fault endpoint or workload DELETE grant is added. Run scenario mutations sequentially, without submitting unrelated work or editing policy during them. The local command lock covers helper invocations only. Docker/host administrators remain trusted.

Reset removes only the selected case's registered order/outbox and three UUID-tagged lab FHIR records, restores its saved fault baseline, and advances its environment revision. It keeps patients, ordinary orders, all append-only traces/events and FHIR history. It never deletes volumes. A partial load remains recorded for a reset retry; unowned collisions are refused. `scenario-status` identifies the neutral case and lifecycle phase. Evidence selects only correlation IDs from that load, so retained history does not contaminate the next replay.

Verify all three cases twice with resets, then rerun the ordinary workflow smoke:

```bash
python infra/stack.py verify-scenarios --environment demo
python infra/stack.py verify-workflow --environment demo
python infra/stack.py verify-auth
python infra/stack.py down
```

`verify-scenarios` finishes with scenario-owned state cleared and baseline policy restored. It compares business state across resets, distinct actual effects, revision increments, candidate state and the evidence projection. Its operator report is ignored `runtime/scenarios/block07-verification-demo.json`; each nested `evidence` object is the factual projection returned by `scenario-evidence`. Evaluator expectations live only under host-side `evaluation/development/`, outside the image and evidence. `runtime/scenarios/controller.sqlite3` stores cases, revisioned events and private ownership manifests independently of hospital volumes and future checkpoints. The existing local Vite startup/proxy remains unchanged.

## Block 08 capture and candidate preparation

With the virtual environment active and the stack running, load a pending demo case if none is active:

```bash
python infra/stack.py scenario-load --environment demo --fixture dev02
python infra/stack.py scenario-status --environment demo
```

Use the returned revision in the capture command, then use its snapshot UUID for preparation:

```bash
python infra/stack.py snapshot-capture --environment demo --expected-revision N
python infra/stack.py candidate-prepare --environment demo --snapshot-id SNAPSHOT_UUID
python infra/stack.py candidate-status --environment demo --snapshot-id SNAPSHOT_UUID
```

Replace `N` and `SNAPSHOT_UUID` with the actual returned values. All commands authenticate the local operator. The source must be a fully loaded demo scenario. The versioned, hashed JSON file under ignored `runtime/snapshots/` contains only that case's linked app-owned FHIR records, persisted order and lab outbox, sequences/counters, workload position, permission aliases, availability and fault settings. Candidate keeps its own credentials and the source's logical business IDs. Unrelated records and credentials are excluded.

`candidate-prepare` can be repeated before every future plan attempt. It restores the pending order and message, not just service settings. Cleanup checks exact ownership and only replaces the prepared case scope and its referenced app-owned patient. Append-only traces, FHIR history and unrelated candidate state remain. Preparation is marked ready only after real read-backs match the captured business state. `candidate-status` checks source freshness and candidate state again; any intervening source mutation requires a new capture. A candidate mutation invalidates its prior readiness until re-preparation.

Gateway writes share a Linux volume mutation guard for the entire forwarded workflow. Capture/preparation, scenario reset and supported policy edits take its exclusive side. Conflicts fail explicitly, without waiting for a busy workflow. Readiness stays available. The host and Docker administrator remain trusted; direct container/SQL/file edits outside these commands are not supported concurrent mutations. Snapshot state and revision checks also reject stale or incomplete inputs.

Run the focused real-stack check:

```bash
python infra/stack.py verify-snapshot --environment demo
```

It loads `dev02` when demo is idle/reset, proves its pending order/message survives the copy, checks the same denied-write behavior, completes that queued result only in candidate using a local test fault change, then prepares candidate again and verifies the original pending baseline returns. It also checks stale, incomplete, hash-mismatched and conflicting requests. It leaves the demo case and copied candidate pending baseline available. Report: ignored `runtime/snapshots/block08-verification.json`. No action broker or plan execution is implemented. Stop with `python infra/stack.py down` to retain volumes and snapshot files.

## Block 09 candidate action broker

With the existing virtual environment active and Docker Desktop running:

```bash
python infra/setup_credentials.py
python infra/stack.py up
python infra/stack.py verify-broker --environment candidate
```

The focused check captures the loaded demo pending-delivery scenario (or loads dev02 when idle), prepares candidate, validates/previews and executes an ordered recovery plan, repeats it without additional effects, checks invalid/stale/demo requests, exercises a real second-action failure and reconciles a deliberately lost setter outcome. It leaves a fresh pending candidate baseline and saves the report plus durable journals under ignored runtime storage. This release tightens replacement writes; take a fresh Block 08 snapshot after updating instead of using a snapshot with the old permission inventory.

For a manual plan, first capture and prepare a current snapshot using the Block 08 commands. Then generate a fully populated typed example bound to that exact preparation, inspect the diff and execute:

```bash
python infra/stack.py broker-example --environment candidate --kind recovery --output runtime/broker/manual-recovery-plan.json
python infra/stack.py broker-validate --environment candidate --plan-file runtime/broker/manual-recovery-plan.json
python infra/stack.py broker-execute --environment candidate --plan-file runtime/broker/manual-recovery-plan.json
```

Example output must be a new `.json` file under `runtime/`; existing files are not overwritten. `broker-validate` previews the ordered changes and registers the immutable plan ID/revision/hash. It validates inventory, exact scopes, preconditions and preparation/state bindings. It does not certify clinical workflow success. `broker-execute` repeats these checks before persisting any action intent. Changing a plan requires a new revision and recomputed hash; generating a new example gives a new plan ID. A new plan attempt needs fresh candidate preparation. Repeat the same execute command to reuse its recorded result, or reconcile a running intent before any further action.

The allowlist is restrict workstation/primary integration, activate the preconfigured alternate, grant one of three exact alternate PUT scopes (ServiceRequest, Observation or DiagnosticReport), switch integration to that alternate, configure selected-message-once retry, and replay one specified pending message. Targets, paths and arguments are typed. Credentials are resolved locally; no shell, arbitrary URL, clinical-value edit, wildcard grant, assertion override, primary unrestriction or generic rollback operation exists. The integration credential file gains only the already-existing environment-specific alternate credential, without rotating values.

The executor remains candidate-only. Any `--environment demo` invocation is refused before actions, including cached requests. No approval context is accepted until a later block implements one. Independent verification, validation certificates, approvals and agent tooling are deferred.

For the partial-failure example, prepare candidate again, then use `--kind partial` with a new output filename. Action 1 enables selected-message retry; action 2 makes an actual replay under the retained Observation-write denial and fails; action 3 does not start. The journal shows exact before/after changes and retained pending work. It stops rather than undoing containment or blindly retrying.

Use the returned run UUID to retrieve the immutable plan and journal:

```bash
python infra/stack.py broker-journal --environment candidate --run-id RUN_UUID
python infra/stack.py down
```

If execution was interrupted before it printed a run UUID, retrieve the same record with `broker-journal --environment candidate --plan-file runtime/broker/manual-recovery-plan.json`.

Intent commits before each operation. Outcome records include shared ExecutionJournal fields, a preparation/plan/action idempotency binding, correlation and evidence IDs, full scoped observations and a structured change list. Completed/failed requests reuse their history. An uncertain setter is reconciled by exact read-back; an unresolved effect is marked interrupted and stops. Journal evidence is append-only in `runtime/scenarios/controller.sqlite3`; the safe smoke report is `runtime/broker/block09-verification.json`. Re-preparation resets broker-owned connector/retry/scope state but preserves the journal and unrelated data.

## Block 10 independent manual plan tests

Reuse the installed Compose images with one startup, with the existing virtual environment active:

```bash
python infra/stack.py up --no-build
python infra/stack.py verify-validation --environment candidate
python infra/stack.py backend-integration --environment candidate
```

The focused check requires an already-loaded demo scenario and writes only candidate workload data. It checks a compliant plan, containment that breaks the required lab pathway, persisted incorrect synthetic result data, and a rejected excessive scope. The subsequent integration command runs the existing repository, authorization, FHIR and workflow checks once in candidate. It reuses the same stack/images and restarts only candidate integration for the existing pending-work persistence check.

For a manual test, capture a current snapshot using Block 08, then create a portable typed plan and test it:

```bash
python infra/stack.py validation-example --environment candidate --snapshot-id SNAPSHOT_UUID --kind recovery --output runtime/validation/my-manual-plan.json
python infra/stack.py plan-test --environment candidate --plan-file runtime/validation/my-manual-plan.json
```

Use a new output filename. `--kind containment-only` generates the development negative case. `plan-test` always cleans only prior verifier-owned probe records, prepares a fresh candidate, binds the exact manual intent to that preparation, applies it through the broker and runs fixed independent checks. The portable plan uses shared Action/Plan records and a stable intent hash. The compiled broker attempt has a preparation-specific plan ID/hash; the report/certificate retain both hashes, so re-testing never silently changes the operator's original intent.

The verifier uses ordinary synthetic identities, submits a new authorized order, reads the report and live FHIR resources, independently calculates the expected value, and checks patient/order links, units, duplicate submission/delivery, newer then stale results, audit facts and exact scope limits. It reports containment, continuity and integrity separately. **CC-SYNTH-HGB is mandatory**; callers cannot make it optional or omit checks. Health or broker success alone cannot produce a certificate.

A certificate is stored only when every mandatory check passes. It binds the source snapshot/hash/revision, manual plan ID/revision/hash, exact bound broker plan/hash/run, preparation, policy version/hash, evaluated candidate application/runtime revisions, state hash and evidence/check hash. Certificates are historical validation records, not approval or authority to execute in demo. Re-preparation or later candidate writes change the binding; Block 11 must check freshness before any approval. No human approval or demo execution is implemented here.

Reports are ignored `runtime/validation/<evaluation_uuid>.json`; focused/integration summaries are `block10-focused.json` and `block10-integration.json`. Reports and certificates are append-only in the existing host SQLite store. New probe orders are tagged with a neutral evaluation UUID before processing; cleanup deletes only those exact owned order/outbox/FHIR records and preserves patients, unrelated records, audit traces and FHIR history. The controlled incorrect-result fixture is available only to the focused verification code, not to a plan or public command option.

Stop without removing volumes:

```bash
python infra/stack.py down
```

## Verify Block 01

With both services running, from a third Git Bash terminal:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT
curl --fail-with-body -i http://127.0.0.1:8000/health
curl --fail-with-body -i http://127.0.0.1:5173/api/health
cd frontend
npm run build
cd ..
git diff --check
```

Both health requests should return HTTP 200 with `{"status":"ok"}`. The build type-checks the frontend and writes ignored assets to `frontend/dist/`. The proxy belongs to the Vite **development server**; production hosting and routing are deferred. Health confirms API availability only, with no hospital, storage, or agent readiness claims. See `docs/BUILD_PROGRESS.md` for commands actually executed and their results.

## Submission milestones

- Proposal: 20 November 2026, 11:59 PM, as `docs/Proposal.docx` (maximum 10 pages).
- Phase 1 MVP and project plan: 29 November 2026, 11:59 PM.
- Finalist feature development and presentation: 7 December 2026.

The implementation and 5 to 10 minute `project-demo.mp4` remain outstanding. No empty or simulated video file is included.

## Handling credentials and data

Use synthetic patients and permitted public sources. Keep secrets outside version control. Do not upload confidential organiser materials to public repositories or unauthorised services. Declare all reused components and AI tools in `docs/PROJECT_DETAILS.md`.


## Block 11: operator approval and verified demo execution

With the virtual environment active in Windows Git Bash, start the existing images once:

```bash
python infra/stack.py up --no-build
python infra/stack.py status
```

Use Block 10's snapshot/`plan-test` commands to obtain a **passing, current** evaluation. Review prints the exact ordered plan diff, certificate, separate check groups, gateway decisions, traces and FHIR read-backs. These commands authenticate with the existing ignored local operator configuration; no token is supplied in a command line.

```bash
EVALUATION_ID="paste-passing-evaluation-uuid"
python infra/stack.py operator-review --evaluation-id "$EVALUATION_ID"
REVIEW_ID="paste-returned-review-uuid"
python infra/stack.py operator-approve --review-id "$REVIEW_ID"
APPROVAL_ID="paste-returned-approval-uuid"
python infra/stack.py operator-execute --approval-id "$APPROVAL_ID" --plan-file runtime/validation/manual-recovery.json
python infra/stack.py operator-execution --approval-id "$APPROVAL_ID"
```

Use the exact manual plan file used by `plan-test`; its location can differ from this example. Omitting `--plan-file` executes the immutable server-stored intent. A supplied file must match that intent exactly. To reject a review instead:

```bash
python infra/stack.py operator-reject --review-id "$REVIEW_ID"
```

Decisions are final and repeated identical decisions return the same record. A rejected review needs a new review before approval. A changed plan, superseded revision, changed case/policy, candidate preparation/evaluation mutation or relevant demo mutation refuses execution. Capture a fresh snapshot, test again and obtain new review/approval; an old certificate never authorizes a changed baseline. The candidate's pre-action business state must match demo, including connector controls and exact route grants. The current development snapshot/preparation format starts connector controls at their scenario baseline; a nonbaseline control configuration is explicitly rejected rather than silently certified as equivalent.

`operator-execute` uses only approved actions and ordinary gateway authentication. It then submits a new owned synthetic demo order and runs all 15 mandatory independent checks. A completed repeat returns its recorded receipt without further actions or probes. Interrupted/partial execution or failed/inconclusive post-checks return `escalated`, with action history, unstarted actions, actual check evidence and retained restrictions. There is no automatic rollback or removal of restrictions. A later explicit `scenario-reset` restores the selected development fixture, including its connector-control and route-grant baseline. `operator-execution` is a read-only receipt/journal lookup. The controlled failure fixture can leave its owned synthetic result deliberately inconsistent; inspect its evidence rather than treating the lab's health response as success.

```bash
# Focused local development checks; intentionally changes demo and leaves the
# final controlled failure escalated with integration restricted.
python infra/stack.py verify-approval
# Stop services without deleting volumes or operator evidence.
python infra/stack.py down
```

Compose reuses the installed shared image and read-only mounts the two updated Python runtime helpers into gateways/integration. Networks, credentials, volumes and the local Vite workflow remain unchanged. Restart the affected service after changing an imported runtime helper; ordinary policy changes still use the mutation guard. The Docker host and local administrator remain trusted. There is no new HTTP approval endpoint, dashboard or agent access.


## Block 12: bounded Gemini tool smoke

Python 3.13 and the existing dependencies are sufficient; no SDK install, Docker startup or hospital access is needed. This block adds a local CLI, not agent roles or dashboard controls. With `.venv` active in Windows Git Bash:

```bash
python project/smoke_models.py
python infra/model_smoke.py --mode offline
```

Offline mode is an explicitly selected deterministic **test adapter** (`offline-test`). It creates a synthetic Case through the existing application repository and returns typed Evidence containing only locally authored workstation-denial and pending-work observations. No patient, credential inventory, hospital log or evaluator expectation is loaded. `read_synthetic_case_evidence` is the sole registered tool. It requires `case.evidence.read`, exact case UUID/revision, validated arguments and a matching current case/evidence revision. Approval, demo execution, candidate mutation, shell, SQL, files and arbitrary URLs are not model tools.

The initial live model choice is **`gemini-3.5-flash-lite`**, configurable via local JSON or `CARECONTINUITY_GEMINI_MODEL`. Key configuration is local JSON `api_key` or `GEMINI_API_KEY` (environment overrides JSON). `.env` files are not automatically loaded. Never put provider keys in `VITE_*`, command arguments, source files or reports.

```bash
mkdir -p runtime/config
cp infra/model.example.json runtime/config/model.json
# Edit runtime/config/model.json locally: replace the placeholder key.
# Leave model_id as gemini-3.5-flash-lite, or explicitly choose another supported Gemini ID.
```

Block 12 live smoke was **verified on 2026-11-28**. Exact opt-in command:

```bash
python infra/model_smoke.py --mode live --allow-provider-call --config runtime/config/model.json
```

This performs one tool round trip: **two** bounded Gemini API requests and one read of synthetic evidence. It validates the final JSON and evidence references in Python. Missing configuration fails before any provider request; there is no fallback to offline. This task used no provider quota. The CLI cannot determine the billing tier of a key: to require zero spend, use a project/key restricted to free-tier quota before opting in. The smoke itself makes no claim that an arbitrary configured key is unbilled.

Default per-case limits are two model attempts, one tool attempt, 30 seconds per request/tool and 90 seconds for the whole case. JSON may configure lower/higher counts within hard caps. Reservations, failed attempts and cancellation are shared through SQLite; reopening a runtime does not reset a case's budget/deadline. No automatic malformed-output or HTTP retry occurs. A timed-out/cancelled result cannot trigger a later tool/model call. Socket I/O also has a timeout; a cancelled daemon worker may finish its in-flight request/read, but its result is discarded and CLI shutdown does not wait for it. Provider-side completion after cancellation may still consume quota.

Results are in ignored `runtime/models/{offline,live}-smoke.json`, with case/budget/call metadata in `runtime/models/application.sqlite3`. Metrics contain model ID, UTC start, elapsed milliseconds, status, counts and reported token categories; unavailable totals/cost are `null`. Prompts, arguments, headers, keys, raw provider responses and opaque thought/signature steps are not telemetry. Opaque steps remain in memory only to continue the same stateless provider turn. Reported token counts do not imply a known dollar cost.

Protocol references checked for this block: [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), [function calling and stateless continuation](https://aistudio.google.com/docs/function-calling), [Interactions API schema](https://aistudio.google.com/api-reference/interactions-api/create-interaction). The adapter uses the documented `/v1beta/interactions` REST endpoint with `store:false`; no managed-agent or built-in provider tools are enabled.


## Block 13: sequential read-only investigators

The security investigator and workflow analyst use the Block 12 adapter/runtime and one explicit immutable shared-case record. Security reads aliases/access decisions; workflow reads declared inventory/dependencies, observed traffic/traces, pending work and operator priorities. Both are read-only. Neither can approve, change policies, execute a plan, start another agent or access arbitrary files/URLs through a tool.

With the Python 3.13 virtual environment active in Windows Git Bash:

```bash
python project/smoke_investigators.py
python infra/investigate.py --mode offline --case-file data/investigation/case.json
```

The checked-in case is a neutral projection of the **recorded synthetic shared-integration development incident**, not a fresh view of today's demo environment. Its provenance is in `data/investigation/SOURCE.json`. It contains actual captured gateway decisions/traces and pending-message identifiers, plus an explicit operator requirement to retain the existing synthetic lab pathway. No patient data, credentials, private scenario selector, evaluator expectation, feasibility label or prewritten response plan is included. No Docker startup is needed.

The explicit offline adapter (`offline-investigators-test`) derives quotes and proposals from the evidence returned by each role's tool. It is deterministic test code, not a live model. Security runs first; workflow starts only after its finding is accepted and saved. Normal totals are **four model attempts and two evidence reads**, shared across the case, with the Block 12 deadlines/cancellation. A grounding/schema failure stops the pair and preserves completed findings/tool outcomes. Budgets are not reset by re-running a case: this workspace already has the demonstrated offline run. Inspect `runtime/investigations/latest-offline.json`; repeated attempts against the same store may be refused after exhaustion/expiry. Offline and live stores are separate, so offline tests cannot spend the live case's budget.

Each supported claim must quote an actual retrieved typed fact. Unknown/cross-role citations and unsupported claims labelled supported are rejected; explicit uncertain claims require missing-information notes. Restrictions require denied administrative-access evidence for the same alias. Conditional workflow risk requires matching observed traffic, correlated trace, pending work and operator priority. Declared dependencies cannot be presented as observed traffic. Unstructured model summaries are not accepted: the application builds concise summaries/messages from validated facts. This checks grounding in the supplied evidence, not whether a denial proves malicious intent or whether a proposed restriction is safe.

Findings reuse the shared Finding contract; messages reuse AgentMessage and can address the planner or the other investigator. Messages are persisted in an outbox only. No planner, verifier or peer-message execution loop is started. Opaque provider steps/private reasoning are never persisted. SQLite retains the shared evidence revision/hash, ordered tool outcomes, accepted findings/messages and the existing safe usage metrics under ignored `runtime/investigations/`.

**Live status (2026-11-28): Block 12 passed; Block 13 has not passed.** The latest single authorized run accepted the security finding, then workflow failed with invalid_provider_output after its evidence read, before a typed workflow finding reached grounding. See BUILD_PROGRESS.md for the exact outcomes. One bounded opt-in live command, using the same configured Gemini model for both roles:

```bash
mkdir -p runtime/config
cp -n infra/investigation-model.example.json runtime/config/investigation-model.json
# Configure the ignored file locally when you choose to run live.
# Existing GEMINI_API_KEY / CARECONTINUITY_GEMINI_MODEL overrides still apply.
python infra/investigate.py --mode live --case-file data/investigation/case.json --allow-provider-call --config runtime/config/investigation-model.json
```

The example uses gemini-3.5-flash-lite with four model calls, two reads, 30-second request limits and a shared 180-second case deadline. A Block 12 two-call/one-tool config is too small and is rejected before provider access. Normal live execution makes at most **four provider requests** (two per role); malformed output is not retried. Use free-tier-restricted credentials if zero spend is required; the CLI cannot determine project billing. Live model quality, availability and provider compatibility remain unverified until explicitly run.

Optional `--risk-diagnostics` persists typed workflow grounding rejection details: alias, target, recognized operation (unknown text redacted and hashed), cited evidence UUIDs, fixed rejection code and missing proof conditions. It also enables adapter rejection categories, allowlisted provider status/finish reason (unknown strings become `unrecognized`) and text/tool-call presence booleans. It is off by default and records no raw response, arbitrary model prose or credentials. Provider failures before a typed Draft cannot produce risk claims. Do not retry a spent case or make another live call without authorization.

The 2026-11-29 run captured workflow status `incomplete` directly from the provider. Its sent 4,096-token cap covered thinking plus answer output; reported usage was 3,929 + 163 = 4,092. A specific incomplete reason remains unknown. Diagnostics now also record whether the documented `errors` array is empty/nonempty (missing or malformed is unknown), without copying error codes/messages. See BUILD_PROGRESS.md for the evidence and offline checks; no response repair or live retry is automatic.

The experimental `--test-workflow-final-output-tokens 6144` option changes only the workflow investigator's final request cap. All other requests keep 4,096; shared attempt limits and timeouts still apply. The normal default remains 4,096. The single authorized experiment stopped at security grounding before workflow ran, so the larger cap remains unverified live. Exact command/results are in BUILD_PROGRESS.md.

Optional `--workflow-only-from-run RUN_UUID` prepares a workflow-only diagnostic using an immutable accepted security finding for the exact same case/evidence hash, model and offline/live mode. It rechecks the original scoped citations and grounding before any call, records `security_revalidated`, and preserves the source case's budget/deadline. It cannot substitute a finding from another case or reset a spent/expired case. The available recorded live case has an expired and exhausted budget; its prepared command in BUILD_PROGRESS.md is blocked before provider access. A workflow-only result is labelled with its source run and is not a new two-investigator run.

An explicitly authorized separate attempt can use `--diagnostic-attempt UUID` with workflow-only, diagnostics and the 6144 override. It allocates a single-use two-model/one-read budget linked to the unchanged source case/run, preserving original counters/history and the 30s request / 180s diagnostic deadlines. Ordinary workflow-only still uses the original case budget. Source cancellation still blocks the separate attempt; repeating the same diagnostic UUID cannot run again. The one authorized live diagnostic reached the final request but received HTTP 503, so headroom remains unverified. See BUILD_PROGRESS.md; no automatic retry is performed.

## Block 14: offline planner and verification agent

With the Python 3.13 virtual environment active in Windows Git Bash:

```bash
python project/smoke_response_agents.py
python infra/response_agents.py --mode offline
```

The command creates a fresh, explicitly synthetic copy of the recorded case, runs and revalidates both Block 13 offline investigators, proposes one typed candidate plan, and invokes the verification role once. It uses only the labelled offline adapters and simulated candidate measurements. No key, provider, Docker stack or operator credential is required. Output is in ignored `runtime/planning/latest-offline.json`; cases, plans, measurements, objections and bounded-call metrics persist in `runtime/planning/offline.sqlite3`. Block 13 live verification remains **pending**, with its failed attempts preserved.

Plans use the existing broker action allowlist and portable plan hash. Each action needs cited evidence, supported preconditions and an expected effect. Every proposal retains uncertainty and a recovery path that keeps restrictions and requests operator review. Planner has no tools; verifier can only request `test_candidate_plan` with the server-held plan hash/revision and optional broker-journal inspection. All 15 mandatory checks remain server-controlled. A successful first attempt stops immediately. The direct Python `plan_once` / `verify_once` functions support one explicit revision using structured check objections; a failed second revision escalates. There is no autonomous retry loop or graph.

The offline candidate uses real broker projection/precondition functions and the existing mandatory check/pass registry, with **simulated** auth, workflow and result observations. An offline pass issues no certificate or approval and does not establish real FHIR/service behavior. The trusted `StackCandidate` boundary delegates to the existing `validation.test` candidate preparation/broker/verifier operation; only its wiring was tested with mocks here. The CLI accepts only offline mode. Real candidate execution and provider-backed Block 14 behavior remain unverified. Operator review/approval/demo execution stay behind the existing Block 11 controls; no agent tool can invoke them.

## Block 15: persistent offline graph and approval resume

Install the host orchestration extras in the existing virtual environment; the Compose Python image and minimal backend requirements are unchanged:

```bash
python -m pip install -r project/requirements-orchestration.txt
python project/smoke_graph.py
python infra/graph_workflow.py start
```

Copy the returned run UUID. These are separate commands/processes; replace `RUN_ID` and `APPROVAL_ID` with the printed values:

```bash
python infra/graph_workflow.py status --run-id RUN_ID
python infra/graph_workflow.py offline-decide --run-id RUN_ID --decision approved --operator-offline
python infra/graph_workflow.py resume --run-id RUN_ID --approval-id APPROVAL_ID
```

`offline-decide` is an explicit **operator simulation**, with no real demo authority. The graph cannot approve itself, and a resume boolean cannot authorize execution. The approval node only pauses/validates a stored decision; a separate execution node rechecks its bindings and uses durable action journals. Duplicate resumes return the completed result. `cancel --run-id RUN_ID` persists cancellation; `--fixture needs_revision`, `always_fail`, `unavailable`, or `post_failure` on start selects a labelled development fixture. No Gemini API/config is used and LangSmith tracing is disabled for graph execution.

The graph runs the two investigators sequentially into separate state keys, then planning, candidate verification, up to **three total plan attempts**, review, approval interrupt, approved effects, post-checks and terminal outcome. Failed mandatory checks return structured objections to planning; exhaustion/cancellation/deadlines stop explicitly. Shared limits are 13 model attempts, five tools, 30s requests and a 180s case deadline, including after restart. Approval waiting is excluded after a completed, on-time review. A stored approval starts one separately measured execution phase with the same configured time cap; resumes cannot renew that phase or reset model/tool counts. A fresh run has a fresh synthetic case; reusing a run cannot reset its bindings or budget.

Files under ignored `runtime/orchestration/`: `application.sqlite3` holds cases, budgets, immutable node results and existing approval/broker ledgers; `checkpoints.sqlite3` holds LangGraph checkpoints. Stable checkpoint thread ID binds case UUID and run UUID. Checkpoints are not approval or execution authority. Offline approved effects commit actual bounded SQLite state changes atomically with broker journal outcomes; clinical/network behavior remains simulated. Real approval/execution still uses the Block 11 boundary through the separate trusted `graph_stack.StackEffects` adapter, whose wiring is mock-tested here.

To attempt the real isolated candidate check using offline investigator/planner responses:

```bash
python infra/check_planner_candidate.py
```

This requires Docker Desktop's Linux engine, the existing Compose stack, local operator credentials and a loaded synthetic scenario. It captures the selected demo source and sends only the plan to candidate preparation/broker/deterministic verification; it never executes a plan on demo. The real candidate check passed all 15 mandatory checks on 2026-11-29; see BUILD_PROGRESS.md for its immutable evaluation and evidence IDs. It requires pending synthetic work and does not silently load or reset a scenario. The opt-in stack drivers use 30s model requests, a separate 600s tool timeout bounded by a 600s planning phase, and unchanged shared call limits. Default model/tool limits remain unchanged. Block 13 live verification remains pending. No Block 16 API/background worker is implemented.


For the focused graph check against the existing synthetic stack, with the virtual environment active:

```bash
python infra/check_graph_stack.py prepare
# The graph stops at review; inspect its plan/evidence before deciding.
python -m json.tool runtime/orchestration/latest-stack-graph.json
python infra/stack.py operator-approve --review-id REVIEW_UUID
python infra/check_graph_stack.py resume --run-id RUN_UUID --approval-id APPROVAL_UUID
```

Use the run/review IDs printed by prepare and the stored approval ID printed by the authenticated operator command. These commands use offline model adapters, real candidate checks, and existing operator credentials; approval authorizes synthetic demo changes through the existing broker. The ignored report is runtime/orchestration/latest-stack-graph.json. Checkpoints and application data are separate SQLite files. A repeated completed resume returns its persisted outcome.

## Block 16: operator API and background runs

The host API uses one Uvicorn worker, one executor thread, SQLite job records and the existing graph/approval/journal boundaries. Every `/operator/*` route requires the existing local operator bearer credential from ignored `runtime/credentials/control.json`. No Gemini key is used. With credentials already configured, run from the repository root in Windows Git Bash:

```bash
source .venv/Scripts/activate
python -m pip install -r project/requirements-orchestration.txt
export CARECONTINUITY_OPERATOR_API=1
export CARECONTINUITY_OPERATOR_BACKEND=offline
export CARECONTINUITY_API_PORT=8001
python project/main.py
```

`offline` explicitly selects simulated hospital observations with the actual graph, SQLite approvals and action journals; it supports `dev02`. Select `CARECONTINUITY_OPERATOR_BACKEND=stack` before starting to use the existing Docker services, candidate broker and deterministic verifier with offline model responses. Stack failures never fall back to simulation. Keep Docker control on 8000 and the host operator API on 8001. The Docker control image retains its small health/authentication role and needs no Docker-host privileges or LangGraph installation. The existing Vite/frontend workflow is unchanged; dashboard work belongs to Block 17. Real Block 16 candidate/execution checks and Block 13 live Gemini verification remain **pending**.

An authenticated read without displaying the credential:

```bash
python - <<'PY'
import json
from urllib.request import Request, urlopen
with open("runtime/credentials/control.json", encoding="utf-8") as file:
    token = json.load(file)["operator"]
request = Request("http://127.0.0.1:8001/operator/environments",
                  headers={"Authorization": "Bearer " + token})
with urlopen(request, timeout=10) as response:
    print(json.dumps(json.load(response), indent=2))
PY
```

All paths below use the `/operator` prefix. Environment is `demo` or `candidate`; graph starts use demo as the source and test in isolated candidate.

| Method | Path | Input/result |
|---|---|---|
| GET | `/environments`, `/environments/{environment}` | Source revision, selected case and service status; simulation labelled |
| GET | `/environments/{environment}/patients`, `/orders` | Two existing fixture patients; up to 25 orders sorted by ID |
| GET | `/environments/{environment}/orders/{order_id}`, plus `/report` | Existing order and linked report through authorized routes |
| POST | `/environments/{environment}/orders` | `patient_id`, UUID `idempotency_key`; stack backend only |
| POST | `/environments/{environment}/orders/{order_id}/process` | Integer `message_sequence`; stack backend only |
| POST | `/environments/{environment}/scenario/load`, `/reset` | Load body `{"fixture":"dev02"}`; stack also supports dev01/dev03; scoped reset |
| GET | `/cases?environment=demo`, `/cases/{case_id}?environment=demo` | Case records |
| POST | `/runs` | `case_id`, strict integer `source_revision` from environment status; optional `environment:"demo"`, `model_mode:"offline"`; returns 202/run ID promptly |
| GET | `/runs/{run_id}` | Status, current phase, timestamps and stable error code |
| POST | `/runs/{run_id}/cancel` | Persist cancellation; do not release unknown in-flight work |
| GET | `/runs/{run_id}/findings`, `/plan`, `/validation` | Typed findings, exact plan/reviewed diff, checks, receipt, journal and post-checks |
| POST | `/runs/{run_id}/approve`, `/reject` | Exact `review_id`, `plan_hash`, strict integer `plan_revision` copied from `/plan` |
| POST | `/runs/{run_id}/resume` | `{"approval_id":"STORED_UUID"}`; safe interrupted pre-approval checkpoints may use `{}` |
| GET | `/cases/{case_id}/events?after=0&limit=100` | Ordered operator activity and stable `next_cursor`; limit 1..500 |
| GET | `/runs/{run_id}/export?format=json` or `format=csv` | Redacted evidence, findings, plan/diff, validation, actual journal and activity |

Load a scenario, read its case/revision, and start the run. Poll until review or terminal outcome. Review plan/validation, separately approve or reject that exact revision, then resume with the returned approval UUID. No request can supply a replacement plan, arbitrary URL/tool, admin credential or approval boolean. Every mandatory check and existing source/approval/journal binding remains enforced. Repeated completed resume returns the recorded result without scheduling actions again.

A SQLite mutation lease covers all API starts/resumes, resets/loads and manual order mutations across both environments, including the approval pause. Conflicts return 409 `mutation_conflict`. Cancel the paused run before resetting its baseline. Startup marks unfinished queued/running/cancelling jobs interrupted and retains the lease; it never automatically resumes or approves. Missing checkpoints and uncertain candidate outcomes block recovery explicitly. Unknown in-flight work requires trusted local reconciliation, not an API force-unlock. Cancellation cannot undo completed actions; receipts and journals remain available.

API job/lease/event records live in ignored `runtime/operator/{stack,offline}/api.sqlite3`. Stack mode reuses Block 15's `runtime/orchestration/stack-graph.sqlite3` and `stack-checkpoints.sqlite3`, preserving existing case bindings and expired budgets. Offline uses isolated graph/checkpoint files. A process file lock refuses a second API worker. Graceful shutdown waits for bounded active work; abrupt loss is reconciled on next startup. `/health` stays public, and `python project/main.py` defaults to port 8000 without an override.

Errors use `{"error":"STABLE_CODE","correlation_id":"UUID"}` with an OpenAPI enum and matching correlation header. Input values/raw exceptions are omitted. Exports recursively redact credentials, authorization strings and evaluator/private metadata. JSON and CSV share the same redacted view. Cursor numbers are stable sequence IDs, not array offsets; empty pages keep the input cursor.

Offline checks (no Docker/provider calls):

```bash
python project/smoke_operator_api.py
```

## Block 17: operator dashboard

The React dashboard uses the Block 16 API through the existing Vite `/api` proxy. Its default target is now the **host operator API on 8001**; Docker control remains on 8000. To override a local target, export `CARECONTINUITY_API_TARGET=http://127.0.0.1:PORT` before starting Vite (or set it in ignored frontend/.env.local). This is a nonsecret server-side proxy setting; no credential belongs in a VITE_* variable.

Start the host API and Vite with the commands near the top of this README. Use `CARECONTINUITY_OPERATOR_BACKEND=stack` for real Docker order workflows, or explicitly select `offline` for a fully isolated simulated graph case. Both use offline model responses; neither makes Gemini calls. Switching backend mode requires restarting the host API. Disconnect in the UI before switching, then reconnect. The dashboard shows the actual backend/model mode and does not fall back to mock data.

Connect by choosing **runtime/credentials/control.json**, or enter its operator credential in the password field. Only the operator-only JSON shape is accepted; verification/administrator files are rejected. The credential is kept in React memory only, cleared on disconnect/reload/view closure, and is never stored in localStorage/sessionStorage, a URL, source code or exported evidence. A reload therefore requires reconnecting; the API reports an active run and its saved decision so review/resume can continue.

- **Overview:** refresh environment/gateway health, inspect source revisions/cases and declared versus observed dependencies. No diagram traffic is inferred before evidence exists.
- **Lab workflow (stack mode):** choose a fixture patient, submit a new synthetic order, process pending work, and read its persisted report/value/unit and linked FHIR records. Refresh orders to reopen an existing order. Unknown submission outcomes retain the same idempotency key for retry. No mutation is automatically retried. Simulation disables clinical writes rather than inventing a result.
- **Case & run:** load/reset the selected synthetic incident, start one offline-model run from demo, cancel it, or follow a run UUID. The timeline polls ordered sequence cursors. Read investigator summaries, uncertainty, missing information and addressed messages; citation buttons open the actual versioned evidence fact.
- **Plan & approval:** inspect exact revision/hash/source/policy, actions, preconditions, uncertainty/recovery and before/after diff. Every mandatory check is visible. Approve and resume are separate explicit controls; rejection authorizes no execution. Server approval/checkpoint/journal rules remain decisive. Stored decisions survive reconnect. Receipts, post-checks and any recorded journal remain inspectable even when no final receipt exists.
- **Evidence:** inspect untrusted logs/facts as escaped text, distinguish declared inventory from observed traffic (including failures), and download authenticated redacted JSON/CSV exports.

Conflicting controls are disabled while a request or mutation lease is active, including across environments. The server still enforces all conflicts and approval bindings. Pending, failed, interrupted, cancelled and rejected outcomes are shown without fabricating success. A failed poll locks review controls and marks retained observations stale. Run changes, disconnect and unmount abort in-flight polls and clear their timers; polling does not overlap or retry mutations.

Production build:

```bash
cd frontend
npm run build
```

The focused manual checklist and actual Docker/simulation observations are recorded in docs/BUILD_PROGRESS.md. Real candidate remediation/approval/post-checks through this dashboard and Block 13 live Gemini verification remain pending. No Block 18 work is included.
