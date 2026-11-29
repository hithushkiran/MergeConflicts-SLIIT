from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from carecontinuity.domain.contracts import Evidence, Revision, Text


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


ProviderStatus = Literal["requires_action", "completed", "incomplete", "failed", "cancelled", "in_progress", "unrecognized"]
ProviderFinishReason = Literal["STOP", "MAX_TOKENS", "SAFETY", "RECITATION", "LANGUAGE", "OTHER", "BLOCKLIST",
    "PROHIBITED_CONTENT", "SPII", "MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "FINISH_REASON_UNSPECIFIED",
    "stop", "max_tokens", "max_output_tokens", "length", "safety", "other", "unrecognized"]


class ProviderOutputDiagnostic(Strict):
    category: Literal["invalid_envelope", "credential_echo", "invalid_usage", "model_mismatch", "unsupported_status",
        "invalid_steps", "invalid_step", "invalid_tool_call", "invalid_output_content", "unsupported_step_type",
        "status_tool_mismatch", "invalid_text", "unsafe_output_marker", "empty_model_reply", "text_limit",
        "too_many_tool_calls", "duplicate_tool_call_ids", "invalid_model_reply", "invalid_continuation"]
    provider_status: ProviderStatus | None
    finish_reason: ProviderFinishReason | None
    has_text: bool | None
    has_tool_calls: bool | None
    has_provider_errors: bool | None = None


class ModelFault(RuntimeError):
    """Fixed safe codes and optional typed metadata; never raw provider diagnostics."""
    def __init__(self, code, *, usage=None, provider_diagnostic=None):
        super().__init__(code)
        self.usage = usage
        self.provider_diagnostic = provider_diagnostic


class ToolCall(Strict):
    call_id: str = Field(min_length=1, max_length=200)
    name: str = Field(pattern=r"^[a-z_]{1,64}$")
    arguments: dict


class Usage(Strict):
    input_tokens: int | None = Field(default=None, strict=True, ge=0)
    output_tokens: int | None = Field(default=None, strict=True, ge=0)
    thought_tokens: int | None = Field(default=None, strict=True, ge=0)
    total_tokens: int | None = Field(default=None, strict=True, ge=0)


class ModelReply(Strict):
    calls: list[ToolCall] = Field(default_factory=list, max_length=4)
    text: str | None = Field(default=None, min_length=1, max_length=8000)
    usage: Usage = Field(default_factory=Usage)

    @model_validator(mode="after")
    def one_kind(self):
        if bool(self.calls) == bool(self.text) or len({call.call_id for call in self.calls}) != len(self.calls):
            raise ValueError("ambiguous_model_output")
        return self


class EvidenceArgs(Strict):
    case_id: UUID
    case_revision: Revision


class Observation(Strict):
    kind: Literal["gateway_decision", "pending_order"]
    identity_alias: Literal["workstation", "integration", "integration_alt", "lab"]
    status: Literal["denied", "pending"]
    correlation_id: UUID


class SyntheticEvidence(Evidence):
    synthetic: Literal[True] = True
    case_revision: Revision
    observations: list[Observation] = Field(min_length=1, max_length=10)


class FinalAnswer(Strict):
    case_id: UUID
    evidence_ids: list[UUID] = Field(min_length=1, max_length=10)
    summary: Text
