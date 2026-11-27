"""Fixed, owned fixtures. No delete/reset operation; preserve conflicting records."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path

from carecontinuity.fhir.client import FhirClient, FhirValidationError, logical
from carecontinuity.fhir.routes import OWNER_CODE, OWNER_SYSTEM

DATA = Path(os.environ.get("CARECONTINUITY_FIXTURE_DIR", Path(__file__).resolve().parents[3] / "data"))


def fixtures() -> tuple[dict, list[dict]]:
    for line in (DATA / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != digest:
            raise FhirValidationError("Fixture hash does not match recorded provenance")
    manifest = json.loads((DATA / "fixture_manifest.json").read_text(encoding="utf-8"))
    patients = {patient["id"]: patient for patient in (
        json.loads(line) for line in (DATA / "synthea" / "Patient.000.ndjson").read_text(encoding="utf-8").splitlines() if line
    )}
    resources = []
    for selected in manifest["patients"]:
        patient = logical(patients[selected["source_id"]])
        patient["id"] = selected["id"]
        resources.append(patient)
    resources.extend(json.loads((DATA / "lab" / "workflow.json").read_text(encoding="utf-8")))
    for resource in resources:
        resource.setdefault("meta", {}).setdefault("tag", []).append({"system": OWNER_SYSTEM, "code": OWNER_CODE})
        resource.setdefault("identifier", []).append({"system": OWNER_SYSTEM, "value": OWNER_CODE + "/" + resource["id"]})
    actual = {(resource["resourceType"], resource["id"]) for resource in resources}
    expected = {(kind, identifier) for kind, identifiers in manifest["resources"].items() for identifier in identifiers}
    if actual != expected or len(resources) != len(expected):
        raise FhirValidationError("Fixture resources do not match the ownership manifest")
    return manifest, resources


def owns(resource: dict) -> bool:
    return ({"system": OWNER_SYSTEM, "code": OWNER_CODE} in resource.get("meta", {}).get("tag", [])
            and {"system": OWNER_SYSTEM, "value": OWNER_CODE + "/" + resource["id"]} in resource.get("identifier", []))


def seed(client: FhirClient) -> dict:
    manifest, resources = fixtures()
    counts = {"created": 0, "unchanged": 0}
    # Patients first, then request, observation, report; all references are read live.
    patient_id = manifest["patients"][0]["id"]
    for resource in resources:
        expected_patient = None if resource["resourceType"] == "Patient" else patient_id
        client.validate(resource, patient_id=expected_patient)
        current = client.get(resource["resourceType"], resource["id"])
        if current is not None:
            if not owns(current):
                raise FhirValidationError("Fixture ID collision with an unowned record; refusing overwrite")
            if logical(current) != resource:
                raise FhirValidationError("Existing owned fixture differs; refusing to erase local changes")
            counts["unchanged"] += 1
        else:
            client.put(deepcopy(resource), patient_id=expected_patient)
            counts["created"] += 1
    return counts
