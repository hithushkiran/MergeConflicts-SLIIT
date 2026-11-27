"""Block 01 API foundation. No hospital or agent behaviour is implemented."""

from fastapi import FastAPI
from carecontinuity.security import install_operator_policy

app = FastAPI(title="CareContinuity", version="0.1.0")
install_operator_policy(app)


@app.get("/operator/status")
def operator_status() -> dict[str, str]:
    """Authenticated by the operator middleware; no operational action is exposed."""
    return {"status": "ok", "access": "operator"}


@app.get("/health")
def health() -> dict[str, str]:
    """Report API process availability only."""
    return {"status": "ok"}
