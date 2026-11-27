"""Block 01 API foundation. No hospital or agent behaviour is implemented."""

from fastapi import FastAPI

app = FastAPI(title="CareContinuity", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Report API process availability only."""
    return {"status": "ok"}
