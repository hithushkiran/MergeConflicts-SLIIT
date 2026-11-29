"""Local bearer policy and safe decision logs. No clinical or policy-edit API."""

import hmac
import json
import logging
import os
from pathlib import Path
import re
from uuid import UUID, uuid4
from urllib.error import HTTPError

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from carecontinuity.fhir.routes import MAX_BODY, permitted, resource_path, valid_query
from carecontinuity.hospital.routes import gateway_route, target_route
from carecontinuity.hospital.policy import integration_write_denied, scenario_policy
from carecontinuity.scenarios.mutation import guard
from carecontinuity.scenarios.mutation import authorized_lease, revision, operator_capability
from carecontinuity.broker.controls import route_scopes


ROUTES = {
    "/integration/health": ("integration", "/service/health"),
    "/lab/health": ("lab", "/service/health"),
    "/fhir/metadata": ("fhir", "/fhir/metadata"),
}
PERMISSIONS = {
    "workstation": frozenset({("GET", "/integration/health")}),
    "integration_alt": frozenset({("GET", "/integration/health"), ("GET", "/lab/health"), ("GET", "/fhir/metadata")}),
    "clinician": frozenset({("GET", "/integration/health")}),
    "integration": frozenset({("GET", "/lab/health"), ("GET", "/fhir/metadata")}),
    "lab": frozenset({("GET", "/lab/health")}),
    "verification": frozenset(("GET", path) for path in ROUTES),
}

