"""Small R4 resource client. No direct HAPI URL or destructive operation."""

from copy import deepcopy
from urllib.error import HTTPError
from urllib.parse import urlencode
from uuid import uuid4

from carecontinuity.http import request_json
from carecontinuity.scenarios.mutation import operator_capability
from carecontinuity.fhir.routes import OWNER_CODE, OWNER_SYSTEM, RESOURCE_TYPES, valid_id


class FhirError(Exception):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"Gateway FHIR request failed with HTTP {status}")


class FhirValidationError(ValueError):
    pass


def reference(value: object, resource_type: str) -> str:
    ref = value.get("reference") if isinstance(value, dict) else None
    prefix = resource_type + "/"
    if not isinstance(ref, str) or not ref.startswith(prefix) or not valid_id(ref[len(prefix):]):
        raise FhirValidationError(f"Missing or malformed {resource_type} reference")
    return ref[len(prefix):]


def single_reference(value: object, resource_type: str) -> str:
    if not isinstance(value, list) or len(value) != 1:
        raise FhirValidationError(f"Exactly one {resource_type} reference is required")
    return reference(value[0], resource_type)


def logical(resource: dict) -> dict:
    value = deepcopy(resource)
    for field in ("versionId", "lastUpdated", "source"):
        value.get("meta", {}).pop(field, None)
    return value


class FhirClient:
    def __init__(self, environment: str, credential: str, correlation_id: str | None = None):
        if environment not in ("demo", "candidate") or not credential:
            raise ValueError("Select a known environment and local workload credential")
        self.environment = environment
        self._credential = credential
        self._correlation_id = correlation_id
        self._base = f"http://{environment}-gateway:8000/fhir"

    def _request(self, path: str, *, method: str = "GET", payload: dict | None = None) -> dict:
        try:
            return request_json(self._base + path, method=method, payload=payload, headers={
                "Authorization": f"Bearer {self._credential}", "X-Correlation-ID": self._correlation_id or str(uuid4()),
                "Cache-Control": "no-cache",
                "X-Operator-Mutation": operator_capability.get(),
            }).body
        except HTTPError as error:
            raise FhirError(error.code) from None
        except (OSError, ValueError):
            raise FhirError(502) from None

    def get(self, resource_type: str, identifier: str) -> dict | None:
        if resource_type not in RESOURCE_TYPES or not valid_id(identifier):
            raise FhirValidationError("Unsupported resource type or application resource ID")
        try:
            resource = self._request(f"/{resource_type}/{identifier}")
        except FhirError as error:
            if error.status in {404, 410}:
                return None
            raise
        if resource.get("resourceType") != resource_type or resource.get("id") != identifier:
            raise FhirValidationError("Read returned an unexpected resource identity")
        return resource

    def count(self, resource_type: str, *, owned: bool = False) -> int:
        if resource_type not in RESOURCE_TYPES:
            raise FhirValidationError("Unsupported resource type")
        params = {"_summary": "count"}
        if owned:
            params["_tag"] = f"{OWNER_SYSTEM}|{OWNER_CODE}"
        bundle = self._request(f"/{resource_type}?{urlencode(params)}")
        if bundle.get("resourceType") != "Bundle" or type(bundle.get("total")) is not int or bundle["total"] < 0:
            raise FhirValidationError("Expected a FHIR search count Bundle")
        return bundle["total"]

    def validate(self, resource: dict, *, patient_id: str | None = None) -> None:
        kind, identifier = resource.get("resourceType"), resource.get("id")
        if kind not in RESOURCE_TYPES or not valid_id(identifier):
            raise FhirValidationError("Unsupported resource type or application resource ID")
        if kind == "Patient":
            return
        if not valid_id(patient_id) or reference(resource.get("subject"), "Patient") != patient_id:
            raise FhirValidationError("Patient reference does not match the expected patient")
        if self.get("Patient", patient_id) is None:
            raise FhirValidationError("Referenced Patient does not exist")
        if kind == "ServiceRequest":
            return
        request_id = single_reference(resource.get("basedOn"), "ServiceRequest")
        order = self.get("ServiceRequest", request_id)
        if order is None or reference(order.get("subject"), "Patient") != patient_id:
            raise FhirValidationError("Request is missing or belongs to another patient")
        if kind == "DiagnosticReport":
            observation_id = single_reference(resource.get("result"), "Observation")
            observation = self.get("Observation", observation_id)
            if observation is None:
                raise FhirValidationError("Referenced Observation does not exist")
            if (reference(observation.get("subject"), "Patient") != patient_id
                    or single_reference(observation.get("basedOn"), "ServiceRequest") != request_id):
                raise FhirValidationError("Observation does not match report patient/request")

    def put(self, resource: dict, *, patient_id: str | None = None) -> dict:
        self.validate(resource, patient_id=patient_id)
        return self._request(f"/{resource['resourceType']}/{resource['id']}", method="PUT", payload=resource)
