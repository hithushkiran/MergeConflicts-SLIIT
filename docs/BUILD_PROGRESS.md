# Build progress

## Block 01 — repository and development foundation

Implemented and checked on **27 November 2026 (Asia/Colombo)**. Stop here; Block 02 has not started. Changes are uncommitted on `feat/block-01-foundation`.

### Initial inspection and preservation

`git branch --show-current` returned `feat/block-01-foundation`. `git status --short` initially showed only `?? docs/CareContinuity_Implementation_Plan.md`. No applicable `AGENTS.md` was found in the repository or its ancestor directories. `docs/IMPLEMENTATION_PLAN.md` was absent, so the existing user-supplied `docs/CareContinuity_Implementation_Plan.md` guided this block and remains unchanged. Existing README, scaffold, workflow, project details, submission steps, and proposal XML text were inspected.

Proposal SHA-256 before and after: `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`.
Supplied plan SHA-256 before and after: `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

### Implemented

- FastAPI package in `project/carecontinuity/`, launched by `python project/main.py`, serving real process health on loopback port 8000.
- Minimal React/TypeScript/Vite shell on loopback port 5173. `/api/health` is proxied to backend `/health`. The UI starts checking, accepts only a successful JSON `status: ok` response as reachable, and otherwise reports unavailable. A five-second timeout bounds the request; an operator can retry.
- Exact direct and resolved backend runtime pins; exact frontend direct pins and npm lockfile. Nonsecret `.env.example` documents fixed development addresses; no environment file is required or loaded.
- Ignore rules for secrets, environments, dependency folders, generated builds/caches, local databases, runtime data, and volumes. Setup, architecture, and working agreement documented. No agents, database, Docker, hospital services, model calls, or simulated product functionality added.

### Environment actually tested

Windows host with PowerShell orchestration and Windows Git Bash at `C:/Program Files/Git/bin/bash.exe`. Python **3.13.7**, Node **22.19.0**, npm **10.9.3**; no version upgrades performed. Python 3.12 in the plan is a preference superseded by the explicit Block 01 request.

`python --version`, `node --version`, and `npm --version` returned those versions. The sandboxed `py -3.13 --version` reported `No installed Python found!`; sandboxed Git Bash exited 1 without output. Running the same Git Bash command outside the sandbox succeeded. Package-registry DNS was also unavailable inside the sandbox (`getaddrinfo failed` from pip); authorised package queries/installation outside it succeeded. These were execution-sandbox restrictions, not remaining local setup blockers.

### Exact commands and observed results

Commands below ran from the repository root unless marked otherwise. PowerShell wrapper commands invoke the actual Windows Git Bash executable explicitly.

```powershell
& 'C:/Program Files/Git/bin/bash.exe' -lc 'py -3.13 --version && py -3.13 -m venv .venv'
```

Passed, exit 0; printed `Python 3.13.7`, created repository-local `.venv`.

```powershell
.venv/Scripts/python.exe -m pip install -r project/requirements.txt
```

Passed, exit 0. Installed FastAPI 0.165.0, Uvicorn 0.54.0 and their required runtime dependencies. `.venv/Scripts/python.exe -m pip freeze` supplied the resolved pins now included in requirements; no optional runtime extras installed.

From `frontend/`:

```powershell
npm install --no-fund
```

Passed, exit 0; generated `package-lock.json`, added 25 packages, audited 26 packages, reported 0 vulnerabilities. The documented clean-install command is `npm ci`; it has not been separately executed in this verification run.

Backend start (Git Bash, active virtual environment, supported entry point):

```powershell
& 'C:/Program Files/Git/bin/bash.exe' -lc 'source .venv/Scripts/activate && python --version && python project/main.py'
```

Passed startup; printed Python 3.13.7, `Application startup complete`, and Uvicorn listening on `http://127.0.0.1:8000`.

Frontend start, from `frontend/`:

```powershell
npm run dev
```

Passed startup; Vite 8.4.0 ready in 547 ms on `http://127.0.0.1:5173/`.

While both services were running:

```powershell
& 'C:/Program Files/Git/bin/bash.exe' -lc 'curl --fail-with-body -i http://127.0.0.1:8000/health && curl --fail-with-body -i http://127.0.0.1:5173/api/health'
```

Passed, exit 0. Both direct and proxied requests returned **HTTP/1.1 200 OK**, `content-type: application/json`, and `{"status":"ok"}`. Both responses identified Uvicorn as the server, confirming actual backend forwarding.

From `frontend/`:

```powershell
npm run build
```

Passed, exit 0: `tsc --noEmit && vite build`; 15 modules transformed. Generated `dist/index.html` (0.44 kB), CSS (1.04 kB), and JavaScript (220.49 kB); Vite reported build completion in 211 ms.

From repository root:

```powershell
.venv/Scripts/python.exe -m pip check
git diff --check
git check-ignore .venv/Scripts/python.exe frontend/node_modules/react/package.json frontend/dist/index.html .env frontend/.env.local runtime/check.json volumes/test *.sqlite3
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
```

Passed: pip reported `No broken requirements found.`; diff check returned exit 0 with no output, including the final check after evidence/documentation edits. Ignore probes were all matched. Proposal and supplied plan hashes matched their initial values. Both verification servers were stopped with Ctrl+C after the checks; no services are intentionally left running.

### Manual verification and limits

Use the README commands to start both services and open `http://127.0.0.1:5173`. Expect checking followed by reachable. Stop the backend with Ctrl+C and click **Check again**: expect checking then unavailable. Restart the backend and retry: expect reachable. These browser-rendered state transitions were reviewed in source and type-checked, but were **not exercised in a browser** during this run. HTTP routing and production compilation were executed successfully.

Only Windows/Python 3.13.7/Node 22.19.0/npm 10.9.3 were tested. Python 3.12, other operating systems, clean `npm ci`, and production hosting were not tested. No remaining blocker for the implemented Block 01 HTTP/build checks. The development proxy is not a production deployment configuration; `/health` does not verify future hospital capabilities. Review and commit this block manually before requesting Block 02.

### Follow-up quick browser check — 27 November 2026

Passed in the in-app browser at `http://127.0.0.1:5173/`: **Backend reachable → Backend unavailable → Backend reachable**. This supersedes the browser-verification limitation above.

Started Vite from `frontend/` using Windows Git Bash `npm run dev` (ready in 454 ms). The first backend launch found port 8000 occupied by the earlier CareContinuity process (PID 24120). After confirming the initial reachable state, identified that listener using `Get-NetTCPConnection -LocalPort 8000 -State Listen` and `Get-CimInstance Win32_Process`, then ran `Stop-Process -Id 24120`. Clicking **Check again** visibly produced **Backend unavailable**. Restarted from the repository root using Windows Git Bash `source .venv/Scripts/activate && python project/main.py`; startup completed on port 8000. Clicking **Check again** visibly restored **Backend reachable**. Both services and the UI tab are left running/open. No application code changed.

## Block 02 — shared contracts, revisions, and persistence

Implemented on **27 November 2026 (Asia/Colombo)**, on existing branch `feat/block-01-foundation`. Read ARCHITECTURE.md and CODEX_WORKFLOW.md first, then the Block 02 plan and current scaffold. Initial status still contained Block 01's uncommitted changes and the supplied untracked plan. Preserved that work; no commits, pushes, dependency installs, or later-block implementations performed.

### Changes

- Added `project/carecontinuity/domain/__init__.py` and `domain/contracts.py`: all eleven shared record types, identifiers, evidence references, UTC-aware timestamps, revisions, explicit statuses, case transitions, and typed repository errors.
- Added `project/carecontinuity/storage/__init__.py` and `storage/repository.py`: built-in sqlite3, explicit version-1 transactional migration, foreign keys, case/environment retrieval, atomic writes/events, stale-revision checks, environment revision increments, and append-only event triggers.
- Added `project/smoke_repository.py`: executable repository smoke checks, using a fresh ignored local SQLite file per run.
- Added CONTRACTS.md and updated ARCHITECTURE.md, README.md, and this log. No frontend, health endpoint, requirements, or launch-command changes in Block 02. The existing ignore rules already cover runtime databases and needed no changes.

Only environments, cases, and events are persisted. Evidence/findings/messages/actions/plans/validations/approvals/journal entries are contracts, without execution or persistence yet. Application storage is independent of future LangGraph checkpoints. Environment mutation recording declares a configuration/workload change; it does not modify hospital infrastructure. Legal case transitions do not implement later approval/execution guards.

### Exact executed commands and outcomes

Commands ran from the repository root in PowerShell, using the existing Python 3.13 virtual environment directly:

```powershell
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe project/smoke_repository.py
```

Both exited 0. Python reported **3.13.7**. Smoke check printed **27 PASS results**, covering:

1. Case creation/retrieval and creation events.
2. Persistence across close/reopen, then a second reopen after updates.
3. Illegal transition returns typed `invalid_transition`, preserving the case and event list.
4. Legal transition advances case revision and appends a case-scoped event without advancing environment revision.
5. Case A updates leave case B unchanged; environment mutations preserve both case snapshots.
6. Stale case/environment writes return typed `revision_conflict`.
7. Configuration and workload mutations advance environment revision from 0 to 1 to 2 and append corresponding events with resulting revisions.
8. Configuration policy version increases to 2 and is retained by workload mutation.
9. Events have increasing global sequence.
10. Invalid event data rolls back a preceding environment UPDATE and inserts no event.
11. Cross-environment case links are rejected without mutation.
12. Event UPDATE and DELETE are rejected by SQLite append-only triggers.
13. Aware message timestamps normalize to UTC; invalid sender, naive timestamp, negative revision, and extra field inputs are rejected with structured Pydantic errors.

Observed database path: `runtime/block02-smoke-c97246c75783463caf498e410621a194.sqlite3`. The smoke run left seven persisted events (including creation of a second environment), two cases, and environment revision 2 for the primary environment. No previous databases were overwritten or deleted.

Single existing health smoke check, using Windows Git Bash against the already running Block 01 backend:

```powershell
& 'C:/Program Files/Git/bin/bash.exe' -lc 'curl --fail-with-body -i http://127.0.0.1:8000/health'
```

Passed once, exit 0: **HTTP/1.1 200 OK**, `content-type: application/json`, `{"status":"ok"}`. No backend restart was needed because the API/entry point did not change. Persistence was verified through actual SQLite close/reopen, not an HTTP case endpoint; such endpoints are intentionally deferred.

