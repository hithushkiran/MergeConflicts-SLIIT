"""Stateless Gemini Interactions REST adapter. No SDK/automatic function execution."""

from copy import deepcopy
from dataclasses import dataclass, field
import json
from typing import get_args
from urllib.request import Request, ProxyHandler, build_opener
from urllib.error import HTTPError

from carecontinuity.http import NoRedirect
from carecontinuity.models.contracts import (ModelReply, ToolCall, Usage, ModelFault,
    ProviderOutputDiagnostic, ProviderStatus, ProviderFinishReason)
from carecontinuity.models.io import background_read

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"


@dataclass(repr=False)
class Turn:
    reply: ModelReply
    # Opaque provider continuation (including thought signatures) is memory-only.
    steps: list[dict] = field(repr=False)


def output_diagnostic(body, category, secret):
    """Only allowlisted categorical metadata; never stringify provider fields."""
    def safe(value, allowed):
        if value is None:
            return None
        return value if isinstance(value, str) and value != secret and value in get_args(allowed) else "unrecognized"
    mapping = body if isinstance(body, dict) else {}
    steps = mapping.get("steps")
    outputs = [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []
    finish = mapping.get("finish_reason")
    if finish is None:
        finish = next((step["finish_reason"] for step in outputs if step.get("type") == "model_output" and "finish_reason" in step), None)
    return ProviderOutputDiagnostic(category=category,
        provider_status=safe(mapping.get("status"), ProviderStatus),
        finish_reason=safe(finish, ProviderFinishReason),
        has_text=any(step.get("type") == "model_output" and isinstance(step.get("content"), list)
                     and any(isinstance(content, dict) and content.get("type") == "text" for content in step["content"])
                     for step in outputs) if isinstance(steps, list) else None,
        has_tool_calls=any(step.get("type") == "function_call" for step in outputs) if isinstance(steps, list) else None,
        # Interactions documents errors[].code/message, not a dedicated
        # incomplete reason. Retain only presence, never arbitrary fault text.
        has_provider_errors=bool(mapping["errors"]) if isinstance(mapping.get("errors"), list) else None)


def parse_response(body, model_id, secret="", *, diagnostics=False):
    usage = None
    category = "invalid_envelope"
    try:
        if not isinstance(body, dict):
            raise ValueError()
        category = "credential_echo"
        if secret and secret in json.dumps(body):
            raise ValueError()
        category = "invalid_usage"
        raw_usage = body.get("usage") or {}
        usage = Usage(**{key: raw_usage.get("total_" + key) for key in Usage.model_fields if key != "total_tokens"},
                      total_tokens=raw_usage.get("total_tokens"))
        category = "model_mismatch"
        if body.get("model") != model_id:
            raise ValueError()
        category = "unsupported_status"
        if body.get("status") not in {"requires_action", "completed"}:
            raise ValueError()
        category = "invalid_steps"
        steps = body["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
            raise ValueError()
        calls, texts = [], []
        for step in steps:
            category = "invalid_step"
            if step["type"] == "function_call":
                category = "invalid_tool_call"
                calls.append(ToolCall(call_id=step["id"], name=step["name"], arguments=step["arguments"]))
            elif step["type"] == "model_output":
                category = "invalid_output_content"
                for content in step["content"]:
                    if content["type"] != "text":
                        raise ValueError()
                    texts.append(content["text"])
            elif step["type"] != "thought":
                category = "unsupported_step_type"
                raise ValueError()
        category = "status_tool_mismatch"
        if (body["status"] == "requires_action") != bool(calls):
            raise ValueError()
        # A pre-tool preamble has no authority and is not emitted as a result.
        category = "invalid_text"
        text = None if calls else "".join(texts)
        category = "unsafe_output_marker"
        if text and any(value in text for value in ("Authorization", "x-goog-api-key", "Bearer ")):
            raise ValueError()
        # These are the existing ModelReply constraints, classified before the
        # authoritative Pydantic validation. No incomplete output is repaired.
        category = ("too_many_tool_calls" if len(calls) > 4 else
                    "duplicate_tool_call_ids" if len({call.call_id for call in calls}) != len(calls) else
                    "empty_model_reply" if not calls and not text else
                    "text_limit" if text and len(text) > 8000 else "invalid_model_reply")
        reply = ModelReply(calls=calls, text=text, usage=usage)
        category = "invalid_continuation"
        return Turn(reply, deepcopy(steps))
    except Exception:
        diagnostic = output_diagnostic(body, category, secret) if diagnostics else None
        raise ModelFault("invalid_provider_output", usage=usage, provider_diagnostic=diagnostic) from None


class Gemini:
    def __init__(self, settings, *, diagnostics=False):
        self.model_id = settings.model_id
        self._key = settings.api_key.get_secret_value()
        self._diagnostics = diagnostics
        if not self._key.strip() or self._key.startswith("REPLACE_"):
            raise ModelFault("live_configuration_missing: set GEMINI_API_KEY or api_key in ignored runtime/config/model.json")

    def _post(self, payload, timeout):
        # Key is header-only, never URL/query/history/telemetry. No proxies,
        # redirects, provider error bodies, header logging, or automatic retries.
        request = Request(ENDPOINT, data=json.dumps(payload).encode(), method="POST",
                          headers={"Content-Type": "application/json", "x-goog-api-key": self._key})
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
                data = response.read(2 * 1024 * 1024 + 1)
                if len(data) > 2 * 1024 * 1024:
                    raise ValueError()
                return json.loads(data)
        except HTTPError as error:
            # Numeric status only; provider error bodies may echo input.
            raise ModelFault(f"provider_http_{error.code}") from None
        except Exception:
            raise ModelFault("provider_request_failed") from None

    async def generate(self, payload, timeout):
        try:
            body = await background_read(self._post, payload, timeout)
            return parse_response(body, self.model_id, self._key, diagnostics=self._diagnostics)
        except ModelFault:
            raise
        except Exception:
            raise ModelFault("provider_request_failed") from None

    def check_text(self, text):
        if self._key in text or any(value in text for value in ("Authorization", "x-goog-api-key", "Bearer ")):
            raise ModelFault("unsafe_model_or_tool_output")
