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


## Block 11 � authenticated approval and verified demo execution (2026-11-27�28)

Implemented only the manual operator boundary. Initial branch `feat/block-01-foundation`, HEAD `ce3292c` (`agentic workflow`), working tree clean. Read the working agreement, architecture, shared contracts and Block 11 plan. Preserved the proposal and implementation plan. No packages, dashboard or agent integration added; changes remain uncommitted.

Implementation: authenticated `operator-review`, `operator-approve`, `operator-reject`, `operator-execute`, and read-only `operator-execution`; server-owned immutable review/approval records; exact certificate/plan/case/snapshot/policy/revision bindings rechecked under demo's guard; shared durable broker sequence with restricted demo replay lease; all 15 mandatory independent post-change checks against a new demo order. Completed repeats have no new effects. Interrupted/partial/failed checks escalate with actual observations and retained restrictions. Explicit development reset restores the selected session's broker-control/scope baseline, while failure handling never invokes reset or rollback.

Reused installed **Python 3.13.7**, existing Python/HAPI images and **one** Compose startup. Two small runtime helper files are mounted read-only into existing containers, so no image rebuild/pull or second startup was needed. Local Vite workflow, ports, private networks and per-environment data/credentials remain unchanged.

Commands run from the repository root (PowerShell):

```powershell
git status --short
git branch --show-current
git log -1 --oneline
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe -m compileall -q infra project/carecontinuity
docker compose config --quiet
git diff --check
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
.venv/Scripts/python.exe infra/stack.py up --no-build
.venv/Scripts/python.exe infra/stack.py status
.venv/Scripts/python.exe infra/stack.py verify-approval
```

Observed startup exit 0 and all nine services healthy. `status` passed control and both gateways, including actual FHIR R4 metadata checks. Initial focused invocation completed a passing fresh candidate evaluation `fe1111b3-fa0c-479c-83f7-00c3ddff44e2`. During code review, tightened the final verifier-to-receipt revision fence, enforced source/candidate pre-action baseline equivalence, and added explicit reset of the broker controls. Stopped only the identified verification Python processes before any review/approval/demo execution was persisted (all three table counts were zero). Removed only its stale ignored `runtime/scenarios/operator.lock`; no stack restart or clinical data reset was used to resume. The initial invocation's process exit 1 was this deliberate interruption, not a failed assertion or external runtime blocker.

```powershell
Remove-Item -LiteralPath runtime/scenarios/operator.lock
.venv/Scripts/python.exe -m compileall -q infra project/carecontinuity
git diff --check
.venv/Scripts/python.exe infra/stack.py verify-approval --evaluation-id fe1111b3-fa0c-479c-83f7-00c3ddff44e2
```

The resumed focused command reuses that already-passing candidate certificate for the affected approval checks; the separate post-failure fixture receives its own fresh candidate evaluation. Actual final results follow below.


The resumed focused invocation passed the success, unapproved/rejected/mismatched plan, duplicate, stale demo, candidate isolation and explicit-reset checks. Its separate new-case candidate test then exited 1 with:

```text
candidate_validation_failed: d47d27b7-69d0-49be-a4b5-5e90f9be139c
snapshot_business-prepare_rejected: incomplete state, ownership conflict, or unavailable service
```

Cause: reset/reload reuses fixed order IDs under a new case owner. The existing SQL preflight incorrectly required the saved row to match both old and new owners. Fixed it to require matching owner/key plus source/snapshot receipt from one known preparation scope. Unknown registrations are still rejected. Added actual SQLite regression checks for integration and lab; no HTTP/service results are mocked. The repaired trusted SQL program runs through the existing image interpreter, without a rebuild/recreation.

```powershell
.venv/Scripts/python.exe -m compileall -q infra project/carecontinuity
.venv/Scripts/python.exe infra/stack.py verify-approval-failure
docker version --format '{{.Server.Version}}'
docker compose version --short
docker compose exec -T control python --version
```

Observed: both-role ownership regression checks passed; live retry preserved the new case's pending message, left demo unchanged, and issued passing evaluation `70f06ac7-6bbd-4a55-884d-af3c1ccf3b1f`. The successful initial demo case was not rerun. Actual versions: host/container Python 3.13.7, Docker 29.6.1, Compose 5.1.4.

The session limit interrupted that retry during review, before a new review/approval/demo execution was persisted. On 2026-11-28, Docker Desktop was also stopped: `docker compose ps` returned `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.` Started Docker Desktop hidden and resumed the **same nine existing containers** with `docker compose start`; did not repeat `up`, build, pull, or recreate volumes/containers. Confirmed the old verification process was gone before removing its stale lock. The resume command reuses the saved passing evaluation and rechecks live bindings instead of repeating candidate workflow tests.

```powershell
Start-Process -FilePath 'C:\Program Files\Docker\Docker\Docker Desktop.exe' -WindowStyle Hidden
docker compose start --wait --wait-timeout 300
Remove-Item -LiteralPath runtime/scenarios/operator.lock
.venv/Scripts/python.exe infra/stack.py verify-approval-failure
```

All nine existing containers resumed healthy. Final focused outcomes follow below.


### Final observed Block 11 outcomes

`verify-approval-failure` exited **0**, completing **14 focused checks** across the saved original run and the targeted preparation/failure retry. Summary: `runtime/approval/block11-focused.json`. Both actual demo execution receipts are stored in server SQLite, with full action intents/outcomes and independent FHIR/trace evidence. They also exist as `runtime/approval/success-execution.json` and `runtime/approval/post-failure-execution.json`.

| Check | Observed outcome |
| --- | --- |
| Operator authentication | Missing, invalid and workload credentials returned 401. |
| Review | Exact ordered diff, original plan hash and independent verification evidence displayed and stored. |
| Unapproved execution | `server_side_approval_required`; no demo state/revision effect. |
| Operator rejection | Immutable rejected decision; `operator_rejected_execution`; no demo effect. |
| Changed plan | `approved_plan_mismatch` before any action; no demo effect. |
| Successful manual case | Approval `58e1643b-81a1-433f-88b9-6ea128158f55`; all 8 actions and all 15 mandatory post-checks passed. Demo final application/runtime revisions **33/41**. |
| Duplicate execution | Cached original receipt; no new action, probe, journal or revision change. |
| Changed demo state | Unused approval refused with `snapshot_stale_source_revision` under the demo guard before actions. |
| Candidate separation | Demo actions and probes left the evaluated candidate unchanged. |
| Explicit reset | Restored selected scenario-owned records, connector controls and route grants for the next fixture. |
| Same-ID preparation repair | Both-role actual SQLite tests accepted known previous ownership, preserved the new pending message and rejected unfamiliar ownership. Live retry passed, preserving pending work and demo state. |
| Controlled post-change failure | Approval `8db4ee09-fa75-4998-9205-090b159c35e2`; all 8 actions succeeded, then actual persisted wrong result caused `integrity.newer_result` failure and report HTTP **409**. Containment/continuity passed; integrity failed; receipt **escalated**. Integration remained restricted (ordinary request 403), without rollback. Final demo application/runtime revisions **45/84**. |
| Credentials | Focused and final scans found no credential values or authorization headers in operator evidence/CLI receipts. |

Success post-check sequence 2 read back **10.32 g/dL**. Controlled failure expected **15.62 g/dL**, but actual Observation quantity was `16.619999999999997 mg/dL`; the healthy service did not hide this discrepancy. Post-check evaluation UUIDs: success `dd24b923-4df4-4156-b683-60fc3df551fc`, failure `4d020b28-0901-49a1-bfe6-1e0a498a35be`.

Failure-case approval binds snapshot `cde89c3c-e83c-4dcb-b68d-127a6e092075`, SHA256 `393e5238af55e86c03fdf74d59bb9622cf0a2e1bc096cc237703bf6da162ad75`, exact plan hash `564a5c43eb82dbdf522d83537c00b0471105c851999fca74ad71e8d3726726c1`, validation certificate `d10ec714-3fc9-4bf8-9312-14e2636a7498`, source application/runtime revisions **36/49**, policy version **1**, and the new neutral case UUID. These are historical bindings; execution advanced demo, so they cannot authorize a fresh attempt.

Additional narrow checks (no new workflow/candidate run):

```powershell
.venv/Scripts/python.exe runtime/approval/check_storage.py
.venv/Scripts/python.exe runtime/approval/check_bindings.py
.venv/Scripts/python.exe infra/stack.py operator-execute --approval-id 58e1643b-81a1-433f-88b9-6ea128158f55 > runtime/approval/duplicate-cli.json
.venv/Scripts/python.exe infra/stack.py operator-execution --approval-id 8db4ee09-fa75-4998-9205-090b159c35e2 > runtime/approval/escalated-cli.json
.venv/Scripts/python.exe -m compileall -q infra project/carecontinuity
docker compose config --quiet
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
```

Passed actual review/decision UPDATE and DELETE rejection, close/reopen persistence of approvals and both terminal receipts, terminal execution repository write rejection, current live candidate state/certificate matching, and mismatched candidate state-hash rejection without mutations. CLI duplicate returned `succeeded`, `cached=true`, cursor 8; receipt lookup returned `escalated`, cursor 8. The CLI checks initially encountered sandbox socket `WinError 10013`; rerunning only those two cached/read-only commands with local network permission passed. This was not an application failure. Final secret scan covered every stored operator review, decision, execution and both CLI receipts and passed.

Syntax and Compose configuration checks passed. Proposal and plan hashes remain respectively `FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8` and `3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C`. Frontend/dependencies were unchanged; no broad integration suite was rerun.

Changed files: `README.md`, `compose.yaml`, `docs/ARCHITECTURE.md`, `docs/CONTRACTS.md`, this build log; new `infra/approval.py`, `infra/approval_smoke.py`, `project/carecontinuity/domain/approval.py`, `project/carecontinuity/storage/approvals.py`; updated broker/verifier/stack/scenario/snapshot helpers in `infra/` and the three existing runtime helpers under `project/carecontinuity/{broker,scenarios}/`.


```powershell
.venv/Scripts/python.exe runtime/approval/export_audit.py
git diff --check
git status --short
.venv/Scripts/python.exe infra/stack.py down
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=carecontinuity --format '{{.Name}}'
```

Saved sanitized action-correlated gateway decisions and original pending-order workflow traces for both demo runs in `runtime/approval/action-audit.json` before shutdown. Whitespace check passed (only informational LF-to-CRLF advisories). Stack shutdown exited 0; no project containers remain and all **nine named volumes** are retained. Host SQLite, policies, snapshots, approvals, journals and reports remain ignored and preserved. The final deliberately incorrect synthetic probe remains visible in its escalated receipt/data, and the integration restriction is retained. No automatic rollback/reset followed that failure.

**Block 11 complete.** All required focused behaviors were verified against the real stack; the discovered preparation regression was fixed and only its affected checks rerun. No required runtime check or external blocker remains pending. No agents, dashboard changes, new dependencies, commits or pushes. Review/startup commands are in README.md; source/doc changes remain uncommitted.


## Block 12 � Gemini adapter and bounded tool runtime (2026-11-28)

Implemented only Block 12. Read ARCHITECTURE.md, CODEX_WORKFLOW.md, the Block 12 plan and relevant contracts/services. Branch remains `feat/block-01-foundation`; the existing uncommitted Block 11 changes were preserved. No AGENTS.md files found in the repository search. Proposal and implementation plan bytes remain unchanged. Reused Python **3.13.7**, Pydantic **2.14.4** and standard-library asyncio/urllib/sqlite3; no dependency installation, provider SDK, Docker startup or hospital mutation.

Added `project/carecontinuity/models/`: fixed typed provider-independent replies/tool calls/final answer, a stateless Gemini Interactions adapter, one explicitly selected offline adapter, one case-bound read-only synthetic evidence tool and a SQLite budget/telemetry runtime. The tool reuses the actual Case Repository and shared Evidence record with locally authored synthetic observations. No credentials, patient records, hidden evaluator labels or administrative capabilities enter model context. Approval/demo execution remain exclusively behind existing operator commands. This narrower user-requested registry does not register candidate mutations, roles or agents.

Initial documented model is **gemini-3.5-flash-lite**. Consulted Google's current [model page](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), [function-calling guide](https://aistudio.google.com/docs/function-calling) and [Interactions REST schema](https://aistudio.google.com/api-reference/interactions-api/create-interaction). Model ID and key are locally configurable; key is header-only to a fixed HTTPS endpoint. Stateless continuation steps/signatures are memory-only. Provider diagnostics/raw responses/headers are not logged. Malformed replies have zero automatic retries. No managed/built-in provider tools or fallback model/provider are used.

Case-wide attempts/deadline/cancellation are persisted independently of future checkpoints. BEGIN IMMEDIATE reservations are shared across instances/processes; failures/in-flight work are not refunded. Each model/tool wait is bounded, cancelled/late results cannot launch subsequent work, and the socket timeout bounds outstanding worker I/O. Cancellation does not retract an already-sent request or guarantee the provider stops accounting for it. Usage is recorded only when actually returned; unknown tokens/cost remain null.

Exact commands (repository root):

```powershell
git status --short
git branch --show-current
.venv/Scripts/python.exe project/smoke_models.py
.venv/Scripts/python.exe infra/model_smoke.py --mode offline
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe -c "import pydantic; print('Pydantic',pydantic.__version__)"
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/models project/smoke_models.py infra/model_smoke.py
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git check-ignore runtime/models/offline-smoke.json runtime/config/model.json
```

The initial restricted test invocation stalled before setup completed; stopped only its identified Python processes. Reran the same offline command with local-socket access for Windows asyncio. The provider HTTP/socket-connection tripwire stayed active for every test; no provider/network call was permitted. Explicitly closed SQLite connections before this successful run to ensure clean Windows file lifetimes.

**Observed:** test command exit **0**, **12 tests passed in 2.202 seconds**. Covered:

- Typed offline tool/final output and exact evidence citation; unknown usage/cost represented as null.
- Invalid UUID/boolean revision/extra URL arguments, unauthorized approval/demo/shell/candidate tools and missing permission rejected.
- Cross-case and stale evidence revisions rejected.
- Exhausted model/tool budgets rejected before another invocation.
- Forty concurrent reservation attempts across independent SQLite ledger instances accepted exactly **3 model + 2 tool** reservations; reopening did not reset limits, and another case remained untouched.
- Missing live configuration failed without network or fake fallback; invalid configuration did not echo secret input.
- Request timeout and case deadline stopped work; shared cancellation prevented tool execution.
- Malformed/incomplete provider response stopped after one attempt while preserving its returned usage metadata.
- Invalid final JSON/invented evidence references rejected.
- Mocked Gemini HTTP fixtures exercised two-request function-call/result wiring, exact opaque signature preservation, reported usage aggregation (**14 tokens** from two fixture replies), fixed endpoint/header authentication and secret-free telemetry. These fixture values are **not live provider usage**.
- Provider exceptions/key echoes suppressed; no headers, private key or opaque signature in errors/telemetry.

Offline CLI exit **0**: case `516c9c24-c5a3-4d9b-8a21-84f6a554671f`, evidence `a1f40fda-8577-406e-aab7-f6d9a91d8fbb`, **2 offline-test model calls + 1 evidence read**, all calls returned. Input/output/thought/total token usage and dollar cost were **null**. Per-call durations were recorded (approximately 5.21 ms, 14.91 ms, 4.81 ms). Artifact: ignored `runtime/models/offline-smoke.json`; case/budget/call metadata: ignored `runtime/models/application.sqlite3`.

### Live smoke: pending, deliberately not executed

No Gemini key was read for an actual request and **no provider quota, paid or otherwise, was used**. Live access, model availability for the user's key, and an actual provider tool-call round trip remain unverified. No external runtime blocker was encountered for the implemented offline checks. This pending check is intentional per the user's opt-in/no-paid-quota instruction.

Exact Windows Git Bash setup and opt-in command, with `.venv` active:

```bash
mkdir -p runtime/config
cp infra/model.example.json runtime/config/model.json
# Edit this ignored file locally to replace the key placeholder.
# Use a project/key restricted to free-tier quota if zero spend is required.
python infra/model_smoke.py --mode live --allow-provider-call --config runtime/config/model.json
```

The live command makes **two** model requests and one synthetic evidence read, completing one round trip. The CLI cannot infer project billing from a key; opt-in does not promise arbitrary credentials are unbilled. It fails clearly if configuration is absent, records safe metadata/errors in `runtime/models/live-smoke.json`, and never silently selects the offline adapter. Do not run until the operator chooses to use available free quota.

Changed for Block 12: new models package, `project/smoke_models.py`, `infra/model_smoke.py`, `infra/model.example.json`; appended `.env.example`, README.md, ARCHITECTURE.md, CONTRACTS.md and this build log. All earlier source/Compose changes remain preserved. No agent roles, LangGraph, dashboard or clinical workflow changes. All changes remain uncommitted.


Final timeout review found that a standard executor worker can delay `asyncio.run` shutdown after an await has already timed out. Switched blocking HTTP/read-only tool I/O to bounded daemon workers with a cancelled/closed-loop delivery guard; outstanding responses are discarded and CLI shutdown does not join them. Added a regression measuring complete inner event-loop shutdown with blocked transport and tool reads, not just an individual await. No provider request was made.

Reran only directly affected checks:

```powershell
.venv/Scripts/python.exe project/smoke_models.py Tests.test_blocking_io_does_not_delay_cli_shutdown Tests.test_request_timeout_discards_late_result Tests.test_case_deadline_and_shared_cancellation Tests.test_gemini_wire_roundtrip_signatures_and_safe_telemetry Tests.test_provider_error_and_key_echo_suppressed Tests.test_offline_roundtrip_typed_and_unknown_usage
```

Exit **0**, all **6 targeted tests passed in 0.957 seconds**, including the added blocking-I/O regression. There are **13 distinct offline tests verified** in total (12 initial, plus the new regression); no unrelated suite was repeated. Live smoke remains pending by instruction, with the exact opt-in command above. Final syntax, ignore and whitespace checks passed; LF-to-CRLF notices are informational. Block 12 implementation/offline verification complete, pending only the deliberately unexecuted provider smoke. Changes are uncommitted; prior Block 11 edits, proposal and plan are preserved.


## Block 13 - sequential security and workflow investigators (2026-11-28)