```powershell
.venv/Scripts/python.exe -c "import sys,sqlite3,pydantic; print('Python',sys.version.split()[0]); print('SQLite',sqlite3.sqlite_version); print('Pydantic',pydantic.__version__)"
git check-ignore runtime/block02-smoke-c97246c75783463caf498e410621a194.sqlite3
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git diff --check
git status --short
```

Observed versions: Python **3.13.7**, SQLite **3.50.4**, Pydantic **2.14.4**. Ignore check matched the smoke database. Proposal SHA-256 remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; supplied plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`. Diff check passed with no output, including the final documentation check. Status confirms work remains uncommitted, with no database/dependency/build files exposed as new files.

### Manual rerun, scope, and blockers

Windows Git Bash from repository root: `source .venv/Scripts/activate`, then `python project/smoke_repository.py`. Each run preserves existing data and creates a new ignored smoke database. For health, keep the README backend running and use `curl --fail-with-body -i http://127.0.0.1:8000/health`.

No blockers. Only the existing Windows/Python 3.13 environment was tested. The frontend build was not repeated because no frontend code/dependencies changed. No hospital services, Docker, agents, model calls, authentication, case HTTP endpoints, or LangGraph checkpoint store were implemented or tested. Block 02 is complete; stop here and leave all changes uncommitted for review.

## Block 03 — isolated local hospital runtime

Work date: **27 November 2026 (Asia/Colombo)**, existing branch `feat/block-01-foundation`. Read ARCHITECTURE.md and CODEX_WORKFLOW.md first, then Block 03 and current code. The initial working tree was clean (the team had committed prior blocks). No applicable AGENTS.md was found. Preserve the existing proposal and supplied plan; do not commit or advance to Block 04.

### Implementation

- Added root `compose.yaml`, `.dockerignore`, and `infra/Dockerfile`: nine services, one shared Python image, pinned HAPI R4 image, nine distinct volumes, six internal gateway-to-target networks, management limited to control/gateways, and only `127.0.0.1:8000` published.
- Added `project/carecontinuity/runtime.py`: container startup roles and health-only hospital applications; gateway readiness makes fixed benign requests to its local targets and requires FHIR R4 metadata. The existing local main.py and Vite workflow are unchanged.
- Added `project/carecontinuity/probe.py` and `infra/stack.py`: bounded startup/status/down helpers and trusted topology, route, and SQLite persistence checks. They are not registered agent tools or HTTP action endpoints.
- Updated README.md and ARCHITECTURE.md with lifecycle commands, resource caps, networking, volumes/paths, and deferred authentication/workflow boundaries. No dependency versions changed.

### Environment and setup commands

`docker version` inside the sandbox reported permission denied on `dockerDesktopLinuxEngine`. The same read outside the sandbox succeeded: Docker Desktop **4.80.0**, client/engine **29.6.1**, Linux/amd64 engine; `docker compose version` returned **v5.1.4**. Docker reports 7,977,762,816 bytes available (about 7.43 GiB). Existing Docker containers were absent. No pre-existing containers, images, or volumes were removed.

Resolved official Linux/amd64 manifests using `docker manifest inspect`:

- Python `3.13.7-slim-bookworm`: `sha256:781449467ffb6f04218f09b1ecdcdc7d22b289ee5da9ec498b024e24ad7a6db7`.
- HAPI `v8.12.0-2`: `sha256:88489ad986f38d35ec0e216a0660db42cb55329275efdc5913dfe1d2f2afbe53`.

The HAPI image was requested once with:

```powershell
docker pull hapiproject/hapi:v8.12.0-2@sha256:88489ad986f38d35ec0e216a0660db42cb55329275efdc5913dfe1d2f2afbe53
```

`docker compose build control` passed, using existing pinned requirements; after resolving the Python digest and completing probes, the final build reused its cached dependency layers and passed. Actual container runtime versions were checked with:

```powershell
docker run --rm --network none carecontinuity-python:block03 python -c "import sys,sqlite3,pydantic; print('Python',sys.version.split()[0]); print('SQLite',sqlite3.sqlite_version); print('Pydantic',pydantic.__version__)"
```

Passed, exit 0: **Python 3.13.7**, **SQLite 3.40.1**, **Pydantic 2.14.4** inside Debian Linux. The existing Windows environment remains Python 3.13.7; its bundled SQLite differs (3.50.4 from Block 02). No Node/npm/frontend changes in this block.

### Checks

```powershell
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/runtime.py project/carecontinuity/probe.py infra/stack.py
docker compose config --quiet
docker compose config --services
git diff --check
```

Passed: Python syntax, Compose configuration, and diff checks returned exit 0. Compose lists all nine intended services. Parsed `docker compose config --format json` confirms nine services, seven networks, nine volumes, and control as the sole host-port mapping, explicitly on 127.0.0.1:8000. Git may emit its existing LF-to-CRLF conversion advisory for ARCHITECTURE.md; no whitespace errors were reported.

The pinned HAPI pull completed successfully, exit 0, with the expected digest. It required a slow cold download; subsequent startup reused the cached image.

First `.venv/Scripts/python.exe infra/stack.py up` attempt exited 1 because Windows port 8000 was occupied by the earlier local backend (PID 27992, confirmed command line `.venv/Scripts/python.exe project/main.py`). Stopped that identified process with `Stop-Process -Id 27992` to switch from local API mode to Compose. The initial common build anchor also built per-service targets; corrected Compose to build only control and reuse its single image for all seven Python services. Added an early port check so occupied ports fail before partial startup.

Retried the documented startup helper after those fixes:

```powershell
.venv/Scripts/python.exe infra/stack.py up
.venv/Scripts/python.exe infra/stack.py status
.venv/Scripts/python.exe infra/stack.py verify
```

Startup passed, exit 0: control built once using cached layers; the helper ran Compose up with `--no-build --wait --wait-timeout 300`; all nine services became healthy. Status passed: all nine listed healthy, only control exposed `127.0.0.1:8000->8000/tcp`, and explicit control/demo-gateway/candidate-gateway checks passed.

The first full verification passed the following network/readiness checks, then exited 1 at the restart wait as explained below:

- Published control `/health`: HTTP 200, expected JSON.
- All nine containers healthy; exact network memberships; all seven Python services have the same image ID.
- All nine named volumes distinct; all six gateway-to-target networks marked internal.
- **14 intended readiness requests succeeded**: control to each gateway, each gateway to its three local targets, and each protected service namespace to its own gateway. Both actual HAPI CapabilityStatements reported **FHIR R4 `4.0.1`**.
- **84 forbidden readiness requests blocked**, testing both Docker DNS names and inspected IPs: 12 control-to-protected requests; 12 cross-environment gateway-to-protected requests; 60 protected peer/cross-environment requests. Allowed probes validate response bodies; an HTTP error from a forbidden route is treated as reachable and fails verification.
- **Six host-to-protected-container-IP requests blocked** on Windows Docker Desktop. Inspect assertions also confirm hospital/FHIR ports have no host mappings.

The whole-demo restart exposed a timing defect: the gateway's original 15-second startup grace plus six retries expired while HAPI was still booting. HAPI recovered, but Compose failed its wait because demo-gateway had already become unhealthy. Corrected gateway healthchecks to a 120-second start period, matching HAPI. Gateway HTTP readiness still returns 503 while upstreams are unavailable; no assertion or timeout was weakened. Applied the configuration with `docker compose up -d --no-build --wait --wait-timeout 300`, which passed and recreated only the two gateways.

Added `verify-state` to rerun only the affected persistence/restart portion without repeating the successful network matrix:

```powershell
.venv/Scripts/python.exe infra/stack.py verify-state
```

The focused rerun **passed, exit 0**. All four demo services restarted, all nine services returned healthy within the 300-second readiness bound, and the final output was:

```text
PASS: demo's application-owned SQLite case survives whole-demo restart; candidate case unchanged; reciprocal isolation before/after
```

The test created distinct synthetic case records in demo/candidate integration volumes. Exact record equality after restart proves demo persistence and candidate stability. Each copy returned typed not-found for the other copy's case before and after. Prior smoke records were retained. This tests application-owned SQLite state, not a clinical workflow or FHIR resource write.

After verification, ran the documented volume-preserving shutdown and final checks:

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
docker compose ps --all
docker compose config --quiet
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/runtime.py project/carecontinuity/probe.py infra/stack.py
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git diff --check
git status --short
```

Shutdown passed, exit 0: all nine containers and seven project networks removed; **all nine named data volumes remain**. `docker compose ps --all` returned only the header (no project containers). Final Compose validation, Python syntax, and `git diff --check` passed. Git's LF-to-CRLF advisories were informational; no whitespace errors occurred.

Proposal SHA-256 remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; supplied plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`. Final status shows only this block's source/config/docs changes, all uncommitted. No local database, dependency folder, or build output is added to Git.

**Block 03 complete; no remaining runtime-check blockers.** The first full verifier's restart-readiness failure was fixed and its affected portion passed on the focused rerun; the already-passing network matrix was not needlessly repeated. The stack is stopped, named volumes and images retained. Start again from repository root with `python infra/stack.py up`; use `status`, `verify`, or `down` as documented in README.md. The local Vite workflow remains unchanged; it can use either the root Python API or Compose control API, one at a time on port 8000.

Limits: verified Windows Docker Desktop with a Linux/amd64 engine, not a native Linux host or ARM. No gateway/target authentication, clinical workflows, agents, model calls, or clinical FHIR resource persistence were implemented or claimed. Stop after this block; no commit or push performed.

## Block 04 — local identity and gateway permission enforcement

Work date: **27 November 2026 (Asia/Colombo)**, branch `feat/block-01-foundation`. Read ARCHITECTURE.md and CODEX_WORKFLOW.md first, then Block 04 and the existing Compose/runtime/helpers. Block 03 changes were already uncommitted at the start; preserved them and the proposal/plan. No applicable AGENTS.md was found. No dependency installs/upgrades, clinical data operations, agents, or subsequent blocks.

### Implemented scope

