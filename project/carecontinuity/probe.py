"""Trusted Block 03 network/state checks, invoked by infra/stack.py, never an API."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from uuid import UUID

from carecontinuity.domain.contracts import ErrorCode, RepositoryError
from carecontinuity.runtime import read_json
from carecontinuity.storage.repository import Repository


def network_probe(item: dict) -> dict:
    try:
        body = read_json(item["url"], timeout=10 if item["allowed"] else 2)
    except HTTPError as error:
        raise AssertionError(f"HTTP {error.code} proves reachability: {item['url']}") from error
    except (URLError, TimeoutError, ConnectionError, OSError) as error:
        if item["allowed"]:
            raise AssertionError(f"Intended route failed: {item['url']}: {error}") from error
        return {"url": item["url"], "result": "blocked", "reason": type(error).__name__}
    if not item["allowed"]:
        raise AssertionError(f"Forbidden direct route reached: {item['url']}")
    if "/fhir/metadata" in item["url"]:
        assert body.get("resourceType") == "CapabilityStatement" and body.get("fhirVersion") == "4.0.1", body
    else:
        assert body.get("status") == "ok", body
        if "identity" in item:
            assert body.get("identity") == item["identity"], body
    return {"url": item["url"], "result": "reachable", "body": body}


def main() -> None:
    operation = sys.argv[1]
    if operation == "network":
        with ThreadPoolExecutor(max_workers=8) as executor:
            result = list(executor.map(network_probe, json.loads(sys.argv[2])))
    else:
        with Repository(Path(os.environ["CARECONTINUITY_DB_PATH"])) as repository:
            if operation == "seed":
                environment = repository.create_environment(f"Block 03 probe {sys.argv[2]}")
                case = repository.create_case(environment.environment_id, f"Synthetic persistence marker {sys.argv[2]}")
                result = case.model_dump(mode="json")
            elif operation == "get":
                result = repository.get_case(UUID(sys.argv[2])).model_dump(mode="json")
            elif operation == "absent":
                try:
                    repository.get_case(UUID(sys.argv[2]))
                except RepositoryError as error:
                    assert error.error.code == ErrorCode.NOT_FOUND
                    result = {"status": "absent", "case_id": sys.argv[2]}
                else:
                    raise AssertionError("Other environment's marker is present")
            else:
                raise SystemExit("Unknown trusted probe operation")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
