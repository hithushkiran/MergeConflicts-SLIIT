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

The supplied `CareContinuity_Implementation_Plan.md` and proposal define three boundaries: an operator UI; a trusted control application with API, coordinator, restricted broker, verifier, and SQLite; and separate `demo` and `candidate` hospital environments. Blocks 03–07 add isolated topology, local policy, FHIR fixtures, one synthetic laboratory service flow and local development scenarios. Dashboard workflow views and agent execution remain later work.

The eventual workflow is capture evidence and revisions, investigate security and workflow needs, propose a typed plan, execute in candidate, verify, revise or escalate, obtain revision-bound operator approval, execute in demo, and verify again. Human-defined clinical priorities and mandatory security/result-integrity checks constrain execution. Models receive only registered tools, without shell access, arbitrary URLs, raw credentials, evaluation truth, or approval authority.

Use one shared Python package and add modules only when their block needs them. Synthetic records and measurements are fixtures, never clinical advice. Agents, HTTP incident-case operations, persistence for remaining incident contracts, additional hospital workflows, model calls, evaluations, and production hosting are deferred; API health establishes none of those capabilities.

## Block 03 runtime topology

`compose.yaml` defines one `carecontinuity` project with nine services. `infra/Dockerfile` builds the shared `carecontinuity-python:block03` image from Linux/amd64 Python 3.13.7 slim-bookworm, pinned by digest. It installs the existing requirements without extras or version changes. All seven Python services use this same image. The local `python project/main.py` entry point stays unchanged; containers use `python -m carecontinuity.runtime` to bind port 8000 inside their namespace.

| Network | Members | Internal |
| --- | --- | --- |
| management | control, demo-gateway, candidate-gateway | no |
| demo-integration | demo-gateway, demo-integration | yes |
| demo-lab | demo-gateway, demo-lab | yes |
| demo-fhir | demo-gateway, demo-fhir | yes |
| candidate-integration | candidate-gateway, candidate-integration | yes |
| candidate-lab | candidate-gateway, candidate-lab | yes |
| candidate-fhir | candidate-gateway, candidate-fhir | yes |

Only control publishes a host port: `127.0.0.1:8000:8000`. Vite stays on the Windows host with its existing proxy. Integration, lab, and FHIR have no shared peer network or cross-environment attachment. Both gateways are trusted members of management and can reach each other there; this is intentional. Gateways can reach their own targets only. Management is currently a standard bridge, so its members have outbound connectivity; model-provider egress restrictions are not implemented in this block.

Each Python hospital role retains public `GET /health`, without OpenAPI/docs. Block 06 adds only the protected workflow routes below. Readiness includes environment, role and logical identity labels, which are not credentials. Integration/lab health is process availability. Gateway health checks authenticated target health plus actual FHIR R4 metadata (4.0.1), returning 503 if unavailable. There is no general proxy. Control retains Block 01's public API health behaviour.

HAPI uses the official `hapiproject/hapi:v8.12.0-2` Linux/amd64 manifest pinned as `sha256:88489ad986f38d35ec0e216a0660db42cb55329275efdc5913dfe1d2f2afbe53`. Compose explicitly sets R4 and file-backed H2, disables MCP, and uses the bundled Java HealthCheck. Block 05 fixtures and Block 06 workflow resources use this server. Gateway/Python forwarding authentication remains in force.

## Block 04 local identity and gateway policy

`infra/setup_credentials.py` creates random 256-bit URL-safe bearer values in ignored `runtime/credentials/`. Demo and candidate each have distinct clinician/integration/lab/verification workload tokens, an environment-administrator token, and separate forwarding tokens for integration and lab. Control has a separate operator token. The setup is idempotent and does not rotate existing values. `infra/credentials.example.json` contains placeholders, which the runtime refuses as actual credentials.

