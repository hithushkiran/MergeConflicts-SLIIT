"""Trusted import of a public scenario evidence projection, never its evaluator envelope."""

from uuid import UUID
from carecontinuity.investigation.contracts import (SharedCase, Item, Access, Dependency, Trace, Pending, Priority, Inventory, evidence_id)

ALIASES = {"clinician", "integration", "integration_alt", "lab", "workstation", "verification"}
ORIGINS = {"access": "captured-gateway", "observed_dependency": "captured-gateway",
           "declared_dependency": "declared-inventory", "inventory": "declared-inventory", "trace": "captured-trace",
           "pending_work": "captured-trace", "priority": "operator-priority", "document": "untrusted-document"}


def assemble(case, source_revision, captured_at, facts, evidence_revision=1):
    unique = {evidence_id(case.case_id, evidence_revision, fact): fact for fact in facts}
    items = [Item(case_id=case.case_id, environment_id=case.environment_id, correlation_id=getattr(fact, "correlation_id", None) or case.correlation_id,
                  source_revision=source_revision, policy_version=case.policy_version, case_revision=case.revision,
                  evidence_id=identifier, created_at=captured_at, source=ORIGINS[fact.kind], summary=fact.kind + " record",
                  status="observed", fact=fact) for identifier, fact in unique.items()]
    return SharedCase(schema_version=1, synthetic=True, case=case, source_revision=source_revision,
                      captured_at=captured_at, evidence_revision=evidence_revision, evidence=items)


def project_public(case, public, priorities):
    if public["case_id"] != str(case.case_id) or public["environment"] not in {"demo", "candidate"}:
        raise ValueError("case_projection_mismatch")
    facts = [Inventory(aliases=sorted(ALIASES), services=["gateway", "integration", "lab", "fhir"])]
    for edge in public["declared_dependencies"]:
        facts.append(Dependency(kind="declared_dependency", identity_alias=edge["from"], target=edge["to"], operation=edge["operation"], outcome="declared"))
    for event in public["gateway_decisions"]:
        if event["identity"] in ALIASES and (event["operation"].startswith("GET /admin/") or event["operation"] in {
                "PUT /fhir/Observation/{id}", "POST lab.process", "POST results.deliver"}):
            facts.append(Access(identity_alias=event["identity"], operation=event["operation"], target=event["target"],
                                decision=event["decision"], reason=event["reason"], correlation_id=event["correlation_id"]))
        # A workflow failure is not a successful request. Matching service
        # traces establish that dispatch actually reached the target service.
        target_traces = public["workflow_traces"].get(event["target"], [])
        if (event["identity"] in ALIASES and event["operation"] in {"POST lab.process", "POST results.deliver"}
                and event["reason"] == "workflow_request_failed" and any(t["correlation_id"] == event["correlation_id"] for t in target_traces)):
            facts.append(Dependency(kind="observed_dependency", identity_alias=event["identity"], target=event["target"],
                         operation=event["operation"], correlation_id=event["correlation_id"], outcome="failed"))
    for event in public["observed_communications"]:
        if event["from"] in ALIASES and event["operation"].startswith(("POST ", "PUT ")):
            facts.append(Dependency(kind="observed_dependency", identity_alias=event["from"], target=event["to"], operation=event["operation"],
                                    correlation_id=event["correlation_id"], outcome="observed"))
    for service, traces in public["workflow_traces"].items():
        for trace in traces:
            facts.append(Trace(service=service, operation=trace["operation"], correlation_id=trace["correlation_id"], sequence=trace.get("sequence")))
    order = public["order"]
    pending = order["pending_result"]
    if pending is not None:
        facts.append(Pending(order_id=order["order_id"], message_id=pending["message_id"], sequence=pending["message_sequence"], status=order["status"]))
    facts.extend(Priority.model_validate(priority) for priority in priorities)
    return assemble(case, public["revision"], public["captured_at"], facts)