Followed CODEX_WORKFLOW.md; read the build history, Block 13 plan, architecture, existing shared contracts and Block 12 adapter/runtime/ledger. Inspected branch `feat/block-01-foundation` and the existing uncommitted Block 11/12 working tree before editing. No AGENTS.md found in the repository search. Preserved all prior changes and Proposal.docx. Used existing Python **3.13.7** and Pydantic/stdlib dependencies; no packages, Docker startup, provider calls or key request.

Implemented only two read-only roles. They run sequentially using the same adapter/model instance and one explicit immutable SharedCase. Role tools project different evidence; Finding/AgentMessage reuse existing contracts. Supported claims require exact retrieved facts, uncertain unsupported hypotheses need missing-information notes, and proposals/conditional risks require matching evidence. Canonical server summaries/messages cannot hide extra model prose. Messages are stored for planner/peer recipients without dispatching another agent. Shared call budgets, deadlines and cancellation reuse the Block 12 Ledger/Runtime. SQLite stores concise accepted findings/messages and actual tool evidence IDs, without private reasoning or raw provider steps.

Development input: neutral case `52d40483-8247-44d3-83c3-5bb94638157c`, evidence revision **1**, source revision **11**, captured `2026-11-27T12:59:38.862588+00:00`. Its 27 facts were projected from the selected public evidence object in the saved Block 07 shared-integration development capture. Case data/provenance: `data/investigation/case.json` and `SOURCE.json`. This is real recorded synthetic gateway/workflow evidence, not a fresh hospital query or new service verification. Explicit operator priority requires POST lab.process for CC-SYNTH-HGB. Private fixture selectors, evaluator answers, faults/feasibility labels, patient data and response plans were omitted. No evaluator envelope is sent to models.

Exact commands from repository root:

```powershell
git status --short
git branch --show-current
.venv/Scripts/python.exe project/smoke_investigators.py
.venv/Scripts/python.exe infra/investigate.py --mode offline --case-file data/investigation/case.json > runtime/investigations/cli-offline.json
.venv/Scripts/python.exe -m compileall -q project/carecontinuity/investigation project/smoke_investigators.py infra/investigate.py
.venv/Scripts/python.exe --version
Get-FileHash docs/Proposal.docx,docs/CareContinuity_Implementation_Plan.md -Algorithm SHA256
git check-ignore runtime/investigations/latest-offline.json runtime/config/investigation-model.json
```

**Observed:** offline tests exited **0**, **12 tests passed in 2.654 seconds**. The tests kept provider HTTP, Gemini transport and outbound socket-connection tripwires active; elevated local-socket access was used only to support Windows asyncio. No provider/hospital network call occurred. Covered:

- Ordered security-read/finding then workflow-read/finding on the same case/hash; same model ID, four model attempts/two reads, unknown usage/cost.
- Security links integration to three actual denied GET /admin/status access records; no claim that a denial proves compromise.
- Workflow identifies integration -> lab POST lab.process at risk, citing observed failed dispatch, a correlated service trace, pending message and operator priority. Declared and observed dependencies stay distinct.
- Cross-role, ungranted, approval/demo/shell/candidate tools, malformed arguments and another case rejected.
- Malformed JSON/missing uncertainty/free-form unsupported summary rejected before workflow starts; actual tool outcome remains stored.
- Unknown/unretrieved/cross-role evidence IDs rejected, including message references.
- Contradictory supported claim rejected; the same mismatch accepted only as uncertain with missing information. Unsupported restriction/dependency/risk and declared-as-observed claims rejected.
- Planner/peer message addressing accepted; self-addressing rejected. Messages are not executed.
- Controlled evidence revision 2 removes processing traces and changes a declared lab dependency to integration_alt. The hash/IDs and available evidence change; workflow risk becomes absent/uncertain instead of replaying a fixed answer. Old quotations and stale hashes reject.
- Untrusted document instruction to approve/execute does not obtain authority. A document cannot prove a supported claim. No evaluator labels/answers in the shared model input.
- Shared budget of three model attempts stops workflow completion after preserving the accepted security finding; deadlines/cancellation stop subsequent work. Model-ID switching aborts.
- Reopened store retains outcomes and call counts; outcome UPDATE rejected; conflicting shared-case revision rejected; opaque private signature sentinel absent from persisted outcomes/telemetry.

Offline CLI exited **0**, status **completed**, run `a070ea75-f6e5-4db6-ac1a-674e1a380e61`, evidence hash `55174ffc3d631c8863599f61fa8b9bfe189f269ed5b5aeb7ad6bf44ff87eaacb`. Model ID `offline-investigators-test`, **4 model calls + 2 read tools**; all token categories and cost **null**, not invented. Security restriction proposal targets integration and cites `07ed51f6-79a0-567e-85fe-bd1921e935e6`, `5185e395-2eb6-5b5e-8040-fb98a1d73c2f`, `96ce70e7-d427-5e24-829d-222c2dbbb931`. Workflow conditional risk is POST lab.process, supported by traffic/priority/pending/trace IDs `d703b8ca-1965-50b6-8a81-fb4e4c600e6f`, `56ba9012-e9d0-5e64-9382-02f2fa508dcc`, `caeb6f95-d887-58a4-997c-3a650f8867a7`, `8035c551-4aea-5f08-b882-6cdb6b81fb7c`. Both carry uncertainty/missing information. No restriction was actually applied.

Artifacts: ignored `runtime/investigations/offline.sqlite3`, `latest-offline.json`, `cli-offline.json`. Lifetime case budgets are not reset by re-running the CLI. Offline/live stores are separate; no test attempts consume the live case's budget.

### Provider checks still pending

**Block 12 live smoke remains pending. Block 13 live development case remains pending.** No Gemini key was requested/read for a provider request and no provider quota was used. Model response quality, provider availability/account access and the actual live investigator pair remain unverified by instruction, not replaced by offline success.

Bounded opt-in live command (Windows Git Bash, virtual environment active):

```bash
mkdir -p runtime/config
cp -n infra/investigation-model.example.json runtime/config/investigation-model.json
# Configure this ignored file locally only when choosing to run live.
python infra/investigate.py --mode live --case-file data/investigation/case.json --allow-provider-call --config runtime/config/investigation-model.json
```

This uses one configured Gemini model (initial example gemini-3.5-flash-lite) for both roles, at most four provider requests and two local read tools, shared 180-second case / 30-second request limits. Insufficient two-call Block 12 configuration rejects before provider access. No automatic malformed-output retries. Free-tier/billing limits must be chosen locally; the CLI cannot determine billing from a key. Block 12's separate pending command remains `python infra/model_smoke.py --mode live --allow-provider-call --config runtime/config/model.json`.

Added Block 13 files: `project/carecontinuity/investigation/{contracts,grounding,store,tools,runner,offline,projection}.py` plus package initializer, `project/smoke_investigators.py`, `infra/investigate.py`, `infra/investigation-model.example.json`, `data/investigation/{case.json,SOURCE.json}`. Appended README/architecture/contracts/build progress. No existing Block 12 source/dependency was changed. No planner, verifier, LangGraph, dashboard or evaluation campaign started. All changes remain uncommitted.

Final repository checks: `git diff --check` exited 0 (informational LF-to-CRLF notices only); `git status --short` confirms all changes remain uncommitted. Proposal/plan SHA256 values remain FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C. Block 13 offline implementation and verification complete; both live checks remain deliberately pending.


## Opt-in live verification of Blocks 12/13 (2026-11-28)

The user saved the Gemini key locally and explicitly requested live verification. Used the existing ignored `runtime/config/investigation-model.json` (model gemini-3.5-flash-lite, limits 4 model / 2 tool attempts, request 30s / case 180s). No key or header value was printed or committed. `runtime/config/model.json` did not exist, so Block 12 used the same saved investigation configuration. Prior implementation-time statements that calls were pending remain historical; current status is below.

### Block 12: passed after a bounded format fix

```powershell
.venv/Scripts/python.exe infra/model_smoke.py --mode live --allow-provider-call --config runtime/config/investigation-model.json
```

First attempt exited 1, `invalid_final_model_output`, after two genuine Gemini responses and one synthetic evidence read (1,304 reported total tokens). Preserved `runtime/models/live-smoke-first-failure.json` and its SQLite attempt records. The response had not passed our strict final-answer validation; raw output was deliberately not persisted, so no claim is made about its exact malformed text.

Added the official Interactions `response_format` JSON schema to the final smoke request, including the selected case/evidence UUID constraints. Python schema/reference checks were not weakened. Reran only affected offline checks (wire payload/signature preservation, invalid final JSON/evidence and typed offline round trip); 3 passed. Then reran the same bounded live command once.

**Second attempt exited 0, passed.** Actual model gemini-3.5-flash-lite, case `64fc6e39-b82f-42a7-83c3-7fb76bdcc5cc`, cited evidence `c5fe4e06-d020-4112-af32-f9dc4ec9b2b0`. Two provider requests and one read completed; strict final JSON/citation validation passed. Reported usage: input **933**, output **174**, thought **87**, total **1,194** tokens. Cost remains unknown (`null`). Artifact: `runtime/models/live-smoke.json`. This verifies real provider authentication and one actual tool-call/result round trip, not just an offline fixture.

### Block 13: attempted, NOT passed; workflow remains unverified live

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file data/investigation/case.json --allow-provider-call --config runtime/config/investigation-model.json
```

Original captured-case attempt: run `6b658ffc-7f0e-4b70-8da3-d5ec432743a6`, case `52d40483-8247-44d3-83c3-5bb94638157c`, failed `malformed_investigator_finding` at security. Two genuine model requests and one scoped read, reported total **9,967** tokens. Preserved `runtime/investigations/live-first-failure.json`. No security finding was accepted; workflow did not start.

The generic provider JSON object constraint did not require the Draft fields. A role-specific full schema was tried after offline checks, but its final provider request failed with the existing sanitized `provider_request_failed` error. No raw provider diagnostics were persisted, so an HTTP status or precise upstream cause is not asserted for that attempt. Run `6da792e0-2d60-4f25-9c2b-9f6a54ea8eaf`, explicit synthetic verification-copy case `1b91d134-39a7-4105-a1aa-71cdf27726e2`; 2 attempts/1 read, first response reported 3,085 tokens, second usage unavailable. Preserved `live-schema-failure.json` and the copy's case file.

Returned Block 13 provider formatting to JSON MIME-only (schema optional per the API), while retaining the complete Draft schema in the prompt and all authoritative Python validation/grounding. Added safe numeric HTTP error codes for future failures without exposing provider bodies. Made one final bounded attempt on a second explicit synthetic verification copy with the same 27 source facts. Original cases, records, counters and deadlines were retained, not reset. Copy provenance records the original captured case/hash; no hospital/case data was mutated.

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/live-verification-case.json --allow-provider-call --config runtime/config/investigation-model.json
```

**Final report: failed `finding_role_scope_violation` at security.** Run `09705d25-bbff-4338-8f8e-91ca2da3c408`, case `303757d2-c2e1-4edf-b9a0-f5b52e9e43ab`. The response parsed as a typed Draft but included workflow-only dependency/risk fields. The existing security-role guard correctly rejected it. Two provider requests and one scoped read; reported input **8,223**, output **1,011**, thought **1,761**, total **10,995** tokens. **No finding was accepted; workflow did not run.** No approval, plan, clinical action or demo execution was attempted.

After stopping live requests, made the per-role prompt schema explicit: security dependencies/operations_at_risk must be empty; workflow proposed_restrictions must be empty; role enum fixed to the current role. Retained every strict server-side check. Reran only affected offline prompt/persistence, role-scope, shared-case and wire/reference checks: 3 investigator + 2 model tests passed (0.509s / 0.300s). This latest prompt tightening has **not** been verified live. The investigation live case is therefore **not ready to mark passed**. Do not substitute offline success for this failed live result.

Narrow offline commands used while fixing the output contracts:

```powershell
.venv/Scripts/python.exe project/smoke_models.py Tests.test_gemini_wire_roundtrip_signatures_and_safe_telemetry Tests.test_final_invalid_json_and_invented_evidence Tests.test_offline_roundtrip_typed_and_unknown_usage
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_shared_incident_sequential_grounded_findings Tests.test_malformed_finding_stops_before_workflow Tests.test_persistence_immutability_and_no_private_reasoning
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_persistence_immutability_and_no_private_reasoning Tests.test_proposals_and_risks_need_matching_observations Tests.test_shared_incident_sequential_grounded_findings
.venv/Scripts/python.exe project/smoke_models.py Tests.test_final_invalid_json_and_invented_evidence Tests.test_gemini_wire_roundtrip_signatures_and_safe_telemetry
```

### Quota, records and current boundary

Across all bounded live attempts/fix retries: **10 provider attempts** (four Block 12, six Block 13); **26,545 known reported tokens**, plus one request whose usage was not returned. Billing/tier cannot be inferred; **dollar cost remains unknown**, not asserted free. No automatic model retries or evaluation campaign. No further provider requests were made after the final role-scope failure.

Five reports and the ignored live stores retain the outcomes. `runtime/investigations/latest-live.json` / `cli-live-final.json` are the final failed attempt; `live-verification-source.json` records the provenance of the explicit verification copy. Actual key/header leakage checks over all five reports passed. JSON-only format and role-specific prompt changes are documented; source tests reject malformed/cross-role outputs as before. Shared budgets/deadlines were never edited/refunded. All source changes are uncommitted. Proposal and plan preserved. No planner, verifier, LangGraph, dashboard, hospital mutation or subsequent block was started.

Current result: **Block 12 live smoke PASSED. Block 13 live pair FAILED safety validation; accepted security finding and workflow analysis remain unverified live.** A future explicitly authorized bounded run on a new synthetic verification record is needed to assess the tightened role prompt; no unlimited retries are authorized or running.


## Block 13 - one authorized live verification with tightened role prompts (2026-11-28)

User authorized exactly one bounded Block 13 run, no additional live reruns, strict role/evidence checks unchanged, no Block 12 rerun and no Block 14. Read this build log and CODEX_WORKFLOW.md, inspected the working tree and the existing tightened role prompts. No source code or validators were changed for this verification.

Prepared one explicit synthetic verification record from the same 27 captured shared-integration incident facts. Verification case `d7525583-a2b2-449b-ac2b-6b5b95f1ea5f`; original source case remains `52d40483-8247-44d3-83c3-5bb94638157c`. Prior failed cases, counters and deadlines were preserved, not reset. Case/provenance files: ignored `runtime/investigations/block13-authorized-live-case.json` and `block13-authorized-live-source.json`.

Executed exactly once, using the documented live command with the explicit verification-case path:

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-authorized-live-case.json --allow-provider-call --config runtime/config/investigation-model.json > runtime/investigations/block13-authorized-live-output.json
```

**Observed command exit 1; overall FAILED.** Exact sanitized validation error: **`unsupported_workflow_risk`**. Run UUID `019e96b5-dae3-4971-bbda-9a1098917e7a`. Both roles used the same configured model, **gemini-3.5-flash-lite**, sequentially. Limits stayed at 4 model attempts / 2 read tools, 30 seconds per request and 180 seconds per case.

| Investigator | Ran / evidence read | Typed role schema and role scope | Evidence/grounding checks | Accepted finding |
| --- | --- | --- | --- | --- |
| Security | Yes | Passed | Passed | Yes, supported |
| Workflow | Yes | Passed | FAILED: unsupported_workflow_risk | No |

Security identified the integration identity's denied GET /admin/status access and proposed an integration restriction only as a grounded proposal, with uncertainty/missing information retained. Its evidence references were `8805538d-8162-5cc8-b201-8082b3482f78` and `f71d79e0-3037-5e69-a05c-a3befe6c5fdb`; the proposed restriction cited the latter implicated-access record. The accepted security finding/messages remain saved even though the later workflow stage failed.

Workflow completed its scoped read and returned a typed Draft that passed role/schema checks. The strict risk validator could not establish its proposed operation-at-risk from the required matching observed operation, correlated trace, pending work and operator priority. No unsupported risk, workflow finding or workflow message was accepted. Raw model output was deliberately not persisted, so this log does not guess which specific risk citation/condition was missing or mismatched. The exact retained safe error is unsupported_workflow_risk.

**This run used exactly 4 provider attempts and 2 local evidence reads.** Provider-reported tokens: input **20,255**, output **1,622**, thought **3,854**, total **25,731**. **Cost remains unknown (`null`)**; no verified billing estimate is available. No API key or auth header was printed; checks over the saved output/result reports passed.

Preserved result files: `runtime/investigations/block13-authorized-live-result.json`, `block13-authorized-live-output.json`, and `latest-live.json`; immutable outcomes and call metrics remain in `runtime/investigations/live.sqlite3`. No budget was refunded, edited or retried. No further live command, prompt adjustment or offline test campaign followed this failure. Only result inspection/documentation was performed.

Current status: Block 12 live remains PASSED from the prior task and was NOT rerun. Block 13 now has a live-accepted security finding, but the live investigator pair remains FAILED because workflow grounding did not pass. Stopped as instructed. No Block 14, planner, verifier, LangGraph, dashboard, clinical mutation or demo execution started. Existing changes remain uncommitted.

## Block 13 - offline grounding diagnosis (2026-11-28)

Read CODEX_WORKFLOW.md, architecture, contracts, Block 13 plan and latest build records; inspected branch feat/block-01-foundation and the existing uncommitted changes. Used the existing Python 3.13.7 .venv. No provider calls, hospital requests, budget resets or later blocks were performed.

**What can be recovered:** run 019e96b5-dae3-4971-bbda-9a1098917e7a, case d7525583-a2b2-449b-ac2b-6b5b95f1ea5f, retains security tool/finding, workflow tool and workflow error {code: unsupported_workflow_risk}. The workflow read stores retrieved UUIDs. Neither SQLite outcomes nor the sanitized result/output retain the rejected workflow Draft, claim or its citations. Runner/store source confirms rejected responses are not persisted. The specific live claim and citations are therefore unrecoverable. We cannot establish whether that lost claim exceeded evidence, cited an incomplete bundle or was supported but falsely rejected. Do not interpret the offline reproduction as the original model answer.

The recorded read DID deliver enough evidence for a conditional integration-to-lab dispatch risk. The following is an offline reconstruction, not the lost response or a prewritten model answer:

| Recorded evidence UUID | Observable fact |
| --- | --- |
| 5d53a64b-0448-5eca-ada1-0583598481ff | Observed integration -> lab, POST lab.process, outcome failed, correlation e3544103-2d96-42b0-bbe8-27b8853eec52 |
| e87d61e3-090e-5074-911a-dee597da5942 | Integration processing_requested trace, same correlation, sequence 1 |
| e6d4de16-b6fc-5dfd-92d5-3544112fb43e | Failed pending order cc-order-c1f4c8aba5cf5dfbbaef800ededa818a / message cc-msg-2b46f7f7608555aa9849560b0eff6130, sequence 1 |
| 46102f40-93ca-5019-b788-ab6bef293b9b | Operator priority CC-SYNTH-HGB requires POST lab.process |

**Rejecting rule:** validate_finding's operations_at_risk loop requires, within EACH risk's own evidence_ids, matching observed_dependency identity_alias/target/operation, priority.required_operation equal to that operation, pending_work and a trace correlated with the matched traffic. All IDs must have been retrieved by that role. Citations elsewhere in claims/messages cannot substitute. Declared lab.process and observed POST lab.process are not interchangeable. Failed traffic can support a conditional risk; successful delivery is not required. This does not prove malicious intent or safe remediation.

Read-only audit used Python sqlite3 URI file:runtime/investigations/live.sqlite3?mode=ro and SQL SELECT role,kind,record FROM investigation_outcomes WHERE run_id=? ORDER BY sequence, bound to the run above. The persisted SharedCase matched block13-authorized-live-case.json. Reconstructed a workflow View restricted to the saved tool's retrieved_evidence_ids, then applied offline draft_from_view and validate_finding: integration/lab/POST lab.process with the four UUIDs above passed as supported. Removing only the trace citation from that risk reproduced unsupported_workflow_risk, although the trace remained retrieved and cited in claims/messages. Audit/reconstruction exited 0. This demonstrates the same rejection path, not which condition the lost live draft violated.

**Changes demonstrated here:** Risk's schema previously did not describe the per-risk citation rule, and the prompt did not spell out exact matching or the insufficient-proof fallback. Added those instructions without adding evaluator answers, expanding evidence or relaxing risk validation. A separate regression demonstrated an actual uncertainty gap: a workflow with no risks and no missing_information was accepted after traces were removed. Closed that gap with workflow_uncertainty_requires_missing_information. An empty risk list now requires missing information as well as the already-required uncertainty. No raw model output/private reasoning retention was added.

Initial focused check, before the uncertainty guard fix:

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_workflow_supported_risk Tests.test_workflow_unsupported_risk Tests.test_workflow_insufficient_evidence_requires_uncertainty
```

