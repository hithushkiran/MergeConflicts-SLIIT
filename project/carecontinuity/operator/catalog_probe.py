"""Fixed read-only Docker-exec probe; credentials arrive only on private stdin."""
import json
import os
import sqlite3
import sys
from contextlib import closing


def run(data):
    if data["environment"] not in {"demo", "candidate"}:
        raise ValueError()
    if data["kind"] == "patients" and os.environ.get("CARECONTINUITY_ROLE") == "control":
        from carecontinuity.fhir.client import FhirClient
        client = FhirClient(data["environment"], data["credential"])
        return [p for identifier in ("cc-b05-patient-1", "cc-b05-patient-2") if (p := client.get("Patient", identifier))]
    if (data["kind"] == "order_ids" and os.environ.get("CARECONTINUITY_ROLE") == "integration"
            and os.environ.get("CARECONTINUITY_ENVIRONMENT") == data["environment"]):
        with closing(sqlite3.connect("file:" + os.environ["CARECONTINUITY_DB_PATH"] + "?mode=ro", uri=True)) as db:
            return [row[0] for row in db.execute("SELECT order_id FROM workflow_orders ORDER BY order_id LIMIT 25")]
    raise ValueError()


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except Exception:
        raise SystemExit("operator_catalog_unavailable") from None