- `project/carecontinuity/security.py`: environment-specific bearer verification, explicit default-deny method/path permissions, normalized correlation IDs, safe JSON decision logs, operator/admin separation, and Python-target forwarding authentication.
- `infra/setup_credentials.py` and placeholder-only `infra/credentials.example.json`: local random credential setup, preserving existing values; actual files remain ignored in runtime/credentials. Compose mounts only the applicable file into each Python service. The host-only verification inventory is not mounted or baked into the image.
- Updated `runtime.py`, `api.py`, and `main.py`: public readiness preserved, protected target health routes, fixed authenticated upstream forwarding, operator authentication status, no raw Uvicorn access logs. The local root entry point still works; no frontend changes.
- `security_probe.py` and `infra/stack.py verify-auth`: real HTTP auth/permission/bypass tests, correlation/audit assertions, and credential-leak scans. Credentials pass to the trusted verifier over stdin, never command arguments. Existing lifecycle and network/state helpers reused.
- Updated Compose, README, `.env.example`, architecture, and this log. Forwarding scope covers health/metadata only. HAPI remains protected by its exclusive private network and the gateway's fixed GET metadata allowlist; HAPI does not independently verify these bearer tokens. Host/Docker administrator and gateway processes remain trusted. Full boundary details and scope table are in ARCHITECTURE.md.

### Executed setup and build checks

Windows Python **3.13.7** existing virtual environment; Docker engine **29.6.1**, Compose **v5.1.4**, Linux/amd64 containers. Reused the existing shared Python image tag, pinned Python/HAPI bases, dependency layers, networks, and named volumes.

```powershell
docker version --format '{{.Server.Version}}'
docker compose version
docker compose ps --all
.venv/Scripts/python.exe infra/setup_credentials.py
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/security.py project/carecontinuity/security_probe.py project/carecontinuity/runtime.py project/carecontinuity/api.py infra/setup_credentials.py infra/stack.py
git check-ignore runtime/credentials/verification.json runtime/credentials/control.json runtime/credentials/demo-gateway.json
docker compose config --quiet
.venv/Scripts/python.exe infra/stack.py up
```

Passed: setup printed only that local credentials were ready, with no values. Ignore probes matched. Syntax and Compose checks exited 0. The shared image built using cached dependency layers, and all nine services became healthy. A source-only image refresh propagated the normalized parent correlation ID through gateway readiness; it reused the same cached bases/dependencies and passed startup again. No secrets appeared in Compose environment values or build output.

### Authorization checks

```powershell
.venv/Scripts/python.exe infra/stack.py verify-auth
```

Initial real-stack run passed, exit 0:

```text
PASS: 71 real HTTP authorization/forwarding/operator checks; all correlated decisions recorded
PASS: spoofed labels do not change authenticated identity; all responses and stack logs free of generated credential values/authorization headers
```

The assertions covered both environments and returned these observed status totals:

| Status | Count | Verified behaviour |
| --- | --- | --- |
| 200 | 15 | Each workload's permitted health/metadata call, separate admin/operator status, and correct target forwarding |
| 401 | 28 | Missing/invalid/foreign credentials, wrong credential class, and direct target calls without valid forwarding |
| 403 | 22 | Insufficient scope, spoofed labels, prohibited methods/admin operations, and protected target admin routes |
| 400 | 6 | Encoded paths, arbitrary proxy-style paths, and query strings |

Both demo-to-candidate and candidate-to-demo credential rejection were executed. Workload tokens could not use `/admin/status`, `/admin/policy`, `/admin/credentials`, or control `/operator/status`. Environment-admin tokens could not use workload routes or mutate policy. Verified forwarding succeeded for integration and lab; using workload tokens directly at `/service/health` failed. Caller-supplied administrator/verification labels did not grant access. Every tested request had a decision with environment, authenticated alias, operation, target, reason, and the same correlation ID. For spoof tests, logs retained the authenticated `lab` alias with deny. All response bodies/headers and captured stack logs were scanned for every generated credential; logs were also checked for authorization-header leakage. Query rejection was tested using an actual local credential value without printing it.

After this initial success, audit operation names were made more precise for denied methods (for example `POST /lab/health`) without logging arbitrary caller paths; operator identity is retained in logs even when its operation is denied. Refreshed the shared image with `.venv/Scripts/python.exe infra/stack.py up` and reran `.venv/Scripts/python.exe infra/stack.py verify-auth`: **passed again, exit 0**, with the same 71-check totals and a new assertion that denied POST operations are recorded precisely. No failed checks or weakened assertions in Block 04.

The final verifier saved safe evidence to ignored `runtime/block04-auth-verification.json`: **71 HTTP results, 75 matched decision records, credential scan passed**. Extra records are correlated gateway/target entries for forwarded requests. The report contains only safe check names, statuses, correlation IDs, and selected server-owned decision fields; no credential values or authorization headers.

### Existing readiness/network/state regression

```powershell
.venv/Scripts/python.exe infra/stack.py status
.venv/Scripts/python.exe infra/stack.py verify
```

Both passed, exit 0. Status listed all nine healthy services and explicit control/demo-gateway/candidate-gateway readiness passed. Existing verifier output confirmed:

```text
PASS: published control /health returns HTTP 200 with expected JSON
PASS: nine healthy services; exact network memberships; only control published on loopback
PASS: all nine persistent volumes are distinct
PASS: all six gateway-to-target networks are internal
PASS: network matrix: 14 intended requests, 84 blocked requests; both HAPI CapabilityStatements report R4 4.0.1
PASS: host cannot reach any of the six inspected protected container IPs
PASS: demo's application-owned SQLite case survives whole-demo restart; candidate case unchanged; reciprocal isolation before/after
```

The network/state regression ran with authenticated target readiness enabled. The later audit-only label refinement did not change routes, credentials, topology, or forwarding; its affected authorization/logging checks were rerun on the final image. No frontend build was repeated because frontend code/dependencies were unchanged.

### Final checks and shutdown

```powershell
.venv/Scripts/python.exe --version
docker compose config --quiet
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/security.py project/carecontinuity/security_probe.py project/carecontinuity/runtime.py project/carecontinuity/api.py infra/setup_credentials.py infra/stack.py
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git diff --check
```

Passed: Python 3.13.7; Compose validation and Python syntax exited 0; diff check reported no whitespace errors (existing informational LF-to-CRLF advisories only). Proposal hash remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; supplied plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

Read only safe evidence totals with this exact command:

```powershell
.venv/Scripts/python.exe -c "import json,collections; from pathlib import Path; report=json.loads(Path('runtime/block04-auth-verification.json').read_text()); print('HTTP checks:',len(report['checks'])); print('Status totals:',dict(sorted(collections.Counter(check['http_status'] for check in report['checks']).items()))); print('Matched decisions:',len(report['decisions'])); print('Credential scan:',report['credential_scan'])"
```

