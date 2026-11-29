"""Docker-exec-only connector/retry controls, never a workload HTTP endpoint."""

import json
import os
from pathlib import Path
import sys

from carecontinuity.broker.controls import Controls, read_controls, save_controls, route_scopes
from carecontinuity.security import load_credentials, matches
from carecontinuity.scenarios.mutation import revision
from carecontinuity.storage.workflow import WorkflowStore


def run(data):
    role, env = os.environ["CARECONTINUITY_ROLE"], os.environ["CARECONTINUITY_ENVIRONMENT"]
    if env != data["environment"]:
        raise ValueError()
    action = data["action"]
    config = load_credentials(role, env)
    if role == "gateway":
        if not matches(data["administrator"], config["administrator"]):
            raise ValueError()
        if action == "tick" and env in {"candidate", "demo"}:
            return {"revision": revision(advance=True)}
        if action == "state":
            return {"route_scopes": route_scopes(), "runtime_revision": revision()}
    if role == "integration":
        path = Path(os.environ["CARECONTINUITY_DB_PATH"])
        if action == "state":
            return {"controls": read_controls(path).model_dump(), "replacement_configured": bool(config.get("replacement"))}
        if action == "set-controls" and env in {"candidate", "demo"}:
            value = Controls.model_validate(data["controls"])
            if (value.active_connector == "integration_alt" or value.replacement_active) and not config.get("replacement"):
                raise ValueError()
            with WorkflowStore(path) as store, store._transaction():
                save_controls(store._connection, value)
            return {"controls": value.model_dump()}
    raise ValueError()


if __name__ == "__main__":
    try:
        result = run(json.load(sys.stdin))
    except Exception:
        raise SystemExit("Trusted broker operation rejected") from None
    print(json.dumps(result))
