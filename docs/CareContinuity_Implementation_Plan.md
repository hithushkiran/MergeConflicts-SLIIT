# CareContinuity: complete implementation plan

20 sequential implementation blocks, with setup, copy-ready Codex prompts, verification, and notes. This is an implementation specification, not a claim that any component has already been built.

## 1. Architecture we will implement

**Product:** investigate a controlled pathology IT incident, propose a containment/recovery plan, test it in an isolated environment, obtain operator approval, execute the approved revision, and verify the outcome. Preserve both access restrictions and correct authorised order-to-result delivery.

| Layer | Choice | Responsibility |
| --- | --- | --- |
| Operator interface | React, TypeScript, Vite | Orders, service status, incidents, findings, plans, approval, results |
| Control API | Python 3.12, FastAPI, Pydantic | Case lifecycle, typed endpoints, background runs, operator authentication |
| Agent coordination | LangGraph | Shared state, role-specific tools, bounded revisions, approval interruption |
| Application storage | SQLite | Cases, evidence, plans, execution journal, events, persistent graph checkpoints |
| Hospital test services | Small FastAPI applications from the same Python codebase | Access gateway, integration connector, deterministic laboratory |
| Clinical records | HAPI FHIR, pinned to support FHIR R4 | Patient, ServiceRequest, Observation, DiagnosticReport |
| Synthetic input | Small fixed Synthea-derived fixture | Synthetic patients; locally defined synthetic laboratory workloads |
| Local runtime | Docker Compose | Reproducible services, explicit networks, separate demo/candidate state |
| Verification | Ordinary Python checks and pytest | Executed access, delivery, integrity, and approval checks |

Use one repository and one shared Python package. Separate runtime processes are needed for real HTTP interactions; they do not require separate repositories or elaborate microservice frameworks. Use one model/provider integration for all agent roles and the single-agent baseline. Record the exact model identifier when selected. The model used in Codex to write code is separate from the model API used by CareContinuity.

### Three boundaries

1. **Control application:** API, case manager, LangGraph, restricted tool registry, broker, verifier, SQLite.
2. **Hospital environments:** two copies of the same gateway/integration/lab/FHIR setup, called `demo` and `candidate`. Separate volumes, identities, policies, queues, and records.
3. **Operator UI:** one dashboard talking only to the control API. The API brokers hospital operations.

All protected hospital traffic passes through the gateway. Do not give every hospital service a common unrestricted network. Use separate gateway-to-integration, gateway-to-lab, and gateway-to-FHIR networks, with no direct integration-to-FHIR route. Only the gateways and control application share the management network. Protected targets also authenticate gateway forwarding. Publish only the operator API to localhost; use the Vite development proxy for the UI. HAPI and service administration stay internal. Confirm these properties with actual connection attempts.

The control application is trusted code. The LLM receives only registered, schema-validated tool functions. It receives no shell, Docker socket, arbitrary URL client, database connection, resource deletion tool, raw credentials, scenario truth, or approval-signing capability.

### Hospital workflow

An operator submits a synthetic order through the control API and gateway. The integration service creates the order record, requests a deterministic laboratory result through the gateway, then writes Observation and DiagnosticReport resources through the gateway. The portal reads the stored report through its permitted route. A unique order identifier, result identifier, patient reference, and source sequence connect every step.

Synthetic results are test fixtures, not diagnoses. Implement one laboratory test pathway first. Clinical values, units, patient/order matching, and message sequence are protected data, not agent-editable fields.

### Agent workflow

Capture state -> security/workflow investigation -> structured plan -> candidate execution -> verification -> revision or escalation -> operator approval -> demo execution -> post-change verification.

- Security and workflow agents inspect evidence and can run concurrently once the sequential version works.
- The planner creates typed actions with preconditions and expected effects.
- The verifier interprets executed checks; mandatory checks run regardless of the model's preferences.
- A correct first plan can proceed immediately. Never force a failure or scripted conversation for presentation.
- Hard security and result-integrity requirements take priority. If no compliant recovery exists, retain the required restrictions and escalate.

### Initial operational limits

- One active mutating incident run per local installation. Read-only status requests remain available.
- At most three candidate plan attempts, 20 aggregate model requests, 30 aggregate registered tool calls (including verification-tool invocations), and 180 seconds of active automated planning, configurable and recorded. Lower-level HTTP probes are measured separately from tool invocations. Reserve tool/time capacity for mandatory verification before any mutation; budget exhaustion must prevent a new mutation rather than skip its checks.
- Approval wait is excluded from automated planning time. Resume establishes a new measured execution phase, without resetting consumed case budgets.
- A small restart-safe background executor in the API process; one API worker. Interrupted jobs become explicitly interrupted/recoverable rather than silently disappearing.
- Human approval is bound to case, plan revision/hash, snapshot/environment revision, policy version, and validation certificate.

### Proposed package layout

`project/main.py` remains the required entry point. The implementation lives under `project/carecontinuity/`, with `api/`, `domain/`, `storage/`, `hospital/`, `fhir/`, `scenarios/`, `broker/`, `verification/`, `agents/`, and `evaluation/`. The UI lives in `frontend/`; runtime configuration in `infra/`; tests in `tests/`; fixtures in `data/`; documentation in `docs/`. Evaluation truth belongs in a separate evaluator-only fixture area and is never included in runtime model context.