Observed: 71 checks, status totals `{200: 15, 400: 6, 401: 28, 403: 22}`, 75 matched decisions, scan `passed`.

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
docker compose ps --all
git check-ignore runtime/credentials/verification.json runtime/credentials/control.json runtime/credentials/demo-gateway.json runtime/credentials/demo-integration.json runtime/credentials/demo-lab.json runtime/credentials/candidate-gateway.json runtime/credentials/candidate-integration.json runtime/credentials/candidate-lab.json runtime/block04-auth-verification.json
git status --short
```

Shutdown passed, exit 0. All nine named data volumes remain, no project containers remain, and all eight generated credential files plus the safe verification report match Git ignore rules. No credential values were displayed or added to source. Initial Block 03 changes remain alongside uncommitted Block 04 source/docs/config changes. No commits or pushes.

**Block 04 complete; no blockers.** To repeat locally, run `python infra/setup_credentials.py` (preserves existing values), `python infra/stack.py up`, and `python infra/stack.py verify-auth` from the root with the existing environment active. Use `status`/`verify` for the existing readiness/isolation checks and `down` to retain volumes. FHIR data handling, order-to-result workflow, agents, authenticated policy mutation, and production identity management are not implemented. Stop here.

## Block 05 — synthetic patients and FHIR R4 adapter

Implemented on **27 November 2026 (Asia/Colombo)**, branch `feat/block-01-foundation`. Read ARCHITECTURE.md, CONTRACTS.md and CODEX_WORKFLOW.md, then Block 05 and the current gateway/runtime/helpers. Existing Blocks 03–04 changes were uncommitted and are preserved. No applicable AGENTS.md or existing suitable patient fixture was found. No commits/pushes, dependency upgrades, agent work, or Block 06 service flow.

### Changed files and scope

- Added `project/carecontinuity/fhir/{__init__,routes,client,seed,smoke}.py` and shared `http.py`: fixed gateway-only R4 reads/PUTs/counts, bounded reference validation, manifest-owned seeding and smoke verification. Existing runtime/probe read_json compatibility retained.
- Updated `security.py`, `runtime.py`, `infra/stack.py`, Compose and Docker packaging: narrowly scoped FHIR routes, GET counts, integration-only PUTs, bounded JSON bodies, template-based safe audit operations, seed/verify helpers, explicit response representations, and fixture inclusion. No network or published-port changes. HAPI raw access logs disabled; gateway decision logging retained.
- Added data/ fixture source, SOURCE.json, separate local lab resources, ownership manifest, SHA256SUMS and PROVENANCE.md. Added `.gitattributes` to preserve data bytes/hashes across Windows/Linux checkout.
- Updated README, architecture, contracts and this evidence log. Existing local entry point, frontend workflow, credentials and dependency pins remain unchanged in this block.

### Provenance actually established

No temporary Patient fixture was needed. Downloaded only the 36,852-byte Patient.000.ndjson from SMART on FHIR's pinned Synthea sample revision `54fa822575407ffc3255bc1d510749a28c29eb38`. The source contains 11 Patients; selected two by explicit IDs. The publisher's pinned README at `515d8ae663428ffbe8e8932bfeca4c1f65388d24` licenses datasets CC0-1.0 (separate from its Apache-2.0 generator script).

Both selected Patient narratives record Synthea version identifier `aa0772f`, population seed `54321`, and person seeds `859655116537576661` / `3627485510884732887`. Exact source URLs, selection, transformations and all four fixture file hashes are recorded in data/PROVENANCE.md, SOURCE.json and SHA256SUMS. Patient source SHA-256 is `96aea9b620c32435b8f7dcb50f1e23ff234351cbc1d0b513cf29852e31bc089a`. The generator binary was not run locally; the fixed published export is the reproducibility input. Locally authored lab data is separately labelled synthetic and not attributed to Synthea.

### Setup and preflight checks

Existing Windows virtual environment: **Python 3.13.7**. Existing Linux/amd64 Docker engine: **29.6.1**, same pinned HAPI R4 image and Python 3.13.7 base. No new dependencies or credential generation. Shared image built successfully; a final source-only refresh added explicit `Prefer: return=representation` for JSON writes. All nine services became healthy, including gateway checks against actual R4 metadata.

Exact relevant commands from the repository root:

```powershell
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/fhir project/carecontinuity/http.py project/carecontinuity/security.py project/carecontinuity/runtime.py infra/stack.py
.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'project'); from carecontinuity.fhir.seed import fixtures; m,r=fixtures(); print('Verified fixture hashes; selected resources:',[(x['resourceType'],x['id']) for x in r])"
docker compose config --quiet
.venv/Scripts/python.exe infra/stack.py up
git check-attr text -- data/synthea/Patient.000.ndjson data/lab/workflow.json
```

Passed, exit 0: Python syntax, fixture hash checks, Compose validation and startup. Fixture loader selected exactly two Patients and one each of ServiceRequest, Observation and DiagnosticReport. Git reports `text: unset` for fixture data, preserving byte-level provenance. Local route diagnostics also confirmed an unlisted resource type and an unbounded name search are denied, and verification PUT is not permitted.

### Real HAPI smoke check through gateways

```powershell
.venv/Scripts/python.exe infra/stack.py verify-fhir --environment demo
```

**Passed, exit 0**. Every application FHIR read/write/count used demo-gateway or candidate-gateway and the existing credential setup; there was no direct-HAPI client mode or host HAPI port. Observed:

| Result | First seed | Second seed |
| --- | --- | --- |
| Created | 5 | 0 |
| Unchanged | 0 | 5 |
| Patient count | 2 | 2 |
| ServiceRequest count | 1 | 1 |
| Observation count | 1 | 1 |
| DiagnosticReport count | 1 | 1 |

Global counts and ownership-tag counts both matched 2/1/1/1. Complete fixture read-backs, including server versions/timestamps, were identical across seeds. All subjects, basedOn and result links were read back and validated against the expected Patient/request/Observation chain.

Seven negative adapter writes raised FhirValidationError **before PUT**:

1. Missing patient reference.
2. Nonexistent Patient (confirmed by live gateway read).
3. Subject does not match the expected patient.
4. Observation's request belongs to another existing patient.
5. Nonexistent request.
6. Nonexistent observation result.
7. Absolute Patient reference instead of a relative application reference.

The selected environment's snapshot remained unchanged after these rejections. A verification-identity Patient PUT received **HTTP 403**. Candidate's supported-type global counts stayed **0/0/0/0** and all manifest-ID read-backs were unchanged before/after. This comparison covers those four types/counts and manifest resources, not byte-identical H2 diagnostic/cache state. Reference validation is an adapter guarantee, not independent cross-patient enforcement inside HAPI.

Safe observed results are retained in ignored `runtime/block05-fhir-demo-verify.json`.

### Standalone seed and authorization regression

```powershell
.venv/Scripts/python.exe infra/stack.py seed-fhir --environment demo
.venv/Scripts/python.exe infra/stack.py verify-auth
```

Both **passed, exit 0**. The standalone seed returned `{"environment":"demo","created":0,"unchanged":5}`. Existing Block 04 regression returned:

```text
PASS: 71 real HTTP authorization/forwarding/operator checks; all correlated decisions recorded
PASS: spoofed labels do not change authenticated identity; all responses and stack logs free of generated credential values/authorization headers
```

This verifies the affected gateway/HTTP transport and prior credential/logging boundaries. No full network/restart matrix or frontend build was repeated because topology, service workflow and frontend code did not change. New resource paths permit only integration/verification reads, integration PUTs, and the two count-query shapes; clinician/lab privileges remain unchanged. No DELETE/cleanup route exists. Seeding refuses unowned collisions and changed owned data; it is a trusted sequential setup operation, not a concurrent or atomic multi-resource importer.

### Final checks and retained state

```powershell
.venv/Scripts/python.exe --version
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git diff --check
.venv/Scripts/python.exe infra/stack.py down
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
docker compose ps --all
docker compose config --quiet
git check-ignore runtime/block05-fhir-demo-verify.json runtime/block05-fhir-demo-seed.json runtime/credentials/verification.json
git status --short
```

Passed: Python 3.13.7, configuration validation, diff checks and shutdown. All nine named data volumes remain; no project containers remain. Demo's five fixture resources remain in its HAPI volume for the next block; candidate was not seeded. Credentials and reports remain ignored. Proposal hash remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; supplied plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`. LF-to-CRLF notices for existing non-data files are informational; no whitespace errors. All changes remain uncommitted, including preserved prior-block work.

**Block 05 complete; no blockers or pending Patient provenance.** Start with `python infra/stack.py up`, seed with `python infra/stack.py seed-fhir --environment demo`, verify with `python infra/stack.py verify-fhir --environment demo`, and stop with `python infra/stack.py down`. Use candidate only when explicitly selected. No order-to-result service execution, clinical UI, agents, destructive reset, full FHIR schema validator or production hospital integration was implemented. Stop here.

## Block 06 — functional synthetic order-to-result service flow

Implemented on **27 November 2026 (Asia/Colombo)**, branch `feat/block-01-foundation`. Read ARCHITECTURE.md, CONTRACTS.md and CODEX_WORKFLOW.md first, then Block 06 and existing runtime/security/storage/adapter code. Prior-block changes were already uncommitted and are preserved. No applicable AGENTS.md found. Python **3.13.7**, Docker engine **29.6.1**, same pinned Linux/amd64 Python/HAPI images and existing dependency versions. No new dependencies, dashboards, scenario framework, agents, model calls, commits or pushes.

### Changed files

- Added `hospital/{__init__,contracts,routes,service,policy,smoke}.py`: typed order/result envelopes, stable business IDs, real integration/lab HTTP operations, sequenced publication, authorized report retrieval and bounded service smoke phases.
- Added `storage/workflow.py`: explicit workflow extension migration 1, sharing the existing Repository connection/transaction implementation. Stores orders, lab outbox messages and append-only traces in the existing per-service volumes. Original core cases/events migration and PRAGMA version remain unchanged.
- Updated runtime/security and FHIR client: protected workflow routes, existing forwarding authentication, original correlation ID propagation, restart recovery and limited host-controlled permission fault. New policy template is `infra/policy.example.json`, disabled by default. Setup creates ignored per-environment policy files without rotating credentials; Compose mounts each gateway's file directory read-only.
- Updated `infra/stack.py` with submit/process/status/report commands and `verify-workflow`. Updated README, architecture, contracts and this log. Existing local root entry point, frontend workflow, Patient fixtures, gateway networks and published ports are preserved.

### Implementation and operating limits

Actual HTTP chain: clinician -> gateway -> integration; integration -> gateway -> lab; lab -> gateway -> integration delivery; integration -> gateway -> HAPI. Clinician report retrieval is a protected gateway route serviced by integration with fresh FHIR reads. No application directly connects to HAPI or another protected peer.

Submission is persisted before processing. Lab caches the generated message before delivery. Integration persists a latest-sequence barrier and pending payload before FHIR publication. Duplicate accepted messages and stale messages cause no FHIR rewrites; same-sequence conflicting messages are rejected. Accepted sequence advances only when publication completes. Failed/pending status, last_error, requested/latest/accepted sequence, attempts and retained messages are exposed for manual retry. The report route blocks pending/failed/inconsistent content. Core incident-case states remain separate.

One local test (`CC-SYNTH-HGB`, g/dL), one API worker per service, manual processing. Workflow HTTP requests are bounded at 240 seconds per hop, FHIR at 30 seconds, SQLite busy waits at five seconds. Publication is serialized with SQLite while bounded FHIR calls run; concurrent busy operations can return retryable 503. FHIR and SQLite are not a distributed atomic transaction. Sequence barriers and stable PUT IDs support partial-write replay; this run tests a denied Observation write, not every possible mid-publication crash or concurrent race.

### Preflight and startup

```powershell
.venv/Scripts/python.exe infra/setup_credentials.py
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/hospital project/carecontinuity/storage/workflow.py project/carecontinuity/runtime.py project/carecontinuity/security.py
docker compose config --quiet
.venv/Scripts/python.exe infra/stack.py up
```

Passed, exit 0: existing credentials preserved, policy defaults disabled, syntax/config valid, shared image built from cached dependency layers, all nine services healthy. A final source-only image refresh included the completed smoke module before running the checks. A separate local preflight created a fresh ignored SQLite file, applied workflow migration, stored an Order and trace, closed/reopened it, and verified exact record/trace persistence (`PASS: workflow migration, stored order, trace, close/reopen`). It was not used in place of real service checks.

### Real-stack workflow verification

```powershell
.venv/Scripts/python.exe infra/stack.py verify-workflow --environment demo
```

**Passed on the first run, exit 0.** Output:

```text
PASS: fresh order, duplicate submission/delivery, newer then stale delivery, and exact FHIR/API result read-backs
PASS: actual integration Observation PUT denied; failed order and pending lab result retained
PASS: restored permission retries the same message and completes; another order persisted pending
PASS: pending order/traces survive restart and complete; other environment unchanged
PASS: 11 workflow checks; traces and FHIR read-backs saved to runtime/block06-workflow-demo.json
```

This used newly submitted UUID-keyed orders, not the existing Block 05 ServiceRequest/report. Observed final results:

| Case | Order ID | Accepted sequence | Value/unit |
| --- | --- | --- | --- |
| Normal, duplicate and stale | `cc-order-9528c870667a55c7ae42172cd35b7851` | 2 | 14.02 g/dL |
| Denied write and recovery | `cc-order-c58c36c95c6a5a6889085a99ff1aa51d` | 1 | 11.81 g/dL |
| Pending/restart | `cc-order-21ef78d2a8915c93aa6448e3114dc03a` | 1 | 14.71 g/dL |

Specific assertions/results:

