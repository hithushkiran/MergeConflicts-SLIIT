"""Explicit offline model fixtures and candidate simulator. No HTTP or certificates."""
from copy import deepcopy
from contextlib import nullcontext
import json
from uuid import UUID, uuid4
from pydantic import TypeAdapter

from carecontinuity.broker.contracts import BrokerAction, ManualPlan
from carecontinuity.broker.controls import SCOPES
from carecontinuity.domain.contracts import Plan
from carecontinuity.models.gemini import parse_response
from carecontinuity.models.offline import Offline
from carecontinuity.planning.contracts import Proposal, Measurement
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.verification.contracts import MANDATORY, Check, certifiable


def make_proposal(context, previous=None):
    case = context["case"]
    common = {key: case[key] for key in ("case_id", "environment_id", "correlation_id", "policy_version")}
    common["source_revision"] = context["source_revision"]
    security, workflow = context["findings"]["security"], context["findings"]["workflow"]
    pending = next(item["fact"] for item in context["evidence"] if item["fact"]["kind"] == "pending_work")
    pending_id = next(item["evidence_id"] for item in context["evidence"] if item["fact"]["kind"] == "pending_work")
    inventory_id = next(item["evidence_id"] for item in context["evidence"] if item["fact"]["kind"] == "inventory")
    alias = security["proposed_restrictions"][0]["identity_alias"]
    actions = []
    def add(operation, target, arguments, conditions=(), support=None):
        actions.append(TypeAdapter(BrokerAction).validate_python({**common, "operation": operation, "target": target,
            "arguments": arguments, "preconditions": ["candidate_prepared", *conditions],
            "expected_effect": {"restrict_identity": "Deny requests by the implicated identity", "activate_connector": "Activate the configured replacement",
                "grant_scope": "Allow this exact approved FHIR write", "switch_connector": "Use the replacement for legitimate delivery",
                "configure_retry": "Enable only the selected pending message", "replay_pending": "Deliver the specified pending message once"}[operation],
            "evidence_ids": support or [inventory_id, workflow["operations_at_risk"][0]["evidence_ids"][0]]}))
    add("restrict_identity", alias, {}, support=security["proposed_restrictions"][0]["evidence_ids"])
    needs_delivery = bool(workflow["operations_at_risk"])
    if previous:
        measured_failures = {objection["check"] for objection in previous["objections"]}
        needs_delivery = any(name.startswith("continuity.") for name in measured_failures) or any(
            action["operation"] == "switch_connector" for action in previous["proposal"]["manual"]["actions"])
    if needs_delivery:
        add("activate_connector", "integration_alt", {})
        for path in SCOPES:
            add("grant_scope", "integration_alt", {"method": "PUT", "path": path}, ("replacement_active",))
        add("switch_connector", "integration", {"connector": "integration_alt"}, ("replacement_active",))
        add("configure_retry", "integration", {"mode": "selected_pending_once"})
        add("replay_pending", pending["order_id"], {"message_id": pending["message_id"], "message_sequence": pending["sequence"]}, ("message_pending",), [pending_id])
    evidence = sorted({str(identifier) for action in actions for identifier in action.evidence_ids})
    plan = Plan(**common, plan_id=previous["proposal"]["manual"]["plan"]["plan_id"] if previous else uuid4(),
        plan_revision=previous["proposal"]["manual"]["plan"]["plan_revision"] + 1 if previous else 1,
        plan_hash="0" * 64, evidence_ids=evidence, action_ids=[a.action_id for a in actions])
    raw = {"schema_version": 1, "target_environment": "candidate", "snapshot_id": context["snapshot_id"],
           "plan": plan.model_dump(mode="json"), "actions": [a.model_dump(mode="json") for a in actions]}
    hashed = deepcopy(raw); hashed["plan"].pop("plan_hash")
    raw["plan"]["plan_hash"] = digest(hashed)
    return Proposal(manual=ManualPlan.model_validate(raw),
        uncertainty=["Replacement availability and workflow effects require independent candidate measurements."],
        recovery={"operation": "retain_restrictions_and_escalate", "max_revisions": context.get("max_plan_attempts", 2) - 1, "requires_operator_review": True},
        previous_plan_hash=previous["proposal"]["manual"]["plan"]["plan_hash"] if previous else None,
        addressed_objections=[o["objection_id"] for o in previous["objections"]] if previous else [])


class OfflineResponseAgents(Offline):
    model_id = "offline-response-agents-test"
    async def generate(self, payload, timeout):
        request = json.loads(payload["input"][0]["content"][0]["text"])
        if request["role"] == "planner":
            text = make_proposal(request["context"], request["previous"]).model_dump_json()
            steps = [{"type": "model_output", "content": [{"type": "text", "text": text}]}]
            status = "completed"
        else:
            results = [step for step in payload["input"] if step["type"] == "function_result"]
            if not results:
                steps = [{"type": "function_call", "id": "offline-candidate-test", "name": "test_candidate_plan",
                    "arguments": {"plan_hash": request["plan_hash"], "plan_revision": request["plan_revision"], "optional_checks": ["broker_journal"]}}]
                status = "requires_action"
            else:
                result = json.loads(results[0]["result"][0]["text"])
                checks = {name: Check.model_validate(value) for name, value in result["measurement"]["checks"].items()}
                passed = certifiable(checks) and result["measurement"]["broker_status"] == "succeeded"
                unavailable = any(check.details.get("reason") == "replacement_unavailable" for check in checks.values())
                text = json.dumps({"decision": "passed" if passed else "escalate" if unavailable else "revise",
                    "objection_ids": [o["objection_id"] for o in result["objections"]],
                    "uncertainty": ["Offline measurements do not establish live hospital or approval readiness."]})
                steps = [{"type": "model_output", "content": [{"type": "text", "text": text}]}]
                status = "completed"
        return parse_response({"model": self.model_id, "status": status, "steps": steps}, self.model_id)


