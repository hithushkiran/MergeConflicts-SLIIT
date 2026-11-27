# CareContinuity architecture

## Implemented in Block 01

- `project/main.py` is the supported root-level launch command with the virtual environment active. It starts Uvicorn on `127.0.0.1:8000` with one API process.
- `project/carecontinuity/api.py` defines the FastAPI application. `GET /health` returns HTTP 200 and `{"status":"ok"}`. This checks process availability only.
- `frontend/` is a React + TypeScript + Vite development shell on `127.0.0.1:5173`. Relative `GET /api/health` requests pass through Vite to backend `/health`. There is no mocked success response or direct cross-origin browser request.
- The UI checks on mount and on operator retry. Non-200 responses, invalid JSON/status, and a five-second timeout produce unavailable. Accessible status text accompanies the colour indicator.
- Python runtime dependencies are pinned in `project/requirements.txt`. npm's lockfile records the frontend dependency graph. `.venv`, dependencies, builds, secrets, and local runtime state are ignored. Block 01 reads no environment configuration and persists no application data.

## Implemented in Block 02

`project/carecontinuity/domain/contracts.py` defines shared Pydantic records, UTC timestamps, identifiers/revisions, typed errors, and legal case transitions. `storage/repository.py` uses built-in sqlite3 with explicit migration 1, transactional writes, revision checks, and append-only event guards. It stores environments, cases, and events independently of future LangGraph checkpoints. Other record types are contracts only. `project/smoke_repository.py` exercises a fresh ignored local database; the health-only API opens no database or case endpoints. See [contracts](CONTRACTS.md) for field and storage semantics.

## Planned boundaries, not implemented

The supplied `CareContinuity_Implementation_Plan.md` and proposal define three boundaries: an operator UI; a trusted control application with API, coordinator, restricted broker, verifier, and SQLite; and separate `demo` and `candidate` hospital environments. Later blocks add the gateway, integration, deterministic lab, and pinned FHIR R4 server. Separate environments must keep state, identities, policies, and networks isolated. Protected hospital traffic must pass through the gateway.

The eventual workflow is capture evidence and revisions, investigate security and workflow needs, propose a typed plan, execute in candidate, verify, revise or escalate, obtain revision-bound operator approval, execute in demo, and verify again. Human-defined clinical priorities and mandatory security/result-integrity checks constrain execution. Models receive only registered tools, without shell access, arbitrary URLs, raw credentials, evaluation truth, or approval authority.

Use one shared Python package and add modules only when their block needs them. Synthetic records and measurements are fixtures, never clinical advice. Agents, HTTP case operations, persistence for remaining contracts, authentication, Docker, hospital services, model calls, evaluations, and production hosting are deferred; API health establishes none of those capabilities.

## Development references

- [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Vite server proxy](https://vite.dev/config/server-options/#server-proxy)
- [Vite runtime requirements](https://vite.dev/guide/)

See the README for exact Windows Git Bash commands and BUILD_PROGRESS.md for tested versions and evidence.
