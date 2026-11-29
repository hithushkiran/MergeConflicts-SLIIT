"""Disabled-by-default permission fault, editable only by the trusted Docker host."""

import json
from pathlib import Path

from carecontinuity.fhir.routes import RESOURCE_TYPES


BASELINE = {"version": 1, "restricted_aliases": [], "deny_integration_fhir_put": [], "unavailable_aliases": []}


def scenario_policy() -> dict:
    path = Path("/run/policy/scenario.json")
    if not path.exists():
        return {**BASELINE}
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        if set(config) != set(BASELINE) or type(config["version"]) is not int or config["version"] != 1:
            raise ValueError()
        for key, permitted in (("restricted_aliases", {"workstation", "integration"}),
                               ("deny_integration_fhir_put", set(RESOURCE_TYPES)),
                               ("unavailable_aliases", {"integration_alt"})):
            if not isinstance(config[key], list) or any(item not in permitted for item in config[key]):
                raise ValueError()
        return config
    except (OSError, ValueError, TypeError):
        raise ValueError("Trusted scenario policy unavailable") from None


def integration_write_denied(resource_type: str) -> bool:
    # The gateway mounts this directory read-only; workloads get no editing endpoint.
    try:
        config = json.loads(Path("/run/policy/policy.json").read_text(encoding="utf-8"))
        if set(config) != {"enabled", "deny_integration_fhir_put"} or type(config["enabled"]) is not bool:
            raise ValueError()
        denied = config["deny_integration_fhir_put"]
        if not isinstance(denied, list) or any(kind not in RESOURCE_TYPES for kind in denied):
            raise ValueError()
        return config["enabled"] and resource_type in denied
    except (OSError, ValueError, TypeError):
        raise ValueError("Trusted policy configuration unavailable") from None