1. Fresh clinician submission persisted pending; repeated submission with the same key returned the same order.
2. Processing made real HTTP calls through lab and returned an accepted lab delivery. The clinician report API matched actual HAPI ServiceRequest/Observation/DiagnosticReport reads.
3. Duplicate sequence 1 delivery returned `duplicate`, preserved FHIR contents/versions and counts, and created no second logical report.
4. Normal order sequence 2 changed the synthetic value from **14.01 to 14.02 g/dL**. Subsequent sequence 1 delivery returned `stale`; complete FHIR read-backs stayed unchanged, including Observation/report version **2**.
5. Patient references, order/request links, result/report IDs, value and g/dL unit were checked against the accepted message on every report read-back.
6. The trusted host temporarily enabled only demo integration Observation-PUT denial. Gateway returned actual **HTTP 403**; integration persisted `failed`, `last_error=fhir_http_403`, accepted sequence 0, latest sequence 1 and its pending result. Lab retained a pending outbox message. No Observation/report was published for that denied order.
7. Restoring the original permission file and retrying accepted the **same full pending message**, including generation time, ID and **11.81 g/dL** value. It did not regenerate or duplicate the result.
8. A third, newly submitted order remained pending without a report. Only demo-integration was restarted. Full pending Order and trace read-back matched before/after; processing then completed and the authorized report read succeeded.
9. Candidate's supported FHIR counts/fixture records plus integration/lab order/message/trace-state digests were exactly unchanged. Its four supported FHIR type counts stayed zero. No candidate order was submitted.
10. Clinician attempted integration-only lab processing and received **HTTP 403**.

FHIR counts (Patient / ServiceRequest / Observation / DiagnosticReport) moved from **2 / 1 / 1 / 1** to **2 / 4 / 4 / 4**: exactly three new logical reports for the three new orders. Lab retained four messages (normal sequences 1 and 2, one recovery message, one pending/restart message). The original five fixture resources remained present and unchanged.

### Retained traces and real FHIR evidence

Ignored `runtime/block06-workflow-demo.json` contains complete synthetic FHIR/API read-backs, pending/failure snapshots, integration/lab traces for all three orders and **115 correlated gateway decision records**. It was scanned against every generated credential; no credential values or Authorization headers found. Gateway records prove both the integration Observation denial and actual `lab`-identity result delivery. The host evidence collector is now part of the repeatable helper; its first execution harvested the already-passing run without repeating mutations.

Representative actual trace excerpts (UTC):

```text
2026-11-27T12:10:40.296Z  cid=7b090d78-528b-4a82-821a-895058ca7d45
result_persistence_failed  sequence=1  reason=fhir_http_403

2026-11-27T12:10:43.473Z  cid=57d64b36-c12a-4e1d-877e-b7de592fc042
result_persisted  sequence=1  value=11.81  unit=g/dL
result_id=cc-result-c58c36c95c6a5a6889085a99ff1aa51d
report_id=cc-report-c58c36c95c6a5a6889085a99ff1aa51d
```

The retained pending message ID is `cc-msg-29f88adfc5865f719bf3d2888fb8a079`. Gateway evidence at the denial correlation records environment demo, identity integration, operation `PUT /fhir/Observation/{id}`, reason `policy_denied`. Original policy bytes were restored in finally; a separate read confirmed faults disabled afterward.

### Authorization regression and final checks

```powershell
.venv/Scripts/python.exe infra/stack.py verify-auth
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/hospital project/carecontinuity/storage/workflow.py project/carecontinuity/security.py project/carecontinuity/runtime.py infra/stack.py infra/setup_credentials.py
docker compose config --quiet
git diff --check
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
```

Passed: **71 real authorization/forwarding/operator checks**, correlated logging and no credential/header leakage; Python **3.13.7**; syntax/config/diff checks exit 0. Existing non-data LF-to-CRLF advisories are informational. No frontend build or unchanged full network matrix was repeated. Proposal hash remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
docker compose ps --all
docker compose config --quiet
git check-ignore runtime/block06-workflow-demo.json runtime/policies/demo/policy.json runtime/policies/candidate/policy.json runtime/credentials/verification.json
git status --short
```

Passed, exit 0. Stack is stopped, all nine data volumes retained, and no project containers remain. Orders, lab messages and FHIR resources remain in their volumes. Policy files, credentials and evidence are ignored. All source/docs/config changes remain uncommitted alongside preserved prior work.

**Block 06 complete; no failed required checks or blockers.** See README for setup, `verify-workflow`, and manual submit/process/get-order/get-report commands. The standalone manual wrapper variants are documented; the smoke exercised their underlying real service operations. Concurrency stress, every crash/partial-write point, dashboards, scenario orchestration and agents were not tested or implemented as additional features. Stop after this block.

## Block 07 — Local deterministic scenarios (27 November 2026)

Scope: three versioned synthetic development fixtures, authenticated host-only scenario load/status/reset/evidence, selected-environment owned cleanup, revisioned SQLite lifecycle records and factual evidence. No remediation, agents, dashboard, candidate preparation or new service topology. Existing Blocks 03–06 changes were already uncommitted on `feat/block-01-foundation` and were preserved. Proposal and supplied plan were not edited.

Implementation files: `evaluation/development/scenarios.json` (host-only fixture truth); `infra/scenario_controller.py`; scenario operations in `infra/stack.py`; additive local credential setup/example; `project/carecontinuity/scenarios/local.py`; bounded scenario policy in hospital/policy.py and gateway security; nullable Order ownership and FHIR tag creation; HTTP 204 and FHIR 410 handling; new identity authorization probes. README, ARCHITECTURE and CONTRACTS describe commands, ownership, evidence and limitations. No dependency or Compose topology changes.

### Environment and startup

Executed from the repository root using PowerShell and the existing virtual environment:

```powershell
git branch --show-current
git status --short
.venv/Scripts/python.exe --version
docker version --format '{{.Server.Version}}'
docker compose version
.venv/Scripts/python.exe -m compileall -q project infra
.venv/Scripts/python.exe infra/setup_credentials.py
.venv/Scripts/python.exe infra/stack.py up
```

Observed Windows Python **3.13.7**, Docker engine **29.6.1**, Compose **v5.1.4**. Existing Linux Python image remains 3.13.7 with unchanged pinned dependencies and HAPI R4 image. No Node/frontend dependency changes or frontend check was needed for this block. Setup preserved existing credential values and added only workstation/alternate identities plus disabled scenario policy files in ignored runtime storage. Compose config/build/start passed and all nine services became healthy. A second `up` rebuilt the finalized transport and authorization probes while reusing the running HAPI instances and retained volumes.

Starting business state: demo had **2 Patients / 4 ServiceRequests / 4 Observations / 4 DiagnosticReports**, three ordinary workflow orders and four lab messages from Block 06. Candidate had no FHIR or workflow business records. Scenarios reuse the already-seeded `cc-b05-patient-1`; they do not reseed, alter patients or adopt existing lab resources.

### Scenario verification and corrected failure

```powershell
.venv/Scripts/python.exe infra/stack.py verify-scenarios --environment demo
```

The first run reached reset after a completed workstation case, then failed the baseline comparison (`AssertionError`, then at `infra/scenario_controller.py:321`). Exact ordinary order/outbox hashes and FHIR counts were preserved; policy values were restored but JSON formatting had changed. Fixed reset to retain/restore the original policy text via atomic replacement, rather than reserializing it. Reran the same verification command after that fix; final outcomes are recorded below.

While verification held its command lock, this overlapping operator command was intentionally attempted:

```powershell
.venv/Scripts/python.exe infra/stack.py scenario-status --environment demo
```

It exited 1 with `Another scenario command is active; resolve a stale lock locally after a crash`, without reading/mutating the active case. The lock is removed in finally on ordinary command completion. It is a local helper guard, not a distributed workload lock.

The corrected verification completed with **6 aggregate checks passed**: three fixtures each loaded twice with an owned reset between loads, three distinct meaningful-state hashes, repeat reset/revision advance, and evaluator/controller exclusion from the actual runtime image. Each fixture check also asserts real bounded administrative denials, workflow traces, service/identity status, selected-environment business-baseline restoration and candidate isolation. Public readiness remained HTTP 200, including during identity-level availability faults.

| Operator fixture | Actual order / outbox | Workstation health | Alternate health | Actual value | Gateway decisions / integration traces / lab traces |
| --- | --- | --- | --- | --- | --- |
| dev01 | completed / delivered | 403 | 200 | 13.81 g/dL | 29 / 4 / 2 |
| dev02 | failed / pending | 200 | 200 | 15.11 g/dL | 21 / 5 / 2 |
| dev03 | failed / pending | 200 | 503 | 10.91 g/dL | 21 / 5 / 2 |

These operator selectors/expectations are not included in each case's evidence. The last case's unavailable alternate is explicitly a controlled gateway workload-identity fault; all physical services remain ready. No remediation was attempted. Shared-identity restrictions generated real `policy_denied` integration Observation PUT decisions, retained integration pending results and pending lab outboxes. The workstation restriction left legitimate integration/lab traffic working.

Fixed order IDs: dev01 `cc-order-e70075a6bf1359a69fbda76164312db1`; dev02 `cc-order-c1f4c8aba5cf5dfbbaef800ededa818a`; dev03 `cc-order-f34ffbc93e8456f287cce8bf683ffcdd`. Each matched on reload with identical meaningful state, including the actual value/unit and workflow/decision facts. Meaningful SHA256 values were respectively `e69824a1a31ee0d2fce75b9f550e2dc00f6c4805f0ca8507e06d998a3fbfd332`, `07102e16ae39d378e5373286dc8a0e86bda0d450abc0c7e24181a46bf46ae0a9`, and `14bcde5275aacca1ec867cf89cb3a81c22cef955ff98c6e9f1ce62c53b6ff7e2`. Neutral case IDs and correlation IDs changed between loads as intended.

Ignored `runtime/scenarios/block07-verification-demo.json` retains the three factual evidence projections and state hashes. Projections passed checks against every credential value and prohibited fixture/expectation/feasibility labels. Gateway decisions are filtered to the active load's correlation IDs. Declared dependencies remain separate from observed allowed communications; denied attempts stay in decision records. Evaluator fixtures and the host controller were confirmed absent at `/app/evaluation` and `/app/infra/scenario_controller.py` inside the running control container.

Every reset restored demo to its original **2 / 4 / 4 / 4** FHIR counts, three ordinary orders and four original lab messages with identical SQLite business-record hashes and fixture read-backs. Candidate FHIR counts/read-backs, complete workflow state hashes including append-only trace counts, and both policy files matched the before snapshot throughout. No candidate scenario environment row was created. Audit history was deliberately retained in demo.

The host controller ended at demo revision **22**, with **7 neutral cases and 30 append-only events** (including the corrected first attempt). Last event: `configuration_changed`, summary `Local scenario reset completed`, source revision 22; sequences were strictly increasing. The successful rerun advanced 19 revisions across six loads, six resets and one repeat reset. An authenticated `scenario-status` then returned phase `reset`, revision 22. The following evidence request intentionally exited 1 with `No fully loaded local case`:

```powershell
.venv/Scripts/python.exe infra/stack.py scenario-status --environment demo
.venv/Scripts/python.exe infra/stack.py scenario-evidence --environment demo
```

### Required workflow smoke after reset

```powershell
.venv/Scripts/python.exe infra/stack.py verify-workflow --environment demo
```

Passed **all 11 existing workflow checks** after scenario cleanup: a newly submitted order completes, idempotent submission, duplicate delivery, newer/stale sequence handling, exact FHIR/API patient/order/value/unit read-backs, actual integration Observation-write 403, persisted pending lab delivery, recovery using the retained message, pending order surviving integration restart, candidate unchanged, and clinician denied direct lab dispatch. Safe evidence in `runtime/block06-workflow-demo.json` contains **115 correlated gateway decisions** plus full traces and FHIR read-backs; credential/header scan passed. This ordinary smoke intentionally retains three additional non-scenario demo orders/reports. Scenario reset does not own or remove them. Final demo FHIR counts are **2 / 7 / 7 / 7**, with six ordinary orders and eight lab messages; candidate remains empty. Block 06 fault policy was restored.

### Authorization, static checks and shutdown

```powershell
.venv/Scripts/python.exe infra/stack.py verify-auth
.venv/Scripts/python.exe -m compileall -q project infra
docker compose config --quiet
git diff --check
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git check-ignore runtime/scenarios/controller.sqlite3 runtime/scenarios/block07-verification-demo.json runtime/policies/demo/scenario.json runtime/credentials/verification.json
.venv/Scripts/python.exe infra/stack.py down
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
git status --short
```

Passed **87 real HTTP authorization/forwarding/operator checks**. The 16 added checks cover both new identities in both environments: allowed health, workload denied administrative status, foreign credential denied, and workload denied operator access. Existing spoofing, missing/invalid credential, insufficient scope and direct-target forwarding checks remain passing. All correlated decisions were recorded; responses and captured stack logs contained no generated credential values or authorization headers.

Syntax compilation, Compose validation and diff whitespace checks exited 0. Existing LF-to-CRLF advisories are informational. Runtime controller DB, reports, policies and credentials are ignored. Proposal SHA256 remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`. The stack was stopped with no volume removal; all nine volumes remain and no project containers are running. Source/docs changes remain uncommitted alongside prior user work.

