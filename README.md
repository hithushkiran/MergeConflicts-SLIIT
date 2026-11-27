# CareContinuity

Multi-agent containment and recovery planning for hospital pathology systems.

**Status: Blocks 01–02 implemented: a local API/frontend shell, shared contracts, and a SQLite repository. The hospital workflow and agent MVP remain planned.**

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

The MVP will use a React interface, a Python API and agent coordinator, local pathology and integration services, a HAPI FHIR server, synthetic records, an isolated test stack, and a restricted action broker. The API health endpoint, frontend shell, shared contracts, and SQLite repository for environments/cases/events are implemented. Backend dependencies are pinned in `project/requirements.txt`; frontend dependencies are locked in `frontend/package-lock.json`. The inference model remains unselected.

The supplied plan is [CareContinuity_Implementation_Plan.md](docs/CareContinuity_Implementation_Plan.md); `docs/IMPLEMENTATION_PLAN.md` was absent. See [architecture](docs/ARCHITECTURE.md), [contracts and repository smoke command](docs/CONTRACTS.md), [Codex workflow](docs/CODEX_WORKFLOW.md), and [build evidence](docs/BUILD_PROGRESS.md).

The planned comparisons are a conventional playbook, a capable single AI agent, the multi-agent system, and documented human performance. Metrics cover containment, workflow continuity, data integrity, response time, operating cost, and safe escalation.

## Windows Git Bash setup

Use the existing **Python 3.13.7, Node 22.19.0, and npm 10.9.3** installations. Python 3.12 in the plan is a preference superseded for this block. No Docker or model credentials are needed. Open **Git Bash**, then run:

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
