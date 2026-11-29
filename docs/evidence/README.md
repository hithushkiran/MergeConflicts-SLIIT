# Phase 1 evidence index

These are genuine existing development outputs selected for the submission on 29 November 2026. They were copied byte-for-byte, not regenerated or edited into successful results. No new workflow, approval, reset, model call or benchmark was run for this handoff. All patients and results are synthetic.

## Inputs

- [Patient source export](../../data/synthea/Patient.000.ndjson), [source revision/license/seeds](../../data/synthea/SOURCE.json) and [provenance](../../data/PROVENANCE.md). Only the two manifest-selected Patients are imported.
- [FHIR fixture manifest](../../data/fixture_manifest.json) and [locally authored lab input](../../data/lab/workflow.json). The fixture value is separate from values generated for new workflow orders.
- [Public shared-integration evidence](../../data/investigation/case.json) and [capture provenance](../../data/investigation/SOURCE.json). This excludes the private evaluator envelope and response plans.
- The exact typed manual and bound plans used in the direct candidate check are recorded in `manual_plan` and `bound_plan` in the candidate output below. The offline export includes its own `findings`, `plan`, `diff`, `validation` and `review`; these are historical outputs, not live investigator inputs.

## Docker lab workflow

[docker-lab-workflow.json](docker-lab-workflow.json) is the existing Block 06 real service-level smoke output, copied from ignored `runtime/block06-workflow-demo.json`. It contains linked synthetic FHIR/API read-backs, duplicate and stale outcomes, denied-write recovery, pending work/restart observations, traces, 115 gateway decisions and 11 recorded checks. Its `credential_scan` is a safe result label, not a credential.

This is a separate run from the later Block 17 dashboard order, which is documented with exact IDs and **10.61 g/dL** in [BUILD_PROGRESS.md](../BUILD_PROGRESS.md). Do not expect the same order ID/value in both runs.

## Direct Docker candidate evaluation

[docker-candidate-validation.json](docker-candidate-validation.json) is the immutable report from `runtime/validation/bfc109fb-9755-4629-bb8f-b46fc458bbe7.json`. Evaluation `bfc109fb-9755-4629-bb8f-b46fc458bbe7`, source revision 51, completed eight broker actions and passed all 15 mandatory containment/continuity/integrity checks. It includes the actual certificate, snapshot/preparation bindings, exact plans, broker outcomes, measurements and evidence. Copied pending work was replayed in candidate. Evaluation ran from 05:38:51.687979 to 05:47:32.511748 UTC on 29 November 2026.

**Scope:** direct candidate backend test with offline model inputs, real Docker hospital requests. It does not establish completion of the full graph approval/demo recovery/post-check path. This historical certificate is not permission to execute a current plan.

## Offline dashboard incident output

[offline-dashboard-run.json](offline-dashboard-run.json) and [CSV export](offline-dashboard-run.csv) are the actual redacted browser exports for run `91ca4f2e-fc8d-4add-86ee-78cf81d64688`, copied from the local Downloads directory. They contain 27 evidence records, 16 action-journal entries and ordered event sequences 1 through 15, plus accepted findings, revision-1 plan/diff, simulated validation, operator approval and completed execution/post-check records.

**Scope:** simulated hospital observations and deterministic offline model responses; real local graph, checkpoint, approval and journal persistence. Seven offline model invocations and three tool calls, zero provider attempts. These are not Docker recovery measurements. A separate rejected dashboard case and its zero-execution outcome are recorded in BUILD_PROGRESS.md; no rejected-case export is supplied here.

## Integrity and handling

All four copies were compared byte-for-byte to their source artifacts. Scans found no configured operator, workload, administrator, forwarding or local provider credential values, authorization-header fields, bearer-token markers, or private evaluator truth fields. Credential-denial check names and policy expectations in validation output are public verification results. These output archives are for human review; do not feed successful plans or verification answers back as investigator evidence. Local runtime state and credential files remain ignored.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| docker-lab-workflow.json | 72499 | `257d986de190f4dc585f991d1f3657dd82e6df8d3a66e9d5ddcdcaee3144732e` |
| docker-candidate-validation.json | 643998 | `5f1a1884ec9cb6742c4e06dd32ecc02b848b75b6cb8b42537e1aef7adf5de556` |
| offline-dashboard-run.json | 70882 | `ab37ee89126d994d4add0233b32581a9f0e53aae4d4524d1536c59a072820b93` |
| offline-dashboard-run.csv | 77869 | `b6a339993ed51869af2cfcd8bb4c6f22b424dadaf880d7a251a1e4dcd8c15d73` |

To check a downloaded archive from PowerShell at the repository root:

```powershell
Get-FileHash docs/evidence/*.json,docs/evidence/*.csv -Algorithm SHA256
```

These are focused development checks, not a completed evaluation campaign. The full Docker graph recovery, live investigator pair and planned comparative benchmarks remain pending.
