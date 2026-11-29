# CareContinuity project details

## Phase 1 verification summary

CareContinuity is a local cybersecurity/healthcare-continuity prototype with a React operator dashboard, Python API, gateway-protected synthetic hospital services, separate demo/candidate environments, typed evidence and plans, a bounded action broker, independent checks and operator approval. Current implementation records extend through Block 17; later evaluation/hardening work is not claimed complete.

The [build log](BUILD_PROGRESS.md) is chronological and contains superseded pending statements. This summary uses the narrower latest supported outcomes. No new runtime or model verification was performed for this documentation handoff.

| Capability | Actual recorded verification | Limit |
| --- | --- | --- |
| Real Docker lab workflow | Block 17 dashboard order `cc-order-26bbf12966e15a07a88fdb99dbb3364a`, Patient `cc-b05-patient-1`, sequence 1, **10.61 g/dL**. Completed ServiceRequest and final linked Observation/DiagnosticReport read back through real routes. Block 06 separately exercised duplicate/stale delivery, denied-write recovery and pending work across restart. | One synthetic hemoglobin pathway; no clinical validation. |
| Direct Docker candidate evaluation | Evaluation `bfc109fb-9755-4629-bb8f-b46fc458bbe7`, source revision 51, eight completed broker actions; **15/15 mandatory checks passed**. Copied pending work was replayed. Newer results 13.61 then 13.62 g/dL, exact references, duplicate/stale and audit/revision checks passed. | A direct candidate test, **not a completed graph-driven demo recovery**. Measured evaluation duration 520.824 seconds is one run, not a benchmark. |
| Offline dashboard incident workflow | Run `91ca4f2e-fc8d-4add-86ee-78cf81d64688`: both findings, exact revision-1 plan, simulated candidate checks, authenticated approval, reconnect, resume, eight actions, 16 journal rows and 15 simulated post-check passes. | Hospital measurements simulated; actual graph, decisions and journals in local SQLite. Seven offline model invocations, three tools, zero provider attempts. |
| Offline dashboard rejection | Run `0ae43ec4-9819-43b6-87c7-5969985aa571`: rejected review, execution unauthorized, zero journal rows and no execution/post-check receipt. | Separate offline case, not Docker enforcement evidence. |
| Full Docker-backed graph recovery | Candidate checks passed in one graph run but review expired. A fresh run exhausted its deadline before a completed final candidate result. | Approval through demo recovery, real post-checks and duplicate resume for that complete graph path **remain pending**. Earlier service/manual checks do not establish this path. |
| Live model integration | Block 12 Gemini tool-call smoke passed: two provider requests, one read, strict JSON/citation validation. | Full Block 13 two-investigator schema/grounding and evidence-backed dispatch-risk verification **remain pending**. |

The [evidence index](evidence/README.md) links actual archived outputs, their source locations and hashes. The successful simulation export is genuine recorded output; it is not a Docker validation certificate. No demo video was completed for submission; see [VIDEO_STATUS.txt](../demo-video/VIDEO_STATUS.txt).

## Design and boundaries

The security investigator and workflow analyst read scoped evidence sequentially against a shared case. The planner proposes only broker-allowlisted defensive actions. The verification agent uses independent deterministic checks; failed checks return structured objections within existing budgets. LangGraph persists case/run checkpoints. The operator API uses one worker, SQLite-backed run records and an in-process executor; it enforces a single active mutating run.

Candidate preparation copies app-owned state, including pending messages, under a mutation guard. Demo and candidate have separate volumes, credentials and runtime identities. An authenticated operator reviews and approves the exact plan/hash/revision, source snapshot/revision, policy and passing certificate. Bindings are rechecked immediately before demo execution. Completed broker actions retain their journal outcomes; partial or uncertain results require review. See [workflow](Workflow.md), [architecture](ARCHITECTURE.md) and [contracts](CONTRACTS.md).