## 2. How to use this plan with Codex

1. Clone/open the actual submitted repository. Preserve `docs/Proposal.docx` and all existing work.
2. Save this file in the repository as `docs/IMPLEMENTATION_PLAN.md`.
3. Run **one block prompt at a time**, in numerical order. Do not ask Codex to implement the entire document.
4. After each block, review its report and checklist. Commit the reviewed change yourself before the next block. Do not advance with an unresolved failed prerequisite.
5. In a new Codex session, supply the block number and ask it to read `docs/CODEX_WORKFLOW.md` and the relevant architecture/contracts. It should inspect relevant files, not reread every dependency or scan all repository history.
6. Setup steps below are actions for you unless already satisfied. Prompts ask Codex to make the code/configuration changes. Secrets are entered locally, never pasted into chats or committed.

### Working agreement to use throughout

Implement only the requested block. Respect existing repository instructions and user edits. Reuse existing code and contracts. Make the smallest coherent implementation; add abstractions only for a current requirement. Install only this block's needed dependencies, pin working versions, and reuse caches. No unrelated refactoring, dependency upgrades, cloud deployment, automatic pushes, or future blocks. Do not start paid model calls, full evaluation campaigns, large downloads, or lengthy browser exercises unless that block explicitly authorises them. Distinguish implemented, mocked, unexecuted, and blocked work.

Run the focused checks named in the block. After they pass, stop verification unless new failures or changes justify another run. Fix failures attributable to the block; do not weaken assertions, silently skip failures, or claim an unrun check passed. If an external dependency blocks completion, report the exact command/error and the smallest next step. Do not spend the rest of the session repeatedly retrying an unchanged command.

At the end report: (1) behaviour implemented, (2) files changed, (3) exact checks and outcomes, (4) a short manual verification procedure, (5) remaining blockers. Update `docs/BUILD_PROGRESS.md` with observed results. Do not start the next block or automatically commit/push.

The prompts are deliberately bounded. Some infrastructure and integration blocks may still need a follow-up fix; do not impose a time limit that causes incomplete or unverified work to be reported as finished.

## Block 01 — Repository and development foundation

**Outcome:** the existing repository has a runnable API and UI shell, dependency locks, and a shared working agreement.

**Setup:** install Git, Python 3.12, a supported Node LTS, and Docker Desktop with the Compose plugin. On Windows, ensure Docker's Linux-container/WSL2 backend works. Open the real repository in Codex and save this plan under `docs/IMPLEMENTATION_PLAN.md`. Check `git status`, `python --version` (or `py -3.12 --version`), `node --version`, `npm --version`, and `docker compose version`. Existing working installations can be reused.

**Codex prompt**

```text
Implement only Block 01 of docs/IMPLEMENTATION_PLAN.md. Inspect repository instructions, git status, the existing scaffold, and the proposal's available text. Preserve user changes and docs/Proposal.docx. Establish project/carecontinuity as the Python package, retaining project/main.py as its supported entry point. Create a minimal FastAPI /health endpoint and a React+TypeScript Vite shell showing API availability. Define documented Python and Node versions, isolated Python environment instructions, minimal pinned backend dependencies, and the npm lockfile. Use a Vite proxy for local API access. Add .env.example with nonsecret placeholders and ignore secrets, local databases, volumes, caches, node_modules, and builds. Write docs/ARCHITECTURE.md from the architectural decisions in this plan and docs/CODEX_WORKFLOW.md from its working agreement; preserve any stronger existing repository instructions. Create docs/BUILD_PROGRESS.md. Do not build hospital services or agents. Run the health smoke check and frontend production build once; report actual results and stop.
```

**Verify**

- [ ] The documented API command starts and `/health` responds.
- [ ] The UI displays actual API availability; production build succeeds.
- [ ] Required entry point works from the documented repository directory.
- [ ] No real secret or generated dependency directory is tracked.

**Note:** this block may create a local virtual environment and download dependencies. It does not install every future dependency in advance.

## Block 02 — Shared contracts, revisions, and persistence

**Outcome:** every later component uses the same typed state and durable identifiers.

