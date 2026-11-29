"""Trusted real-stack auth checks. Credentials arrive over stdin, never arguments."""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4


def main() -> None:
    master = json.load(sys.stdin)
    results = []

    def check(name: str, environment: str, path: str, expected: int, token: str = "", *, method: str = "GET", headers: dict | None = None):
        cid = str(uuid4())
        request_headers = {"X-Correlation-ID": cid, **(headers or {})}
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        host = "control" if environment == "control" else f"{environment}-gateway"
        request = Request(f"http://{host}:8000{path}", method=method, headers=request_headers)
        try:
            response = build_opener(ProxyHandler({})).open(request, timeout=15)
        except HTTPError as error:
            response = error
        except (URLError, OSError) as error:
            raise RuntimeError(f"Transport failed during auth check: {name}") from None
        with response:
            body = response.read().decode()
            response_headers = dict(response.headers)
            actual = response.status
        # Assertions identify only the named check, never token/header/body values.
        if actual != expected or response_headers.get("x-correlation-id", response_headers.get("X-Correlation-ID")) != cid:
            raise AssertionError(f"Auth check failed: {name}; HTTP {actual}, expected {expected}")
        for credential in all_tokens(master):
            if credential in body or credential in json.dumps(response_headers):
                raise AssertionError(f"Credential appeared in response: {name}")
        results.append({"check": name, "http_status": actual, "correlation_id": cid})

    for environment in ("demo", "candidate"):
        config = master["environments"][environment]
        workloads = config["workloads"]
        for alias, path in (("clinician", "/integration/health"), ("integration", "/fhir/metadata"),
                            ("lab", "/lab/health"), ("verification", "/fhir/metadata"),
                            ("workstation", "/integration/health"), ("integration_alt", "/integration/health")):
            check(f"{environment}: permitted {alias}", environment, path, 200, workloads[alias])
        for alias in ("workstation", "integration_alt"):
            check(f"{environment}: {alias} not administrator", environment, "/admin/status", 403, workloads[alias])
            other = "candidate" if environment == "demo" else "demo"
            check(f"{environment}: foreign {alias} denied", other, "/integration/health", 401, workloads[alias])
            check(f"{environment}: {alias} not operator", "control", "/operator/status", 401, workloads[alias])
        check(f"{environment}: missing", environment, "/integration/health", 401)
        check(f"{environment}: invalid", environment, "/integration/health", 401, "invalid-local-token")
        check(f"{environment}: insufficient scope", environment, "/fhir/metadata", 403, workloads["clinician"])
        check(f"{environment}: identity spoof", environment, "/fhir/metadata", 403, workloads["lab"],
              headers={"X-Identity": "verification", "X-Workload-Identity": "verification"})
        check(f"{environment}: method denied", environment, "/lab/health", 403, workloads["verification"], method="POST")
        check(f"{environment}: fixed destinations only", environment, "/proxy/http://candidate-fhir:8080/fhir/metadata", 400, workloads["verification"])
        check(f"{environment}: encoded path denied", environment, "/%66hir/metadata", 400, workloads["verification"])
        check(f"{environment}: query denied", environment, f"/lab/health?token={workloads['lab']}", 400, workloads["verification"])
        for path in ("/admin/status", "/admin/policy", "/admin/credentials"):
            check(f"{environment}: workload denied {path}", environment, path, 403, workloads["verification"])
        check(f"{environment}: administrative status", environment, "/admin/status", 200, config["administrator"])
        check(f"{environment}: administrator not workload", environment, "/fhir/metadata", 401, config["administrator"])
        check(f"{environment}: policy edits not exposed", environment, "/admin/policy", 403, config["administrator"], method="POST")
        check(f"{environment}: operator not administrator", environment, "/admin/status", 401, master["operator"])
        other = "candidate" if environment == "demo" else "demo"
        check(f"{environment}: foreign workload denied", other, "/integration/health", 401, workloads["clinician"])
        check(f"{environment}: foreign administrator denied", other, "/admin/status", 401, config["administrator"])
        check(f"{environment}: workload not operator", "control", "/operator/status", 401, workloads["verification"])
    check("operator: authorized", "control", "/operator/status", 200, master["operator"])
    check("operator: missing denied", "control", "/operator/status", 401)
    check("operator: admin not operator", "control", "/operator/status", 401, master["environments"]["demo"]["administrator"])
    print(json.dumps({"results": results, "responses_redacted": True}))


def all_tokens(value) -> list[str]:
    if isinstance(value, dict):
        return [token for child in value.values() for token in all_tokens(child)]
    return [value] if isinstance(value, str) and len(value) == 43 else []


def target_checks() -> None:
    from carecontinuity.security import load_credentials

    environment = os.environ["CARECONTINUITY_ENVIRONMENT"]
    config = load_credentials("gateway", environment)
    results = []
    for role in ("integration", "lab"):
        forwarding = config["forwarding"][role]
        for name, path, method, token, expected in (
            ("missing forwarding", "/service/health", "GET", "", 401),
            ("invalid forwarding", "/service/health", "GET", "invalid-local-token", 401),
            ("workload bypass", "/service/health", "GET", config["workloads"][role], 401),
            ("verified forwarding", "/service/health", "GET", forwarding, 200),
            ("forwarding method denied", "/service/health", "POST", forwarding, 403),
            ("target admin denied", "/admin/status", "GET", forwarding, 403),
        ):
            cid = str(uuid4())
            headers = {"X-Correlation-ID": cid, "X-Identity": "environment_administrator"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            try:
                response = build_opener(ProxyHandler({})).open(
                    Request(f"http://{environment}-{role}:8000{path}", method=method, headers=headers), timeout=10)
            except HTTPError as error:
                response = error
            except (URLError, OSError):
                raise RuntimeError(f"Transport failed in {environment} target check") from None
            with response:
                body = response.read().decode()
                if response.status != expected:
                    raise AssertionError(f"{environment} {role}: {name} expected HTTP {expected}")
                exposed = body + str(response.headers)
                if any(credential in exposed for credential in all_tokens(config)):
                    raise AssertionError("Credential appeared in target response")
            results.append({"check": f"{environment}:{role}: {name}", "http_status": expected, "correlation_id": cid})
    print(json.dumps({"results": results, "responses_redacted": True}))


if __name__ == "__main__":
    if sys.argv[1:] == ["targets"]:
        target_checks()
    else:
        main()