The host-only `verification.json` contains the test credential inventory; it is not mounted in any container or copied into the image. Compose file-backed secrets mount only control's operator file, each gateway's environment configuration, and each target's own forwarding/workload file. Targets receive no administrator or operator tokens. These are local read-only file mounts, not an encrypted vault. The host and Docker administrator remain trusted. Gateways load credentials at startup; credential changes require restart. Policies live in reviewed source, with no policy/credential mutation HTTP routes.

Gateway identity comes only from a verified Authorization bearer value, compared with `hmac.compare_digest`. Caller-supplied identity labels and forwarding headers grant no authority and are not forwarded. Permissions are an explicit method/path allowlist, with all unlisted combinations denied:

| Workload alias | Permitted gateway operations |
| --- | --- |
| clinician | GET /integration/health |
| integration | GET /lab/health; GET /fhir/metadata |
| lab | GET /lab/health |
| verification | GET /integration/health; GET /lab/health; GET /fhir/metadata |

These baseline scopes exercise health/metadata only; Block 05 adds the specific resource permissions below. Missing/invalid credentials return 401; insufficient scope returns 403. Encoded paths, repeated slashes, unknown methods/routes and unapproved queries/bodies are denied. Destinations are fixed by the gateway; redirects are not followed. Caller URLs, hosts and Authorization values never determine the upstream destination or credential. Only explicitly validated FHIR queries/bodies are forwarded.

Gateway GET `/admin/status` requires that environment's administrator token; workload tokens cannot use it. The administrator token grants no workload-route access. Policy edits and credential operations remain host-side only, with `/admin/policy` and `/admin/credentials` denied rather than stubbed as successful operations. Control GET `/operator/status` accepts only the separate operator credential. It is a local authentication check, without case, broker, or infrastructure operations. The local `python project/main.py` entry point can read generated control credentials from runtime storage; `/health` remains usable without credentials.

Python targets retain public GET `/health` as a readiness exception. Protected health and workflow calls use fresh target-specific forwarding bearer values and normalized correlation IDs. Targets reject workload-token bypasses and unlisted methods/paths, including administrative paths. Gateway readiness uses authenticated target health. Public readiness exposes availability/role labels only, never credentials or clinical data.

**HAPI enforcement is network plus gateway policy, not HAPI bearer validation.** Each HAPI instance joins only its environment's private gateway-to-FHIR network, with no host port, management attachment, or peer-service connection. The matching gateway is its sole ordinary network peer. Workloads authenticate to that gateway, which forwards only the allowlisted metadata/resource operations and sends no workload token to HAPI. HAPI itself does not validate these local bearer tokens. A compromised gateway/HAPI process or a Docker administrator can bypass this boundary; the privileged namespace probe is intentionally trusted. Do not claim independent HAPI forwarding authentication or clinical resource authorization.

## Block 05 FHIR adapter and fixed fixture

`carecontinuity.fhir` provides a thin R4 client, exact route definitions, fixture loader and seed/smoke functions. Shared stdlib HTTP transport lives in `carecontinuity.http`; existing readiness probes retain their read_json interface. The client accepts only demo/candidate plus an existing workload credential and constructs the gateway URL itself. It has no direct-HAPI mode. Gateway destinations remain fixed per environment and all responses retain sanitized errors/correlation IDs.

Additional permissions for each of Patient, ServiceRequest, Observation and DiagnosticReport:

| Operation | Identities |
| --- | --- |
| GET /fhir/{type}/{application-id} | integration, verification |
| PUT /fhir/{type}/{application-id} | integration only |
| GET /fhir/{type}?_summary=count | integration, verification |
| Same count with exact fixture `_tag=https://carecontinuity.local/fixtures\|block05-v1` | integration, verification |

No new clinician/lab permissions, broad searches, POST/PATCH/DELETE, history, include/revinclude, arbitrary resource types or transaction bundles are enabled. Application IDs match `cc-[a-z0-9-]{1,60}`. PUT requires an application/fhir+json object of the same type/ID as the path, a bounded Content-Length (64 KiB maximum), and no transfer encoding. Only the two count-query shapes are accepted; arbitrary/duplicate parameters are rejected. Fixed no-cache headers keep counts current. The shared transport caps JSON responses at 2 MiB and requests representations for PUTs; gateway forwards successful HAPI statuses, including 201. FHIR failures expose only safe status/reason, not upstream diagnostics or submitted resource contents.