**Setup:** finish Block 01. Use a fresh ignored development SQLite file. Read `docs/ARCHITECTURE.md` and `docs/CODEX_WORKFLOW.md`.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 02. Define Pydantic contracts for environment state, case, evidence, finding, agent message, action, plan, validation result, approval, execution journal, and event. Include case_id, environment_id, source/snapshot revision, plan revision/hash, policy version, correlation IDs, UTC timestamps, evidence references, and explicit statuses. Define typed error responses and legal case-state transitions. Use SQLite with small explicit migrations, transactions, and repository functions; choose one simple persistence approach and document it. Keep application records and LangGraph checkpoints conceptually distinct. Persist append-only application events and a monotonically increasing environment revision for relevant configuration/workload changes. Add minimal create/get case endpoints or a repository smoke script. No hospital behaviour or AI yet. Verify persistence after reopening the database, rejection of an illegal transition, and isolation between two cases. Update CONTRACTS.md and BUILD_PROGRESS.md and stop.
```

**Verify**

- [ ] A case survives backend restart.
- [ ] Invalid messages/transitions produce clear validation errors.
- [ ] Revisions advance on mutation; one case cannot overwrite another.
- [ ] Event records are append-only through the application API.

**Note:** an append-only application log is not a claim of tamper-proof storage against the machine owner.

## Block 03 — Local hospital runtime and two isolated environments

**Outcome:** `demo` and `candidate` environments run from identical service code with separate state.

**Setup:** start Docker Desktop. Reserve memory for two small HAPI instances and the Python processes. Pull each selected image once; reuse it. Do not delete existing Docker volumes to free space.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 03. Add Docker Compose configuration for the control API and two copies of gateway, integration, lab, and HAPI FHIR using shared Python code/images where applicable. Start the Python service roles as health-only applications for now. Configure and pin a verified HAPI image for FHIR R4. Separate demo/candidate volumes, SQLite paths, logical identities, and network names. Use dedicated gateway-to-target networks so integration, lab, and FHIR cannot directly bypass the gateway or reach the other environment. Put only control and gateways on the management network; only control needs model-provider internet egress later. Publish the operator API on localhost, not raw hospital/FHIR/admin ports. Add readiness checks, bounded startup waits, and reusable startup/status scripts. Validate compose config, service readiness, actual FHIR R4 capability responses through a trusted internal probe, and blocked direct cross-service/cross-environment connections. Pin the working images and document resource settings. Stop after these infrastructure checks.
```

**Verify**

- [ ] Both HAPI instances report R4 and become ready.
- [ ] Restarting one environment preserves its own state.
- [ ] Protected services are not directly reachable from the host or peer services.
- [ ] Neither environment can reach the other's protected resources.

**Note:** gateway enforcement is completed next. Topology and health alone do not establish a security boundary.

## Block 04 — Gateway identity and permission enforcement

**Outcome:** real requests are allowed or denied according to a deterministic policy.

**Setup:** generate local development tokens using a supplied setup script, without printing them into reports. Separate operator, environment-administrator, forwarding, and workload credentials. Store actual values only in ignored local configuration.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 04. Add authenticated gateway forwarding with an explicit route/method allowlist and a default-deny policy per environment. Resolve workload identity from validated credentials; do not trust a user-supplied identity header. Support narrowly scoped clinician, integration, lab, probe, and control-administrator identities. Authenticate gateway-to-target forwarding and protect all target admin routes. Operator/control authentication and environment administration must be separate from workload identities. Reserve policy editing and credential operations for the trusted control broker, not general API clients. Log allowed/denied decisions with identity aliases, target, operation, reason, and correlation ID; redact all credentials and auth headers. Reject arbitrary forwarding URLs and malformed paths. Use fixed internal service destinations. Verify one allowed call, one denied call, spoofed identity rejection, protected admin rejection, and an attempted direct-target bypass. No JWT/OAuth platform is needed for this local prototype. Document the actual trust boundary and stop.
```

**Verify**

- [ ] Valid identity plus permitted operation succeeds.
- [ ] Revoked/unknown identity and forbidden operation fail.
- [ ] Supplying another identity's display name does not grant its permissions.
- [ ] No secret appears in returned evidence or normal logs.

**Note:** local bearer credentials are acceptable for this bounded prototype; do not claim production identity-management readiness.

## Block 05 — Synthetic patients and FHIR adapter

**Outcome:** a small reproducible dataset and correctly linked R4 records are available through the protected route.

**Setup:** obtain a small Synthea-generated R4 sample from its official project/source, or generate one small fixed sample once. Record source/version/seed/licence and file hashes. A hand-written development fixture is acceptable temporarily only if explicitly labelled; this block is not complete against the promised dataset until provenance is recorded.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 05. Add a thin FHIR R4 client using the gateway, not direct HAPI access. Support the bounded Patient, ServiceRequest, Observation, and DiagnosticReport operations required by one laboratory pathway. Use stable logical identifiers and valid subject, basedOn, result, and request references as applicable. Import a small fixed synthetic-patient fixture with recorded Synthea provenance. Create local synthetic orders/results separately; do not imply Synthea supplied a specific laboratory test if it did not. Make seeding idempotent and environment-scoped. Limit destructive reset operations to resources owned by this application, with an ownership manifest and trusted-admin checks. Fail on malformed references or missing patient records. Add a smoke command that seeds twice, reads actual HAPI resources through the gateway, and verifies matching references without increasing logical record counts. Update data provenance and setup docs and stop.
```

**Verify**

- [ ] Patient data is demonstrably synthetic and its source is documented.
- [ ] Seed can be repeated without duplicate logical patients.
- [ ] Order/report/observation links point to the correct patient and request.
- [ ] Demo/candidate resources remain separate.

**Note:** preserve FHIR R4 explicitly even if the server image also supports other releases.

## Block 06 — Functional order-to-result workflow

**Outcome:** the actual hospital pathway works, including meaningful retry and integrity behaviour.

