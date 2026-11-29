# Block 05 data provenance

The Patient source is a **Synthea-generated synthetic population**, published by [SMART on FHIR](https://github.com/smart-on-fhir/sample-bulk-fhir-datasets). No real patient records are used. The full 36,852-byte Patient source file contains 11 records; the upstream branch is named `10-patients`. Only the two IDs selected in `fixture_manifest.json` are imported.

- Sample revision: `54fa822575407ffc3255bc1d510749a28c29eb38`.
- Exact source: [Patient.000.ndjson](https://raw.githubusercontent.com/smart-on-fhir/sample-bulk-fhir-datasets/54fa822575407ffc3255bc1d510749a28c29eb38/Patient.000.ndjson).
- Dataset license: **CC0-1.0**, per the publisher's [pinned license declaration](https://github.com/smart-on-fhir/sample-bulk-fhir-datasets/blob/515d8ae663428ffbe8e8932bfeca4c1f65388d24/README.md#license). The generation script has a separate Apache-2.0 license; that is not the dataset license.
- Synthea version identifier in both selected Patient narratives: `aa0772f`.
- Population seed in those narratives: `54321`.
- Person seed `859655116537576661`: source Patient `0bee1bc6-1a91-bcd5-7bc0-02fadc5217d6`, imported as `cc-b05-patient-1`.
- Person seed `3627485510884732887`: source Patient `32576ada-5829-2fd7-63ee-2253bdd5da55`, imported as `cc-b05-patient-2`.

`synthea/SOURCE.json` records these facts in machine-readable form. The exact generator binary/build options were not reproduced locally; this block uses the fixed published export. No sample archive or Java generator installation was needed. The imported Patient content preserves the source fields/narratives, with deterministic application IDs and added ownership tag/identifier. Source server-managed metadata, if any, is excluded on import.

`lab/workflow.json` is **locally authored synthetic development data**, not Synthea laboratory output. It defines one ServiceRequest, Observation and DiagnosticReport for patient 1. `CC-SYNTH-HGB` is a local test code, with a fixed illustrative quantity of 13.5 g/dL and fixed timestamps. It is a fixture for linking/testing software, not a diagnosis or validated clinical model. No service-based order-to-result execution is implemented here.

All five resources have `meta.tag` system `https://carecontinuity.local/fixtures`, code `block05-v1`, plus an ownership identifier in the same system whose value is `block05-v1/<resource-id>`. The manifest lists every owned ID. Seeding refuses collisions with unowned records and refuses to overwrite changed owned records. There is no delete or reset command. Existing data, unrelated records, and the other environment are preserved. Seeding is a trusted, sequential local setup operation; it is not a distributed/concurrent importer.

## SHA-256

| File | SHA-256 |
| --- | --- |
| synthea/Patient.000.ndjson | `96aea9b620c32435b8f7dcb50f1e23ff234351cbc1d0b513cf29852e31bc089a` |
| synthea/SOURCE.json | `260cef0ab2e91656e1255a1f21cddf23364bb9b27a41d6cc08ac43b46a87381a` |
| lab/workflow.json | `326af704fd3e7cf6af630de792d30bc922777042aa359df660e87287605eaa5e` |
| fixture_manifest.json | `c6b14ffaa99dd15e8dea450e2b2ccd0f5b1132dc9893ca6812ea1974aa3f4cd6` |

The importer checks `SHA256SUMS` before every seed/snapshot. `.gitattributes` preserves bytes under data/ across Windows/Linux checkouts. Fixture updates require deliberate provenance/hash review. The Docker image includes only the selected fixture directories, manifest and checksums; evaluation truth and runtime secrets are excluded.
