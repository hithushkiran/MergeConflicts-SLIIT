# CareContinuity

Multi-agent containment and recovery planning for hospital pathology systems.

**Status: Blocks 01–06 implemented, including one persisted synthetic order-to-result service flow. Dashboard workflow views, incident scenarios, and agents remain planned.**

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

The MVP will use a React interface, a Python API and agent coordinator, local pathology and integration services, a HAPI FHIR server, synthetic records, an isolated test stack, and a restricted action broker. The API/frontend shell, contracts/storage, isolated stacks, gateway permissions, FHIR adapter/fixtures, and one durable synthetic lab service flow are implemented. Backend dependencies are pinned in `project/requirements.txt`; frontend dependencies are locked in `frontend/package-lock.json`. The inference model remains unselected.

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
python -m pip install -r project/requirements.txt
cd frontend
npm ci
cd ..
```

Create `.venv` once; activate it in each new backend terminal. `.env.example` documents the fixed local addresses; no `.env` is needed or loaded in this block. Keep local secrets and runtime state out of Git.

## Start the services

Terminal 1, **Git Bash from the repository root**:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT
source .venv/Scripts/activate
python project/main.py
```

Terminal 2, **Git Bash**:

```bash
cd /c/Users/User/Desktop/MergeConflicts-SLIIT/frontend
npm run dev
```

Open [the UI](http://127.0.0.1:5173). It starts in **checking**, then shows **reachable** only after `/api/health` returns the expected JSON, or **unavailable** on HTTP, network, timeout, or malformed-response failure. Use **Check again** after stopping or restarting the backend. Each check has a five-second timeout; this is a point-in-time result, not continuous monitoring. Both services bind to loopback; stop each with `Ctrl+C`. If a port is occupied, stop its existing owner before starting another instance.

The API exposes [health](http://127.0.0.1:8000/health) and [OpenAPI docs](http://127.0.0.1:8000/docs). Vite forwards `/api/health` to `http://127.0.0.1:8000/health`; no permissive CORS configuration is needed.

## Docker runtime (Blocks 03–04)

Docker Desktop must be running with Linux containers. Reuse the existing Python environment; the lifecycle helper uses only the standard library. Stop a manually running `python project/main.py` before starting Compose, because both use port 8000. Keep the Vite workflow in its separate terminal unchanged.

From the repository root in Windows Git Bash, generate the local credentials once before the first Block 04 startup:

```bash
python infra/setup_credentials.py
```

This writes only ignored `runtime/credentials/` files and prints no values. Existing values are preserved on rerun. `infra/credentials.example.json` shows placeholders only. Compose mounts each service's own credential file read-only; never copy these files into source or paste their values into logs/chats. No `.env` or credential editing over HTTP is required.

Then start with **one command**:

```bash
python infra/stack.py up
```

This validates Compose, builds the shared Python image, and waits up to 300 seconds for service readiness after container creation (initial downloads/builds take additional time). The helper bounds each Docker subprocess at 600 seconds. It starts nine services: control plus demo/candidate gateway, integration, lab, and HAPI FHIR. Only control publishes `127.0.0.1:8000`; Vite still calls its `/health` through the existing development proxy.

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