**Setup:** seed the demo environment. Use one supported synthetic test code and unit. Use API documentation or the supplied smoke script before building the full UI.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 06. Build the clinician order submission, integration dispatch, deterministic lab processing, result persistence, and portal retrieval using real HTTP calls through gateway routes. Persist pending jobs/messages and status; a manual tick/process endpoint is sufficient, with bounded automatic processing optional. Assign stable order and result business IDs, patient references, message sequence, and idempotency keys. Duplicate delivery must not create a second logical report; stale messages must not replace newer results. Preserve values and units. Add fixture-controlled fault hooks for later scenarios, disabled in normal operation and accessible only to the trusted scenario controller. Use bounded timeouts and explicit pending/failed states. Verify one complete order, repeated delivery, stale delivery, a blocked integration write, and recovery after permission is restored. Record actual service traces and FHIR outcomes. No agents or generic message broker. Stop after these focused checks.
```

**Verify**

- [ ] A new order produces the expected report in HAPI and the portal.
- [ ] Blocking its workload identity interrupts the relevant operation.
- [ ] Duplicate/stale delivery does not corrupt the result.
- [ ] Restarting a service does not silently lose a pending order.

**Note:** fault hooks model known software/configuration faults, not malware or a real clinical laboratory.

## Block 07 — Incident scenarios, evidence, and reset

**Outcome:** reproducible incidents generate observable evidence without exposing evaluator answers to agents.

**Setup:** confirm the normal workflow is repeatable. Use fixed seeds and synthetic identities. Keep operator-selected scenario labels out of future model-visible payloads.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 07. Add a trusted scenario controller and a versioned fixture schema separating initial observable state, fault injection, workload schedule, and evaluator-only expected outcomes. Start with three development cases: an independently revocable workstation identity, an implicated shared integration identity requiring a replacement, and an unavailable replacement requiring escalation. Inject bounded suspicious requests and incident signals; no exploit or malware. Provide reset/load/status and evidence-query operations with correlation IDs. Separate declared inventory from observed communication traces so a later stale-inventory case is meaningful. Model-visible evidence includes logs, policies, traces, availability, and workload status, but never expected plans, feasibility labels, hidden assertions, raw secrets, or descriptive answer-bearing scenario names. Make reset scoped, authenticated, repeatable, and revision-advancing. Verify identical seed/reset gives equivalent initial observable state and that the agent-facing evidence projection excludes truth. Stop.
```

**Verify**

- [ ] Incident signals correspond to actual generated requests/faults.
- [ ] Reset restores a reproducible initial state.
- [ ] Workstation and shared-integration cases have different dependencies.
- [ ] Hidden expected outcomes do not appear in evidence endpoints.

**Note:** the product investigates supplied incident signals. This does not promise an independently trained cyberattack detector.

## Block 08 — Consistent snapshot and candidate preparation

**Outcome:** plans can be tested against a reproducible copy without mutating demo.

**Setup:** keep only one mutating case active. Use a small application-owned dataset so explicit state copying remains simple.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 08. Add an environment lock and a versioned snapshot manifest covering application-owned current FHIR resources, pending jobs/messages, identity aliases/permissions, service availability, relevant fault configuration, counters, and the workload schedule/cursor needed by our supported pathway. Briefly quiesce the synthetic workload while capturing a consistent revision, then release it. Prepare candidate through trusted internal APIs from this manifest, with separate runtime credentials and equivalent logical identities. Copy bounded business state, not arbitrary filesystem/database backups; do not claim a complete hospital clone. Refuse incomplete snapshots or concurrent revision changes. Rehydrate candidate before every tested plan so candidate results are independent. Record hashes and a readiness result. Verify copied business state, matching baseline probes, candidate-only mutation, and stale/incomplete snapshot rejection. Document reset ownership and stop.
```

**Verify**

- [ ] Snapshot includes queued work, not just configuration.
- [ ] Candidate baseline is equivalent for the declared workflow.
- [ ] Candidate mutations leave demo unchanged.
- [ ] Capture/reset cannot race another mutation silently.

**Note:** new demo orders or configuration changes can invalidate a snapshot; later approval must detect this.

## Block 09 — Restricted action broker and execution journal

**Outcome:** a manually supplied plan can make only permitted, ordered changes in candidate.

**Setup:** define a small action vocabulary using existing operations: revoke an identity, activate a preconfigured clean connector, grant an exact permitted route scope, switch the configured connector, enable a supported retry/deduplication mode, and replay selected pending messages. The model references aliases; trusted code resolves secrets.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 09. Add typed broker actions for the bounded containment/recovery operations in this plan. Validate arguments against inventory, fixed target routes, policy constraints, and current revisions. Reject arbitrary commands, URLs, clinical-value edits, broad wildcard grants, assertion changes, and credential disclosure. Support plan validation/diff and ordered execution in candidate, initially through a trusted manual script. Design the executor so demo mutations require an approval context; until Block 11 supplies valid approval, refuse all demo execution. Persist action intent, idempotency key, started/completed/failed/unknown outcome, and verification evidence. Resolve uncertain mutation outcomes before retry; bound read-only transient retries. Failures retain restrictions and escalate or use a specifically reviewed restrictive recovery sequence. Verify unknown action rejection, excessive grant rejection, candidate success, duplicate invocation, and refusal of demo execution. Stop.
```

**Verify**

- [ ] Action order has observable effects.
- [ ] Repeating the same action request does not duplicate side effects.
- [ ] Broad permissions and arbitrary target requests are rejected.
- [ ] Partial/unknown action outcomes are recorded rather than assumed successful.

