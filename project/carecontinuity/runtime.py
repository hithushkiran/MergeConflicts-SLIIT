"""Container roles and benign readiness probes. No clinical or gateway actions."""

from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys

from fastapi import FastAPI, Request as ApiRequest
from fastapi.responses import JSONResponse
import uvicorn

from carecontinuity.api import app as control_app
from carecontinuity.storage.repository import Repository
from carecontinuity.security import ROUTES, install_hospital_policy, load_credentials
from carecontinuity.http import JsonResult, read_json, request_json
from carecontinuity.fhir.routes import resource_path
from carecontinuity.hospital.routes import gateway_route
from carecontinuity.hospital.service import install_services, changed
from carecontinuity.storage.workflow import WorkflowStore
from uuid import uuid4


def hospital_app(role: str, environment: str, identity: str) -> FastAPI:
    config = load_credentials(role, environment)

    def forward(path: str, cid: str, method: str = "GET", payload: dict | None = None, query: str = "", capability: str = "") -> JsonResult:
        workflow = gateway_route(path)
        target, upstream_path = ((workflow.target, workflow.upstream) if workflow else
                                 ("fhir", path) if resource_path(path) else ROUTES[path])
        port = 8080 if target == "fhir" else 8000
        headers = {"X-Correlation-ID": cid, "Cache-Control": "no-cache"}
        if target != "fhir":
            headers["Authorization"] = f"Bearer {config['forwarding'][target]}"
            if capability:
                headers["X-Operator-Mutation"] = capability
        suffix = "?" + query if query else ""
        return request_json(f"http://{environment}-{target}:{port}{upstream_path}{suffix}",
                            method=method, payload=payload, headers=headers,
                            timeout=240 if workflow else 30 if resource_path(path) else 3)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        path = Path(os.environ["CARECONTINUITY_DB_PATH"])
        if role == "gateway":
            with Repository(path):
                pass
        else:
            with WorkflowStore(path) as store, store._transaction():
                if role == "integration":
                    for row in store._connection.execute("SELECT order_id FROM workflow_orders").fetchall():
                        order = store.order(row[0])
                        if order.status == "processing":
                            store.save(changed(order, status="pending", last_error="interrupted_retry_required"))
                            store.trace(order.order_id, str(uuid4()), "processing_interrupted")
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    install_hospital_policy(app, role, environment, config, forward)

    @app.get("/health")
    def health(request: ApiRequest):
        result = {"status": "ok", "environment": environment, "role": role, "identity": identity}
        if role == "gateway":
            targets = {}
            for target in ("integration", "lab", "fhir"):
                try:
                    path = "/fhir/metadata" if target == "fhir" else f"/{target}/health"
                    body = forward(path, request.state.correlation_id).body
                    if target == "fhir":
                        if body.get("resourceType") != "CapabilityStatement" or body.get("fhirVersion") != "4.0.1":
                            raise ValueError("Expected FHIR R4 CapabilityStatement")
                        targets[target] = {"status": "ok", "fhirVersion": body["fhirVersion"]}
                    else:
                        if body.get("status") != "ok" or body.get("identity") != f"{environment}:{target}":
                            raise ValueError("Unexpected health identity")
                        targets[target] = {"status": "ok", "identity": body["identity"]}
                except (OSError, ValueError) as error:
                    targets[target] = {"status": "unavailable", "reason": type(error).__name__}
                    result["status"] = "unavailable"
            result["targets"] = targets
        return JSONResponse(result, status_code=200 if result["status"] == "ok" else 503)

    if role != "gateway":
        app.add_api_route("/service/health", health, methods=["GET"])
        install_services(app, role, environment, config, Path(os.environ["CARECONTINUITY_DB_PATH"]))

    return app


def main() -> None:
    if sys.argv[1:] == ["check"]:
        body = read_json("http://127.0.0.1:8000/health", timeout=10)
        if body.get("status") != "ok":
            raise SystemExit("Service not ready")
        return
    role = os.environ.get("CARECONTINUITY_ROLE", "control")
    if role == "control":
        app = control_app
    else:
        environment = os.environ["CARECONTINUITY_ENVIRONMENT"]
        identity = os.environ["CARECONTINUITY_IDENTITY"]
        if role not in ("gateway", "integration", "lab") or environment not in ("demo", "candidate"):
            raise SystemExit("Unknown runtime role/environment")
        if identity != f"{environment}:{role}":
            raise SystemExit("Runtime identity does not match role/environment")
        app = hospital_app(role, environment, identity)
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)


if __name__ == "__main__":
    main()
