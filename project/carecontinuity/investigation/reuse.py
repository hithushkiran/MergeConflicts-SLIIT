"""Revalidate an immutable accepted security outcome for the exact recorded case."""

import json
from uuid import UUID

from carecontinuity.investigation.contracts import Draft, Outcome, View
from carecontinuity.investigation.grounding import validate_finding
from carecontinuity.investigation.tools import KINDS
from carecontinuity.models.contracts import ModelFault


def revalidate_security(store, shared, source_run_id, model_id, mode):
    try:
        source_run_id = str(UUID(str(source_run_id)))
        with store.connection() as db:
            row = db.execute("SELECT record FROM investigation_runs WHERE run_id=?", (source_run_id,)).fetchone()
        if not row:
            raise ValueError()
        run = json.loads(row[0])
        expected = {"case_id": str(shared.case.case_id), "case_revision": shared.case.revision,
                    "evidence_revision": shared.evidence_revision, "evidence_hash": shared.content_hash(),
                    "model_id": model_id, "mode": mode}
        if any(run.get(key) != value for key, value in expected.items()):
            raise ValueError()
        rows = store.outcomes(source_run_id)
        reads = [row["record"] for row in rows if row["role"] == "security" and row["kind"] == "tool"]
        accepted = [row["record"] for row in rows if row["role"] == "security" and row["kind"] == "finding"]
        if len(reads) != 1 or len(accepted) != 1:
            raise ValueError()
        read, outcome = reads[0], Outcome.model_validate(accepted[0])
        if (read["name"] != "read_security_evidence" or read["status"] != "returned"
                or any(read.get(key) != expected[key] for key in ("case_id", "case_revision", "evidence_revision", "evidence_hash"))):
            raise ValueError()
        allowed = {item.evidence_id: item for item in shared.evidence if item.fact.kind in KINDS["security"]}
        ids = [UUID(identifier) for identifier in read["retrieved_evidence_ids"]]
        if len(set(ids)) != len(ids) or any(identifier not in allowed for identifier in ids):
            raise ValueError()
        finding = outcome.finding
        for key, value in {"case_id": shared.case.case_id, "environment_id": shared.case.environment_id,
                "correlation_id": shared.case.correlation_id, "source_revision": shared.source_revision,
                "policy_version": shared.case.policy_version, "role": "security",
                "evidence_revision": shared.evidence_revision, "evidence_hash": shared.content_hash()}.items():
            if getattr(finding, key) != value:
                raise ValueError()
        view = View(case_id=shared.case.case_id, case_revision=shared.case.revision,
                    evidence_revision=shared.evidence_revision, evidence_hash=shared.content_hash(), role="security",
                    evidence=[allowed[identifier] for identifier in ids])
        fields = finding.model_dump(mode="json")
        draft = Draft.model_validate({**{key: fields[key] for key in Draft.model_fields if key != "messages"},
            "messages": [{"recipient": message.recipient, "evidence_ids": message.evidence_ids} for message in outcome.messages]})
        checked = validate_finding(shared, view, draft).finding
        if (checked.status != finding.status or checked.summary != finding.summary
                or set(checked.evidence_ids) != set(finding.evidence_ids)):
            raise ValueError()
        return {"source_run_id": source_run_id, "finding_id": str(finding.finding_id),
                "case_id": str(shared.case.case_id), "evidence_hash": shared.content_hash(),
                "evidence_ids": [str(identifier) for identifier in checked.evidence_ids], "status": "revalidated"}
    except Exception:
        raise ModelFault("security_finding_revalidation_failed") from None