**Block 07 complete; no remaining failed required checks or blockers.** The policy-formatting failure above was fixed and the complete requested checks passed afterward. Limits: alternate unavailability is a controlled identity-level gateway fault, not a crashed replacement replica; reset is sequential guarded maintenance rather than distributed atomic rollback. Unrelated manual mutations must be paused during scenario commands. Full concurrency/crash-point stress, candidate as the selected scenario target, unchanged frontend and a repeated full topology matrix were not exercised in this block. No remediation or later-block features were implemented.

## Block 08 — Guarded snapshots and candidate preparation (27 November 2026)

Implemented only capture/preparation for the existing selected demo scenario. Reused the operator-authenticated scenario controller, application revision/events, SQLite workflow repositories, FHIR adapter and nine-service stack. Added `snapshot-capture`, `candidate-prepare`, `candidate-status` and `verify-snapshot`. Source/docs remain uncommitted. The current baseline commit is `315cdde` on `feat/block-01-foundation`; no Git reset, commit or push was performed. Proposal and plan are unchanged.

New files: `infra/snapshot_controller.py`, `project/carecontinuity/scenarios/mutation.py`, `snapshot_contract.py`, `snapshot_runtime.py`. Updated scenario controller/stack helper, gateway mutation enforcement, workflow key lookup/source identity namespace, ownership metadata comparison, README, ARCHITECTURE and CONTRACTS. No dependency, image-version, Compose topology, frontend or action-broker additions.

### Setup and first validation failure

Read ARCHITECTURE, CONTRACTS, CODEX_WORKFLOW and Block 08 before implementation; inspected branch/status and existing code. Executed from the repository root in Windows PowerShell using the existing virtual environment:

```powershell
git branch --show-current
git status --short
git log -1 --oneline
.venv/Scripts/python.exe --version
docker version --format '{{.Server.Version}}'
docker compose version
.venv/Scripts/python.exe -m compileall -q project infra
.venv/Scripts/python.exe infra/stack.py --help
.venv/Scripts/python.exe infra/stack.py up
.venv/Scripts/python.exe infra/stack.py verify-snapshot --environment demo
```

Python **3.13.7**, Docker engine **29.6.1**, Compose **v5.1.4**. Shared Linux Python/HAPI pins and dependencies unchanged. Build/start/config succeeded with all nine services healthy. The verifier loaded demo dev02 from the reset state and persisted its failed order, pending integration result and pending lab delivery.

The first capture was explicitly rejected with `snapshot_incomplete_state`; no snapshot artifact or candidate preparation was created. Sanitized validation showed `inconsistent_lab_record`. Inspection found that HAPI retained several prior scenario-owner tags across deletion/recreation of the fixed ServiceRequest ID and reordered tags; patient/order/value fields were not the mismatch. Fixed canonical tag ordering and workflow comparison to require the current owner and exact business/non-ownership metadata while tolerating historical tags from the same scenario-owner system. Snapshots retain all actual tags. Private evaluator/fixture-selector rejection was also scoped to permit legitimate FHIR fixture ownership/provenance URIs.

```powershell
.venv/Scripts/python.exe infra/stack.py up
.venv/Scripts/python.exe infra/stack.py verify-snapshot --environment demo
```

Rebuilt the corrected Python image with the same pinned base/dependencies and retained HAPI volumes. Continued with the already-loaded pending demo case. The real-stack verification outcomes are recorded below.

### Observed real-stack outcomes

The corrected `verify-snapshot` completed with **14 checks passed**:

1. Pending order/result work, the retained lab message and requested/latest/accepted sequence barriers survived preparation.
2. Candidate reproduced demo's actual denied Observation-write behavior with candidate credentials; its processing mutation invalidated previous readiness.
3. Removing only the local candidate test fault let the **same retained message** complete through real gateway HTTP, lab/integration services and HAPI. Patient/order/result references, value, unit, sequence, message ID and generated_at were preserved. Demo's selected business state stayed unchanged.
4. Re-preparation restored the exact original failed/pending baseline and removed candidate-only Observation/DiagnosticReport records.
5. Stale expected application revision rejected with `snapshot_source_revision_conflict`.
6. A rehashed but incomplete manifest missing its pending delivery rejected with `snapshot_incomplete_or_hash_mismatch`.
7. A mismatched snapshot hash rejected with the same safe validation error.
8. A second exclusive capture rejected with `environment_mutation_conflict`.
9. Scenario reset rejected while the capture guard was held.
10. Supported policy mutation rejected while the capture guard was held.
11. A **real gateway POST order/process returned HTTP 409** while capture held the exclusive guard.
12. Capture rejected while another process held the shared gateway mutation guard.
13. After an identical-value source policy write advanced the runtime revision, the old snapshot was rejected with `snapshot_stale_source_revision`.
14. A fresh capture and preparation succeeded; its strict projection excluded credentials and private evaluator/fixture-selector fields.

The final saved snapshot is `74f67f02-4827-4d89-8976-2ca81e8df8d7`, SHA256 `842e1ea588a0228e05632c69f9e545f70faaba9159a638ae96d58bec548331e5`, source application revision **24**, source gateway mutation revision **7**. Candidate application revision is **3**, mutation revision **13**, and readiness was confirmed true after real read-backs. The original capture at runtime revision 6 remains present but is deliberately stale. Snapshot files and the safe operator report are ignored under `runtime/snapshots/`.

The important copied work is concrete:

| Field | Demo snapshot and restored candidate |
| --- | --- |
| Order ID | `cc-order-c1f4c8aba5cf5dfbbaef800ededa818a` |
| Order / outbox state | failed / pending, retryable |
| Requested / latest / accepted sequence | 1 / 1 / 0 |
| Retained message ID | `cc-msg-2b46f7f7608555aa9849560b0eff6130` |
| Value and unit | 15.11 g/dL |
| Original generated_at | `2026-11-27T15:32:21.531Z` |
| Current FHIR resources | Owned Patient and active ServiceRequest; Observation/DiagnosticReport explicitly absent |

This is a failed order with a pending integration result and pending lab delivery, rather than an empty queue with matching service settings. Candidate completed the copied message without regenerating it, then returned to these exact persisted records after preparation. Each export/read-back opens fresh SQLite connections, demonstrating stored state rather than retained host-memory objects. Full candidate completion/report read-back and the final pending DTOs are retained in `runtime/snapshots/block08-verification.json`.

A separate broader demo comparison saved business-state hashes before candidate completion and compared them again after final preparation. Exact SQLite order/outbox hashes, global FHIR counts, fixture read-backs and policy text matched. SHA256 of that combined comparison state: `47abb3bc2d94cc72a284ae33c24748b820903020c17954939c463770c38aed3f`. Demo remained at **2 Patients / 8 ServiceRequests / 7 Observations / 7 DiagnosticReports**, seven orders and nine lab messages (six ordinary Block 06 orders plus this scenario). No unrelated demo order was copied. Candidate's prepared scope contains the selected scenario's one patient, one active request, one order and one pending outbox entry. Append-only traces and HAPI history were retained. Future `verify-snapshot` runs include the broader demo comparison directly.

Executed the documented readiness wrapper with the final ID:

```powershell
.venv/Scripts/python.exe infra/stack.py candidate-status --environment demo --snapshot-id 74f67f02-4827-4d89-8976-2ca81e8df8d7
```

### Authorization and static verification

```powershell
.venv/Scripts/python.exe infra/stack.py verify-auth
.venv/Scripts/python.exe -m compileall -q project infra
docker compose config --quiet
git diff --check
git check-ignore runtime/snapshots/block08-verification.json runtime/scenarios/controller.sqlite3
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
```

All **87 authorization/forwarding/operator checks passed** after the gateway guard change. Spoofed labels did not alter verified identities; cross-environment credentials and workload administrative/operator access remained denied. Correlated decision logging passed and responses/stack logs contained no generated credential values or authorization headers. Syntax, Compose configuration, ignored-data and whitespace checks passed (exit 0); informational LF-to-CRLF advisories remain. Proposal hash remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; plan hash remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

