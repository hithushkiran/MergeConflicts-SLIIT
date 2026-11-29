"""Exact resource/method/query shapes shared by the gateway and thin client."""

import re
from urllib.parse import parse_qsl

RESOURCE_TYPES = ("Patient", "ServiceRequest", "Observation", "DiagnosticReport")
OWNER_SYSTEM = "https://carecontinuity.local/fixtures"
OWNER_CODE = "block05-v1"
MAX_BODY = 64 * 1024
ID_PATTERN = r"cc-[a-z0-9-]{1,60}"


def resource_path(path: str) -> tuple[str, str | None] | None:
    match = re.fullmatch(r"/fhir/(Patient|ServiceRequest|Observation|DiagnosticReport)(?:/(" + ID_PATTERN + r"))?", path)
    return (match[1], match[2]) if match else None


def valid_id(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(ID_PATTERN, value) is not None


def valid_query(raw: bytes, collection: bool) -> bool:
    if not collection:
        return not raw
    try:
        pairs = parse_qsl(raw.decode("ascii"), strict_parsing=True, keep_blank_values=True, max_num_fields=2)
    except (UnicodeError, ValueError):
        return False
    params = dict(pairs)
    return (len(params) == len(pairs) and params.get("_summary") == "count"
            and (params == {"_summary": "count"}
                 or params == {"_summary": "count", "_tag": f"{OWNER_SYSTEM}|{OWNER_CODE}"}))


def permitted(alias: str, method: str, identifier: str | None) -> bool:
    return ((method == "GET" and alias in {"integration", "verification"})
            or (method == "PUT" and identifier is not None and alias == "integration"))