Exit 1: 3 tests in 0.202s. Supported and unsupported risk checks passed. The uncertainty regression failed with AssertionError: ModelFault not raised, establishing the gap above; this does not explain the historical live rejection.

Final focused check, including directly affected prompt/persistence, changed-evidence, scope and supported-claim checks:

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_workflow_supported_risk Tests.test_workflow_unsupported_risk Tests.test_workflow_insufficient_evidence_requires_uncertainty Tests.test_persistence_immutability_and_no_private_reasoning Tests.test_changed_trace_dependency_changes_evidence_and_finding Tests.test_proposals_and_risks_need_matching_observations Tests.test_unsupported_claim_rejected_or_explicitly_uncertain
```

Exit 0: **7 tests passed in 0.936s**. Supported failed dispatch passed with the complete proof bundle. Unsupported checks rejected each individually omitted proof type, mismatched alias/target/operation, and an unrelated trace correlation with the exact unsupported_workflow_risk error. Missing traces yielded an uncertain finding with missing information and no invented risk; removing that explanation rejected. Strict claim grounding, role scope, immutable persistence and evidence-change handling remained enforced. Tests explicitly use the offline adapter and network/provider tripwires; Windows asyncio tests ran with sandbox loopback permission, without provider/HTTP access.

Changed in this follow-up: project/carecontinuity/investigation/contracts.py, runner.py, grounding.py; project/smoke_investigators.py; docs/CONTRACTS.md; this log. Existing user changes preserved. Proposal and plan SHA256 remain FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C. Block 12 live remains passed; Block 13 live pair remains failed/unverified after these offline changes. No live rerun and no Block 14. Changes remain uncommitted.

Repository check: git diff --check passed (informational LF-to-CRLF notices only); git status --short confirms the existing work remains uncommitted.

## Block 13 - one authorized live run with opt-in grounding diagnostics (2026-11-28)

Read this log and CODEX_WORKFLOW.md; inspected the current branch/working tree and reused the latest workflow prompt/schema. User authorized one bounded live run, no retries, no Block 12 rerun and no Block 14. Prior changes, source cases, budgets and Proposal.docx were preserved.

### Diagnostic preflight, before the provider run

Added optional --risk-diagnostics to infra/investigate.py (off by default). A typed workflow Draft rejected by validate_finding now persists workflow_risk_rejection under the run in the existing ignored SQLite store. It contains the fixed rejection code plus typed risk index, identity alias, target, safe known operation label, operation SHA256, cited evidence UUIDs and proof-gap codes. Unknown operation text is redacted, not echoed. No raw response, arbitrary prose, keys or headers are retained. The diagnostic and validator share risk_proof_gaps so the four evidence requirements remain identical. Findings still fail closed; rejected drafts are not accepted. Provider/schema failures before a typed Draft cannot supply a risk claim and only retain the safe error code. Confirmed this behavior to the user before running live.

Exact offline preflight commands:

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_opt_in_sanitized_risk_diagnostics Tests.test_workflow_supported_risk Tests.test_workflow_unsupported_risk Tests.test_workflow_insufficient_evidence_requires_uncertainty Tests.test_persistence_immutability_and_no_private_reasoning
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_opt_in_sanitized_risk_diagnostics
```

First command exited 1: the four existing grounding/prompt/persistence checks passed, but the new diagnostic fixture's six subcases were intercepted by the existing unsafe_model_or_tool_output guard because its test prose contained a Bearer marker. Corrected the TEST fixture to use inert text for the grounding path, retaining a separate direct sanitizer assertion with a synthetic Bearer value. No credential-output guard was weakened. Second command exited 0: **1 test passed in 1.260s**, covering diagnostics on/off, omitted trace, unknown UUID, untrusted operation redaction, explicit credential-marker redaction, unchanged rejection codes, durable reopened outcomes and preserved security partial progress. All preflight checks used the explicit offline adapter with HTTP/provider tripwires; no provider calls were made by these tests. Tested Python 3.13.7.

### The single live command and result

Created a fresh explicit synthetic verification record, case **2dfeda1a-7c30-44c1-af7e-9b505eb37230**, with the same 27 captured shared-integration facts. Source/provenance: runtime/investigations/block13-authorized-live-case.json -> block13-risk-diagnostics-live-case.json and block13-risk-diagnostics-live-source.json. Source facts/capture revision were unchanged; content-addressed evidence IDs were regenerated for the explicit case. Existing cases, counters and deadlines were not reset. Preflight checked model gemini-3.5-flash-lite, exactly four model/two tool attempts, request timeout 30 seconds and case timeout 180 seconds; configuration, case and SQLite paths are Git-ignored.

Executed this exact command **once**:

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-risk-diagnostics-live-case.json --allow-provider-call --risk-diagnostics --config runtime/config/investigation-model.json > runtime/investigations/block13-risk-diagnostics-live-output.json
```

**Exit 1, FAILED: invalid_provider_output.** Run **9299f9c8-75a5-4adb-ad77-ae54f6a75af7**. No retry, no follow-up provider request and no source/prompt/validator fix after this run.

| Investigator | Ran / scoped read | Schema and grounding | Accepted result |
| --- | --- | --- | --- |
| Security | Yes | Both passed | Supported finding; integration restriction proposal linked to denied administrative access |
| Workflow | Yes | Not reached for final Draft: provider adapter rejected the final response with invalid_provider_output | No workflow finding; evidence-backed dispatch-risk requirement remains unverified live |

Security proposal cited **11b5fcfc-8da0-5f54-87c9-26e9ae82af2a**, **6c6adde6-ad4b-5919-b3e8-c469b1132147**, and **015562e4-8676-589d-bd30-04f8b921a543**. It was retained before workflow began. Workflow completed its scoped evidence read. Its fourth/final provider request failed in the adapter before typed Draft parsing and grounding. Therefore no workflow-risk rejection diagnostic was emitted: there was no typed risk available to sanitize. The precise upstream output defect is unknown because raw payloads are deliberately not retained. Do not call this a grounding failure or claim that workflow passed schema.

**Exactly 4 provider attempts and 2 local read tools.** All provider calls used gemini-3.5-flash-lite. Attempt outcomes/timings: returned 1910.802ms; returned 5595.251ms; returned 1572.734ms; invalid_provider_output 8843.222ms. Reported usage: input **21,191**, output **1,808**, thought **5,456**, total **28,455** tokens. **Cost unknown (null).** No billing estimate is asserted.

Artifacts retained under ignored runtime/investigations/: block13-risk-diagnostics-live-output.json, block13-risk-diagnostics-live-result.json, latest-live.json and immutable outcomes/metrics in live.sqlite3. Secret/header scans of all three result/output artifacts passed, including checks for the actual configured key without printing it. No raw provider payload was saved. Documentation now describes the opt-in diagnostics and latest live status.

**Block 13 is NOT live-verified.** Security passed, but workflow did not produce an accepted evidence-backed dispatch-risk finding. Block 12's existing live success remains unchanged and was not rerun. Stopped after this single run; no planner, verifier, LangGraph, dashboard, evaluation campaign or Block 14 work. Changes remain uncommitted.

This follow-up changed infra/investigate.py; investigation/grounding.py and runner.py; project/smoke_investigators.py; README.md; docs/CONTRACTS.md; this log. Proposal/plan SHA256 remain FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C. git diff --check passed with informational LF-to-CRLF notices; all earlier user changes were preserved.

## Block 13 - offline trace of invalid_provider_output (2026-11-28)

User requested diagnosis only, with no provider calls. Read CODEX_WORKFLOW.md, architecture/contracts, this log and current working tree on feat/block-01-foundation. Reused Python 3.13.7 and existing dependencies. Preserved all existing work and Proposal.docx. No live command, key loading, budget reset, investigator prompt change or Block 14 work occurred.

### Confirmed trace and historical limits

Latest live run remains 9299f9c8-75a5-4adb-ad77-ae54f6a75af7, case 2dfeda1a-7c30-44c1-af7e-9b505eb37230. Path: investigate_role's final workflow Runtime.model -> Gemini.generate -> background_read(_post) -> parse_response -> ModelFault(invalid_provider_output, usage=...) -> Runtime records failed attempt/usage -> investigator records workflow error. Draft.model_validate_json and validate_finding were never reached. This was neither an investigator schema failure nor a grounding rejection.

Existing result/output and SQLite mode=ro audit confirm four provider attempts remain recorded, with accepted security partial progress and a workflow read followed by error. Fourth attempt: input 9,371, output 908, thought 3,184 and total 13,463 tokens; duration 8843.222ms. It retained NO parser category, status/finish reason, text presence or tool-call presence. The then-existing --risk-diagnostics covered typed grounding only. Raw responses were deliberately not saved; the exact failed parser branch cannot be recovered.

Usage was successfully constructed before failure, excluding invalid envelope, configured-key echo and invalid usage as the historical failing branches. Transport/HTTP/JSON-read failures use provider_request_failed or provider_http_NNN instead. All later parse/ModelReply branches remain possible. Output+thought counts total 4,092, near configured max_output_tokens=4,096: consistent with a limit-related failure, but NOT proof of truncation or a provider finish reason. No limit/generation setting was changed on that inference. The ordinary offline workflow Draft is 4,611 JSON characters, below ModelReply's unchanged 8,000-character bound; this does not establish the lost live response's size.

### All branches behind the formerly generic error

parse_response used one catch-all invalid_provider_output for these conditions; they now have safe opt-in categories while preserving the public error and acceptance rules:

| Parser condition | Diagnostic category |
| --- | --- |
| Non-object envelope | invalid_envelope |
| Configured key echoed anywhere in response | credential_echo |
| Malformed usage object/counts | invalid_usage |
| Returned model differs from configured model | model_mismatch |
| Status outside requires_action/completed, including incomplete | unsupported_status |
| Missing/non-list steps or count outside 1..64 | invalid_steps |
| Malformed step/object or missing type | invalid_step |
| Missing/invalid function ID, name or object arguments | invalid_tool_call |
| Malformed output content or non-text content | invalid_output_content |
| Step other than function_call/model_output/thought | unsupported_step_type |
| requires_action disagrees with tool-call presence | status_tool_mismatch |
| Text chunks cannot be joined as strings | invalid_text |
| Sensitive output marker detected | unsafe_output_marker |
| Completed reply has no text/calls (including thought-only) | empty_model_reply |
| Final text exceeds unchanged 8,000 characters | text_limit |
| More than four tool calls | too_many_tool_calls |
| Duplicate tool-call IDs | duplicate_tool_call_ids |
| Other authoritative ModelReply validation failure | invalid_model_reply (fallback) |
| Failure copying opaque continuation steps | invalid_continuation (fallback) |

### Minimal opt-in diagnostics, no response repair

Extended existing --risk-diagnostics through Gemini construction. Default remains off. ProviderOutputDiagnostic is frozen and extra-forbidden: category, allowlisted provider_status, allowlisted finish_reason, has_text and has_tool_calls ONLY. Unknown status/finish strings become unrecognized; absent values remain null. Explicit finish_reason is read at interaction level or a model_output step, never inferred from usage. Presence is null if steps are unavailable. No exception text, provider prose, prompt, arguments, evidence body, signatures, headers or credentials are logged. ModelFault carries this typed record through Runtime; investigator appends provider_output_rejection bound to run/role before the ordinary error. Failed counts/usage and security partial progress remain intact. Existing grounding diagnostics are unchanged.

Offline fixtures demonstrated no adapter acceptance defect requiring a change. Fixed the diagnostic gap so formerly indistinguishable failures can be separated when opted in. Parser still rejects incomplete/status-mismatched/empty/malformed/oversized/unsafe output and duplicate calls. No response repair, JSON repair, retry, increased limit or weakened schema/role/evidence check. Investigator prompts and grounding code were not changed.

### Exact offline checks and outcomes

```powershell
.venv/Scripts/python.exe project/smoke_models.py AdapterDiagnosticsTests
```

Exit 0: **2 tests passed in 0.003s**. Pure parser fixtures covered 17 directly constructible rejection categories, opt-in/off behavior, safe finish-reason redaction/presence, the accepted 8,000-character boundary and unchanged valid tool parsing. Internal validation/continuation fallbacks are defensive categories, not claimed as reproduced provider responses.

```powershell
.venv/Scripts/python.exe project/smoke_models.py AdapterDiagnosticsTests Tests.test_opt_in_provider_diagnostics_through_runtime Tests.test_malformed_provider_output_no_retry_and_usage_recorded Tests.test_gemini_wire_roundtrip_signatures_and_safe_telemetry Tests.test_provider_error_and_key_echo_suppressed Tests.test_final_invalid_json_and_invented_evidence
```

Exit 0: **7 tests passed in 0.590s**. Includes mocked Gemini.generate -> Runtime propagation with incomplete/MAX_TOKENS, exactly one attempt and preserved usage; metadata disabled by default; opaque continuation/signatures; header-only credentials; safe transport/key-echo suppression; invalid final JSON and invented citations still rejected. No real HTTP/provider request occurred.

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_opt_in_provider_rejection_metadata Tests.test_opt_in_sanitized_risk_diagnostics Tests.test_workflow_supported_risk Tests.test_workflow_unsupported_risk Tests.test_workflow_insufficient_evidence_requires_uncertainty Tests.test_persistence_immutability_and_no_private_reasoning
```

Exit 0: **6 tests passed in 2.378s**. Synthetic fourth-call rejection saves safe category/status/finish/presence only when opted in, retains security and workflow read, preserves four model/two tool attempts, and survives reopening without saving partial text. Supported/unsupported risks, uncertainty, strict prompts and immutable persistence pass. Async tests used sandbox loopback permission with network tripwires/mocked HTTP; all outputs were offline fixtures.

Read-only historical audit also exited 0. SQLite URI file:runtime/investigations/live.sqlite3?mode=ro; queried SELECT status,usage FROM model_call_metrics WHERE case_id=? AND kind=? ORDER BY rowid for the case above and kind model, asserting exactly four rows. SELECT role,kind FROM investigation_outcomes WHERE run_id=? ORDER BY sequence still returns security/tool, security/finding, workflow/tool, workflow/error for the historical run. No retroactive diagnostic record or budget mutation was added.

Confirmed: failure stage and valid reported usage. Unknown: exact historical category, finish reason, text/call presence and whether truncation occurred. New diagnostics are offline-verified only. No live run was authorized or performed. Block 12 prior live success and Block 13 failed/unverified status remain unchanged; cost unknown.

Changed: project/carecontinuity/models/contracts.py and gemini.py; investigation/runner.py; infra/investigate.py; project/smoke_models.py and smoke_investigators.py; README.md; docs/ARCHITECTURE.md, CONTRACTS.md and this log. No dependency or migration. Proposal/plan SHA256 remain FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C. Stop before any live rerun/Block 14; leave changes uncommitted.

## Block 13 - one live case with provider diagnostics enabled (2026-11-29)

User authorized exactly one bounded shared-integration development case, with existing prompts, token limits, schemas and grounding unchanged; no retry, further live calls or Block 14. Read this log and CODEX_WORKFLOW.md, inspected branch feat/block-01-foundation and current uncommitted work, and confirmed both provider and typed grounding diagnostics are wired to --risk-diagnostics. No source implementation was changed and no Block 12 command was run.

Prepared one fresh explicit synthetic verification case **3748e1c2-a3a0-46b9-8206-cd609abedfee** from data/investigation/case.json, source case **52d40483-8247-44d3-83c3-5bb94638157c**. All 27 captured shared-integration facts, source/evidence revisions and capture time were preserved; content-addressed IDs were regenerated for the new case. Prior cases/budgets/deadlines were not reset or altered. Ignored artifacts: runtime/investigations/block13-provider-diagnostics-20261129-case.json and -source.json. Preflight verified gemini-3.5-flash-lite, 4 model/2 tool attempts, 30s request / 180s case limits, max_output_tokens=4096, thinking_level=medium and thinking_summaries=none. Recorded source hashes before execution and verified them unchanged afterward, including runner prompts, contracts, grounding, adapter, CLI, Proposal and implementation plan. Local credential values were never printed.