Offline responses are explicitly selected test adapters. Dashboard `stack` mode still uses offline models but real hospital HTTP; `offline` mode simulates hospital checks too. They are separate approval domains. Ordinary model tools cannot approve or execute demo changes, change evaluator checks, or access unrestricted shell/SQL/admin operations.

## AI tools and model disclosure

| Tool/model | Actual use | Status and limits |
| --- | --- | --- |
| ChatGPT / Codex assistance | Design discussions, implementation, tests, troubleshooting and documentation | Used; exact authoring model identifier was not consistently retained, so no identifier is invented. |
| Gemini API, configured `gemini-3.5-flash-lite` | Thin adapter/tool-call smoke and bounded investigator development attempts | Block 12 live smoke passed. Later investigator attempts encountered schema/grounding rejection, incomplete output and provider errors; Block 13 live pair remains unverified. No provider calls in the submission walkthrough or this handoff. |
| Explicit offline adapter | Deterministic investigator/planner/verifier responses for development tests and dashboard simulation | Used; fixture success is not evidence of live model reliability. |

No model training or fine-tuning is recorded. No Qwen/local 3B inference implementation or completed model comparison is recorded. Provider cost is unknown where unavailable; token counts in development logs do not establish a cost or quality benchmark. Credentials stay in ignored local configuration; no API key is required for the documented reviewer path.

## Third-party software and data

Actual adopted components are Python 3.13.7 (including built-in `sqlite3`), FastAPI, Uvicorn, Pydantic, React, TypeScript, Vite, Node 22.19.0/npm 10.9.3, LangGraph with SQLite checkpoints, Docker Compose and HAPI FHIR. Exact dependency pins are in [backend requirements](../project/requirements.txt), [orchestration requirements](../project/requirements-orchestration.txt) and the [npm lockfile](../frontend/package-lock.json). The shared Python image and pinned HAPI image are defined in [Compose](../compose.yaml); the recorded HAPI version is **8.12.0-2**, serving **FHIR R4 4.0.1**. These are third-party components, not original team implementations.

The two imported synthetic Patients come from SMART on FHIR's Synthea-generated export, sample revision `54fa822575407ffc3255bc1d510749a28c29eb38`, dataset **CC0-1.0**. The selected narratives identify generator revision `aa0772f` and population seed `54321`; the original generator was not rerun locally. [Provenance and hashes](../data/PROVENANCE.md) distinguish this dataset license from its publisher's generation-script license. Lab fixtures and deterministic measurements are locally authored synthetic development data, not Synthea clinical results. The [incident capture](../data/investigation/SOURCE.json) documents selected public evidence from the local development stack.

The NHS pathology reference informed declared architecture only. It does not imply NHS endorsement, hospital integration or clinical validation. Source context is in the [proposal](Proposal.docx). Dependency manifests are version disclosures, not a complete third-party license audit; upstream license obligations still apply.

## Limitations and remaining work

- Full Docker graph execution from approval through recovery/post-checks and successful live Gemini investigator-pair verification remain pending. Deadline/provider failures are retained rather than reported as successes.
- Three development scenario fixtures exist; the archived dashboard walkthrough covers shared integration. Complete cross-scenario graph coverage, interrupted/cancelled/partial-failure real-stack UI coverage and broad browser/device validation are unfinished.
- Planned playbook, single-agent, multi-agent and human comparisons, held-out scenarios, repeated trials and reproducible benchmark outputs are pending. No completed comparative scores, speedups, operating-cost advantage or human study is reported.
- Cold installation on a clean reviewer machine was not reverified during documentation preparation. The recorded Windows setup and warm-stack checks are the basis of the reproduction instructions.
- This is one local synthetic lab pathway, not production security architecture, medical advice, a clinically validated result generator, a real hospital connection or evidence of a hospital partnership. Practitioner interviews and financial/clinical benefits remain unvalidated.
- A demo video is not included. The text note records the omission; there is no placeholder MP4.

The [README](../README.md) provides exact startup, mode switching, login and reviewer walkthroughs. The [build log](BUILD_PROGRESS.md) retains commands, actual outcomes and unfinished checks without converting plans into delivered results.
