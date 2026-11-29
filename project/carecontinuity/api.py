"""Single-worker local operator API; Docker control readiness remains lightweight."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from carecontinuity.security import install_operator_policy, correlation


def create_app(service=None, *, enabled=None):
    if enabled is None:
        enabled = os.environ.get("CARECONTINUITY_OPERATOR_API", "0" if os.environ.get("CARECONTINUITY_ROLE") == "control" else "1") == "1"
    if enabled and service is None:
        from carecontinuity.operator.backend import Backend, OfflineBackend
        from carecontinuity.operator.service import Service
        mode = os.environ.get("CARECONTINUITY_OPERATOR_BACKEND", "stack")
        if mode not in {"stack", "offline"}:
            raise RuntimeError("Unknown operator backend")
        folder = Path(__file__).resolve().parents[2] / "runtime/operator" / mode
        service = Service(folder, (OfflineBackend if mode == "offline" else Backend)(folder))

    @asynccontextmanager
    async def lifespan(app):
        if enabled:
            service.startup()
        try:
            yield
        finally:
            if enabled:
                service.close()

    from carecontinuity.operator.contracts import ErrorBody
    app = FastAPI(title="CareContinuity", version="0.2.0", lifespan=lifespan,
                  responses={code: {"model": ErrorBody} for code in (401, 404, 405, 409, 422, 503)})
    install_operator_policy(app, extended=enabled)
    app.state.operator_service = service

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/operator/status")
    def operator_status():
        return service.overview() if enabled else {"status": "ok", "access": "operator"}

    if enabled:
        from carecontinuity.operator.contracts import ApiFault
        from carecontinuity.operator.routes import router
        from carecontinuity.models.contracts import ModelFault
        from carecontinuity.operator.service import safe_error

        def failure(request, code, status):
            cid = getattr(request.state, "correlation_id", None) or correlation(request)
            return JSONResponse({"error": code, "correlation_id": cid}, status_code=status)

        @app.exception_handler(ApiFault)
        async def operation_error(request: Request, error: ApiFault):
            return failure(request, error.code, error.status)

        @app.exception_handler(RequestValidationError)
        async def validation_error(request: Request, error: RequestValidationError):
            return failure(request, "invalid_request", 422)

        @app.exception_handler(ModelFault)
        async def model_boundary_error(request: Request, error: ModelFault):
            return failure(request, safe_error(error), 409)

        @app.exception_handler(HTTPException)
        async def http_error(request: Request, error: HTTPException):
            return failure(request, {404: "route_not_found", 405: "method_not_allowed"}.get(error.status_code, "request_failed"), error.status_code)

        app.include_router(router(service))
    return app


app = create_app()
