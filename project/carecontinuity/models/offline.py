"""Explicit deterministic test adapter. Never selected by live configuration."""

import json
from carecontinuity.models.gemini import parse_response


class Offline:
    model_id = "offline-test"

    async def generate(self, payload, timeout):
        results = [step for step in payload["input"] if step["type"] == "function_result"]
        if not results:
            text = payload["input"][0]["content"][0]["text"]
            context = json.loads(text)
            steps = [{"type": "function_call", "id": "offline-call-1", "name": "read_synthetic_case_evidence",
                      "arguments": {"case_id": context["case_id"], "case_revision": context["case_revision"]}}]
            status = "requires_action"
        else:
            evidence = json.loads(results[0]["result"][0]["text"])
            final = {"case_id": evidence["case_id"], "evidence_ids": [evidence["evidence_id"]],
                     "summary": "Synthetic evidence records a denied workstation request and pending integration work."}
            steps = [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(final)}]}]
            status = "completed"
        # Usage intentionally absent: offline does not invent provider tokens.
        return parse_response({"model": self.model_id, "status": status, "steps": steps}, self.model_id)

    def check_text(self, text):
        from carecontinuity.models.contracts import ModelFault
        if any(value in text for value in ("Authorization", "x-goog-api-key", "Bearer ")):
            raise ModelFault("unsafe_model_or_tool_output")
