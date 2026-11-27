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