The adapter checks Patient existence, expected subject, request/observation existence and same-patient/request linkage before writes. See CONTRACTS.md for the bounded reference contract. Block 06 uses the adapter from integration; full resource-schema/clinical validation and an operator dashboard remain later work.

## Block 06 synthetic order-to-result service flow

The implementation lives in `hospital/` and `storage/workflow.py`, reusing the same Python image, per-role SQLite volumes, gateway credentials and FHIR adapter. One local synthetic test (`CC-SYNTH-HGB`, g/dL) is supported. Values are deterministic by order/test/sequence; they are fixture values, not diagnoses.

Real HTTP path: clinician -> gateway -> integration order submission; integration -> gateway -> lab dispatch; lab -> gateway -> integration result delivery; integration -> gateway -> HAPI Patient/reference reads and ServiceRequest/Observation/DiagnosticReport persistence. Authorized report retrieval goes clinician -> gateway -> integration -> gateway -> HAPI. Integration and lab never connect directly to each other or FHIR. No new network, host port or dashboard was introduced.

| Gateway route | Method | Authenticated workload |
| --- | --- | --- |
| /integration/orders | POST | clinician |
| /integration/orders/{order_id} | GET | clinician, integration, verification |
| /integration/orders/{order_id}/process | POST | integration |
| /integration/orders/{order_id}/report | GET | clinician, integration, verification |
| /lab/process | POST | integration |
| /integration/results | POST | lab |
| /integration/state; /lab/state; /lab/orders/{order_id} | GET | verification |

Targets accept only their corresponding `/service/...` routes from verified gateway-forwarding credentials. Request JSON is bounded to 64 KiB and schema-validated; errors do not echo input. Workload labels remain ignored, admin routes remain denied, and policy/credential operations are not ordinary workload APIs. The published control API is still health/operator-status only; the trusted CLI uses private gateway routes from the control container, passing credentials over stdin.

Integration persists the order before dispatch, with UUID idempotency key and stable environment-specific order/result/report IDs. Lab persists each generated message before delivery and reuses it for retries. Sequence intake is committed before external FHIR writes; publication is serialized with SQLite, accepted sequence advances only after successful publication, and duplicate/stale deliveries do not rewrite resources. Pending/failed statuses, requested/latest/accepted sequences, attempts, retained messages and append-only traces are visible through the status API. Interrupted processing is recoverable after restart. See CONTRACTS.md for transaction/timeout limits and partial-write recovery.

Manual processing is deliberate; there is no background scheduler, generic broker or scenario engine. The report route performs actual FHIR reads and verifies complete logical resources against accepted patient/order/value/unit/sequence data. It refuses pending/failed or inconsistent content, rather than serving a partial result. Workflow-owned resources use a separate `lab-v1` tag/identifier and never overwrite unowned ID collisions. Block 05 fixture records remain unchanged.

`infra/setup_credentials.py` also initializes ignored `runtime/policies/{demo,candidate}/policy.json` with faults disabled. Each gateway mounts only its own policy directory read-only. The sole bounded fault hook temporarily denies integration PUTs for selected existing FHIR types; malformed policy fails closed for writes. It is edited only on the trusted Docker host, never through a workload/admin HTTP mutation endpoint. The gateway rereads it per write. `verify-workflow` saves/restores exact original bytes in a finally block, denies demo Observation writes, verifies persisted failure/outbox state, restores permission and retries the same result. This is a fixture-controlled test hook, not Block 07 scenario orchestration or the later action broker.

The service smoke uses three newly submitted orders: normal/duplicate/stale, denied-write recovery, and pending/restart. It compares candidate FHIR and workflow state, retains actual FHIR read-backs and integration/lab traces, and matches gateway decisions by correlation ID. Evidence is saved to ignored `runtime/block06-workflow-<environment>.json`, after scanning it/logs for credential values. No inference/model calls are made.

