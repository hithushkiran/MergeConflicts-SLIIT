"""Redact every response/export, including nested untrusted evidence strings."""
import re

PRIVATE = re.compile(r"credential|authorization|api.?key|secret|password|bearer|administrator|forwarding|evaluator|feasibility|expectation|fixture|raw|prompt|system_instruction", re.I)
TOKEN = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])")
BEARER = re.compile(r"Bearer\s+\S+", re.I)
SAFE_KEYS = {"containment.credentials"}  # A mandatory check name, not credential material.
SAFE_VALUES = {"candidate_outcome_uncertain_requires_review", "pending_synthetic_order_required"}


def redact(value):
    if isinstance(value, dict):
        return {redact(str(k)): redact(v) for k, v in value.items() if str(k) in SAFE_KEYS or not PRIVATE.search(str(k))}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        if value in SAFE_VALUES:
            return value
        return TOKEN.sub("[REDACTED]", BEARER.sub("[REDACTED]", value))
    return value
