FROM python:3.13.7-slim-bookworm@sha256:781449467ffb6f04218f09b1ecdcdc7d22b289ee5da9ec498b024e24ad7a6db7

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV CARECONTINUITY_FIXTURE_DIR=/app/data
WORKDIR /app
COPY project/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY project/ ./
COPY data/synthea/ ./data/synthea/
COPY data/lab/ ./data/lab/
COPY data/fixture_manifest.json data/SHA256SUMS ./data/
CMD ["python", "-m", "carecontinuity.runtime"]