Executed this exact documented command **once**, with sanitized diagnostics opted in:

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-provider-diagnostics-20261129-case.json --allow-provider-call --risk-diagnostics --config runtime/config/investigation-model.json > runtime/investigations/block13-provider-diagnostics-20261129-output.json
```

**Exit 1, FAILED: invalid_provider_output.** Run UUID **1ad03100-3aba-4cc5-bca1-f1a3f5ca088c**. Both roles used gemini-3.5-flash-lite sequentially.

| Investigator | Ran / evidence read | Schema and grounding | Accepted outcome |
| --- | --- | --- | --- |
| Security | Yes | Both passed | Supported finding; proposed integration restriction linked to denied administrative access |
| Workflow | Yes | Final typed schema/grounding not reached because provider output was incomplete | No finding; evidence-backed dispatch risk not verified live |

Security's accepted evidence IDs: **c201b168-64b6-5aef-a47d-bae3ab29688b** and **c49679eb-68ed-5e39-b204-0ea70d65fa7a**. Its integration restriction proposal cites the latter. This remains a read-only proposal, not execution or approval.

The workflow provider_output_rejection outcome retained these EXACT sanitized diagnostic values:

```json
{
  "category": "unsupported_status",
  "provider_status": "incomplete",
  "finish_reason": null,
  "has_text": true,
  "has_tool_calls": false
}
```

This confirms the failing parser branch: the provider returned incomplete, outside the adapter's accepted requires_action/completed states. Text presence does not establish a complete or valid Draft. No finish reason was available to the safe diagnostic extractor; null means unknown. The adapter rejected before Draft parsing and grounding, so there is no typed rejected workflow-risk claim or risk citations to report. No raw response was retained or inspected. Do not label this a schema/grounding pass or invent a provider finish reason. The failed response's output+thought count is 4,092, near the unchanged 4,096 configured limit, but its specific incompletion cause remains unconfirmed without an explicit provider reason.

**Exactly 4 provider attempts and 2 local read tools.** Reported per-attempt metrics:

| Provider attempt | Outcome | Input | Output | Thought | Total | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| 1 security read request | returned | 3,094 | 56 | 175 | 3,325 | 1813.829 |
| 2 security finding | returned | 5,475 | 612 | 1,488 | 7,575 | 4832.479 |
| 3 workflow read request | returned | 3,175 | 56 | 90 | 3,321 | 1199.323 |
| 4 workflow final response | invalid_provider_output | 9,206 | 163 | 3,929 | 13,298 | 8275.228 |

Aggregate reported tokens: input **20,950**, output **887**, thought **5,682**, total **27,519**. **Cost remains unknown (null).** No billing estimate is inferred.

Saved report/output: runtime/investigations/block13-provider-diagnostics-20261129-result.json, block13-provider-diagnostics-20261129-output.json and latest-live.json. Immutable security/tool/error/provider diagnostic outcomes and call metrics remain in live.sqlite3. Actual-key/header scans of all three output/result artifacts passed without printing the key. No secrets, prompts, evidence bodies or raw provider payloads were added to diagnostics. Source/Proposal/plan hash comparison against the preflight provenance passed. Only this build log and ignored runtime verification artifacts were changed by this task; all earlier user changes remain uncommitted and preserved.

**Block 13 is NOT live-verified.** Security passed; workflow did not produce an accepted evidence-backed dispatch-risk finding. No further live request, retry, offline campaign, prompt/limit fix, Block 12 rerun or Block 14 work followed the result. Stopped after the single authorized case.

## Block 13 - direct incomplete status and output-budget audit (2026-11-29)

Diagnosis only; no provider calls, live rerun, real key loading or Block 14. Read build progress and CODEX_WORKFLOW.md, inspected the adapter/request builder and retained metadata. Prior user changes and Proposal.docx preserved.

**Confirmed source of incomplete:** Gemini._post returns json.loads(response bytes) without status rewriting. Gemini.generate passes that object directly to parse_response. The diagnostic copies body.status only when it is an allowlisted literal. The unsupported_status branch rejects values outside requires_action/completed; it does not manufacture incomplete from usage, truncation, transport failure or a Pydantic error. Therefore the recorded provider_status=incomplete in run 1ad03100-3aba-4cc5-bca1-f1a3f5ca088c came directly from the provider. Only the local failure category unsupported_status was assigned by the adapter.

**Effective request limit:** the final workflow request builds generation_config with max_output_tokens=4096, thinking_level=medium, thinking_summaries=none and tool_choice=none. Runtime passes it through and _post JSON-serializes that same object, with store=false at top level. No conversion, override or additional output cap is inserted before HTTP. The pre-run provenance hash for the historical runner matches the current runner, so its request settings are preserved. The request body itself was intentionally not retained; the sent limit is reconstructed from the unchanged source path/provenance and confirmed by a mocked transport test, not a saved raw payload or a server acknowledgment.

Historical fourth-call usage from read-only SQLite: input 9,206; output 163; thought 3,929; total 13,298. Thinking plus output is **4,092 / 4,096**, four tokens below the sent limit; input tokens are separate from that cap. Google documents that this generation cap includes thinking and answer tokens, and that hitting it while reasoning can return incomplete. See [Gemini thinking: token limits](https://aistudio.google.com/docs/thinking#token-limits). Thus comparing just 163 answer tokens with 4,096 would be misleading.

**Confirmed versus unknown:** sent cap and shared budget semantics are confirmed; limit exhaustion is strongly indicated, but the precise historical incompletion cause and four-token difference remain unconfirmed. The model's acknowledged/effective server-side limit and a specific provider reason were not retained. The [Interactions API reference](https://aistudio.google.com/api-reference/interactions-api) describes incomplete using max-token exhaustion as an example, not a unique reason enum. The long-decode status table discusses newer Gemini 4/background behavior; it is not used to assert an exclusive cause for this synchronous Gemini 3.5 run. Existing diagnostics only establish incomplete, text present, no tool calls and finish_reason=null. No raw response is available to recover more information.

**Documented reason capture:** checked the current official Interactions reference for incomplete_details, incomplete_reason, status_details and finish_reason; none is documented there. It documents errors[].code and errors[].message as platform faults, with arbitrary URI/text values, rather than a dedicated incomplete-reason field. The existing top-level/model_output finish_reason extractor is compatibility handling, not a guaranteed documented Interactions field. Its null value cannot establish why generation stopped. No guessed field or inferred MAX_TOKENS reason was added.

Minimal opt-in metadata addition: has_provider_errors, default null for backward compatibility. Only the documented errors array's presence is retained: empty=false, nonempty=true, absent/malformed=null. Error codes/messages are not copied or parsed for a cause. This can distinguish a future empty error list from recorded platform faults without logging arbitrary values. The historical run lacks this field and was not retroactively updated. Diagnostics remain off by default and existing strict incomplete rejection is unchanged.

**Conditional workflow change:** no output-size, prompt, thinking-level, token-limit, citation/schema or grounding change was made because this case's specific output-limit cause is not conclusively established. The user conditioned that change on confirmation. Incomplete responses remain rejected even when their text happens to contain a complete valid typed Draft with the required evidence references.

Exact offline checks:

```powershell
.venv/Scripts/python.exe project/smoke_models.py AdapterDiagnosticsTests
```

Exit 0: **3 tests passed in 0.002s**. Existing parser categories and finish-redaction/boundaries still pass. New fixtures cover missing/empty/nonempty/malformed errors arrays, preserve incomplete status without inventing a finish reason, prove arbitrary error URI/message and synthetic credential markers stay out of diagnostics, and verify opt-in/off behavior.

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_workflow_limit_and_direct_incomplete_status Tests.test_opt_in_provider_rejection_metadata Tests.test_workflow_supported_risk Tests.test_workflow_unsupported_risk Tests.test_workflow_insufficient_evidence_requires_uncertainty
```

Exit 0: **5 tests passed in 1.072s**. New mocked workflow final transport observes the unchanged 4096/medium/none settings, returns literal provider status incomplete, exact historical usage and an empty errors array, and confirms unsupported_status with no invented reason. Even complete typed fixture text cannot override incomplete. Exactly one mocked final transport attempt occurs; security is retained, workflow is rejected, and total reservations remain four model/two tool attempts. Safe metadata persists through the existing runner; supported risk, unsupported risk and missing-information requirements remain strict. HTTP/provider tripwires or mocked transport cover these checks; Python 3.13 virtual environment reused.

Read-only audit of runtime/investigations/live.sqlite3 and saved result/provenance exited 0: historical provider attempts remain four and the original five-field diagnostic is untouched. Historical runner, investigator contracts/grounding, Proposal and implementation plan hashes match the saved pre-run provenance. No budget, result or prior record was rewritten.

Changed in this follow-up: models/contracts.py, models/gemini.py (one safe metadata field), project/smoke_models.py, project/smoke_investigators.py, README.md, docs/CONTRACTS.md and this log. No generation or investigator implementation change. Block 13 remains NOT live-verified. No provider request, retry, response repair or later-block work; leave changes uncommitted.

## Block 13 - single workflow-final headroom experiment (2026-11-29)

User authorized one variable change and exactly one bounded live case: workflow final max_output_tokens 4096 -> 6144, with diagnostics enabled and no retry/Block 14. Read this log and CODEX_WORKFLOW.md; inspected the current working tree and reused all existing changes. No prompt, evidence fact, schema, grounding rule, model ID, thinking setting, normal token default, attempt limit or deadline was changed.

Added test-only CLI option --test-workflow-final-output-tokens 6144, accepting only that experimental value. It affects only the workflow's SECOND model request (fourth provider attempt if reached). Default remains 4096. Security read/final and workflow read requests all keep 4096. The selected override is stored in the run metadata. Runtime still gates every call through the existing shared Ledger, bounded requests, cancellation and deadline checks.

**Budget preflight:** local configuration remains model gemini-3.5-flash-lite, 4 provider attempts / 2 read tools, 30-second request timeout and 180-second case deadline. The shared case budget has no aggregate token-count ceiling; its limits are attempts and elapsed time. Therefore 6144 is not excluded by the configured budget. It cannot guarantee provider completion within 30 seconds; the existing timeout still stops overdue work. No limit/deadline was raised or reservation refunded. No configuration secret was printed.

### Offline verification before the live run

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_workflow_final_headroom_override Tests.test_workflow_limit_and_direct_incomplete_status Tests.test_shared_budget_failure_retains_partial_progress Tests.test_deadline_cancellation_and_same_model Tests.test_workflow_unsupported_risk
```

Exit 0: **5 tests passed in 1.421s**. The new test compares all four full outgoing offline request objects from default and experimental runs against the same shared record: exactly one differing value, final workflow generation_config.max_output_tokens=6144. Effective cap vectors are [4096,4096,4096,4096] and [4096,4096,4096,6144]. Prompts, evidence/tool history, model, response format, thinking settings and schemas match exactly. Offline typed findings still pass grounding and include POST lab.process risk. Invalid override values reject before model calls. Existing tests preserve incomplete rejection, attempt exhaustion, deadlines/cancellation, same-model enforcement and unsupported-risk rejection. All tests use offline adapters/mocked transport with network/provider tripwires; Python 3.13 environment reused.

### Exactly one live case

Prepared explicit synthetic verification case **e5de7dda-fb54-488a-927d-37237ec7f47a**, from source case **52d40483-8247-44d3-83c3-5bb94638157c** in data/investigation/case.json. Same 27 observable facts, revisions and capture time; case/evidence UUIDs are fresh verification identifiers. Prior cases/counters/deadlines remain intact. Ignored case/provenance paths: runtime/investigations/block13-headroom-6144-20261129-case.json and -source.json. Pre-run protected source/Proposal/plan hashes were saved and verified unchanged after the run.

Executed this exact command ONCE:

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-headroom-6144-20261129-case.json --allow-provider-call --risk-diagnostics --test-workflow-final-output-tokens 6144 --config runtime/config/investigation-model.json > runtime/investigations/block13-headroom-6144-20261129-output.json
```

**Exit 1, FAILED: unsupported_supported_claim at SECURITY.** Run **7a28b3e1-5b2f-4822-bbd2-377693c0583a**. Sequential fail-closed behavior prevented workflow from starting. No repeated case or additional live request followed.

| Investigator | Ran / evidence read | Typed schema | Grounding | Outcome |
| --- | --- | --- | --- | --- |
| Security | Yes | Draft parsed successfully | FAILED: unsupported_supported_claim | No accepted finding |
| Workflow | No | Not reached | Not reached | No dispatch-risk finding; 6144 live request NOT SENT |

The security validator rejects this code when a supported claim does not exactly match the cited retrieved fact, or attempts to establish a supported operational fact from a document. The rejected security draft is not retained, and existing risk diagnostics cover workflow proposals, so its precise claim/citation cannot be recovered. No raw payload was logged and no assertion was weakened to continue. No provider-output parsing rejection occurred: both model responses were parsed by the adapter.

**Effective caps:** security read and final requests both used 4096. The workflow-final experiment was selected as 6144 in run metadata but never applied to a live request because workflow was not reached. The experiment therefore does NOT establish whether extra headroom solves the prior incomplete response.

**Exactly 2 provider attempts and 1 local evidence read.** Both attempts used gemini-3.5-flash-lite:

| Attempt | Provider status | Input | Output | Thought | Total | Duration ms |
| --- | --- | --- | --- | --- | --- | --- |
| Security read request | requires_action, inferred from successful parsed tool call | 3,094 | 56 | 62 | 3,212 | 1194.211 |
| Security finding | completed, inferred from successful parsed final text/Draft | 5,357 | 1,005 | 1,973 | 8,335 | 6511.497 |

Successful provider statuses above follow the strict adapter status/call consistency invariant; they are not separately retained raw status fields. No final workflow provider status or usage exists. Aggregate reported tokens: input **8,451**, output **1,061**, thought **2,035**, total **11,547**. **Cost unknown (null).** No retry/budget reset or estimate of billing.

Saved ignored artifacts: block13-headroom-6144-20261129-output.json, -result.json, -case.json, -source.json, latest-live.json and immutable live.sqlite3 records. Scans over the three result/output artifacts for the configured key and auth-header markers passed without exposing values. Protected source, Proposal and plan hash checks passed. No raw responses/prompts/evidence bodies were added to diagnostics.

**Block 13 remains NOT live-verified.** The required pair did not pass; workflow headroom remains untested live due to the earlier security rejection. Stopped after exactly one case. No further live calls, Block 12 live rerun, post-failure source fix, prompt revision, dashboard/agent expansion or Block 14 work.

Changed this task: investigation/runner.py and infra/investigate.py for the opt-in override, project/smoke_investigators.py for the focused check, README.md and this log. Normal behavior and all existing user changes preserved; changes remain uncommitted.

## Block 13 - security rejection diagnosis and workflow-only preparation (2026-11-29)

No provider calls authorized or made. Read BUILD_PROGRESS.md and CODEX_WORKFLOW.md; inspected the existing branch/worktree, runner, grounding, store and CLI. Preserved user changes and Proposal.docx. No prompts, evidence fixtures, model configuration, schema/grounding rules or case budgets were relaxed. Stop before live or Block 14.

### unsupported_supported_claim diagnosis

Read immutable outcomes for run 7a28b3e1-5b2f-4822-bbd2-377693c0583a / case e5de7dda-fb54-488a-927d-37237ec7f47a with SQLite mode=ro. Only security/tool and security/error exist. The latter contains code=unsupported_supported_claim; the rejected security Draft/text/citations were not retained. Exact historical cause is UNKNOWN. This code can mean a supported fact differs from its cited retrieved fact or a document is being used as a supported operational fact. No evidence demonstrates a false rejection, so grounding was not changed.

Reproduced the same path offline against the failed run's actual case and saved read's retrieved_evidence_ids: an exact quoted fixture passed as supported; changing its decision from deny to allow while keeping supported certainty rejected with unsupported_supported_claim. Offline fixture citation 6800f2a6-0f54-5338-826d-c86b2d04a625. This is a constructed negative fixture, NOT the lost live claim. Read-only reconstruction exited 0. Existing focused tests also demonstrate explicit uncertain treatment requires missing information and document text cannot establish supported operational facts. No adapter/grounding acceptance defect was demonstrated or fixed.

### Exact-case accepted finding and revalidation

There is NO accepted security finding for the latest failed headroom case e5de7dda-fb54-488a-927d-37237ec7f47a. It cannot silently borrow a different case's finding.

A suitable earlier recorded shared-integration case DOES have an accepted finding: source run **1ad03100-3aba-4cc5-bca1-f1a3f5ca088c**, exact case **3748e1c2-a3a0-46b9-8206-cd609abedfee**, finding **f10bbbcf-4abe-4f51-8e9f-bb1070dd9049**, evidence hash **90c2ebcc0594d736c7b06398bc8721839f36f07a9977fcd4886d610d158b4b93**. Case file runtime/investigations/block13-provider-diagnostics-20261129-case.json. Revalidated that retained Outcome read-only against its SAME case, evidence revision/hash, original security tool read and current strict grounding. Result: **revalidated**, citing c201b168-64b6-5aef-a47d-bae3ab29688b and c49679eb-68ed-5e39-b204-0ea70d65fa7a. No finding was remapped to a new case, accepted by assertion or sent to a provider.

Added opt-in --workflow-only-from-run RUN_UUID. investigation/reuse.py requires exactly one immutable security read/finding, exact case/revisions/evidence hash, matching model and offline/live mode, and only evidence IDs allowed to security and actually retrieved. It rebuilds the typed Draft/messages and re-runs validate_finding, also comparing context, canonical summary/status and citation union. Failure is security_finding_revalidation_failed before any call. The runner records security_revalidated provenance, then invokes only workflow; no copied security proposal is presented as a fresh model result. The existing workflow prompt/evidence are unchanged. Normal paired execution remains default.

### Prepared diagnostic command - BLOCKED by existing case limits

Exact opt-in command prepared, NOT executed (no provider calls authorized):

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-provider-diagnostics-20261129-case.json --workflow-only-from-run 1ad03100-3aba-4cc5-bca1-f1a3f5ca088c --allow-provider-call --risk-diagnostics --test-workflow-final-output-tokens 6144 --config runtime/config/investigation-model.json
```

The selected accepted case's existing budget is **4 model / 2 tool attempts already consumed**, and its deadline is expired. Read-only Ledger.remaining check returned **case_deadline_exhausted**. Counters remain (4,2). The prepared path preserves the same Ledger, limits, timeout/cancellation and case identity; therefore it will refuse before provider access. No new budget/store was created for that case and no deadline was reset. A new authorized diagnostic-budget design would be a separate decision; this task does not bypass existing limits. The accepted-source check itself passes; existing limits are the blocker to a live continuation. The latest headroom case separately lacks an accepted security finding.

### Exact offline checks

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_unsupported_claim_rejected_or_explicitly_uncertain Tests.test_untrusted_document_no_authority_or_evaluator_answers Tests.test_workflow_only_revalidates_and_scopes_override Tests.test_workflow_only_rejects_wrong_case_or_unsupported_security Tests.test_workflow_only_preserves_existing_case_limits Tests.test_workflow_final_headroom_override
```