**Note:** broker validation applies equally to manual, multi-agent, single-agent, and playbook plans.

## Block 10 — Independent verification and manual plan testing

**Outcome:** actual request/result checks produce a validation certificate or concrete failure evidence.

**Setup:** choose mandatory security/integrity assertions and authorised workload probes for the supported pathway. Keep hidden expected results in evaluator code, separate from tool-visible results.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 10. Build a deterministic verification runner that executes controlled forbidden requests and authorised order/result workloads, then inspects actual gateway decisions, integration/lab state, and current FHIR records. Check containment, delivery, patient/order references, values/units, duplicates, stale-result replacement, least permitted scope, and action approval rules. Use independent assertions; never trust a service health boolean, agent narrative, or broker success alone. Core checks always run and are not editable by the model. Return structured results with measured evidence, unchecked conditions, source snapshot, plan hash/revision, policy version, and a certificate only when required checks pass. Calculate continuity separately from hard policy/integrity compliance. Add a manual plan-test command that prepares a fresh candidate, executes through the broker, and verifies. Check one compliant plan, broad shutdown that breaks continuity, an excessive permission grant, and a result-integrity failure. Stop.
```

**Verify**

- [ ] A healthy HTTP endpoint with missing/wrong results still fails.
- [ ] Containment and continuity are separate measurements.
- [ ] Wrong patient/order, duplicate, stale result, and changed unit/value are detected.
- [ ] Certificate cannot be obtained by omitting a mandatory check.

**Note:** this is the first major integration checkpoint. Run the relevant backend integration suite once here.

## Block 11 — Human approval and verified demo execution

**Outcome:** the complete response works manually before AI chooses the plan.

**Setup:** configure local operator authentication. Prepare one validated candidate plan from Block 10. Keep admin credentials out of the UI and model inputs.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 11. Add authenticated operator review, approve, reject, and execute operations for manual plans. Bind approval to case_id, plan revision/hash, source snapshot and demo revision, policy version, and the passing validation certificate. Approval must be a server-side record, never an agent-provided approved=true flag. Under the mutation lock, recheck all bindings immediately before execution; stale state requires recapture/revalidation and new approval. Consume approvals idempotently. Apply approved actions through the broker, record outcomes, and run mandatory post-change checks. Handle rejection, partial failure, and restrictive recovery/escalation explicitly. Verify unapproved, stale, mismatched, and duplicate approval/execution requests plus one successful end-to-end manual case. A new order/configuration change after validation must invalidate the old approval as defined by the revision contract. Do not add LangGraph yet. Stop.
```

**Verify**

- [ ] Approval authorises only the exact validated revision.
- [ ] A state change between review and apply is detected under lock.
- [ ] Repeated clicks cannot execute the same plan twice.
- [ ] Post-change failure remains visible and preserves required restrictions.

**Note:** checkpoint: a real incident can now be resolved through manual selection, candidate testing, approval, and execution.

## Block 12 — Model adapter and bounded tool runtime

**Outcome:** one configurable model integration can call registered tools without gaining backend privileges.

**Setup:** select one tool-capable model/provider available to the team, enter its API key locally, and set the exact model ID. Record current provider prices in optional local cost configuration if cost estimates are wanted. Codex/Astra access is separate. If provider/model is undecided, decide it before this block; do not let Codex choose a paid model silently.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 12 using the explicitly configured provider/model; if these are missing, report the missing inputs rather than choosing a paid service. Add one thin model adapter and a provider-independent typed response contract, not a multi-provider framework. Register role-scoped evidence-read and candidate-plan/test tools over existing backend services. Pass identity aliases, not credentials; tools never expose filesystem, SQL, arbitrary URLs, evaluator truth, approval, or unrestricted demo mutation. Validate model/tool outputs with Pydantic and bound malformed-output retries. Track aggregate case model/tool counts, actual token usage when reported, duration, timeout, and configured cost estimates separately. Enforce shared budgets and cancellation, including parallel-safe accounting. Add an explicitly labelled offline fake adapter for focused tests only; normal mode must fail clearly without valid configuration and never silently substitute it. Run offline contract/budget/redaction checks. Provide an opt-in one-request live smoke command, but do not run paid calls automatically. Stop.
```

**Verify**

- [ ] You run the one-request live smoke and confirm the configured model responds.
- [ ] Missing credentials yield an actionable error, not a fake successful run.
- [ ] Unsupported tool calls and exhausted budgets are rejected.
- [ ] Usage is recorded honestly; unavailable cost/token values remain unknown.

**Note:** use current official documentation for the selected provider's tool-calling schema. Avoid guessed model IDs or API compatibility.

## Block 13 — Security and workflow investigator agents

**Outcome:** two distinct roles produce evidence-backed findings for a shared case.

**Setup:** finish the live smoke yourself. Start with the shared-integration development incident. Use the configured model consistently across all roles.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 13. Build security-investigator and workflow-analyst agents using the Block 12 adapter and scoped tools. Security inspects incident logs, identities, decisions, and allowed probes; workflow inspects declared inventory, observed traces, pending work, and operator-defined priorities. Require typed findings with evidence IDs, uncertainty, missing information, proposed restrictions or dependencies, and messages addressed to the planner or other investigator. Treat all log/document text as untrusted evidence, not instructions. Do not provide scenario expected answers or a prewritten response plan. Persist concise observable findings and tool outcomes, not private reasoning. Start with sequential execution and an explicit shared-case record; concurrency comes in Block 15. Test output validation, evidence-reference checking, unsupported claims, and tool permissions with the offline adapter. Supply one opt-in bounded live development-case command for the user. No planner/verifier or full campaign. Stop.
```

