"""Seed/verify the fixed R4 fixture via gateways. Credentials arrive over stdin."""

from copy import deepcopy
import json
import sys

from carecontinuity.fhir.client import FhirClient, FhirError, FhirValidationError, logical
from carecontinuity.fhir.routes import RESOURCE_TYPES
from carecontinuity.fhir.seed import fixtures, seed


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def snapshot(client: FhirClient) -> dict:
    manifest, _ = fixtures()
    return {
        "counts": {kind: client.count(kind) for kind in RESOURCE_TYPES},
        "owned_counts": {kind: client.count(kind, owned=True) for kind in RESOURCE_TYPES},
        "records": {f"{kind}/{identifier}": client.get(kind, identifier)
                    for kind, identifiers in manifest["resources"].items() for identifier in identifiers},
    }


def verify(environment: str, credentials: dict) -> dict:
    other = "candidate" if environment == "demo" else "demo"
    writer = FhirClient(environment, credentials[environment]["integration"])
    reader = FhirClient(environment, credentials[environment]["verification"])
    other_reader = FhirClient(other, credentials[other]["verification"])
    manifest, resources = fixtures()
    other_before = snapshot(other_reader)
    first_seed = seed(writer)
    first = snapshot(reader)
    second_seed = seed(writer)
    second = snapshot(reader)
    require(first == second, "Second seed changed counts, contents, or versions")
    require(second_seed == {"created": 0, "unchanged": 5}, "Second seed was not a no-op")
    require(second["owned_counts"] == {kind: len(ids) for kind, ids in manifest["resources"].items()},
            "Owned record counts do not match the manifest")
    patient_id = manifest["patients"][0]["id"]
    for resource in resources:
        actual = second["records"][resource["resourceType"] + "/" + resource["id"]]
        require(actual is not None and logical(actual) == resource, "Read-back differs from the fixed fixture")
        writer.validate(actual, patient_id=None if resource["resourceType"] == "Patient" else patient_id)

    lab = {resource["resourceType"]: resource for resource in resources if resource["resourceType"] != "Patient"}
    cases = []
    missing_subject = deepcopy(lab["ServiceRequest"])
    missing_subject.pop("subject")
    cases.append(("missing patient reference", missing_subject, patient_id))
    missing_patient = deepcopy(lab["ServiceRequest"])
    missing_patient["subject"] = {"reference": "Patient/cc-b05-absent-patient"}
    cases.append(("nonexistent patient", missing_patient, "cc-b05-absent-patient"))
    mismatched = deepcopy(lab["ServiceRequest"])
    mismatched["subject"] = {"reference": "Patient/cc-b05-patient-2"}
    cases.append(("mismatched expected patient", mismatched, patient_id))
    wrong_request_patient = deepcopy(lab["Observation"])
    wrong_request_patient["subject"] = {"reference": "Patient/cc-b05-patient-2"}
    cases.append(("request belongs to another patient", wrong_request_patient, "cc-b05-patient-2"))
    bad_request = deepcopy(lab["Observation"])
    bad_request["basedOn"] = [{"reference": "ServiceRequest/cc-b05-absent-request"}]
    cases.append(("missing request", bad_request, patient_id))
    bad_result = deepcopy(lab["DiagnosticReport"])
    bad_result["result"] = [{"reference": "Observation/cc-b05-absent-observation"}]
    cases.append(("missing observation", bad_result, patient_id))
    absolute_subject = deepcopy(lab["ServiceRequest"])
    absolute_subject["subject"] = {"reference": "http://demo-fhir:8080/fhir/Patient/cc-b05-patient-1"}
    cases.append(("absolute reference denied", absolute_subject, patient_id))
    rejected = []
    for name, resource, expected_patient in cases:
        try:
            writer.put(resource, patient_id=expected_patient)
        except FhirValidationError:
            rejected.append(name)
        else:
            raise AssertionError(f"Invalid reference was accepted: {name}")
    require(snapshot(reader) == second, "Rejected writes changed the selected environment")
    require(snapshot(other_reader) == other_before, "Other environment changed")
    try:
        reader.put(deepcopy(resources[0]))
    except FhirError as error:
        require(error.status == 403, "Verification identity did not receive forbidden-write status")
    else:
        raise AssertionError("Read-only verification identity wrote a Patient")
    return {"environment": environment, "source_hashes": "verified", "first_seed": first_seed,
            "second_seed": second_seed, "global_counts": second["counts"], "owned_counts": second["owned_counts"],
            "readback_and_links": "passed", "invalid_references_rejected": rejected,
            "verification_write": "denied HTTP 403", "other_environment": other,
            "other_environment_unchanged": True, "other_environment_counts": other_before["counts"]}


def main() -> None:
    mode, environment = sys.argv[1:]
    credentials = json.load(sys.stdin)
    if mode == "seed":
        result = {"environment": environment, **seed(FhirClient(environment, credentials[environment]["integration"]))}
    elif mode == "verify":
        result = verify(environment, credentials)
    else:
        raise SystemExit("Unknown FHIR fixture operation")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