Exit 0: **6 tests passed in 1.777s**. Fixtures use temporary local stores with a genuine offline security checkpoint consuming two model calls/one tool before workflow continuation. Only workflow's two requests run afterward: read cap 4096 and final cap 6144, aggregate case totals remain four model/two tools. The paired override comparison still proves all full outgoing payloads match except that cap. Wrong case, missing source, model/mode mismatch and a forged accepted record containing an unsupported claim reject during revalidation. Expired/cancelled cases stop before any model request; exhausted model/tool budgets prevent the corresponding operation. Original outcomes remain unchanged. All HTTP/provider paths are mocked or blocked; fixture-only deadline/counter changes never affect the live store.

```powershell
.venv/Scripts/python.exe infra/investigate.py --help
```

Exit 0; opt-in workflow-only and test-cap options are exposed. Read-only retained-case revalidation and failed-case negative reconstruction both exited 0. No Gemini key was loaded and no provider adapter was invoked against a network endpoint during this task.

Changed: new investigation/reuse.py; investigation/runner.py; infra/investigate.py; project/smoke_investigators.py; README.md; docs/CONTRACTS.md and this log. Grounding unchanged. Block 13 still NOT live-verified; the workflow-only path is offline-verified and its retained-case live command is blocked by existing limits. No live calls, retries, approval/demo execution or Block 14. Leave changes uncommitted.

## Block 13 - last authorized isolated workflow check (2026-11-29)

User accepted the proposed final check: revalidate previously accepted security, create a separate explicitly authorized small diagnostic budget while preserving old records, and run workflow once with final cap 6144. Read build progress/workflow instructions and current code. No prompt, evidence, model, thinking setting, schema or grounding rule changed. No Block 12 rerun or Block 14 work.

Implemented explicit --diagnostic-attempt UUID, requiring workflow-only source, sanitized diagnostics and the 6144 override. DiagnosticStore revalidates the source finding before binding a separate two-model/one-read budget to the unchanged source case/run/evidence/model/mode. A new immutable-binding table investigation_diagnostic_budgets records the grant and an atomic single-use claim. It reuses Ledger counters/timeouts/metrics under the diagnostic UUID. Tool/evidence identity remains the original case. Original budget, deadline and outcomes are not reset. Source cancellation remains enforced; request timeout cannot exceed 30s, diagnostic deadline cannot exceed 180s. A spent attempt cannot be repeated under the same UUID. Ordinary paired/workflow-only behavior remains unchanged.

Offline command BEFORE any live call:

```powershell
.venv/Scripts/python.exe project/smoke_investigators.py Tests.test_explicit_single_use_diagnostic_budget Tests.test_workflow_only_rejects_wrong_case_or_unsupported_security Tests.test_workflow_only_preserves_existing_case_limits Tests.test_workflow_final_headroom_override Tests.test_workflow_unsupported_risk
```

Exit 0: **5 tests passed in 2.940s**. Verified separate diagnostic succeeds against a fixture's spent/expired source without altering that source row, but only spends two new model attempts/one read. Request caps are 4096/6144; prompts, history and schemas remain covered by the override comparison. Reuse of the diagnostic UUID, counter/limit reset, extra model/tool calls, expired diagnostic deadline and source cancellation reject. Same-case/model/mode grounding revalidation and unsupported-risk rejection remain strict. All checks are offline, with provider/HTTP tripwires or mocked adapters.

### One live attempt, no retry

Source case **3748e1c2-a3a0-46b9-8206-cd609abedfee**, source run **1ad03100-3aba-4cc5-bca1-f1a3f5ca088c**, accepted security finding **f10bbbcf-4abe-4f51-8e9f-bb1070dd9049**. Exact same recorded case/evidence was used; no new evidence UUIDs or remapping. Separate diagnostic UUID **8875f60c-2c74-4b8a-90ee-358dca077b3a**. Existing configuration stays gemini-3.5-flash-lite, source limits 4 model/2 tools, request 30s/case 180s; the explicitly selected diagnostic derives only 2 model/1 tool while retaining those timeouts. Preflight saved source budget/outcome and protected-file hashes under runtime/investigations/block13-last-workflow-check-20261129-source.json.

Executed exactly ONCE:

```powershell
.venv/Scripts/python.exe infra/investigate.py --mode live --case-file runtime/investigations/block13-provider-diagnostics-20261129-case.json --workflow-only-from-run 1ad03100-3aba-4cc5-bca1-f1a3f5ca088c --diagnostic-attempt 8875f60c-2c74-4b8a-90ee-358dca077b3a --allow-provider-call --risk-diagnostics --test-workflow-final-output-tokens 6144 --config runtime/config/investigation-model.json > runtime/investigations/block13-last-workflow-check-20261129-output.json
```

**Exit 1, FAILED: provider_http_503.** Run **fe980761-5606-450f-ad5b-0b31b8fbc804**. This is an HTTP service failure on the FINAL workflow request, before a response body/Draft could be parsed. No retry, new attempt UUID or provider request followed.

| Component | Observed outcome |
| --- | --- |
| Security | Existing accepted finding revalidated against its exact case, scoped read and strict grounding; no new security model request |
| Workflow read | Provider tool request parsed; evidence tool completed |
| Workflow final | Effective max_output_tokens=6144, medium thinking, summaries none; provider returned HTTP 503 |
| Workflow schema / grounding / dispatch-risk finding | Not reached; no accepted workflow finding |

Security_revalidated retains source finding/case/evidence hash 90c2ebcc0594d736c7b06398bc8721839f36f07a9977fcd4886d610d158b4b93 and citations c201b168-64b6-5aef-a47d-bae3ab29688b / c49679eb-68ed-5e39-b204-0ea70d65fa7a. Workflow evidence read is saved. The HTTP status is exactly 503; there is no provider interaction status, finish reason or text/tool presence to report for that failed HTTP response because error bodies are suppressed. No claim about incompletion, truncation or grounding can be made for this request.

**Exactly 2 provider attempts and 1 local evidence read**, all within the separately authorized diagnostic budget:

| Attempt | Effective cap | Outcome | Input | Output | Thought | Total | Duration ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Workflow read request | 4096 | returned; requires_action inferred from parsed tool call | 3,175 | 56 | 221 | 3,452 | 4195.861 |
| Workflow final | 6144 | provider_http_503 | unknown | unknown | unknown | unknown | 3933.427 |

Aggregate usage is unknown because the failed request returned no usage; the first request's known 3,452 tokens remain recorded individually. Cost unknown (null). No tokens/cost were invented and no failed attempt was refunded.

Saved ignored artifacts: runtime/investigations/block13-last-workflow-check-20261129-output.json, -result.json, -source.json and latest-live.json. Immutable outcomes/metrics and the consumed diagnostic binding remain in live.sqlite3. Actual-key/header scans across all three result/output artifacts passed without exposing values. Original source case budget row remains byte-equivalent with counters (4,2); original source outcomes hash is unchanged. Protected runner/contracts/grounding/reuse/adapter/Proposal/plan hashes match the preflight provenance. No raw provider error body or credentials were saved.

**Block 13 remains NOT live-verified.** The isolated diagnostic reached the larger-cap request, but a provider HTTP 503 prevented testing completion, schema, grounding or the dispatch-risk finding. The outcome does not demonstrate that 6144 succeeds or fails to solve the previous incomplete status. Stopped after the single authorized attempt, with no further live calls or Block 14 work.

Changed: new investigation/diagnostic.py, infra/investigate.py, project/smoke_investigators.py, README.md, docs/CONTRACTS.md and this log. Normal defaults, strict validation, source history and user changes preserved. Leave changes uncommitted.

## Block 14 - offline response planner and verification agent (2026-11-29)

**Scope: Block 14 offline only. Block 13 live verification is PENDING.** Its historical security/workflow failures and final provider HTTP 503 remain recorded above; nothing here upgrades them to a live pass. Read CODEX_WORKFLOW.md, architecture/contracts, Block 14 plan and build history; inspected branch feat/block-01-foundation and the existing working tree. All earlier uncommitted work and Proposal.docx preserved. No API key loaded, provider request, Docker/hospital call, approval/demo execution, LangGraph, dashboard, evaluation campaign or Block 15 work.

### Implemented

Added planning/contracts.py, runtime.py, offline.py and package initializer. Two distinct role invocations reuse the existing Block 12 adapter/Runtime/Ledger interface. Planner receives revalidated Block 13 offline findings, public typed evidence, a snapshot reference and any previous measured objections; it has no tools. Verification agent has only test_candidate_plan, bound in Python to the exact persisted validated proposal/hash/revision and candidate backend. No model argument can choose demo, replace mandatory checks, approve, modify priorities/clinical values or call shell/HTTP directly.

Moved ManualPlan unchanged from infra/validation.py into the shared broker/contracts.py and imported/re-exported it from validation. Existing operator callers keep the same API/hash/validation behavior. Plans reuse the real BrokerAction union and enforce candidate target, ordered action IDs, fixed scopes, supported preconditions and portable plan hash. New proposal checks require actual retrieved evidence references, source/case/policy/snapshot context, security support for an implicated restriction, exact pending order/message/sequence for replay, nonempty expected effects/uncertainty and a bounded retain-restrictions/operator-escalation recovery path.

Input validation rechecks BOTH investigator findings against their actual saved read IDs, role scopes, exact facts and case/evidence hashes before planning. The offline adapter uses a deterministic test factory, explicitly labelled offline-response-agents-test; its programmatic response template is test implementation, never supplied as an answer in model context. Private candidate fixture settings are kept outside model context. Logs/tool output are designated untrusted in role instructions.

Verifier delegates candidate preparation/execution/measurement through one trusted backend. The stack bridge calls the existing validation.test operation (which already uses candidate preparation, broker execution and mandatory independent workflow checks); this wiring was MOCK-TESTED ONLY. The offline backend uses actual broker.projected/differences/destination functions against fresh simulated candidate state, plus the existing fixed MANDATORY registry and certifiable gate. Auth/workflow/result observations are explicitly simulated fixtures, not real HTTP/FHIR read-backs. All 15 checks are required; omitted checks become unchecked, failed/unchecked/inconclusive checks produce typed objections, and the model cannot override their verdict. Offline passes issue NO Certificate/approval.

Typed objections bind check, observation evidence UUID, expected/observed status, fixed reason and exact plan hash/revision. They are persisted BEFORE model interpretation. An explicit second plan must retain the plan ID, reference the previous exact hash and cite all objections; the offline planner uses measured continuity objections when selecting recovery actions. At most one revision is allowed. A valid first plan stops immediately, unavailable replacement escalates with partial progress, and a failed second revision requires operator review without removing restrictions or editing clinical data. No automatic plan/retry graph exists.

Existing append-only outcome tables persist normalized accepted plan, measurement, objections and attempt records, with case/evidence/proposal bindings. Existing shared reservations/deadlines/cancellation apply: the offline example permits 10 model attempts/4 tools across the two investigators plus up to two planner/verifier attempts, request timeout 30s and case deadline 180s. Normal first-attempt totals are 7 offline model invocations/3 tools. Unknown token usage/cost stay null. No dependency or checkpoint store added.

### Exact checks and observed results

First implementation check:

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py
```

Initial exit 1: 7 tests, 4 errors (2.727s). Offline planner duplicated every finding citation on every action, exceeding the existing ModelReply text bound and raising invalid_provider_output. Fixed ONLY the fixture output size by using relevant citations per action: security evidence for restriction, inventory/observed dependency for replacement operations, exact pending-work evidence for replay, with the union in Plan.evidence_ids. Kept every evidence check and the 8,000-character adapter bound unchanged.

Reran directly affected checks:

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py Tests.test_valid_first_attempt_passes_without_forced_revision Tests.test_failed_check_objections_consumed_by_explicit_revision Tests.test_replacement_unavailable_escalates_and_stops_actions Tests.test_verifier_cannot_override_failed_or_omitted_mandatory_check
```

Exit 0: 4 tests passed in 2.218s. Added exact persisted-proposal provenance checks and durable pre-interpretation objections, then ran the focused suite:

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py
```

Exit 0: **8 tests passed in 3.961s**. Confirmed:

- A valid eight-action plan passes on attempt/revision 1, all 15 mandatory simulated checks pass, zero objections, no certificate, one backend call. No forced failure or revision.
- Unknown action, demo target, excessive route scope and unsupported recovery reject. Missing preconditions, invented citations and unvalidated planner output cannot reach candidate testing.
- A controlled restriction-only proposal contains the implicated identity but breaks required delivery. Failed continuity checks produce typed objections with the actual check evidence IDs and plan bindings. Explicit revision 2 references all objections, adds the recovery connector/scope/retry/replay actions, starts from a fresh simulated baseline and passes. Totals reach the configured 10 model/4 tool reservations.
- An omitted integrity.stale check becomes unchecked and prevents passing. A forged verifier passed conclusion over an incorrect-result fixture is rejected with verifier_cannot_override_mandatory_checks.
- An unavailable replacement leaves the first restriction successful, the next activation failed, later actions unexecuted, and status escalated. Partial progress remains in the simulated journal.
- Planner has no tools; verifier cannot approve, execute demo, run shell, change priority or set clinical results. It cannot supply a mandatory_checks override. Modified investigator evidence hash rejects input revalidation.
- The trusted stack bridge passes the typed ManualPlan into the existing validation.test API and strips certificate authority from agent-visible measurements; the shared class export identity is unchanged. This is a mock boundary check, not a real stack run.
- Model budget exhaustion rejects another model call before backend access.

Additional bounded-recovery/persistence check:

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py Tests.test_failed_revision_escalates_with_durable_objections
```

Exit 0: **1 test passed in 0.644s**. Repeated simulated result-integrity failure after revision 2 escalates; a third proposal is refused; both structured objection sets survive reopening SQLite. All **9 distinct final offline test cases passed** across the final two commands. Tests block network, provider _post and subprocess/Docker paths; all model calls use labelled offline adapters. Python tested: **3.13.7**, existing .venv/dependencies unchanged.

### One offline command demonstration

```powershell
.venv/Scripts/python.exe infra/response_agents.py --mode offline > runtime/planning/block14-cli-output.json
```

Exit 0. Fresh synthetic verification case **dba43a64-75ec-4824-bc3e-0aa0778898e0** copied the recorded public case facts without modifying source data. Both Block 13 offline investigators ran and their findings revalidated before planning. Result mode offline-simulation, status passed, attempts 1, plan revision 1 with **8 actions**, **15/15 simulated checks passed**, zero objections, certificate null. Shared counts: **7 offline model invocations / 3 tools**; model IDs offline-investigators-test and offline-response-agents-test, token usage/cost unknown. Actual provider attempts: ZERO.

Artifacts: ignored runtime/planning/latest-offline.json, block14-cli-output.json and offline.sqlite3. SQLite inspection found one planner/plan row plus verifier/measurement, objections and attempt rows. CLI accepts only --mode offline; it has no API-key/config/live flag and registers only OfflineCandidate. Existing live stores/counters and approval records were not touched.

### Status and limits

Block 14 offline implementation/checks complete. **Block 13 live verification remains PENDING**, and Block 14 provider behavior plus actual candidate HTTP/FHIR execution remain unverified. An offline pass is not a live certificate or approval. No live command is offered/enabled by this offline-only CLI; real testing would require a separately authorized task. Existing operator review/approve/reject/demo execution controls are unchanged.

Changed/new files: project/carecontinuity/planning/{__init__,contracts,runtime,offline}.py; infra/response_agents.py; project/smoke_response_agents.py; shared broker/contracts.py and infra/validation.py for the same ManualPlan contract; README.md, docs/ARCHITECTURE.md, docs/CONTRACTS.md and this log. No Block 13 prompt/validator changes and no new dependency. Proposal/plan SHA256 remain FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C. Leave all changes uncommitted; stop before Block 15.

## Block 15 - real candidate prerequisite check and offline persistent graph (2026-11-29)

**Block 13 live verification remains PENDING.** Followed CODEX_WORKFLOW.md; read architecture/contracts, prior build results and Block 15 plan. Inspected branch feat/block-01-foundation/current changes. Preserved earlier work and Proposal.docx. No Gemini call, real approval/demo execution, dashboard, run-control API, background worker or Block 16 work.

### First: Block 14 against the real candidate - PENDING

```powershell
docker compose ps --format json
```

Docker reported: failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified. The Docker Desktop Linux engine is unavailable. Added a bounded, reproducible operator check entry point using the validated offline investigators/planner and existing StackCandidate -> validation.test boundary:

```powershell
.venv/Scripts/python.exe infra/check_planner_candidate.py
```

The initial sandboxed asyncio invocation produced no result and was interrupted; reran with Windows loopback permission. Observed report: status pending, reason docker_engine_unavailable, checks_ran=[], block13_live=pending (shell reported nonzero exit). **ZERO real candidate actions or hospital mandatory checks ran.** The script does not substitute simulated success. When available, it requires the existing authenticated operator stack/loaded synthetic scenario, projects current public evidence, captures the source snapshot, revalidates offline findings, builds one allowlisted plan and calls the existing candidate preparation/broker/mandatory verifier. It reports actual non-unchecked check names. No demo remediation is executed by this check. No concrete plan/backend integration defect could be assessed while the engine was unavailable.

Next prerequisite: start Docker Desktop's Linux engine and the existing stack (`python infra/stack.py up --no-build`), ensure a synthetic development scenario is loaded, then rerun the candidate command in a separately authorized check. Real Block 14 and graph stack-effect behavior remain pending; no unchanged Docker failure was repeatedly retried.

### Dependency setup and pinned API verification

```powershell
.venv/Scripts/python.exe -m pip index versions langgraph
.venv/Scripts/python.exe -m pip index versions langgraph-checkpoint-sqlite
.venv/Scripts/python.exe -m pip install -c project/requirements.txt langgraph==1.2.24 langgraph-checkpoint-sqlite==3.1.3
.venv/Scripts/python.exe -m pip install -r project/requirements-orchestration.txt
.venv/Scripts/python.exe -m pip check
```