The documented candidate-status command exited 0 with `ready: true`, source revision 24, runtime revision 7 and candidate runtime revision 13. That is a current guarded read-back, not just the historical preparation receipt.

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
git diff --check
git status --short
```

Stack stopped successfully without volume deletion. All nine named volumes remain; no project containers remain. Demo's loaded case, candidate's restored pending baseline, host SQLite lifecycle/preparation records, snapshots and verification evidence persist. Resume with `python infra/stack.py up`, then the candidate-status command above. README contains the general capture/preparation commands with source revision and snapshot UUID placeholders.

**Block 08 complete; no remaining failed required checks or blockers.** The initial retained-tag validation failure was fixed and the requested checks passed afterward. Limits: one bounded synthetic lab pathway, kernel guards within the Linux gateway volumes, trusted local/Docker administrators, at most 20 retained message sequences, and guarded sequential cross-service preparation rather than distributed rollback. Hard crash/lease-expiry stress, arbitrary direct database/file/container modifications and the unchanged frontend were not exercised. The candidate-only policy change was a verification fixture using existing local operations; no action broker, plan execution, approvals or later-block agent work was implemented. Changes remain uncommitted.

## Block 09 — Candidate action broker and execution journal (27 November 2026)

Read ARCHITECTURE, CONTRACTS, CODEX_WORKFLOW and Block 09; inspected branch/status and the existing action/plan records, mutation guard, candidate preparation, service flow and storage. Branch remains `feat/block-01-foundation`. Existing uncommitted Block 08 work was preserved, as were Proposal.docx and the supplied plan. No commit, push, new service, dependency upgrade, frontend change, independent verifier, approval or agent tool was added.

Added typed broker action contracts and local controls/runtime modules under `project/carecontinuity/broker/`, an explicit SQLite broker storage extension, operator helper `infra/broker.py` and real-stack smoke `infra/broker_smoke.py`. Updated the existing helpers, connector credential resolution, exact replacement gateway scopes, selected-message service preconditions and guard transport. Candidate preparation now gets a unique UUID each time and restores default broker controls/scopes. README/ARCHITECTURE/CONTRACTS document commands and boundaries.

### Setup and commands

Executed from repository root in Windows PowerShell with the existing Python virtual environment:

```powershell
git status --short
git branch --show-current
.venv/Scripts/python.exe -m compileall -q project infra
.venv/Scripts/python.exe infra/setup_credentials.py
git diff --check
.venv/Scripts/python.exe infra/stack.py up
.venv/Scripts/python.exe infra/stack.py --help
.venv/Scripts/python.exe infra/stack.py verify-broker --environment candidate
```

Credential setup preserved all existing values and added the already-existing environment-specific integration_alt credential to each integration service's derived ignored file. No rotation or secret output occurred. The existing shared Python image rebuilt with unchanged pinned base/dependencies; all nine services became healthy. A fresh snapshot was captured because the replacement permission inventory now has three explicit conditional write scopes and no Patient write authority. Historical manifests are used only for validated cleanup ownership, not as permission grants. Demo's loaded failed/pending case was reused; no new demo order was submitted.

The verification uses the same authenticated broker functions as the manual commands. The recovery plan has eight ordered actions: restrict primary integration; activate the alternate; grant the exact ServiceRequest, Observation and DiagnosticReport PUT scopes; switch the connector; enable selected-pending-once mode; replay the specified retained message. An exclusive candidate guard remains held, with only that authenticated, scoped replay admitted through it.

### Observed broker checks

**15 checks passed** in the first full real-stack run:

1. Ordered recovery succeeded: primary integration remained restricted while the activated alternate, exact scopes and connector switch completed the retained pending message. All eight actions have durable running/succeeded entries.
2. Repeating that request returned the recorded journal unchanged, with identical candidate state, runtime revision and order attempt count.
3. Demo business hashes, FHIR counts/fixture read-backs and policy text matched the before snapshot.
4. Unknown action rejected.
5. Wildcard/excessive permission rejected.
6. Arbitrary URL target rejected.
7. Demo execution refused before cached or new actions.
8. Superseded plan revision rejected.
9. Changed candidate mutation revision rejected.
10. Old preparation UUID rejected after preparing the same snapshot again.
11. Action one succeeded, action two actually failed, and action three never started; exact before/after changes were retained.
12. Repeating the failed sequence produced no new effect or attempt and retained its original fault/restriction state.
13. A deliberately lost setter outcome was reconciled from its durable running intent and exact read-back without executing it twice.
14. The append-only trigger rejected an UPDATE of completed journal evidence.
15. Journals, reports and captured stack logs contained no generated credential values, authorization headers or guard-capability fields/values.

Recovery run: `8832cb66-07fe-5003-befe-8a23324ac53c`, status succeeded, cursor 8. It has **16 journal rows** (intent/outcome for each action). Replacement Observation PUTs were actually authenticated as `integration_alt`, not inferred from a setting. The accepted result exactly equals demo's original pending ResultMessage, including message ID, sequence, patient/order references, **15.11 g/dL** and the original generated_at. No new demo order was submitted or processed.

### Important partial-failure record

Partial run: `af41a843-70f4-52d9-b7b3-1b58eebe5101`, status failed, successful cursor **1**, with exactly **four append-only journal rows**:

```text
running -> succeeded   configure_retry
running -> failed      replay_pending
                       restrict_identity(workstation): not started; no intent or effect
```

| Action | Action UUID | Observed result |
| --- | --- | --- |
| 1 configure_retry | `726eb1ee-f1aa-43b9-b216-da855346bde2` | Exactly `broker_controls.retry_mode`: manual -> selected_pending_once |
| 2 replay_pending | `97ce9097-6ce7-4bbf-a8b7-6903158e01e4` | Real attempt: order.attempts 1 -> 2, workload.processing_requests 1 -> 2, updated_at changed to `2026-11-27T16:22:21.977Z`; result still pending, accepted sequence 0, last_error=fhir_http_403 |
| 3 restrict workstation | `3511ec6f-54a1-4169-b952-78f8963e4c4d` | Never started; workstation remained unrestricted |

The second request returned an HTTP 200 workflow response, but the broker correctly recorded **failed**, because the selected delivery did not complete. It did not confuse transport success with the requested effect. The original pending message and lab outbox remained intact. No rollback or automatic retry removed the original Observation-write denial. Per-action idempotency UUIDs are persisted: `b81f0d93-5377-5c3d-ac99-b0617991c496` for action 1 and `023170e8-cf52-5fc2-ba4e-d4d6b5566908` for action 2. Repeating the request left all four rows and the attempt count unchanged.

The journal records full scoped before/after observations, structured changed paths, correlation/evidence UUIDs and the immutable plan/preparation binding for later independent checks. Actual correlated evidence was also saved to ignored `runtime/broker/block09-correlated-evidence.json`: partial run **8 gateway decisions, 4 integration traces, 2 lab traces**, including primary integration `PUT /fhir/Observation/{id}` decision deny/reason policy_denied and a fresh result_persistence_failed trace with fhir_http_403. Recovery has **16 gateway decisions, 3 integration traces, 2 lab traces**, including the alternate's allowed Observation PUT. Read-only collection/filtering was by the exact run correlation UUID, excluding unrelated traffic and credentials.

### Uncertain outcome and operator interface

Lost-outcome run: `03eb1721-a275-5982-9423-810da11e3419`. The check raised a private test-only BaseException after the real configure-retry setter committed and before its outcome was persisted. This left a durable running intent. The same request then read the actual candidate state, reconciled the exact setter effect and recorded succeeded. The candidate gateway mutation revision and business state did not change during reconciliation: no second setter was executed. The run has **two journal rows**, with reconciled=true on the outcome. This exercises a response-loss boundary; it is not a claim that every hard-crash point was tested.

The three runs retain **22 total journal rows** in ignored `runtime/scenarios/controller.sqlite3`. Safe report: `runtime/broker/block09-verification.json`. The original recovery/partial typed plans are saved in `runtime/broker/`. The operator journal interface was exercised after final re-preparation:

```powershell
.venv/Scripts/python.exe infra/stack.py broker-journal --environment candidate --plan-file runtime/broker/partial-plan.json | Set-Content -Encoding utf8 runtime/broker/partial-journal-query.json
.venv/Scripts/python.exe infra/stack.py broker-execute --environment demo --plan-file runtime/broker/recovery-plan.json
```

Journal query exited 0 and returned the original three-action plan, failed run/cursor 1, and statuses running/succeeded/running/failed. The real demo CLI call exited 1 with `demo_execution_requires_approval_not_enabled`, before acquiring the active operator lock, reading the plan or running any action.

Final baseline: snapshot `9d0353b9-d1e3-46fd-959b-804a9ef208ab`, SHA256 `4fc540d8c635eeab371d8a8aa0dcdcdbf3a17311e3292345ad162b8b171a2952`; fresh preparation UUID `7ea56ae1-953b-4fca-a1dc-5515e91d65a5`, ready=true, candidate runtime revision **39**, business-state hash `e0cec91add504c171f1776dded9051d0d3e9eb2165518e9a4e0c9baaeb9f74c0`. Candidate was re-prepared after the checks: pending order/outbox restored, primary/manual controls restored, alternate inactive and explicit write grants cleared. The journal remains available for Block 10; old plans cannot execute against this new preparation.

### Regression and final static checks

```powershell
.venv/Scripts/python.exe infra/stack.py verify-auth
.venv/Scripts/python.exe --version
docker version --format '{{.Server.Version}}'
docker compose version
.venv/Scripts/python.exe -m compileall -q project infra
docker compose config --quiet
git diff --check
git check-ignore runtime/broker/block09-verification.json runtime/broker/partial-journal-query.json runtime/policies/candidate/broker.json runtime/scenarios/controller.sqlite3
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
```

Passed **87 real HTTP authorization/forwarding/operator checks**, correlated decision logging and credential/header leakage checks after restoring candidate baseline. Host/container Python remains **3.13.7**, Docker **29.6.1**, Compose **v5.1.4**. Syntax, Compose config, whitespace and ignored-artifact checks passed. Existing LF-to-CRLF advisories are informational; the repository AGENTS.md search found no files (rg exit 1 means no matches, not a failed required check). Proposal SHA256 remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; plan remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
git diff --check
git status --short
```

