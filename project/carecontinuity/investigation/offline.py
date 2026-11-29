"""Explicit test adapter: derives quotes/proposals from the returned view, not fixture labels."""

import json
from carecontinuity.models.offline import Offline
from carecontinuity.models.gemini import parse_response


def draft_from_view(view):
    role = view["role"]
    items = view["evidence"]
    selected = []
    restrictions, dependencies, risks = [], [], []
    missing = ["Malicious intent and effect of a future restriction are not established by these read-only observations."]
    if role == "security":
        selected = [item for item in items if item["fact"]["kind"] == "access"
                    and item["fact"]["decision"] == "deny" and item["fact"]["operation"].startswith("GET /admin/")][:4]
        for alias in sorted({item["fact"]["identity_alias"] for item in selected}):
            restrictions.append({"identity_alias": alias, "evidence_ids": [item["evidence_id"] for item in selected if item["fact"]["identity_alias"] == alias]})
    else:
        declared = [item for item in items if item["fact"]["kind"] == "declared_dependency"][:6]
        for item in declared:
            fact = item["fact"]
            dependencies.append({"identity_alias": fact["identity_alias"], "target": fact["target"], "operation": fact["operation"],
                                 "basis": fact["kind"], "evidence_ids": [item["evidence_id"]]})
        selected.extend(declared)
        for traffic in [item for item in items if item["fact"]["kind"] == "observed_dependency"]:
            fact = traffic["fact"]
            priority = next((item for item in items if item["fact"]["kind"] == "priority" and item["fact"]["required_operation"] == fact["operation"]), None)
            pending = next((item for item in items if item["fact"]["kind"] == "pending_work"), None)
            trace = next((item for item in items if item["fact"]["kind"] == "trace" and item["fact"]["correlation_id"] == fact["correlation_id"]), None)
            if priority and pending and trace:
                proof = [traffic, priority, pending, trace]
                selected.extend(proof)
                risks.append({"identity_alias": fact["identity_alias"], "target": fact["target"], "operation": fact["operation"],
                              "evidence_ids": [item["evidence_id"] for item in proof]})
                break
        if not risks:
            missing.append("No matching observed operation, trace, pending work and operator priority were retrieved together.")
    if not selected:
        selected = [item for item in items if item["fact"]["kind"] == "inventory"][:1]
    selected = list({item["evidence_id"]: item for item in selected}.values())
    return {"role": role, "claims": [{"evidence_id": item["evidence_id"], "fact": item["fact"], "certainty": "supported"} for item in selected],
            "uncertainty": ["These are recorded synthetic observations, not proof of compromise or a verified remediation."],
            "missing_information": missing, "proposed_restrictions": restrictions, "dependencies": dependencies, "operations_at_risk": risks,
            "messages": [{"recipient": "planner", "evidence_ids": [item["evidence_id"] for item in selected]}]}


class OfflineInvestigators(Offline):
    model_id = "offline-investigators-test"

    async def generate(self, payload, timeout):
        request = json.loads(payload["input"][0]["content"][0]["text"])
        results = [step for step in payload["input"] if step["type"] == "function_result"]
        if not results:
            steps = [{"type": "function_call", "id": "offline-" + request["role"], "name": "read_" + request["role"] + "_evidence",
                      "arguments": {"case_id": request["case_id"], "case_revision": request["case_revision"]}}]
            status = "requires_action"
        else:
            view = json.loads(results[0]["result"][0]["text"])
            steps = [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(draft_from_view(view))}]}]
            status = "completed"
        return parse_response({"model": self.model_id, "status": status, "steps": steps}, self.model_id)
