"""Deterministic citation/typed-fact checks, not another model or verifier agent."""

from hashlib import sha256

from carecontinuity.domain.contracts import AgentMessage
from carecontinuity.models.contracts import ModelFault
from carecontinuity.investigation.contracts import InvestigatorFinding, Outcome


def risk_proof_gaps(risk, retrieved):
    if any(identifier not in retrieved for identifier in risk.evidence_ids):
        return ["evidence_not_retrieved_by_role"]
    proof = [retrieved[identifier].fact for identifier in risk.evidence_ids]
    traffic = [f for f in proof if f.kind == "observed_dependency" and f.identity_alias == risk.identity_alias
               and f.target == risk.target and f.operation == risk.operation]
    checks = {
        "missing_matching_observed_dependency": bool(traffic),
        "missing_matching_priority": any(f.kind == "priority" and f.required_operation == risk.operation for f in proof),
        "missing_pending_work": any(f.kind == "pending_work" for f in proof),
        "missing_correlated_trace": any(f.kind == "trace" and f.correlation_id in {t.correlation_id for t in traffic} for f in proof),
    }
    return [reason for reason, passed in checks.items() if not passed]


def sanitized_risk_rejection(view, draft, code):
    """Opt-in typed diagnostics only; arbitrary model strings are never retained."""
    known_operations = {"POST lab.process", "lab.process", "POST results.deliver", "results.deliver",
                        "PUT /fhir/Observation/{id}", "PUT /fhir/DiagnosticReport/{id}", "POST orders.submit"}
    retrieved = {item.evidence_id: item for item in view.evidence}
    risks = []
    for index, risk in enumerate(draft.operations_at_risk):
        risks.append({"index": index, "identity_alias": risk.identity_alias, "target": risk.target,
            "operation": risk.operation if risk.operation in known_operations else "[redacted-unrecognized-operation]",
            "operation_sha256": sha256(risk.operation.encode()).hexdigest(),
            "evidence_ids": [str(identifier) for identifier in risk.evidence_ids],
            "proof_gaps": risk_proof_gaps(risk, retrieved)})
    return {"code": code, "risks": risks}


def validate_finding(shared, view, draft):
    if draft.role != view.role:
        raise ModelFault("finding_role_mismatch")
    retrieved = {item.evidence_id: item for item in view.evidence}
    cited = set()
    def facts(ids):
        if not ids or any(identifier not in retrieved for identifier in ids):
            raise ModelFault("evidence_not_retrieved_by_role")
        cited.update(ids)
        return [retrieved[identifier].fact for identifier in ids]
    uncertain = False
    for claim in draft.claims:
        actual = facts([claim.evidence_id])[0]
        if claim.certainty == "supported" and (actual != claim.fact or actual.kind == "document"):
            raise ModelFault("unsupported_supported_claim")
        if claim.certainty == "uncertain":
            uncertain = True
            if not draft.missing_information:
                raise ModelFault("uncertain_claim_requires_missing_information")
    if view.role == "security" and (draft.dependencies or draft.operations_at_risk):
        raise ModelFault("finding_role_scope_violation")
    if view.role == "workflow" and draft.proposed_restrictions:
        raise ModelFault("finding_role_scope_violation")
    if view.role == "workflow" and not draft.operations_at_risk and not draft.missing_information:
        raise ModelFault("workflow_uncertainty_requires_missing_information")
    for proposal in draft.proposed_restrictions:
        if not any(f.kind == "access" and f.identity_alias == proposal.identity_alias and f.decision == "deny"
                   and f.operation.startswith("GET /admin/") for f in facts(proposal.evidence_ids)):
            raise ModelFault("restriction_not_linked_to_implicated_access")
    for proposal in draft.dependencies:
        if not any(f.kind == proposal.basis and f.identity_alias == proposal.identity_alias
                   and f.target == proposal.target and f.operation == proposal.operation for f in facts(proposal.evidence_ids)):
            raise ModelFault("unsupported_dependency")
    for risk in draft.operations_at_risk:
        facts(risk.evidence_ids)
        if risk_proof_gaps(risk, retrieved):
            raise ModelFault("unsupported_workflow_risk")
    for message in draft.messages:
        if message.recipient not in {"planner", "workflow" if view.role == "security" else "security"}:
            raise ModelFault("message_recipient_not_authorized")
        facts(message.evidence_ids)
    # Model prose cannot smuggle an ungrounded assertion into a supported
    # summary/message: only validated structured observations are summarized.
    descriptions = []
    for claim in draft.claims:
        fact = claim.fact
        subject = getattr(fact, "identity_alias", getattr(fact, "service", fact.kind))
        operation = getattr(fact, "operation", fact.kind)
        descriptions.append(f"{claim.certainty}: {subject} {operation}")
    summary = "; ".join(descriptions)[:1900]
    common = {"case_id": shared.case.case_id, "environment_id": shared.case.environment_id,
              "correlation_id": shared.case.correlation_id, "source_revision": shared.source_revision,
              "policy_version": shared.case.policy_version}
    finding = InvestigatorFinding(**common, role=view.role, summary=summary,
        evidence_ids=sorted(cited, key=str), status="uncertain" if uncertain or (view.role == "workflow" and not draft.operations_at_risk) else "supported",
        evidence_revision=shared.evidence_revision, evidence_hash=shared.content_hash(), claims=draft.claims,
        uncertainty=draft.uncertainty, missing_information=draft.missing_information,
        proposed_restrictions=draft.proposed_restrictions, dependencies=draft.dependencies, operations_at_risk=draft.operations_at_risk)
    messages = [AgentMessage(**common, sender=view.role, recipient=message.recipient,
        content=("; ".join(description for claim, description in zip(draft.claims, descriptions)
                           if claim.evidence_id in message.evidence_ids)[:1900] or "Referenced evidence supplied for review; no execution requested."),
        evidence_ids=message.evidence_ids, status="finding") for message in draft.messages]
    return Outcome(finding=finding, messages=messages)