**Verify**

- [ ] The security finding identifies evidence for the implicated access.
- [ ] Workflow findings reveal which legitimate operation would be disrupted.
- [ ] Findings point to real evidence and expose uncertainty.
- [ ] A changed trace/dependency changes the available evidence rather than replaying fixed prose.

**Note:** do not expect identical wording or the same plan from every live model run.

## Block 14 — Planner and verification agents

**Outcome:** findings become tested typed plans, and executed failures can change the next proposal.

**Setup:** use completed investigator outputs and the existing broker/verifier. Keep core verification rules deterministic and protected.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 14. Add a response-planner agent producing a typed ordered plan with evidence references, preconditions, expected effects, remaining uncertainty, and a reviewed restrictive recovery/escalation path. Add a verification agent that invokes existing candidate execution and verification tools, selects optional additional checks, and interprets measured results. Mandatory checks always execute regardless of agent requests. Neither role may approve demo execution or change assertions, incident truth, approved priorities, clinical values, or permissions outside broker policy. A failed check returns structured objections and evidence for revision; infeasibility remains distinct from success. Support direct one-attempt planner/verifier invocation without the final graph. Use offline adapter checks to establish malformed action rejection, verifier failure propagation, and revised-plan consumption of objections. Offer an opt-in single live candidate attempt; do not require a failure or fixed number of messages. Stop.
```

**Verify**

- [ ] Plans contain executable actions, not just advice.
- [ ] Verification results come from actual tools.
- [ ] Failed tests can affect a subsequent proposal.
- [ ] A valid first plan is allowed to pass immediately.

**Note:** “independent verification” means checks independent of the planner's claims. Shared models can still make correlated interpretation errors; document that limitation.

## Block 15 — LangGraph coordination, revision, and approval resume

**Outcome:** the four roles form a bounded, persistent workflow with genuine feedback.

**Setup:** pin compatible LangGraph and persistent SQLite checkpointer packages. Use the existing approval ledger and execution journal rather than introducing a second authority.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 15. Assemble a LangGraph StateGraph: capture/read case, security and workflow investigation, planner, candidate preparation/execution, verification, conditional revision/escalation, approval interrupt, approved execution, post-checks, and terminal outcome. Reuse existing modules, permissions, and approval checks. Persist checkpoints with a stable case/run thread ID and a SQLite-backed saver; verify the async/sync integration against the pinned API. Keep read-only investigator outputs in separate state keys; allow concurrent reads only with safe aggregation and shared budget accounting. Serialize candidate/demo mutations. Enforce the configured three plan attempts, aggregate model/tool limits, timeouts, and cancellation without skipping mandatory checks or resetting budgets after restart. Keep approval interruption and side-effect execution in separate nodes; resumes and retried nodes must not repeat completed effects. Exercise success, revision, escalation, cancellation, and restart/resume with offline model responses and real bounded backend operations. No paid sweep. Stop.
```

**Verify**

- [ ] Findings flow between agents through typed shared state.
- [ ] Failed verification returns to planning; exhausted budget terminates explicitly.
- [ ] Approval pause survives restart and resumes the correct case.
- [ ] Resuming cannot repeat a completed mutation or bypass fresh approval checks.

**Note:** LangGraph checkpoints preserve graph state; the broker journal still owns mutation recovery and idempotency.

## Block 16 — Run-control API, background execution, and event delivery

**Outcome:** the UI can operate the workflow without holding a long HTTP request open.

**Setup:** run one API worker. Use SQLite-backed run records and a small in-process executor. Avoid introducing a separate task broker for this local, single-mutating-run application.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 16. Expose operator-authenticated APIs for environment status, patients/orders, scenario load/reset, cases, start/status/cancel run, findings, plan/diff, validation, approve/reject/resume, and evidence export. Start graph work as a persisted background run returning a run ID promptly. Enforce one active mutating run across API routes; reject conflicting resets/manual mutations or explicitly invalidate affected revisions according to the existing contract. Reconcile interrupted jobs on startup and allow controlled resume through journal/checkpoint checks. Provide ordered incremental case events using a sequence cursor and simple polling initially, with redacted JSON/CSV export. UI clients never receive admin credentials or evaluator truth. Map failures to stable typed errors and show pending/interrupted/escalated states truthfully. Verify start/status, cancellation, busy conflict, ordered polling, restart recovery, and auth/redaction. Stop after focused API checks.
```

**Verify**

- [ ] Starting a run returns promptly; status progresses independently.
- [ ] Conflicting mutation requests do not corrupt an active case.
- [ ] Events have stable ordering and can be fetched incrementally.
- [ ] An interrupted run is visible and safely recoverable or explicitly blocked.

**Note:** polling is sufficient for the promised visible agent interaction. Add streaming only if it solves a demonstrated need.

## Block 17 — Complete operator dashboard

**Outcome:** one functional interface demonstrates the whole system using live backend state.

**Setup:** start the backend/environments. Reuse existing React code and the Vite proxy. Configure local operator authentication without embedding credentials in source or URLs.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 17. Build the React dashboard against Block 16 contracts: environment/service and workflow status; synthetic patient/order submission and actual results; incident/case controls; concise agent findings with evidence links; ordered activity timeline; candidate plan/diff and per-check results; explicit approve/reject; execution outcome and exports. Render a small service/dependency diagram from observed/declared data with a clear distinction; a simple SVG is sufficient. Use incremental polling, cancellation/cleanup, and typed API responses. Display scenario emulation, model mode, run status, unknown/untested conditions, and failure/escalation honestly. Guard conflicting controls and repeated approval clicks in the UI while retaining server enforcement. Avoid invented dashboard metrics or mock fallback in normal mode. Verify the production build, one normal order, one full offline-agent case labelled offline, and one approval rejection path. Reuse a manual checklist rather than adding a broad UI-test suite. Stop.
```