The fixture selects two Synthea Patients from a pinned, permitted small public export; generator version, population/person seeds and byte hashes are recorded in data/PROVENANCE.md and SOURCE.json. Three lab resources are authored locally and labelled synthetic separately. Import remaps IDs, adds ownership markers, and preserves other patient content. SHA256SUMS is verified on every load; data bytes are protected against checkout line-ending conversion. The shared image copies only these fixture directories and manifest/checksums, without runtime secrets or evaluation truth.

Seeding is environment-explicit and sequential, with stable resource IDs in an ownership manifest. Identical existing records are skipped; unowned collisions or changed owned records stop the seed. There is no cleanup/reset or destructive permission. Smoke checks compare selected-environment counts, complete fixture content and server versions across repeated seeding. The other-environment snapshot covers global counts for the four supported types plus complete read-backs of all manifest IDs; it does not claim byte-identical H2 files or unchanged server diagnostic counters.

Gateway audit operations use resource-type templates (`GET /fhir/Patient/{id}`), not submitted IDs, queries, bodies or headers. HAPI's raw access logger is disabled to avoid recording resource URLs/parameters; sanitized gateway decision logs remain available. Credentials and upstream networking retain Block 04's boundaries.

FHIR R4 references: [ServiceRequest.subject](https://hl7.org/fhir/R4/servicerequest-definitions.html), [DiagnosticReport links](https://hl7.org/fhir/R4/diagnosticreport-definitions.html). Seed/verify commands are in README.md and observed results in BUILD_PROGRESS.md.

`security.py` logs JSON allow/deny decisions with environment, verified identity alias (or anonymous/unknown), fixed operation and target, reason, and UUID correlation ID. It never logs raw headers, token values, caller identity labels, URLs, query strings, or bodies. Responses carry a normalized X-Correlation-ID. Forwarded requests retain that ID. Uvicorn access logs are disabled to avoid raw query logging; normal startup/error diagnostics remain. The real-stack `verify-auth` helper scans responses and captured stack logs for every generated credential and authorization-header leakage, reporting only safe results. Local HTTP bearer credentials are suitable for this bounded prototype, without production identity-management claims.

There are nine separate named volumes: control plus one for each hospital service in each environment. Python paths are `/data/control/application.sqlite3`, `/data/demo/{gateway,integration,lab}.sqlite3`, and `/data/candidate/{gateway,integration,lab}.sqlite3`; each role mounts only its own volume. Hospital startup initializes Block 02's application schema. HAPI runs as its image's nonroot user with its own writable `/tmp` volume, storing H2 at `/tmp/demo/hapi` or `/tmp/candidate/hapi` and indexes beneath the matching directory. No host runtime data or credentials are copied into images. Future graph checkpoints remain independent.

Resource caps: each HAPI has 1.5 GiB and one CPU, with Java heap 128–768 MiB and two active processors; each Python service has 256 MiB and half a CPU. Maximum container memory caps total 4.75 GiB; allow additional headroom for Docker/OS and image builds (about 6–8 GiB available to Docker is practical). Startup uses dependency healthchecks and a bounded 300-second readiness wait; HAPI and gateways have a 120-second healthcheck start period. Gateway grace accommodates HAPI boot during whole-environment restarts; unhealthy upstreams still yield HTTP 503 immediately. The helper bounds Docker subprocesses at 600 seconds. Image pulls/builds reuse caches. No automatic volume cleanup is performed.

`infra/stack.py` offers up/status/verify/down. The trusted verification helper runs only from the host through Docker; it is not an application/agent tool or API. It probes DNS and actual IP routes, including from HAPI's network namespace using a temporary copy of the same Python image with `--network container:<id>`. That probe does not join extra networks. It then uses the existing repository to create synthetic case markers in each integration volume and compares them after restarting the entire demo copy. Docker Desktop host-to-container isolation is checked with benign direct IP requests; it is not a tamper-proof boundary against the Docker/host administrator.

Configuration references: [official HAPI starter](https://github.com/hapifhir/hapi-fhir-jpaserver-starter), [HAPI embedded H2 support](https://hapifhir.io/hapi-fhir/docs/server_jpa/get_started.html), and [Compose health dependencies](https://docs.docker.com/compose/how-tos/startup-order/). Actual runtime outcomes and tested versions belong in BUILD_PROGRESS.md.

## Block 07 trusted local scenarios

`infra/scenario_controller.py`, invoked through `infra/stack.py`, is an operator-only host controller. Every operation authenticates the separate operator credential at control `/operator/status`. A local exclusive command lock prevents overlapping scenario commands; it does not quiesce other Docker administrators or manual workload clients. Use a sequential development maintenance window. There is no scenario HTTP endpoint, model tool, remediation, dashboard or independent incident detector.

Versioned fixtures under `evaluation/development/scenarios.json` separate initial observable state, fault injection, bounded request schedule and evaluator-only expectations. They use the existing synthetic patient, fixed UUID order keys and deterministic lab results. Three real denied administrative probes generate incident signals. All submissions, dispatches, results and status probes use authenticated gateway HTTP. The fixture names and expected outcomes stay on the host; `.dockerignore` excludes evaluation and the host controller from every runtime image.

Two additive environment-specific credentials are generated without rotating existing tokens: `workstation` can only read integration health; `integration_alt` has integration scopes plus its integration health probe. Verified identity controls all decisions. A host-written, gateway-read-only `scenario.json` applies separate identity restriction, primary integration FHIR write restriction, and alternate identity availability controls. Missing policy means disabled; malformed policy fails protected workload requests closed. Public readiness and separate administrative credentials remain available. This does not alter Block 06's separate `policy.json` fault configuration.

The alternate identity shares the existing integration service. Its unavailability is an explicit gateway-level local fault (503 for that authenticated identity), while physical service readiness remains independently observable. No extra replica or automatic failover is claimed. The first case completes legitimate result delivery despite workstation restriction; the other two retain a failed order, pending integration result and lab outbox, with different alternate-identity health observations.

The host SQLite controller reuses the application Repository for neutral cases, monotonically increasing environment revisions and append-only events. An explicit scenario_sessions table stores private ownership manifests and partial-load phases. Hospital CLI maintenance is available only through trusted Docker exec, not workload HTTP. Registration records an order/key/case UUID in each service's private scenario_owned_orders table before processing. Orders created by these cases carry a neutral ownership UUID; their FHIR records receive a matching ownership tag.

Reset checks exact ownership before deleting only that order/outbox and its ServiceRequest, Observation and DiagnosticReport. FHIR cleanup runs as a separately authenticated environment administrator inside the gateway's existing private FHIR network; application operations still all use the gateway. No application DELETE route or permission is introduced. Patients, unrelated records, append-only traces/events, HAPI tombstone/history versions and volumes remain. A failed reset retains its manifest for retry; an interrupted pending submission can be identified by its recorded submission correlation ID. Policy baseline is restored only in the selected environment. Reset/reload is a sequence of guarded local transactions, not a distributed atomic operation or Block 08 snapshot protocol.

Evidence contains neutral case/environment/revision context, UTC capture time, applied nonsecret policy facts, actual readiness/identity probes, pending/accepted order and outbox status, gateway decisions and correlated workflow traces. Declared dependencies are explicitly separate from observed allowed communications; a denied attempt is not recorded as successful traffic. Correlation filtering excludes previous runs' retained traces. The projection is constructed separately from the fixture and scanned for evaluator labels, expectations and every credential value before output. Verification normalizes only volatile case IDs/times/correlation IDs/revisions/HAPI history when comparing meaningful replay state; actual order IDs, values, status, decisions and workflow effects must match.

## Development references

- [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Vite server proxy](https://vite.dev/config/server-options/#server-proxy)
- [Vite runtime requirements](https://vite.dev/guide/)

See the README for exact Windows Git Bash commands and BUILD_PROGRESS.md for tested versions and evidence.