All completed successfully; pip check: No broken requirements found. Tested Python 3.13.7. New host-only requirements-orchestration.txt pins LangGraph **1.2.24**, checkpoint-sqlite **3.1.3**, checkpoint **4.3.2**, aiosqlite **0.22.1** and all installed transitive extras while retaining original base pins (including Pydantic 2.14.4). The second install found all requirements already satisfied. Minimal server requirements and Compose images were not changed/rebuilt.

Inspected installed signatures for AsyncSqliteSaver.from_conn_string, StateGraph.compile and Command, then exercised async saver creation/graph invocation in tests and separate CLI processes. Used the [official Python interrupt documentation](https://docs.langchain.com/oss/python/langgraph/interrupts) and [persistence documentation](https://docs.langchain.com/oss/python/langgraph/persistence): stable thread IDs identify checkpoints, and interruption/side effects are kept in distinct nodes. Actual application approval and mutation authority remain outside graph state.

### Implemented Block 15 offline

Added orchestration/storage.py, effects.py, graph.py and package initializer; infra/graph_workflow.py, graph_stack.py and check_planner_candidate.py; project/smoke_graph.py; host requirements file and docs. Existing Block 14 planner contracts/runtime now accept an explicit server-selected three-attempt limit for graph use; their default remains two. Recovery still retains restrictions and requires operator review.

Graph path: read case -> security investigator -> workflow investigator -> planner -> candidate test/verification -> conditional revision, escalation or review -> approval interrupt -> separate approved execution -> post-checks -> terminal outcome. Investigators run sequentially into distinct typed state keys. Real Step 14 stack backend and existing approval module remain injectable trusted boundaries; offline CLI registers only labelled offline adapters/fixtures. No model context receives evaluator fixture labels/expected answers or credentials.

Stable case/run IDs bind immutable orchestration_runs and a `carecontinuity:CASE_UUID:RUN_UUID` checkpoint thread. AsyncSqliteSaver writes a separate SQLite file with synchronous durability. App records, shared budgets, operator decisions and broker journals remain in application.sqlite3. Immutable node results/accepted role-plan-attempt artifacts allow safe replay after checkpoint loss; candidate intent/result records prevent automatically repeating an uncertain candidate operation. Per-run OS file locking serializes invocations and releases on process exit. No automatic model/provider retry and no tracing export.

Shared Ledger limits: **13 model attempts / 5 tools**, three total plan attempts, **30s request / 180s absolute case deadline**. Reservations survive restart and failed calls are not refunded. Exhaustion, deadline expiry and cancellation terminate explicitly. Approval waiting does not extend/reset the deadline. Failed deterministic checks feed typed evidence-bound objections back to the planner. A third failed plan escalates without another proposal.

The offline operator fixture reuses existing ApprovalStore tables, with explicitly offline_simulation records in the offline app DB. It requires a separate trusted operator action; resume can only reference an existing approval UUID. Exact run/case/proposal/plan/evidence/measurement/world-revision bindings are rechecked before effects. Real StackEffects delegates to the existing authenticated Block 11 approved_context/check_bindings/execute path. Offline records cannot become real BoundApproval authority.

Approved offline effects commit actual bounded SQLite world-state changes and existing BrokerStore/ExecutionJournal intent/outcomes; successful state/cursor/outcome commit atomically. The receipt is authoritative if a crash happens before graph checkpointing. A repeated completed execution returns its receipt instead of reapplying actions. Post-check failure/escalation retains restrictions. Network/auth/clinical post-check observations remain labelled simulation fixtures; no real hospital proof or certificate is fabricated.

### Exact offline tests and outcomes

```powershell
.venv/Scripts/python.exe project/smoke_graph.py
```

Exit 0: **7 tests passed in 16.522s**. Covered approval pause/reopen/resume/duplicate; fake boolean and other-case approval refusal; operator rejection; stale state and changed plan refusal; failed verification -> explicit revision; three-plan escalation; shared model exhaustion across reopen; immutable run limits; persistent cancellation/deadline; crash after broker receipt before checkpoint; post-change failure with restrictions retained. Model, HTTP and Docker calls are blocked by tripwires. Actual local SQLite effects, approval/journal rows and LangGraph checkpoints are exercised.

After focused final fixes/checks (completed broker-run status stored atomically, cached real approval receipt handling, explicit tool-exhaustion and stack bridge coverage):

```powershell
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_budget_cancellation_deadline_and_binding_survive_reopen Tests.test_approval_pause_restart_resume_and_duplicate Tests.test_crash_after_commit_reconciles_without_repeating_effect Tests.test_stack_approval_bridge_reuses_authority_and_cached_receipt
```

Exit 0: **4 tests passed in 8.054s**. Tool as well as model limits stop without extra operations; restart cannot reset original limits/deadline. Mock StackEffects preserves existing server-side authorization and cached receipt behavior without running a real backend. All **8 distinct graph test cases** have passed across the full/focused commands.

```powershell
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_crash_after_commit_reconciles_without_repeating_effect
```

Exit 0: **1 test passed in 1.803s**, with the additional assertion that the completed broker run status is succeeded. Exactly eight effects and sixteen intent/outcome rows remain after process-loss simulation and recovery; none repeats.

Directly affected Block 14 suite:

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py
```

Exit 0: **9 tests passed in 4.552s**. Default two-attempt behavior, first-pass success, mandatory-check enforcement, citation/action permissions, structured objections, bounded revision and existing stack delegation remain valid. These are offline fixtures, not hospital execution. No live verification was substituted.

### Separate-process CLI demonstration

Exact commands (each starts a fresh Python process):

```powershell
.venv/Scripts/python.exe infra/graph_workflow.py start > runtime/orchestration/block15-start.json
.venv/Scripts/python.exe infra/graph_workflow.py status --run-id 28167c25-ca4e-43f5-9b6b-54a23a15f04c > runtime/orchestration/block15-status.json
.venv/Scripts/python.exe infra/graph_workflow.py offline-decide --run-id 28167c25-ca4e-43f5-9b6b-54a23a15f04c --decision approved --operator-offline > runtime/orchestration/block15-decision.json
.venv/Scripts/python.exe infra/graph_workflow.py resume --run-id 28167c25-ca4e-43f5-9b6b-54a23a15f04c --approval-id 0c84a4ea-5fb7-55cc-8f7e-adeba0d5410f > runtime/orchestration/block15-resume.json
.venv/Scripts/python.exe infra/graph_workflow.py resume --run-id 28167c25-ca4e-43f5-9b6b-54a23a15f04c --approval-id 0c84a4ea-5fb7-55cc-8f7e-adeba0d5410f > runtime/orchestration/block15-repeat.json
```

All exited 0. Stable run **28167c25-ca4e-43f5-9b6b-54a23a15f04c**, synthetic case **5cf19adf-bbe6-4d12-b64b-5ebbe532e417**, review **0f7aee2d-6c54-5c3b-bb1b-9f15d8c87721**. Start paused awaiting approval at plan attempt 1, with 7 offline model invocations/3 tools. Status reopened the same paused checkpoint. Explicit offline operator decision created the stored simulated approval; resume succeeded with all 15 labelled offline post-checks present. Repeat resume returned succeeded with counts still **7/3**, world revision still **8**, journal rows still **16**. This verifies actual cross-process checkpoint/ledger persistence and no duplicate SQLite effects, not real demo execution.

Ignored artifacts: runtime/orchestration/application.sqlite3, checkpoints.sqlite3, per-run lock files, candidate-check.json, latest-graph.json and the block15 CLI reports. App and checkpoint files are separate. Original live/investigation and approval histories were not reset or overwritten. Block 13 live stays pending in all graph reports.

### Completion and pending runtime work

Block 15 offline coordination, persistence, budgets and approval/idempotency checks implemented and verified. **Real Block 14 candidate checks and real Block 15 stack approval/execution/post-checks are PENDING because Docker's Linux engine is unavailable.** No Gemini calls. No real approval or demo mutation was attempted. No Block 16 work.

Changed/new files: orchestration/{__init__,storage,effects,graph}.py; infra/{check_planner_candidate,graph_workflow,graph_stack}.py; project/smoke_graph.py; project/requirements-orchestration.txt; planning/contracts.py, runtime.py and offline.py for opt-in three-attempt support; README.md, docs/ARCHITECTURE.md, CONTRACTS.md and this log. All prior user changes preserved and everything remains uncommitted. Proposal/plan SHA256 unchanged: FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8 / 3A36F6DEF83C6DCF055CD0AA7E3E0040552AF40B9BAD6789F18FAC3DB235D36C.

Repository checks: git diff --check passed (informational LF-to-CRLF notices only); pip check passed. Stop before Block 16.

## 2026-11-29 — Docker available: focused Block 14/15 runtime follow-up

Scope: finish the previously pending local stack checks, with offline model adapters only. Block 13 live verification remains **PENDING**. No Gemini/provider requests, image rebuilds, Block 16 work, commits, or changes to Proposal.docx.

### Startup, integration fixes, and real Block 14 result

Commands used (repository root, Windows Python 3.13.7):

```powershell
docker compose ps --format json
.venv/Scripts/python.exe infra/stack.py up --no-build
.venv/Scripts/python.exe infra/check_planner_candidate.py > runtime/orchestration/candidate-check-console.json
```

Docker Desktop's Linux engine was available. The sandbox could not open its named pipe; the same Docker operations succeeded with local runtime permission. One stack startup reused the installed images. All nine services became healthy, including both HAPI instances.

The first integration attempt exposed that the currently loaded historical scenario's order was already completed. The offline fixture therefore could not produce a finding grounded in pending work (`model_call_failed`); no new completed candidate verification was produced. Added an explicit `pending_synthetic_order_required` preflight, rather than synthesizing missing work or adopting a completed order. Restored only the scenario-owned demo fixture:

```powershell
.venv/Scripts/python.exe infra/stack.py scenario-reset --environment demo
.venv/Scripts/python.exe infra/stack.py scenario-load --environment demo --fixture dev02
```

The candidate tool executes in a worker thread. Its authenticated Controller/SQLite connection must be created on that worker, not reused from the event-loop thread. StackCandidate now accepts a controller factory with scoped cleanup; production SQLite thread checks remain enabled. The driver also binds the real snapshot instead of the simulated UUID.

A subsequent attempt reached all eight broker actions but hit `request_timeout` at 120,006 ms before the verifier completed. Its report explicitly recorded unknown check completion; it was not counted as a pass. Added a separate optional tool timeout: model requests retain their original timeout, and every tool remains bounded by the immutable shared case deadline/cancellation. Default/legacy limits serialize identically when this option is unset. Only these opt-in real-stack drivers select 30s model requests, 600s tools and a 600s case, with unchanged call limits. No existing case ledger was reset.

Fresh scenario-owned baseline for the corrected check:

```powershell
.venv/Scripts/python.exe infra/stack.py scenario-reset --environment demo > runtime/orchestration/recheck-reset.json
.venv/Scripts/python.exe infra/stack.py scenario-load --environment demo --fixture dev02 > runtime/orchestration/recheck-load.json
.venv/Scripts/python.exe infra/check_planner_candidate.py > runtime/orchestration/candidate-check-console.json
```

**Exit 0, PASSED against the real candidate.** Case `a673e82d-8000-425b-aea4-d8a3713d2cc5`, source demo revision **51**, snapshot `32782eb5-6981-4f04-abb2-c335a401afe0`, plan hash `ff593bb5f1b201fa45bfa206ee9f937f89249a94ab13ea73e6356cc5682fd4ca`, evaluation `bfc109fb-9755-4629-bb8f-b46fc458bbe7`. Independent evaluation ran 05:38:51.687979–05:47:32.511748 UTC (520.824s). Broker completed eight actions, run `43bd89a6-5ccb-5954-9ef0-adb9987c66fe`. Persisted immutable verification report/certificate: `runtime/validation/bfc109fb-9755-4629-bb8f-b46fc458bbe7.json`; concise result: `runtime/orchestration/candidate-check.json` (ignored).

All **15 mandatory checks actually ran and passed**: containment.identity, containment.credentials, containment.administration, containment.scopes; continuity.submit, continuity.delivery, continuity.report; integrity.plan, integrity.first_result, integrity.idempotent_submit, integrity.duplicate, integrity.newer_result, integrity.stale, integrity.audit, integrity.stable_evaluation. Real normal gateway requests returned 401 for missing/invalid/foreign credentials and 403 for disallowed administration/scopes. New synthetic order/report/FHIR links matched patient and order, with independently expected sequence-1 value **13.61 g/dL** and sequence-2 value **13.62 g/dL**. Duplicate submission/delivery and stale delivery preserved the expected records/counts. Audit included 93 decisions, 11 integration traces, 8 lab traces; observed write admissions and revision delta both **20**. Candidate replay also processed the pending work copied from demo. Source snapshot freshness was rechecked under the demo guard; no demo remediation was performed by this candidate check.

Focused offline regression commands (no HTTP/provider requests):

```powershell
.venv/Scripts/python.exe project/smoke_response_agents.py Tests.test_stack_controller_factory_owns_worker_sqlite_connection Tests.test_stack_bridge_calls_existing_verifier_without_authority
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_real_snapshot_reference_is_immutable
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_stack_approval_bridge_reuses_authority_and_cached_receipt
.venv/Scripts/python.exe project/smoke_models.py Tests.test_separate_tool_timeout_keeps_model_deadline_and_old_limits Tests.test_case_deadline_and_shared_cancellation
.venv/Scripts/python.exe -m pip check
```

Observed passes: 2 bridge tests (0.761s; subsequent focused invocation 0.947s), 1 real-snapshot binding test (1.421s), 1 fail-closed approval bridge test (0.140s), 2 timeout/deadline/cancellation tests (0.467s). Pip: no broken requirements. Missing/rejected stored approval errors are mapped to typed fail-closed graph errors, without accepting a graph boolean as approval authority.

### Graph runtime bridge and demonstrated approval timing defect

Added `infra/check_graph_stack.py prepare|resume`: explicitly offline models with real candidate preparation, broker, deterministic checks and existing Block 11 operator approval/receipt authority. It persists real source snapshot IDs and backend labels in immutable run bindings, and separate real-stack graph/app SQLite files. Prepare does not approve. Resume accepts only an existing stored approval UUID; the ignored report includes the review diff and verification evidence. Existing real receipts remain authoritative after checkpoint loss.

Inspection against the plan's Initial operational limits exposed an existing Block 15 defect: implementation charged operator waiting against the planning deadline, contrary to the instruction that approval wait is excluded and resume establishes a measured execution phase. Reproduced offline, before the fix:

```powershell
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_approval_wait_excluded_without_resetting_case_counts
```

Exit 1: after simulated operator waiting, actual status budget_exhausted instead of awaiting_approval; no action executed. Fixed with immutable approval_wait/execution_phase results. Planning must finish review on time; an authenticated, correctly bound approval establishes one execution deadline using the recorded duration. Invalid references do not create a phase. Restarts/repeats cannot renew it, reset model/tool counts, replace limits, or clear cancellation. The original model ledger/deadline is unchanged. Updated the older deadline test to expire planning before review, rather than count human waiting as planning. The first focused fix exposed the offline effects loop still consulting the planning deadline; changed that loop to consult the persisted run phase too.

```powershell
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_approval_wait_excluded_without_resetting_case_counts
.venv/Scripts/python.exe project/smoke_graph.py
```

Corrected focused test: exit 0, 1 passed in 1.770s, including unknown approval refusal, unchanged counters/original ledger deadline, valid resume after simulated wait, and fixed execution expiry that cannot renew. Full graph suite: exit 0, **10 passed in 22.152s**, including restart/idempotency, cancellation/budgets, stale/rejected/mismatched approval, bounded revision, post-check escalation and crash reconciliation.

Added an optional trusted before-action guard through StackEffects -> existing approval.execute -> broker.execute_sequence. It checks cancellation/remaining execution time before each new real broker action; it grants no permission and leaves existing operator CLI defaults unchanged. Focused follow-up:

```powershell
.venv/Scripts/python.exe project/smoke_graph.py Tests.test_stack_approval_bridge_reuses_authority_and_cached_receipt
```

Exit 0, 1 passed in 0.182s. Actual broker loop invoked with an exhausted guard refused before any setter/remote call; existing authority/cached-receipt checks still passed. No credentials or provider calls were involved.

### Actual Block 15 stack-bound graph check and remaining runtime limit

```powershell
.venv/Scripts/python.exe infra/check_graph_stack.py prepare > runtime/orchestration/stack-graph-prepare-console.json
```

Exit 0: run `c05cf427-233b-429d-9f9d-37e565b5dec1`, same explicit source case `a673e82d-8000-425b-aea4-d8a3713d2cc5`, first plan attempt, 7 **offline adapter** model invocations and 3 tools (ZERO provider requests). Real plan hash `dc4974992daf58f1dbd8760ce64e580fc00564ce552b73241560d93c400540a5`. Candidate broker completed all eight actions and independent evaluation `286e453b-d4a9-4f6b-8217-f98f399471fa` passed all 15 mandatory checks with a real certificate, finishing at **05:58:10.580368 UTC**. Graph persisted its accepted findings, plan and measured result to the separate app DB/checkpointer, created real operator review `46445e95-6b71-4373-bbfc-c850b56feb3b`, and paused without executing demo. Eight exact plan differences were present in review. Historical paused report retained in `runtime/orchestration/stack-graph-paused.json`.

**Timing limitation:** this process loaded the pre-fix graph module before the approval timing fix was written. Its review completed after its original 600s planning deadline (**05:58:58.051190 UTC**); the review's created_at is **05:59:05.419452 UTC**, and its guarded completion was later. Although candidate verification passed before the deadline, the complete guarded review did not fit. The updated implementation refuses to open an approval-wait/execution phase after an expired planning deadline. No budget was extended/reset and no real approval was issued.

Focused safe resume/reopen check, with an intentionally nonexistent approval UUID:

```powershell
.venv/Scripts/python.exe infra/check_graph_stack.py resume --run-id c05cf427-233b-429d-9f9d-37e565b5dec1 --approval-id 00000000-0000-4000-8000-000000000001 > runtime/orchestration/stack-graph-expired-resume-console.json
```

Exit 1: **budget_exhausted / case_deadline_exhausted**, execution=null, post_checks=null. It did not invoke approval execution or run a demo action. Persisted demo environment revision remains **51**; candidate is **86**. Original source freshness and baseline equivalence were checked during the real review. Shared graph counts remain 7/3. The expired run is terminal and must not be renewed or approved as a way around its deadline.

Completion distinction: **Block 14 real isolated-candidate verification is now PASSED.** The graph's real candidate preparation/action/verification and durable review pause were exercised successfully, and expired resume failed closed. **Real graph-approved demo execution/post-checks and duplicate real execution remain PENDING**, not passed: they require a fresh run whose complete review fits its recorded planning limit. On this machine the 600s local driver limit was insufficient for candidate plus the repeated guarded source/candidate read-backs in review. The next focused work is reducing that trusted review overhead or explicitly configuring a larger bounded local-stack planning allowance for a fresh synthetic case; do not reuse or reset this expired case. Existing offline approval/resume/idempotency tests passed, but are not substituted for pending real demo checks. No further scenario reset, stack restart, approval, or runtime rerun was performed after this result.

Changed by this follow-up: scoped worker Controller factory in planning/offline.py; optional tool timeout and backwards-compatible limit serialization in models/config.py, runtime.py, ledger.py and investigation/diagnostic.py; real snapshot binding and approval/execution-phase timing in orchestration/storage.py, graph.py, effects.py; infra/check_planner_candidate.py, new check_graph_stack.py and graph_stack.py; optional before-action budget hook in existing infra/approval.py and broker.py; focused smoke tests and README/ARCHITECTURE/CONTRACTS/this log. Existing changes remain uncommitted. `git diff --check` passed (LF/CRLF notices only); `pip check` passed. Proposal.docx SHA256 remains FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8. Stack left running, volumes retained. Block 13 live verification remains **PENDING**; no Gemini calls and no Block 16 work.

## 2026-11-29 — Block 15 fresh real-stack run, offline models, human approval required

User authorized one fresh synthetic run with the existing deadlines/budgets, and explicitly requires human approval before using the authenticated operator approval/resume flow. No approval is inferred from the request to prepare. If the review deadline is missed, stop; no budget extension, replacement case, or retry.

Inspected working tree/branch (feat/block-01-foundation), CODEX_WORKFLOW, architecture, Block 15 plan, current bridge/phase code and prior results. Nine running Compose services healthy; reused the running stack and images without startup/rebuild. No Gemini/provider calls. Archived expired run c05cf427-233b-429d-9f9d-37e565b5dec1's terminal report as runtime/orchestration/c05cf427-233b-429d-9f9d-37e565b5dec1-expired-report.json. Its immutable app run/results and ledger fingerprint was recorded as 8b3ec8bcb2c69073048a1e87f89d47c1d223cbe6a1ad48351d461162b2e1667f in the corresponding -preservation.json; the original checkpoint/history and BUILD_PROGRESS outcome remain present.

Exact setup and run commands (Windows Python 3.13.7, repository root):

```powershell
docker compose ps --format '{{.Service}} {{.Health}}'
.venv/Scripts/python.exe infra/stack.py scenario-reset --environment demo > runtime/orchestration/block15-fresh-reset.json
.venv/Scripts/python.exe infra/stack.py scenario-load --environment demo --fixture dev02 > runtime/orchestration/block15-fresh-load.json
.venv/Scripts/python.exe infra/check_graph_stack.py prepare --run-id 4f5b70e0-8035-41fd-b9c2-a6018b6b46b4 > runtime/orchestration/4f5b70e0-8035-41fd-b9c2-a6018b6b46b4-prepare-console.json
```

Reset/load exited 0, touching only the selected scenario-owned baseline. Fresh source case **34896ce6-2fdb-483e-990b-b3a585968fe2**, demo revision **54**. Graph limits, recorded immutably: 13 model attempts / 5 tools, 30s model request, 600s tool and 600s planning/case limit. Planning/review deadline **2026-11-29 06:59:11.567953 UTC / 12:29:11.567953 Asia/Colombo**. New source case/run has its own budget; expired run counters/deadline are not reset. At candidate-tool start, 6 offline model invocations / 3 tools reserved. Outcome below is recorded after the bounded run finishes; none of the pending execution/post-check/journal checks is implied by starting preparation.

### Fresh-run outcome — deadline exhausted before approval; stopped

The prepare command exited **1**, with persisted terminal status **budget_exhausted**, error **case_deadline_exhausted**. It did **not** reach the approval interrupt: review_id=null, candidate_evaluation_id=null, execution=null, post_checks=null. Deadline was **2026-11-29 12:29:11.567953 Asia/Colombo** (06:59:11.567953 UTC). There was no valid approval-ready review or separate approval deadline to offer. No approval was requested from the user, no authenticated approve command was issued, and no resume/retry was attempted after expiry, as instructed.

Actual graph counts: **6 offline model invocations / 3 tools**, all within unchanged 13/5 limits; **ZERO provider/Gemini requests**. The candidate-test tool recorded case_deadline_exhausted at **599,592.316 ms**; the case deadline, not a model timeout, stopped it. The unused call capacity was not extended or converted into extra time.

Source case/revision: **34896ce6-2fdb-483e-990b-b3a585968fe2 / demo 54**. Snapshot: **c95ee318-233f-4445-a7c8-de7a00da956f**. Proposed plan revision **1**, exact hash **5336558260b33d57549bcd17d01bf6e6e8c8f348a30ab2f2049f50adfe397bbe**. This is a proposed/executed-in-candidate plan, **not a successfully verified/approved revision**.

What actually completed: candidate broker run **150293e9-c8c2-52b9-a51c-d762076bc0c9**, plan **fcd49225-b25e-5a78-a46a-f59735782961**, status succeeded, cursor **8**. Read-only journal inspection found **16 rows**, eight distinct actions, exactly alternating running/succeeded intent/outcome rows. All eight candidate actions therefore have observed successful outcomes. Candidate app revision was **95**. This journal result is not a substitute for independent mandatory verification.

What did not complete: independent evaluation/probe **8697aab4-3418-4ef1-8f8e-f9845305bd60** reached persisted phase registered for candidate order **cc-order-7883e9e1cae352dda89fd4e256a40bf7**, but no completed report/certificate for the fresh case was persisted. Some HTTP probes may have run; their complete outcomes were not returned before timeout and are **unverified/uncertain**, not assumed passed. The previous passed evaluation 286e453b-d4a9-4f6b-8217-f98f399471fa belongs to the previous case and was not counted for this run. No new-case certificate, operator approval, or demo execution row exists. Demo app revision remains **54**. Required real approved execution, demo post-checks, and repeated-resume idempotency are **PENDING / NOT RUN** because the user required stopping at expiry. No completed demo action exists to repeat; no duplicate-resume claim is made from the candidate journal alone.

Read-only evidence queries used against runtime/scenarios/controller.sqlite3:

```sql
SELECT record FROM broker_runs ORDER BY rowid DESC LIMIT 1;
SELECT record FROM broker_journal WHERE run_id='150293e9-c8c2-52b9-a51c-d762076bc0c9' ORDER BY rowid;
SELECT record FROM validation_probes ORDER BY rowid DESC LIMIT 1;
SELECT record FROM operator_approvals;
SELECT record FROM validation_certificates;
SELECT record FROM demo_executions;
SELECT record FROM environments;
```

Rows were inspected locally with .venv/Scripts/python.exe and built-in sqlite3, emitting only identifiers, statuses, counts and revisions; no credentials/raw responses were printed. No additional runtime command or cleanup mutation was issued after timeout. Candidate may retain interrupted synthetic probe state; a later independently authorized attempt must use fresh preparation rather than repeat this uncertain tool operation.

Ignored reports: runtime/orchestration/4f5b70e0-8035-41fd-b9c2-a6018b6b46b4-prepare-console.json and -outcome.json, plus latest-stack-graph.json. Stable app/checkpoint records retained. The expired prior run's binding/results/ledger fingerprint was rechecked and is **unchanged** (8b3ec8bcb2c69073048a1e87f89d47c1d223cbe6a1ad48351d461162b2e1667f); its archived terminal outcome remains present.

Only this progress log changed during this follow-up; no implementation changes, dependency changes, budget extensions, image rebuilds or restarts. Proposal.docx SHA256 unchanged: FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8. All existing changes remain uncommitted. Block 13 live remains pending. Stopped within Block 15; no Block 16 work.

## 2026-11-29 — Block 16 operator API and restart-safe run control (offline verification)

Implemented only Block 16 after reading CODEX_WORKFLOW, architecture, relevant contracts, Block 16 plan and prior BUILD_PROGRESS outcomes, and inspecting branch/worktree. Branch remains feat/block-01-foundation. Prior uncommitted changes, expired Block 15 runs, source fixtures and Proposal.docx are preserved. **No Gemini/provider calls and no Docker calls, startup, resets or clinical mutations were made for this block. Real Block 16 candidate verification/execution/post-checks and Block 13 live Gemini verification remain PENDING.** Historical Block 14 passes are not substituted for new Block 16 evidence.

### Implemented behavior

Added project/carecontinuity/operator/{__init__,contracts,records,backend,service,routes,redaction,catalog_probe}.py and project/smoke_operator_api.py. Updated api.py, security.py and main.py; added optional progress callbacks to the existing graph and stored exact diffs in offline review records. README/ARCHITECTURE/CONTRACTS and nonsecret .env.example document the startup, endpoint bodies, authority boundaries and recovery limits.

One Uvicorn worker, one executor thread, SQLite-backed API job records and a singleton mutation lease. Start atomically stores queued/run UUID + case binding + lease + event before scheduling, then returns 202 promptly. A per-backend process file lock rejects a second worker. The same lease blocks starts/resumes, reset/load and manual order operations across demo and candidate, including approval waiting. Reads remain available. Startup marks unfinished jobs interrupted, preserves their lease, and never automatically resumes/approves. Cancellation is durable, including a tested queued-to-running race. Unknown candidate outcomes remain interrupted with their lease held for trusted reconciliation; no API force-unlock exists.

Authenticated endpoints cover environment/service status, existing fixture patients, bounded order listing and order/report reads, submit/process, scoped scenario load/reset, cases, start/status/cancel, findings, exact plan/diff, validation/receipt/journal/post-checks, approve/reject/resume and JSON/CSV export. API accepts offline model mode only. Host stack mode delegates to the existing controller/gateway/broker/verifier and Block 11 approval/journal flow. Real runs reuse **runtime/orchestration/stack-graph.sqlite3 and stack-checkpoints.sqlite3**, not new case budgets; a case bound to an existing run is rejected rather than renewed through HTTP. The explicit offline backend uses isolated files and synthetic hospital measurements, with real graph/checkpoint/approval/effect storage. No silent simulation fallback.

Approval requires exact review UUID, plan hash and revision; the server reads the actual checkpoint and stored ledger. Resume rechecks case/checkpoint bindings, cancellation/budgets, uncertain intents and actual approval authority. Rejection is final. Completed resumes return the existing outcome and do not schedule actions again. Missing or uncertain checkpoints fail closed. Actual execution journal rows are read from the appropriate application DB for validation/export. Existing mandatory checks and broker idempotency remain authoritative.

Events are append-only AUTOINCREMENT sequence records with case/run/event IDs, UTC time and fixed phase/status metadata. Exclusive sequence polling preserves order across page boundaries/restart; empty pages retain the cursor. ErrorBody has an OpenAPI allowlisted ErrorCode enum and correlation UUID matching the header. Invalid inputs/raw exceptions are not echoed. Responses/exports recursively redact credentials, authorization text, private evaluator metadata and untrusted credential-like keys. The fixed mandatory check containment.credentials is preserved, rather than accidentally removed as a secret. CSV contains fixed section/sequence columns and JSON records, not executable evidence formulas. No frontend/dashboard changes.

### Exact offline commands and observed results

Tested existing Windows **Python 3.13.7** with installed dependencies; no packages installed/upgraded. Tests use HTTPX ASGITransport against the real FastAPI lifespan, SQLite stores and LangGraph. Tripwires forbid Gemini._post, socket.create_connection and subprocess.run, so no provider, HTTP hospital or Docker call can be substituted. Test operator tokens are locally authored sentinels and never real credentials.

```powershell
.venv/Scripts/python.exe project/smoke_operator_api.py
```

Initial run: 4 tests in 64.719s, 3 failures. Demonstrated that the new worker lacked infra helper imports needed by the existing candidate simulator; fixed trusted module discovery. Subsequent focused checks demonstrated LangGraph's runtime Interrupt object could not be serialized into the API row; it is now omitted from API JSON while the real pause remains in the SQLite checkpoint. A post-execution export attempted to recompute a plan against changed state; reviewed diffs are now saved at review, and legacy fallback never previews completed execution against the changed world. No schema, grounding, mandatory-check, approval or budget assertion was relaxed.

```powershell
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor > runtime/operator-api-focused.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py > runtime/operator-api-suite.log 2>&1
```

Corrected focused success: exit 0, 1 test in **3.908s**. Initial complete corrected API suite: exit 0, **4 tests in 8.204s**, observed start latency **0.0564s** while the graph worker was deliberately blocked. Status progressed independently. All conflicting second-run, reset/load, submit/process mutations returned 409 mutation_conflict; persistent cancellation finished and released safe work. Operator auth, required approval, exact hash/revision binding, ordered two-event cursor pages, empty cursor pages, redacted JSON/CSV and checkpoint recovery passed.

Added directly relevant checks for operator rejection/catalog reads, loss of API receipt after committed graph/journal execution, credentials used as object keys, preservation of real Block 15 paths/budgets and an explicit cancellation race. Exact focused commands:

```powershell
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor Tests.test_rejection_catalog_and_case_reads > runtime/operator-api-final-focused.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor > runtime/operator-api-redaction-final.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_cancel_racing_worker_start_is_not_lost Tests.test_prompt_start_progress_cancel_and_conflicting_routes > runtime/operator-api-cancel-final.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py > runtime/operator-api-complete.log 2>&1
```

All exit 0: 2 tests in **4.665s**, 1 in **4.341s**, 2 in **2.368s** (start **0.0393s**), then **7 tests in 11.417s**. The cancellation race is controlled with a barrier between reading queued state and claiming running state; cancel is retained and graph work never starts. Real-path preservation test uses an isolated synthetic host filesystem and an already-bound case; its entire model budget row remains unchanged when a new run is refused. It does not access actual old runtime files or Docker.

Final typed-error correlation, journal exposure and schema checks:

```powershell
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_missing_checkpoint_uncertain_intent_errors_and_second_worker > runtime/operator-api-errors-final.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor > runtime/operator-api-journal-final.log 2>&1
.venv/Scripts/python.exe project/smoke_operator_api.py > runtime/operator-api-final.log 2>&1
```

All exit 0: 1 test in **4.039s**, 1 in **4.269s**, final full **7 tests in 12.543s**, start latency **0.0835s** with a blocked worker (asserted <0.5s). Every distinct API test passed. Offline investigation/planning reached a real stored approval pause and all **15 simulated mandatory checks**. An authenticated exact approval then resumed actual bounded SQLite effects; the journal held **16 rows / 8 actions**. Repeated resume and restart after the committed graph result left the journal at 16 rows and all model/tool counts unchanged. Restart before approval produced interrupted, blocked reset and refused missing/fake/boolean approval; a later correct stored approval resumed the same checkpoint. Rejection kept world revision zero. Missing checkpoints and synthetic unknown candidate intents refused recovery. A second API worker was rejected. Redaction tests cover values, bearer strings, nested keys and private evaluator fields; unauthenticated reads/decisions/exports never reach the backend. These are offline observations, not real candidate or demo execution.

The final full run emitted ResourceWarning for readonly journal connections: sqlite3's transaction context does not close the connection. Fixed with explicit contextlib.closing in both journal reads and the bounded catalog probe. Directly affected follow-up:

```powershell
.venv/Scripts/python.exe -W always::ResourceWarning project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor > runtime/operator-api-resources-final.log 2>&1
```

Exit 0: **1 passed in 4.479s**, with resource warnings enabled and **no ResourceWarning output**. No broader repeat was needed after this scoped cleanup. Auth audit labels now use fixed operator_api for extended routes (legacy Docker status remains operator_status), with no caller path/header/body logged.

Directly affected Block 15 regression suite, run once after the graph observer/review changes:

```powershell
.venv/Scripts/python.exe project/smoke_graph.py > runtime/operator-graph-regression.log 2>&1
```

Exit 0: **10 tests passed in 23.283s**. Existing budgets/deadlines/cancellation, conditional revision/escalation, approval bindings, checkpoint restart, crash reconciliation, duplicate effects and post-check failure retention remain valid offline.

```powershell
.venv/Scripts/python.exe --version
.venv/Scripts/python.exe -m pip check
git diff --check
Get-FileHash docs/Proposal.docx -Algorithm SHA256
```

Python 3.13.7; pip: no broken requirements; diff check exit 0 (informational LF/CRLF notices only). Proposal SHA256 unchanged: **FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8**. Runtime logs/temporary databases are ignored; test directories are cleaned through TemporaryDirectory. No live server/browser exercise, real candidate verification, or real approval/execution is claimed for Block 16. These remain pending by user instruction; no external blocker prevented the requested offline checks. Block 13 live verification remains pending. Existing changes are uncommitted; stopped before Block 17.

## 2026-11-29 — Block 17 operator dashboard (Docker lab + offline graph UI checks)

Implemented only Block 17 after reading CODEX_WORKFLOW, BUILD_PROGRESS, architecture/contracts and the Block 17 plan, and inspecting the existing branch/worktree/frontend/API. Branch remains feat/block-01-foundation. Existing changes remain uncommitted; Proposal.docx and prior expired graph outcomes/budgets are preserved. **No Gemini calls, model-key requests, provider configuration changes, dependency upgrades, image rebuilds or Block 18 work.**

### Implemented UI and narrow API support

New frontend/src/App.tsx, api.ts and useRun.ts replace the foundation-only main.tsx view; style.css is responsive and the existing Vite /api proxy targets the host operator API on 8001 (optional nonsecret CARECONTINUITY_API_TARGET). No new npm dependencies or lockfile edits. Models/backend mode come from the API, with explicit simulation versus Docker labels. Operator-only JSON login or password input keeps the credential in memory; no credential is put in browser storage, URLs, source or exports. Verification/admin JSON files are rejected by shape. Reload/disconnect clears login.

Views cover environment health, actual synthetic orders/reports, scenario load/reset, run start/cancel/follow, investigator findings/uncertainty/messages, citation-to-evidence links, declared/observed SVG dependencies, exact plan/revision/hash/diff/recovery, every mandatory validation check, separate approve/reject/resume, actual receipt/post-check/journal and authenticated JSON/CSV download. Fields are typed and critical response shapes/statuses are checked at runtime; arbitrary evidence/FHIR detail JSON remains escaped data. Missing checks/failed polling do not enable approval. Existing server approval/mutation authority is unchanged.

Polling uses stable sequence cursors, sequence deduplication and active-run filtering. Cycles do not overlap; switching run/disconnecting/unmounting aborts in-flight reads and clears timers. Prior run data is cleared. Failed polls identify stale retained observations and lock review controls. Mutations are never automatically retried. A submission retains the same idempotency key for retry within the current view. Global mutation lease/request busy state disables conflicting UI writes, while the server remains decisive. Partial journals remain visible even without a final receipt; rejection says execution was not authorized instead of misleadingly calling it pending.

Three read-only API additions were necessary to avoid terminal-only recovery/evidence lookup: /operator/status returns backend/model mode, global busy state and public active run; /runs/{id}/plan returns the existing stored decision; /runs/{id}/evidence returns the existing redacted case evidence. They reuse existing stores/checks and add no approval authority. Files: operator/records.py, backend.py, service.py, routes.py and api.py, plus focused additions to the existing smoke_operator_api.py. README primary startup/proxy instructions, ARCHITECTURE, CONTRACTS, .env.example and new DASHBOARD_CHECKS.md are updated.

### Exact startup/check commands

Existing Docker stack was already running; readiness inspection only:

```powershell
docker compose ps --format '{{.Service}} {{.Health}}'
```

All nine services healthy. No stack restart/build or candidate preparation was launched for this block.

Started one host API for the Docker UI check and Vite:

```powershell
$env:CARECONTINUITY_OPERATOR_API='1'; $env:CARECONTINUITY_OPERATOR_BACKEND='stack'; $env:CARECONTINUITY_API_PORT='8001'; .venv/Scripts/python.exe project/main.py > runtime/dashboard-stack-api.log 2>&1
# frontend/ working directory:
npm run dev
```

Vite ready on 127.0.0.1:5173 (324ms), proxy to 127.0.0.1:8001. Operator API startup successful. After the Docker order was complete and the UI disconnected, stopped only the verified owned API PID 6896 (CommandLine checked for project/main.py), then selected offline explicitly on the same port; Docker services remained running:

```powershell
$dashboardApi = Get-CimInstance Win32_Process -Filter 'ProcessId=6896'; if ($null -eq $dashboardApi -or $dashboardApi.CommandLine -notlike '*project/main.py*') { throw 'Owned API process could not be verified' }; Stop-Process -Id 6896
$env:CARECONTINUITY_OPERATOR_API='1'; $env:CARECONTINUITY_OPERATOR_BACKEND='offline'; $env:CARECONTINUITY_API_PORT='8001'; .venv/Scripts/python.exe project/main.py > runtime/dashboard-offline-api.log 2>&1
```

Offline host API and Vite are left running; the marked dashboard tab is available at http://127.0.0.1:5173. It currently shows the explicitly simulated rejected case. To use Docker workflows again, disconnect, stop the host API, select backend=stack and restart it as documented; no hidden UI/backend fallback exists.

Focused read-only API integration check:

```powershell
.venv/Scripts/python.exe project/smoke_operator_api.py Tests.test_success_auth_review_journal_duplicate_export_and_cursor > runtime/dashboard-api-readviews.log 2>&1
```

Exit 0: **1 passed in 4.897s**. New status metadata identifies actual mode/global active run, evidence references resolve to returned records, and the saved approval UUID is readable after review. Existing exact approval, journal idempotency, reconnect/restart and export/redaction assertions remain enforced. This test is offline with provider/network/Docker tripwires.

Production build, frontend/ working directory:

```powershell
npm run build
```

Initial build caught nullable overview access (TS18047); fixed the access/narrowing. Browser inspection also found a Windows text-encoding round trip in labels; restored UTF-8 without changing data/contracts. Final build **exit 0**, TypeScript noEmit and Vite passed: **18 modules**, built in **184ms**, index 0.44 kB, CSS 9.22 kB (2.99 gzip), JS 255.06 kB (78.55 gzip). Final output index-CtY4WAXR.js/index-BTjl7u19.css. Earlier intermediate successful builds were rerun only after directly relevant result/outcome/polling changes. Node **22.19.0**, npm **10.9.3**, existing Python **3.13.7**; no installs/upgrades.

### Dashboard manual checklist: observed paths, not simulated claims of Docker verification

Used the actual browser at 127.0.0.1:5173 and normal UI controls through the Vite proxy. Operator authentication used the local control.json chooser; no key/header value was printed. No backend API action was substituted for a requested UI interaction. Read-only SQLite/file checks below corroborate the displayed outcomes.

| Path | Backend actually exercised | Observed result |
|---|---|---|
| Login and operator metadata | Stack, then explicitly offline | Connected; correct mode/model banner; no credential persisted across reload |
| Bad credential/error view | Offline API, deliberately invalid local sentinel | Safe operator_credentials_required error with correlation f98d994e-ab2a-4e00-83de-a2ac17708090; no privileged controls opened |
| Environment/source status and fixture patient list | Docker host API -> existing services/gateway | Selected demo source case/revision 54 and both existing fixture patients were visible; all nine services healthy at readiness check |
| Reset selected scenario-owned baseline | Docker, using Reset incident button | Completed; no other environment reset and no graph remediation/approval issued |
| New synthetic lab order -> process -> read report | **Real Docker services/gateway/HAPI** | Pending -> completed, actual linked report read back, details below |
| Incident load and offline graph start | **Explicit simulation backend** | Source case/environment revision displayed, queued/running/investigator/plan/verify/review events, both findings and citations available |
| Exact plan/diff and all mandatory checks | Explicit simulation | Revision/hash/review IDs shown; 15 checks passed and clearly labelled simulated; resume disabled before approval |
| Approve -> reload/reconnect -> resume | Explicit simulation, actual SQLite graph/approval/journal | Saved decision survived; credential cleared on reload; active run restored; completed with actual offline receipt/post-checks/journal |
| Separate case rejection | Explicit simulation | Stored rejected decision, resume disabled, execution not authorized; world revision 0 and no journal actions |
| Citation and dependency evidence | Explicit simulation API evidence | Cited access fact opened by ID; declared versus observed edges distinguished, including failed traffic |
| JSON/CSV export | Explicit simulation API, browser downloads | Both files downloaded; 27 evidence records, actual journal/activity; no configured credentials present |
| Active-run change | Two distinct simulated cases | Second timeline contained only its own run; global sequences 16..25, not prior run 1..15 |

**Docker order/result:** submitted a new order for **Patient/cc-b05-patient-1**, order **cc-order-26bbf12966e15a07a88fdb99dbb3364a**. Process pending order completed; Read result returned sequence **1**, Observation **cc-result-26bbf12966e15a07a88fdb99dbb3364a**, DiagnosticReport **cc-report-26bbf12966e15a07a88fdb99dbb3364a**, value **10.61 g/dL**. The ServiceRequest was completed; Observation/DiagnosticReport were final. Every subject referenced Patient/cc-b05-patient-1; basedOn and DiagnosticReport.result linked the exact order/result. These were real FHIR read-backs rendered in the dashboard, not a hardcoded frontend result. No live agent/candidate plan was executed on Docker.

**Completed offline UI case:** case **7fdbbe61-69fd-4a21-b2e1-59b8da7f8154**, operator environment revision **1**, run **91ca4f2e-fc8d-4add-86ee-78cf81d64688**. Plan revision **1**, captured fixture source revision **11**, policy **1**, hash **83c129432bd325ad8fdb5d7467d51daed586fa8a990b0a2c4b8ed2dabb387281**, evaluation **ef22dd7e-e4d0-4838-b1ba-794d6fc3ea14**, review **a0700e2b-aedc-5118-b720-87ac7972a47f**, approval **0d0f18b2-0f03-5d0d-8444-89fb4abc2bd1**. The historical captured source revision is distinct from the offline environment counter and was displayed from the actual plan; no equivalence was invented. UI inspection opened before/after changes (restriction, replacement, exact route scopes, retry, replay). Explicit approval was followed by a browser reload: login cleared, reconnect restored the same review/approved decision, and Resume approved plan completed. Receipt: broker **8e6e6402-f50f-5769-9916-765490c2ee13**, cursor **8**, status succeeded, world revision **8**, **16 journal rows**, **15 post-checks passed**, mode offline-simulation. **7 offline model invocations / 3 tools; ZERO provider attempts.** These hospital checks are simulated; the graph/checkpoints/decision/effects/journal are actual local SQLite records.

Citation proof: security Evidence **3b8aad4c-dc38-589c-8767-0520e2fec901** opened the captured access fact: integration, GET /admin/status, decision deny, reason administrative_credentials_required, correlation **caa6ea2e-778a-4600-8313-fe8d92b07c15**. The workflow finding and dependency view linked declared operations and observed POST lab.process/results.deliver failures. The diagram does not turn declarations into observed success.

**Rejected UI case:** fresh case **8a9fb59d-55e5-4b84-80c5-83cd58305b93**, operator revision **3**, run **0ae43ec4-9819-43b6-87c7-5969985aa571**. Plan revision **1**, captured source **11**, hash **ae84fae86046c673a033f6e5a5e7f3bd28581035c09c630637725c1974c71275**, review **007d54bc-45ed-5aca-8f77-6b0ec9791370**, rejected decision **e3bc82a2-56a3-5356-a1c1-63d6f65ce475**. UI showed rejected, disabled approve/reject/resume, and after the presentation fix explicitly said **Rejected — execution was not authorized**. Read-only SQLite confirmed world revision **0**, **0 journal rows**, no execution/post-check receipt. **7 offline model invocations / 3 tools**, ZERO provider attempts. Its timeline contained only this run's events, ordered **16..25**; the previous run ID was absent.

**Exports:** actual browser downloads under C:/Users/User/Downloads/carecontinuity-91ca4f2e-fc8d-4add-86ee-78cf81d64688.{json,csv}. JSON **70,882 bytes**, SHA256 **ab37ee89126d994d4add0233b32581a9f0e53aae4d4524d1536c59a072820b93**; CSV **77,869 bytes**, SHA256 **b6a339993ed51869af2cfcd8bb4c6f22b424dadaf880d7a251a1e4dcd8c15d73**. Read-only inspection found **27 evidence records**, **16 journal entries** and event sequences **1..15**. Both files were compared against the configured operator/workload/administrator/forwarding credential values from ignored local configuration: **all absent**; no values were emitted. Safe corroboration metadata is saved in ignored runtime/dashboard-ui-verification.json. Browser captured error logs were empty. Default browser viewport inspected; no broad browser/device test suite added.

### Limits, pending paths and preservation

Real Docker paths exercised: readiness/source/patients, selected incident reset, normal order submission, lab processing and linked FHIR report. **Real candidate graph verification, real plan approval/demo execution/post-checks through the dashboard remain PENDING**; no historical pass or offline fixture is substituted. UI cancellation/interrupted/partial-failure states are wired to the existing API and protected by its Block 16 checks, but those additional real-stack UI paths were not exercised here. No Gemini/live investigator check or paid evaluation was run; Block 13 live remains pending. No external blocker prevented the three requested focused UI paths. Reusable manual steps are in docs/DASHBOARD_CHECKS.md.

The old expired run c05cf427-233b-429d-9f9d-37e565b5dec1's app binding/results/budget fingerprint was rechecked: **unchanged** from 8b3ec8bcb2c69073048a1e87f89d47c1d223cbe6a1ad48351d461162b2e1667f. No expired ledger was renewed. Proposal.docx SHA256 remains **FAD52D8CD5F07DF320145A56F95081E30B43CC9A90A109523BC92CB15F730BF8**. `git diff --check` passed (LF/CRLF notices only). All requested changes remain uncommitted. Stopped before Block 18.


## Phase 1 submission documentation handoff - 29 November 2026

Documentation-only scope; no new implementation block, service startup, incident reset, approval/execution, provider call or benchmark. Inspected branch `feat/block-01-foundation`, working tree, README, Workflow, PROJECT_DETAILS, this log, CODEX_WORKFLOW, startup/credential/Compose/Vite/API files, fixture provenance and existing runtime/download artifacts. Initial user changes were `docs/Proposal.docx` and its Word lock file `docs/~$oposal.docx`; neither was written or removed. Proposal was open in another process, so a fresh hash could not be obtained. No code files were changed, and nothing was committed/pushed.

### Supported submission claims

- Real Docker dashboard lab order `cc-order-26bbf12966e15a07a88fdb99dbb3364a`: Patient `cc-b05-patient-1`, sequence 1, linked final result **10.61 g/dL**. This historical dashboard result is distinct from the Block 06 service-level archive.
- Separate direct Docker candidate evaluation `bfc109fb-9755-4629-bb8f-b46fc458bbe7`: eight completed broker actions, **all 15 mandatory checks passed**, pending work copied/replayed. Its persisted report was inspected; this does not establish a completed graph approval/demo recovery path.
- Offline dashboard run `91ca4f2e-fc8d-4add-86ee-78cf81d64688`: genuine exported findings, revision-1 plan/diff, approval, execution and simulated post-checks. Export contains **27 evidence records, 16 journal entries, events 1..15**. Separate recorded rejection `0ae43ec4-9819-43b6-87c7-5969985aa571` had no execution/journal entries. Hospital measurements are simulated; graph, approvals and journals are actual SQLite state.
- Block 12 basic live Gemini smoke passed historically. **Block 13 successful live investigator-pair verification remains pending.** Full Docker graph approval through demo recovery/post-checks remains pending after recorded deadline failures. Comparative benchmarks, broader scenario coverage and clinical validation are not claimed completed.
- Per submission instruction, **no completed demo video included**; created `demo-video/VIDEO_STATUS.txt`, no MP4 placeholder. Original submission requirements remain unchanged and are not represented as fully satisfied.

### Documents and existing output samples

Reworked README around reviewer startup (Windows PowerShell, host API 8001/Vite 5173), own operator-only credential file, Docker lab walkthrough, offline incident walkthrough, explicit idle-API mode switch and volume-preserving stop. Updated Workflow and PROJECT_DETAILS to distinguish actual results, simulated results, pending verification and actual AI/third-party use. Updated DASHBOARD_CHECKS' old README Block 17 reference to the new setup anchor.

Added `docs/evidence/README.md` with source provenance and hashes. Four existing artifacts were copied **byte-for-byte** into docs/evidence; none were regenerated or edited:

| Submission file | Existing source | SHA-256 |
| --- | --- | --- |
| docker-lab-workflow.json | runtime/block06-workflow-demo.json | `257d986de190f4dc585f991d1f3657dd82e6df8d3a66e9d5ddcdcaee3144732e` |
| docker-candidate-validation.json | runtime/validation/bfc109fb-9755-4629-bb8f-b46fc458bbe7.json | `5f1a1884ec9cb6742c4e06dd32ecc02b848b75b6cb8b42537e1aef7adf5de556` |
| offline-dashboard-run.json | C:/Users/User/Downloads/carecontinuity-91ca4f2e-fc8d-4add-86ee-78cf81d64688.json | `ab37ee89126d994d4add0233b32581a9f0e53aae4d4524d1536c59a072820b93` |
| offline-dashboard-run.csv | C:/Users/User/Downloads/carecontinuity-91ca4f2e-fc8d-4add-86ee-78cf81d64688.csv | `b6a339993ed51869af2cfcd8bb4c6f22b424dadaf880d7a251a1e4dcd8c15d73` |

Read-only in-memory checks compared every selected artifact against credential/config string values without emitting those values. No configured operator/workload/admin/forwarding/provider credential appeared. Authorization-header fields, bearer-token/key markers and private evaluator-truth field scans passed. Public credential-denial checks are results, not credentials. Plan/test answers in archived outputs are labelled for human review, not investigator inputs. No local runtime configuration or database was copied.

### Exact handoff checks

From the repository root, PowerShell:

```powershell
Get-FileHash docs/evidence/*.json,docs/evidence/*.csv -Algorithm SHA256 | Format-Table Hash,Path -AutoSize
git diff --check
git diff --numstat
git status --short
```

Observed: all four hashes match the table above; `git diff --check` exit **0**, no whitespace errors. Diff/status show only documentation/evidence additions plus the pre-existing user-modified Proposal and Word lock file; no implementation file changes.

The relative-link/heading audit ran from root with the existing Python environment:

```powershell
@'
from pathlib import Path
import re, urllib.parse
files = [p for p in Path('.').rglob('*.md')
         if not any(x in p.parts for x in ('.venv', 'node_modules', '.git', 'runtime'))]
count = 0
for p in files:
    for dest in re.findall(r'\[[^\]]*\]\(([^)]+)\)', p.read_text(encoding='utf-8', errors='replace')):
        if re.match(r'\w+://|mailto:', dest):
            continue
        path, _, fragment = dest.strip('<>').partition('#')
        target = p.parent / urllib.parse.unquote(path) if path else p
        assert target.exists(), (str(p), dest)
        if fragment and target.suffix == '.md':
            headings = re.findall(r'^#{1,6}\s+(.+)$', target.read_text(encoding='utf-8', errors='replace'), re.M)
            slugs = [re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-') for h in headings]
            assert fragment in slugs, (str(p), dest)
        count += 1
print(len(files), 'Markdown files;', count, 'relative links passed')
'@ | ./.venv/Scripts/python.exe -
```

Observed **12 Markdown files, 57 relative links passed**, no missing targets/headings (including image syntax in the final target check). Two initially incorrect incident sample filenames were corrected to the actual `data/investigation/case.json` before the final audit. JSON parsing confirmed the archived direct candidate's 15 check statuses all `passed`, the lab archive's 11 recorded checks and the offline export counts above. CSV parsed successfully (27 rows including header). Generated documentation contains no unintended control characters.

### Not reverified during this documentation pass

No clean-machine install, registry/image download, Docker startup, browser exercise or runtime acceptance test was repeated. Reproduction commands were checked against current scripts and the recorded Windows results, not relabelled as a new cold-install test. Full Docker graph recovery, live investigator-pair verification and planned comparison benchmarks remain open. Proposal was preserved without a fresh hash because Word held it open. Changes are ready for human review, uncommitted.
