import json
import os
from pathlib import Path

from pydantic import Field, SecretStr
from carecontinuity.models.contracts import Strict, ModelFault


class Limits(Strict):
    model_calls: int = Field(default=2, strict=True, ge=1, le=20)
    tool_calls: int = Field(default=1, strict=True, ge=0, le=20)
    request_timeout_seconds: float = Field(default=30, gt=0, le=120)
    case_timeout_seconds: float = Field(default=90, gt=0, le=600)
    tool_timeout_seconds: float | None = Field(default=None, gt=0, le=600)


class Settings(Strict):
    model_id: str = Field(default="gemini-3.5-flash-lite", pattern=r"^gemini-[a-z0-9][a-z0-9.-]{0,99}$")
    api_key: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    limits: Limits = Field(default_factory=Limits)


def load_settings(path: Path, *, environ=None) -> Settings:
    env = os.environ if environ is None else environ
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if env.get("GEMINI_API_KEY"):
            data["api_key"] = env["GEMINI_API_KEY"]
        if env.get("CARECONTINUITY_GEMINI_MODEL"):
            data["model_id"] = env["CARECONTINUITY_GEMINI_MODEL"]
        result = Settings.model_validate(data)
    except Exception:
        raise ModelFault("invalid_local_model_configuration") from None
    key = result.api_key.get_secret_value()
    if not key.strip() or key.startswith("REPLACE_"):
        raise ModelFault("live_configuration_missing: set GEMINI_API_KEY or api_key in ignored runtime/config/model.json")
    if any(char.isspace() for char in key):
        raise ModelFault("invalid_local_model_configuration")
    return result