class OfflineCandidate:
    """Test double for the combined Block 10 candidate test boundary.

    Uses real broker projection/precondition code and mandatory verdict registry;
    workload observations are simulated fixtures, never live FHIR evidence.
    """
    def __init__(self, context, *, replacement_available=True, incorrect_result=False):
        self.context, self.available, self.incorrect = context, replacement_available, incorrect_result
        self.calls = 0
        self.journal = []

    def evaluate(self, manual, optional_checks):
        import broker
        self.calls += 1
        broker.destination(manual.target_environment)
        pending = next(item["fact"] for item in self.context["evidence"] if item["fact"]["kind"] == "pending_work")
        message = {"message_id": pending["message_id"], "message_sequence": pending["sequence"]}
        # Fresh baseline for every plan attempt, including revisions.
        state = {"broker_controls": {"replacement_active": False, "active_connector": "integration", "retry_mode": "manual"},
            "faults": {"restricted_aliases": []}, "availability": {"identity_status": {"integration_alt": 200 if self.available else 503}},
            "replacement_configured": True, "route_scopes": [], "order": {"order_id": pending["order_id"], "pending_result": message},
            "outbox": [{"status": "pending", "message": message}]}
        self.journal = []
        error = None
        for action in manual.actions:
            before = deepcopy(state)
            self.journal.append({"action_id": str(action.action_id), "status": "intent"})
            try:
                state = broker.projected(state, action)
                if action.operation == "replay_pending":
                    state["order"]["pending_result"] = None
                    state["outbox"][0]["status"] = "delivered"
                self.journal[-1].update(status="succeeded", changes=broker.differences(before, state))
            except RuntimeError as fault:
                error = str(fault)
                self.journal[-1].update(status="failed")
                break
        alias = self.context["findings"]["security"]["proposed_restrictions"][0]["identity_alias"]
        contained = alias in state["faults"]["restricted_aliases"]
        active = state["broker_controls"]["active_connector"]
        continuity = active not in state["faults"]["restricted_aliases"] and (
            active == "integration" or self.available and state["broker_controls"]["replacement_active"] and set(state["route_scopes"]) == set(SCOPES))
        delivered = continuity and state["order"]["pending_result"] is None
        integrity = delivered and not self.incorrect
        # Fixed simulated observations for auth/duplicate/stale probes. The same
        # mandatory names and pass gate used by Block 10 remain authoritative.
        values = {"containment.identity": contained, "containment.credentials": True, "containment.administration": True,
            "containment.scopes": set(state["route_scopes"]) <= set(SCOPES), "continuity.submit": True,
            "continuity.delivery": delivered, "continuity.report": delivered,
            "integrity.plan": error is None and len(self.journal) == len(manual.actions),
            "integrity.first_result": integrity, "integrity.idempotent_submit": delivered, "integrity.duplicate": integrity,
            "integrity.newer_result": integrity, "integrity.stale": integrity, "integrity.audit": delivered,
            "integrity.stable_evaluation": True}
        checks = {name: Check(status="passed" if values[name] else "failed",
            details={"source": "offline-simulation", "reason": error or "simulated_measurement", "candidate_only": True}) for name in MANDATORY}
        return Measurement(mode="offline-simulation", evaluation_id=uuid4(), plan_hash=manual.plan.plan_hash,
            plan_revision=manual.plan.plan_revision, checks=checks, broker_status="succeeded" if error is None else "partial",
            optional_checks={"broker_journal": all(row["status"] == "succeeded" for row in self.journal)} if "broker_journal" in optional_checks else {})


class StackCandidate:
    """Trusted operator-host bridge; not registered by the offline CLI/tests."""
    def __init__(self, source=None, *, source_factory=None):
        self.source, self.source_factory = source, source_factory
    def evaluate(self, manual, optional_checks):
        import validation
        # Runtime invokes tools on a worker thread. An authenticated Controller
        # (and its SQLite connection) must be opened on that same thread.
        with self.source_factory() if self.source_factory else nullcontext(self.source) as source:
            report = validation.test(source, manual.model_dump(mode="json"))
        return Measurement(mode="stack", evaluation_id=report["evaluation_id"], plan_hash=manual.plan.plan_hash,
            plan_revision=manual.plan.plan_revision, checks={name: Check.model_validate(value) for name, value in report["checks"].items()},
            broker_status="succeeded" if report.get("broker", {}).get("status") == "succeeded" else "partial",
            optional_checks={"broker_journal": report.get("broker", {}).get("cursor") == len(manual.actions)} if "broker_journal" in optional_checks else {})