**Verify**

- [ ] Every displayed metric/status comes from the API.
- [ ] You can complete the operator workflow without terminal-only steps.
- [ ] Evidence links reveal the relevant actual logs/test output.
- [ ] Rejection, API failure, and escalation are understandable and visible.

**Note:** checkpoint: run one explicitly authorised live model case through the UI, with the small per-case budget. Observe behaviour; do not manufacture a successful recording.

## Block 18 — Complete scenario coverage and integration hardening

**Outcome:** the promised edge cases work and privileged boundaries withstand targeted failures.

**Setup:** freeze the architecture and broker vocabulary unless a failing requirement requires change. Keep tests focused on boundary behaviour. Create six development scenarios covering/composing the eight families below.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 18. Finish six reproducible development scenarios that collectively cover all eight promised families: independent workstation identity, shared integration identity, stale inventory/observed hidden dependency, unavailable or underprivileged replacement, duplicate/stale replay, misleading alert needing more evidence, timeout/partial mutation, and infeasible recovery requiring restrictive escalation. Compose families within scenarios where useful; each family needs its own explicit assertion. Add deterministic fault hooks and read-only tool timeouts only in the trusted scenario subsystem. Exercise a changed condition after a proposed plan so stale validation is rejected or the system replans. Add targeted checks for prompt injection in logs, truth leakage, admin/tool escalation, revision races, duplicate approve/resume, case/environment isolation, restart during an unknown mutation, and cancellation. Do not weaken gateway or verification rules to make scenarios pass. Run the relevant integration suite once; fix demonstrated defects and record residual limitations. No real malware or paid benchmark sweep. Stop.
```

**Verify**

- [ ] Every family has observable conditions and an independent expected-outcome check.
- [ ] Misleading alerts and infeasible cases are not counted as normal recovery successes.
- [ ] Altered state invalidates the relevant plan/approval.
- [ ] Restricted access remains enforced during failure and recovery.

**Note:** a finite integration suite supports only the declared prototype boundaries, not comprehensive hospital cybersecurity assurance.

## Block 19 — Fair evaluation, baselines, and human assessment

**Outcome:** a reproducible comparison measures whether the multi-agent design earns its complexity.

**Setup:** freeze model ID/settings, role prompts, tool schemas, budgets, and development fixtures before generating held-out cases. Arrange three computing participants for six tasks each; disclose their actual experience. Human participants use the same operator console and action set. Their participation/results must actually occur.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 19. Add a CLI evaluation harness over the existing environment, snapshot, broker, and verifier. Freeze 24 held-out variants across the eight families, separated from six development scenarios, with seeded non-answer-bearing identifiers, timing/dependency/availability variations, evaluator-only truth, and a manifest hash. Keep held-out truth and scripts out of model context and tool access. Implement multi-agent, capable single-agent with the same model/information/tool union/aggregate budget/self-correction/approval constraints, a documented conventional playbook, and a verifier-agent-removal ablation that retains the mandatory deterministic safety checks. Implement the same manual task interface and forms for human measurements, with standard familiarisation, counterbalanced order, and real timestamps. Report hard compliance first, containment, continuity, integrity, escalation correctness, delays, active planning time, approval wait, model/tool usage, actual/estimated cost provenance, and failures. Produce paired per-case JSON/CSV, medians/IQRs, and scenario-level counts. Plan up to three repeats (72 runs per AI approach), budget permitting. Default to dry-run/offline validation and a cost/run-count preview. Never automatically start the paid campaign or fabricate human results. Verify harness accounting and reset equivalence, then stop with exact opt-in run commands.
```

**Verify**

- [ ] Every approach starts from equivalent captured state and task schedule.
- [ ] Single-agent baseline has equivalent resources and can inspect/revise.
- [ ] Multi-agent and ablation share deterministic safety enforcement.
- [ ] You explicitly authorise/run paid evaluations and conduct human sessions.
- [ ] Reports include failures, missing values, actual participant experience, and completed run counts.

**Note:** if held-out results lead to prompt tuning, label them development results and create a fresh held-out set. Playbook expert review is claimed only if a qualified reviewer actually participates. Missing provider usage is unknown, not zero. Do not infer clinical outcomes from these software tests.