logger = logging.getLogger("carecontinuity.decisions")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def load_credentials(role: str, environment: str | None = None) -> dict:
    path = Path(os.environ.get("CARECONTINUITY_CREDENTIAL_FILE", "/run/secrets/credentials.json"))
    if role == "control" and not path.exists() and "CARECONTINUITY_CREDENTIAL_FILE" not in os.environ:
        path = Path(__file__).resolve().parents[2] / "runtime" / "credentials" / "control.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        if role == "control":
            tokens = [config["operator"]]
        elif role == "gateway":
            if config["environment"] != environment or set(config["workloads"]) != set(PERMISSIONS):
                raise ValueError()
            if set(config["forwarding"]) != {"integration", "lab"}:
                raise ValueError()
            tokens = [*config["workloads"].values(), config["administrator"], *config["forwarding"].values()]
        else:
            if config["environment"] != environment:
                raise ValueError()
            tokens = [config["forwarding"], config["workload"]]
            if role == "integration" and config.get("replacement"):
                tokens.append(config["replacement"])
        if not all(isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", token) for token in tokens):
            raise ValueError()
        if len(tokens) != len(set(tokens)):
            raise ValueError()
        return config
    except (OSError, ValueError, KeyError, TypeError):
        # Never include parser input or token values in configuration errors.
        raise RuntimeError("Local credentials missing or invalid; run infra/setup_credentials.py") from None


def bearer(request: Request) -> str:
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        return ""
    scheme, _, token = values[0].partition(" ")
    return token if scheme.lower() == "bearer" and len(token) <= 128 else ""


def matches(value: str, expected: str) -> bool:
    return bool(value) and hmac.compare_digest(value.encode(), expected.encode())


def correlation(request: Request) -> str:
    try:
        return str(UUID(request.headers.get("x-correlation-id", "")))
    except ValueError:
        return str(uuid4())


def canonical(request: Request, *, allow_query: bool = False, allow_body: bool = False) -> bool:
    try:
        length = int(request.headers.get("content-length", "0"))
    except ValueError:
        return False
    # Only separately validated FHIR operations may carry a query or bounded body.
    return (request.scope.get("raw_path") == request.url.path.encode("ascii", errors="replace")
            and "%" not in request.url.path and "//" not in request.url.path
            and (allow_query or not request.scope.get("query_string"))
            and (0 <= length <= MAX_BODY if allow_body else length == 0)
            and "transfer-encoding" not in request.headers)


def decision(environment: str, alias: str, operation: str, reason: str, cid: str, allowed: bool, target: str = "none") -> None:
    logger.info(json.dumps({"environment": environment, "identity": alias, "operation": operation,
                            "target": target, "decision": "allow" if allowed else "deny",
                            "reason": reason, "correlation_id": cid}))


def reject(status: int, reason: str, cid: str) -> JSONResponse:
    return JSONResponse({"error": reason, "correlation_id": cid}, status_code=status,
                        headers={"X-Correlation-ID": cid})


def install_hospital_policy(app, role: str, environment: str, config: dict, forward) -> None:
    @app.middleware("http")
    async def enforce(request: Request, call_next):
        cid = correlation(request)
        request.state.correlation_id = cid
        path, method = request.url.path, request.method
        fhir = resource_path(path) if role == "gateway" else None
        workflow = gateway_route(path) if role == "gateway" else None
        target_workflow = role != "gateway" and target_route(role, path, method)
        token = bearer(request)
        alias = "anonymous" if not token else "unknown"
        if role == "gateway":
            for identity, credential in config["workloads"].items():
                if matches(token, credential):
                    alias = identity
            if matches(token, config["administrator"]):
                alias = "environment_administrator"
        elif matches(token, config["forwarding"]):
            alias = "gateway_forwarder"

        target = ROUTES.get(path, ("none", ""))[0] if role == "gateway" else role
        # Operation names come from fixed server-owned paths, never caller text.
        known = path in ROUTES or path in {"/health", "/service/health", "/admin/status", "/admin/policy", "/admin/credentials"}
        safe_method = method if method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"} else "UNSUPPORTED"
        operation = f"{safe_method} {path}" if known else "unmatched"
        if fhir:
            target = "fhir"
            operation = f"{safe_method} /fhir/{fhir[0]}" + ("/{id}" if fhir[1] else "")
        if workflow:
            target, operation = workflow.target, f"{safe_method} {workflow.operation}"
        elif target_workflow:
            operation = f"{safe_method} {role}.workflow"

        def deny(status: int, reason: str):
            decision(environment, alias, operation, reason, cid, False, target)
            return reject(status, reason, cid)

        if fhir and not valid_query(request.scope.get("query_string", b""), fhir[1] is None):
            return deny(400, "malformed_request")
        accepts_body = bool((fhir and fhir[1] and method == "PUT") or
                            (workflow and method == workflow.method == "POST") or (target_workflow and method == "POST"))
        if not canonical(request, allow_query=bool(fhir), allow_body=accepts_body):
            return deny(400, "malformed_request")
        if path == "/health" and method == "GET":
            decision(environment, "readiness", operation, "public_readiness", cid, True, role)
            response = await call_next(request)
        elif role == "gateway":
            if path.startswith("/admin/"):
                if alias != "environment_administrator":
                    return deny(403 if alias in PERMISSIONS else 401, "administrative_credentials_required")
                if path != "/admin/status" or method != "GET":
                    return deny(403, "operation_not_enabled")
                decision(environment, alias, operation, "administrative_status", cid, True)
                response = JSONResponse({"status": "ok", "environment": environment, "access": "administrative"})
            else:
                if alias not in PERMISSIONS:
                    return deny(401, "invalid_credentials" if token else "missing_credentials")
                effective_alias = "integration" if alias == "integration_alt" else alias
                try:
                    policy = scenario_policy()
                except ValueError:
                    return deny(503, "policy_configuration_unavailable")
                if alias in policy["restricted_aliases"]:
                    return deny(403, "identity_restricted")
                if alias in policy["unavailable_aliases"]:
                    return deny(503, "workload_unavailable")
                if not ((method, path) in PERMISSIONS[alias] or (fhir and permitted(effective_alias, method, fhir[1]))
                        or (workflow and workflow.method == method and effective_alias in workflow.aliases)):
                    return deny(403, "insufficient_scope")
                if fhir and method == "PUT" and alias == "integration_alt":
                    try:
                        if f"/fhir/{fhir[0]}/{{id}}" not in route_scopes():
                            return deny(403, "replacement_scope_not_granted")
                    except ValueError:
                        return deny(503, "policy_configuration_unavailable")
                payload = None
                if accepts_body:
                    if request.headers.get("content-type", "").split(";")[0] != "application/fhir+json":
                        return deny(400, "invalid_resource_body")
                    try:
                        raw = await request.body()
                        if len(raw) > MAX_BODY:
                            raise ValueError()
                        payload = json.loads(raw)
                        if not isinstance(payload, dict) or (fhir and (payload.get("resourceType") != fhir[0] or payload.get("id") != fhir[1])):
                            raise ValueError()
                    except ValueError:
                        return deny(400, "invalid_resource_body")
                if fhir and method == "PUT" and alias == "integration":
                    try:
                        if integration_write_denied(fhir[0]) or fhir[0] in policy["deny_integration_fhir_put"]:
                            return deny(403, "policy_denied")
                    except ValueError:
                        return deny(503, "policy_configuration_unavailable")
                try:
                    def guarded_forward():
                        capability = request.headers.get("x-operator-mutation", "")
                        leased = authorized_lease(capability, cid, path, method, environment, payload)
                        arguments = (path, cid, method, payload, request.scope.get("query_string", b"").decode("ascii"))
                        if method in {"POST", "PUT", "PATCH", "DELETE"}:
                            if leased:
                                revision(advance=True)
                                return forward(*arguments, capability=capability)
                            with guard(exclusive=False, advance=True):
                                return forward(*arguments)
                        return forward(*arguments)
                    upstream = await run_in_threadpool(guarded_forward)
                except RuntimeError:
                    return deny(409, "environment_mutation_conflict")
                except HTTPError as error:
                    if fhir and error.code in {400, 404, 409, 410, 412, 422}:
                        return deny(error.code, "resource_not_found" if error.code in {404, 410} else "fhir_request_rejected")
                    if workflow and error.code in {400, 404, 409, 422, 503}:
                        return deny(error.code, "workflow_request_failed")
                    return deny(502, "upstream_unavailable")
                except (OSError, ValueError):
                    return deny(502, "upstream_unavailable")
                decision(environment, alias, operation, "permitted", cid, True, target)
                response = JSONResponse(upstream.body, status_code=upstream.status)
        else:
            if alias != "gateway_forwarder":
                return deny(401, "forwarding_credentials_required")
            if not ((path == "/service/health" and method == "GET") or target_workflow):
                return deny(403, "operation_not_enabled")
            decision(environment, alias, operation, "verified_forwarding", cid, True, role)
            context = operator_capability.set(request.headers.get("x-operator-mutation", ""))
            try:
                response = await call_next(request)
            finally:
                operator_capability.reset(context)
        response.headers["X-Correlation-ID"] = cid
        return response


def install_operator_policy(app, *, extended=False) -> None:
    @app.middleware("http")
    async def operator_policy(request: Request, call_next):
        if not request.url.path.startswith("/operator"):
            return await call_next(request)
        cid = correlation(request)
        operation = "operator_api" if extended else "operator_status"
        request.state.correlation_id = cid
        try:
            config = load_credentials("control")
        except RuntimeError:
            decision("control", "unknown", operation, "credentials_unavailable", cid, False)
            return reject(503, "operator_credentials_not_configured", cid)
        authenticated = matches(bearer(request), config["operator"])
        allowed = authenticated
        reason = "verified_operator" if allowed else "operator_credentials_required"
        valid = canonical(request, allow_query=extended, allow_body=extended)
        if not valid or (not extended and (request.url.path != "/operator/status" or request.method != "GET")):
            allowed, reason = False, "operation_not_enabled"
        decision("control", "operator" if authenticated else "unknown", operation, reason, cid, allowed)
        if not allowed:
            return reject(401, reason, cid)
        try:
            response = await call_next(request)
        except Exception:
            return reject(503, "operator_operation_unavailable", cid)
        response.headers["X-Correlation-ID"] = cid
        response.headers["Cache-Control"] = "no-store"
        return response