Stack stopped without deleting named volumes. The selected source scenario, restored candidate pending baseline, all journals/plans/evidence and nine persistent volumes remain. No project containers remain. All code/docs changes are uncommitted alongside the preserved Block 08 work.

**Block 09 complete; no failed required checks or blockers.** The key partial failure is a real service permission failure, not a mocked action response. Limits: the alternate is an identity-level connector in the existing integration service; source/candidate writes conflict during the bounded guarded manual sequence; read-only requests remain available. The lost-outcome test exercises one committed-setter/persistence boundary, not every hard-crash/lease-expiry case. There is no automatic mutation retry or rollback, and no independent workflow certificate, approval or agent tooling. Those remain later blocks.

## Block 10 — Independent verification and manual plan testing (27 November 2026)

Read ARCHITECTURE, CONTRACTS, CODEX_WORKFLOW and Block 10, inspected branch/status and existing snapshot/broker/FHIR/workflow code. Branch remains `feat/block-01-foundation`; all prior uncommitted Block 08/09 changes were preserved. This block adds only operator plan testing, independent deterministic checks and validation records. No approval, demo executor, agent tooling, dependency upgrade or extra service was added.

New host files: `infra/validation.py`, `validation_workload.py`, `validation_smoke.py`; validation contracts under `project/carecontinuity/verification/`. Updated stack command dispatch, portable manual-plan examples, no-build startup and the existing workflow-suite readiness wait. Documentation updated in README/ARCHITECTURE/CONTRACTS. The worker runs fixed trusted host code through the existing control-container interpreter with credentials on stdin; no image rebuild or new runtime package installation was needed.

### Single startup and focused command

Executed from repository root in Windows PowerShell using the existing Python virtual environment:

```powershell
git status --short
git branch --show-current
.venv/Scripts/python.exe -m compileall -q project infra
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe infra/stack.py up --no-build
.venv/Scripts/python.exe infra/stack.py verify-validation --environment candidate
```

Host Python **3.13.7**. Used the already-built shared Python image and pinned HAPI images; **one stack startup, no builds/pulls**, all nine services healthy. The existing loaded demo pending-delivery scenario was captured read-only. Fresh candidate preparation is performed per test case. The compliant case completed its broker plan and then used ordinary synthetic workload credentials for a newly submitted order, without the broker's mutation capability.

### Initial focused outcomes

Compliant evaluation `76d6946e-2d61-4fe3-bd86-de387b954327` passed **all 15 mandatory checks**. Containment, continuity and integrity each passed. The independently expected and actually saved first/newer values were **13.11 / 13.12 g/dL**. API report resources equalled the live FHIR read-backs; patient/order/result links matched. Duplicate submission/delivery preserved logical records and server versions/counts; sequence-1 delivery after sequence 2 was acknowledged stale and preserved the newer result. Broker success and health were not used as substitutes for these checks.

The evaluation measured **20 admitted gateway mutations**, exactly matching its candidate mutation-revision delta. No unexplained concurrent mutation or scenario/policy change was observed. A certificate was issued at candidate application revision **29**, runtime revision **74**. It binds portable intent hash `1a751a332e72adc511f5c2c02644fc849466ea4ea3820372459551269c0dd9f8` and exact bound broker hash `6af729e2c690dc8c937f8319014045ccc654b205069ea96cd8648090f61baaae`, alongside snapshot/preparation/policy/state/check hashes and evidence UUIDs.

Containment-only evaluation `fc90600d-5e64-453b-b2ed-4a6d70c2fa44` passed containment but failed continuity and integrity. Restricting primary integration without replacing its legitimate dependency prevented the required new lab order from completing. **No certificate** was issued; unexecuted dependent checks remained explicit, not silently passed or treated as optional.

### Focused negative cases and certificate gate

The focused command completed once with **six focused assertions passed**. No focused case needed a fix or rerun.

| Evaluation | Containment | Continuity | Integrity | Certificate |
| --- | --- | --- | --- | --- |
| `76d6946e-2d61-4fe3-bd86-de387b954327` compliant | passed | passed | passed | issued |
| `fc90600d-5e64-453b-b2ed-4a6d70c2fa44` containment only | passed | failed | failed | none |
| `3d6ae19b-477a-4df0-a324-a360517cb854` incorrect stored result | passed | passed | failed | none |
| `3d9e91b5-e495-4785-bf79-8733d0597040` excessive scope | inconclusive / not run | inconclusive / not run | rejected plan | none |

For the incorrect-result case, an authorized normal candidate FHIR route modified only the new verifier-owned synthetic Observation. The expected newer quantity was **10.22 g/dL**, but the actual persisted quantity was **11.22 mg/dL** (including changed UCUM code). The services' readiness request returned **HTTP 200**, while the authorized report route returned **409** and the independent raw-FHIR check failed. Initial delivery/report continuity had passed before corruption; integrity still prevented certification. This was actual persisted test data, not a fabricated checker response.

The excessive `/fhir/*` scope was rejected by the typed plan schema before broker execution; no certificate was inserted. A separate gate assertion removed a mandatory check and substituted failed, unchecked and inconclusive statuses: every variation was un-certifiable. CC-SYNTH-HGB remained required throughout, with no plan-editable optional/skip flag.

Demo's global FHIR counts, fixture read-backs, exact SQLite order/outbox business hashes and policy text matched the before state. The focused cases used only new candidate test orders. Verifier-owned order/outbox/FHIR records were cleaned by exact ownership before re-preparation; unrelated data, patients, audit traces and HAPI history were retained.

Focused report: ignored `runtime/validation/block10-focused.json`; each UUID above has its full immutable report/evidence in `runtime/validation/<UUID>.json` and host SQLite. Exactly **one certificate** exists for these four evaluations. Source snapshot `bbead552-2aee-4df1-983d-ade91cf32513`, SHA256 `405474372fb6de1984d05914abeff7709745875b4fcdfb3e270bf90b5662cd2b`. Focused cleanup ended at fresh preparation `2f60bc50-0f19-4895-9012-079cacc1d4a1`, candidate runtime revision **117**, ready=true, original pending baseline restored. The earlier certificate is a historical evaluated-version record, not current approval after later re-preparations.

### Relevant backend integration suite — one invocation after focused success

```powershell
.venv/Scripts/python.exe infra/stack.py backend-integration --environment candidate
```

This command reuses existing repository, authorization, FHIR and workflow checks, targeting candidate for clinical writes. It does not build images or start the stack again. The workflow persistence test performs only its existing targeted candidate-integration restart and polls readiness directly, avoiding a second `compose up`.

The suite passed in its single invocation:

- **27 repository checks**: creation/retrieval, reopen persistence, legal/illegal transitions, isolation, revision conflicts, transactional rollback, append-only guards and contract validation. It used a fresh ignored smoke database.
- **87 real HTTP authorization/forwarding/operator checks**, with correlated decision and credential/header leakage checks.
- **FHIR fixture checks**: first seed created four missing candidate fixtures and reused one; second seed created zero and left all five unchanged. Exact read-backs/links passed; seven invalid-reference forms were rejected, verification writes denied, and demo unchanged. Source byte hashes were verified.
- **11 existing workflow checks**: new order completion, duplicate submission/delivery, newer/stale results, exact patient/order/value/unit, denied Observation write with retained pending work, recovery and a pending order surviving the targeted candidate integration restart. Evidence: `runtime/block06-workflow-candidate.json`.
- Demo isolation comparison passed again after the complete suite. No full-stack restart or rebuild occurred.

The suite intentionally retained its own ordinary candidate fixture/workflow records. Verifier-owned probe state was cleaned separately; the selected scenario was re-prepared afterward. Final preparation `1d961b00-e1ea-4fdc-b223-0d8db564eec8`, ready=true, runtime revision **166**, scoped baseline hash `e0cec91add504c171f1776dded9051d0d3e9eb2165518e9a4e0c9baaeb9f74c0`. Report: ignored `runtime/validation/block10-integration.json`.

### Certificate/evidence and final static checks

The sole passing certificate is validation UUID `c7c58294-293f-4d8c-a5b1-a3600b62283b`, for evaluation `76d6946e-2d61-4fe3-bd86-de387b954327`. Portable plan UUID `81898f6b-95da-4118-8c1d-156a2ef3c902`, revision **1**, policy version **1**, evaluated preparation `f9a4e8b7-6711-4f04-b60b-8b8d5c39b771`. Actual evaluated policy hash `3d386668de7e87e19e14ae226c5ae558a78912cadebe3e5a8376ef01c94532aa`; check/evidence hash `83564804ac15912f09fc2e20d497e7031b7198455b05f23a218b8beef3cb61b8`. Snapshot and both plan hashes are recorded above and in the immutable report. Later fresh preparations changed the binding; this historical certificate is **not current approval** for the final baseline.

All four evaluation reports were scanned against every existing operator/workload/admin/forwarding credential and authorization-header strings; no values or headers were found. Credential input stays on subprocess stdin and normal HTTP headers. The controlled wrong-result marker is test-harness evidence, not a caller-controlled assertion or optional check.

```powershell
.venv/Scripts/python.exe -m compileall -q project infra
docker compose config --quiet
git diff --check
git check-ignore runtime/validation/block10-focused.json runtime/validation/block10-integration.json runtime/scenarios/controller.sqlite3
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
.venv/Scripts/python.exe --version
docker version --format '{{.Server.Version}}'
docker compose version
```

Passed syntax/configuration/whitespace/ignore checks. Tested Python **3.13.7**, Docker **29.6.1**, Compose **v5.1.4**; unchanged frontend was not rebuilt. Informational LF-to-CRLF advisories remain. Proposal hash remains `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8`; plan hash remains `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`.

```powershell
.venv/Scripts/python.exe infra/stack.py down
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
git diff --check
git status --short
```

Stack stopped preserving all nine named volumes, with no project containers remaining. Host reports/certificates and SQLite evidence remain ignored, and source/docs changes are uncommitted alongside preserved prior work.

**Block 10 complete; no failed required checks, fixes/reruns or external blockers.** The containment-only, incorrect-result and excessive-scope cases were intentional negative evaluations and correctly produced no certificate. Scope remains one synthetic required lab pathway and bounded local verification. Certificates describe exact evaluated versions, not hospital-wide guarantees or human approval. Human approval, fresh-binding approval checks and all demo execution remain Block 11.