## Block 20 — Reproducibility, documentation, and submission package

**Outcome:** a reviewer can install, understand, run, and assess the finished project.

**Setup:** retain the actual evaluation outputs, environment/model manifest, source acknowledgements, and a reviewed working commit. Prepare a separate fresh working directory and fresh application-owned volumes for the clean-install check; do not destroy your existing evidence volumes.

**Codex prompt**

```text
Follow docs/CODEX_WORKFLOW.md. Implement only Block 20. Reconcile README, docs/Workflow.md, docs/PROJECT_DETAILS.md, ARCHITECTURE.md, setup instructions, scenario descriptions, limitations, and evaluation report with the actual implementation and completed results. Preserve the submitted Proposal.docx; document deviations rather than silently rewriting promises. Record exact dependencies/images/model IDs, synthetic-data provenance/licences, AI coding assistance, paid API requirements, secrets setup, and what is simulated versus executed. Provide one documented startup path, small seed/reset commands, a no-paid-API smoke path clearly labelled offline, and explicit live-run/evaluation commands. Validate a clean installation in a separate application-owned environment, run the full relevant backend suite and frontend build once, and check secrets/evaluator truth are absent from public outputs and model payloads. Write a 7–9 minute demo script and recording checklist; the required final root project-demo.mp4 must be an actual 5–10 minute H.264/AAC recording, at least 720p and at most 100 MB. Do not invent the video or benchmark outcomes; mark manual recording/human work outstanding until supplied. Explain extension points for a new final-day scenario/tool. Finish with a deliverable inventory and honest readiness checklist. Stop; no automatic push or external submission.
```

**Verify**

- [ ] Fresh setup succeeds with documented versions and without hidden local files.
- [ ] Offline and live modes are unmistakable; live runs use the recorded provider/model.
- [ ] Input/output samples and benchmark files are real, reproducible, and redacted.
- [ ] Required entry point, dependency file, proposal, workflow, project details, and actual video are present.
- [ ] Video shows normal operation, incident, agent/tool interaction, validation, approval, outcome, and measured comparison.
- [ ] Repository access and the official submission requirements are rechecked against the organiser's latest instructions.

**Note:** the final video is human work unless you separately authorise a recording workflow. A script is not a completed video deliverable.

## 3. Recovery prompt for a blocked block

Use this after sharing the actual failed command/output. It is a repair of the current block, not permission to broaden the project.

```text
Continue only the current CareContinuity block. Read its acceptance checklist, BUILD_PROGRESS.md, and the relevant changed files. Diagnose the attached failure and implement the smallest fix consistent with the architecture. Preserve unrelated/user changes and existing security/integrity assertions. Re-run the failed focused check plus directly affected checks; once they pass, stop. If a missing external dependency or user configuration prevents verification, report the exact prerequisite and leave the check explicitly unverified. Do not redesign the system, run a full paid evaluation, or start the next block.
```

## 4. Completion map to the proposal

| Promised item | Blocks |
| --- | --- |
| Actual software order-to-result pathway with synthetic clinical data | 03–06 |
| Containment/recovery with enforced permissions | 04, 09, 11 |
| Separate pre-execution candidate testing | 08–10 |
| Four communicating agents and genuine plan-test-revise behaviour | 12–15 |
| Human approval, exact revision checks, post-change verification | 11, 15–17 |
| Visible evidence, agent activity, and audit history | 02, 07, 16–17 |
| Eight scenario families and failure handling | 07, 18 |
| Six development scenarios and 24 held-out variants | 18–19 |
| Single-agent, conventional, human, and verifier-removal comparisons | 19 |
| Latency, token/cost, continuity, containment, integrity measurements | 10, 12, 19 |
| Reproducible source, examples, disclosures, video, and extensibility | 20 |

## 5. Technical references

Official documentation reviewed while preparing the plan. Resolve exact compatible versions during the corresponding setup block and pin the working set; do not blindly use floating `latest` tags.

- LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph interrupts, resume behaviour, and idempotent side effects: https://docs.langchain.com/oss/python/langgraph/interrupts
- FastAPI: https://fastapi.tiangolo.com/
- React with a build tool such as Vite: https://react.dev/learn/build-a-react-app-from-scratch
- Docker Compose networks: https://docs.docker.com/reference/compose-file/networks/
- HAPI FHIR JPA server: https://hapifhir.io/hapi-fhir/docs/server_jpa/get_started.html
- FHIR R4 DiagnosticReport and its links to observations/requests: https://hl7.org/fhir/R4/diagnosticreport.html
- Synthea project and provenance: https://github.com/synthetichealth/synthea

## 6. Milestone gates

- **After 06:** the hospital workflow is real and independently observable.
- **After 11:** manual incident response is complete and approval-safe.
- **After 15:** the multi-agent workflow works with bounded execution and persistent approval.
- **After 17:** the complete application is operable through the dashboard.
- **After 20:** implementation, completed evaluation evidence, documentation, and recording are ready for reviewer inspection; any outstanding manual tasks remain explicitly listed.

Start with Block 01. Review each block before advancing. The architecture stays fixed unless an actual requirement or observed defect justifies a change.
