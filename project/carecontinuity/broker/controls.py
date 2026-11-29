"""Fixed connector/retry inventory. No credential values enter these records."""

import json
from pathlib import Path
import sqlite3

from pydantic import BaseModel, ConfigDict
from typing import Literal

SCOPES = ("/fhir/ServiceRequest/{id}", "/fhir/Observation/{id}", "/fhir/DiagnosticReport/{id}")


class Controls(BaseModel):
    model_config = ConfigDict(extra="forbid")
    replacement_active: bool = False
    active_connector: Literal["integration", "integration_alt"] = "integration"
    retry_mode: Literal["manual", "selected_pending_once"] = "manual"


def read_controls(path: Path) -> Controls:
    with sqlite3.connect(path, isolation_level=None) as connection:
        exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name='broker_controls'").fetchone()
        row = connection.execute("SELECT record FROM broker_controls WHERE id=1").fetchone() if exists else None
        return Controls.model_validate_json(row[0]) if row else Controls()


def save_controls(connection, value: Controls) -> None:
    connection.execute("CREATE TABLE IF NOT EXISTS broker_controls (id INTEGER PRIMARY KEY CHECK(id=1), record TEXT NOT NULL)")
    connection.execute("INSERT INTO broker_controls VALUES (1,?) ON CONFLICT(id) DO UPDATE SET record=excluded.record", (value.model_dump_json(),))


def route_scopes() -> list[str]:
    path = Path("/run/policy/broker.json")
    if not path.exists():
        return []
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if set(value) != {"schema_version", "route_scopes"} or value["schema_version"] != 1:
            raise ValueError()
        scopes = value["route_scopes"]
        if not isinstance(scopes, list) or len(scopes) != len(set(scopes)) or any(scope not in SCOPES for scope in scopes):
            raise ValueError()
        return sorted(scopes)
    except (OSError, ValueError, TypeError):
        raise ValueError("broker_policy_unavailable") from None
