# CareContinuity workflow

## Phase 1: what was exercised

The prototype has two explicitly labelled hospital backends. **Stack mode** sends actual HTTP requests through the local Docker gateway to integration, lab and HAPI FHIR. **Offline simulation** uses fixed model responses and simulated hospital outcomes, while retaining real local graph checkpoints, case records, approval decisions and execution journals. Both dashboard modes use offline model responses and need no Gemini key.

Recorded results support the Docker lab pathway, a separate direct Docker candidate evaluation, and the full dashboard incident sequence in offline simulation. The complete Docker graph-driven approval, recovery and post-change sequence remains pending. See [verification summary](PROJECT_DETAILS.md) and [archived evidence](evidence/README.md).

## Real Docker order to result

1. Generate local credentials, start the Compose stack, seed the selected synthetic fixtures, and start the host operator API with `CARECONTINUITY_OPERATOR_BACKEND=stack`. Use the exact [README setup](../README.md#reviewer-setup-windows-powershell).
2. An authenticated operator selects a synthetic Patient and submits one hemoglobin order through the dashboard. The API calls the gateway under the permitted workload identity. A stable order ID, idempotency key and pending work are persisted in SQLite.
3. **Process pending order** dispatches through the existing gateway routes to the lab. The lab creates a deterministic synthetic result with a stable result ID and message sequence. Integration persists the linked ServiceRequest, Observation and DiagnosticReport through the FHIR adapter and gateway.
4. **Read result** returns the authorized report. The read-back must preserve patient, order, value, unit and resource links. Duplicate delivery produces one logical report; stale delivery cannot overwrite a newer result. Pending/failed work remains visible for retry.
5. The Block 17 dashboard run returned **10.61 g/dL**, sequence 1, for `cc-order-26bbf12966e15a07a88fdb99dbb3364a`. The separately archived [Block 06 service smoke](evidence/docker-lab-workflow.json) includes real duplicate/stale, denied-write recovery and restart checks. These are separate recorded runs.

The values are synthetic software fixtures, not clinical conclusions. Hospital peers and environments use isolated networks/volumes; gateway authorization is default-deny. Python services authenticate gateway forwarding; HAPI is reachable only on its private gateway-to-FHIR network. This is a local development boundary, not a production deployment claim.

## Incident workflow and the four roles

1. **Case and evidence.** The operator loads the shared-integration development incident. One explicit case connects revisions, public evidence, inventory, gateway access decisions, workflow traces and pending work. Operator-defined lab priorities are inputs. Declared dependencies remain separate from observed traffic, including failed requests.
2. **Security investigator.** Reads only incident logs, identity aliases and access decisions. It returns a typed finding with evidence IDs, uncertainty, missing information, proposed restrictions and addressed messages. It cannot change policy or execute actions.
3. **Workflow analyst.** Reads declared inventory, observed traces, pending work and operator priorities. It identifies the legitimate lab dispatch/delivery dependency at risk from restricting the shared integration identity. Its typed finding must cite evidence it actually retrieved; insufficient support requires uncertainty rather than an invented dependency.
4. **Response planner.** Consumes the validated findings and any structured verification objections. Its typed plan specifies evidence, preconditions, expected effects, uncertainty and bounded recovery/escalation. Actions are restricted to the existing broker allowlist: known test-identity restriction, preconfigured replacement, exact preapproved scopes, supported retry mode and specified pending-message replay.
5. **Verification agent.** Submits the proposed plan to candidate preparation, the broker and the deterministic verifier. It reports containment, continuity and integrity separately, including objections for failed checks. The model cannot award its own certificate or relax mandatory checks. Failed verification returns to planning within the shared budgets/deadline; exhausted or uncertain runs stop/escalate.
6. **Operator review.** A passing candidate result presents the exact plan revision/hash, before/after diff, evidence, source snapshot and deadline. Approval and rejection are authenticated server-side decisions. A separate resume request is needed after approval; an unapproved, rejected, changed or expired plan cannot execute.
7. **Execution and post-checks.** The approved plan passes the same broker boundary. Each action's intent is persisted before its effect and its observed outcome afterward. Completed actions are not repeated on resume. Partial execution or failed post-checks records the actual outcome and escalates; it does not erase restrictions or invent successful recovery.

Logs and documents are untrusted evidence. Role permissions, typed schemas and grounding checks run in Python. Evaluator-only answers, administrative credentials and prewritten response plans are excluded from model evidence. Live Gemini is opt-in outside this walkthrough; the investigator pair has not passed live verification.

## Candidate isolation, snapshots and approval

A versioned snapshot captures app-owned FHIR resources, pending work/message sequences, logical identity permissions, availability/fault settings and workload position. Capture and relevant mutations share a guard. Candidate preparation restores the logical baseline with candidate's own credentials and scoped app-owned cleanup; it must preserve work already in flight.

The broker validates plan revision, preparation, target aliases, preconditions and exact scope. Independent checks test unauthorized access, required authorized lab completion, exact patient/order/value/unit, duplicate/stale behavior and audit/revision consistency. A real certificate requires every mandatory check to pass and is bound to the snapshot, exact plan hash/revision, policy version and evaluated candidate revision.

Before demo execution, the authenticated approval flow rechecks bindings under the demo mutation guard. Relevant demo changes require a fresh snapshot, test and approval. Offline simulation uses explicitly simulated validation/post-check results and a separate approval backend; those records cannot authorize Docker execution.

## Reproduction and evidence boundaries

| Path | Recorded outcome | Reviewer route |
| --- | --- | --- |
| Docker normal synthetic lab order | Real order, processing and linked FHIR read-back rendered in dashboard | README walkthrough A |
| Direct isolated Docker candidate | Eight broker actions; all 15 mandatory checks passed, including copied pending work | Archived candidate report; historical command in BUILD_PROGRESS |
| Offline incident graph and dashboard | Both findings, plan/diff, simulated validation, approval, resume, journal and simulated post-checks; separate rejection | README walkthrough B and archived export |
| Full Docker graph after operator approval | Not completed: recorded runs expired or exhausted the case deadline | Pending; no end-to-end recovery claim |
| Live Gemini investigator pair | Not successfully verified together | Pending; no provider calls needed for submission walkthrough |

The direct candidate pass is not a substitute for graph approval/execution/post-check verification. Offline simulation makes the operator workflow reproducible without waiting for provider availability or Docker candidate latency, but does not establish real hospital recovery.

## Recorded outcomes and remaining evaluation

Application SQLite records retain cases, revisions, append-only events, action intents/outcomes, approval decisions and execution receipts. LangGraph's persistent SQLite checkpoints are separate from application data. Run status, ordered cursor polling and redacted JSON/CSV exports expose actual results. Cancellation, interruption, deadlines and failures remain visible; API mutation conflicts prevent concurrent reset/order/run changes.

Three deterministic development incidents exist: independently restrictable workstation, shared integration restriction with legitimate workflow impact, and unavailable replacement. The submission walkthrough and archived completed dashboard case concern shared integration. Broader scenario coverage, held-out evaluation, playbook/single-agent/multi-agent/human comparisons and production/clinical validation remain pending. No benchmark score, speedup, cost saving or clinical effectiveness is asserted.
