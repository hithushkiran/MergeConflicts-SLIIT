import csv
import io
import json
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Query, Response
from .contracts import Start, Resume, Scenario, Order, Process, Decision, ApiFault
from .redaction import redact

Environment = Literal["demo", "candidate"]


def router(service):
    routes = APIRouter(prefix="/operator")

    @routes.get("/environments")
    def environments():
        return redact([service.backend.catalog("environment", env) for env in ("demo", "candidate")])

    @routes.get("/environments/{environment}")
    def environment_status(environment: Environment):
        return redact(service.backend.catalog("environment", environment))

    @routes.get("/environments/{environment}/patients")
    def patients(environment: Environment):
        return redact(service.backend.catalog("patients", environment))

    @routes.get("/environments/{environment}/orders")
    def orders(environment: Environment):
        return redact(service.backend.catalog("orders", environment))

    @routes.get("/environments/{environment}/orders/{identifier}")
    def order(environment: Environment, identifier: str):
        check_order_id(identifier)
        return redact(service.backend.catalog("order", environment, identifier))

    @routes.get("/environments/{environment}/orders/{identifier}/report")
    def report(environment: Environment, identifier: str):
        check_order_id(identifier)
        return redact(service.backend.catalog("report", environment, identifier))

    @routes.post("/environments/{environment}/orders")
    def submit(environment: Environment, body: Order):
        return service.mutate("submit", environment, body.model_dump(mode="json"))

    @routes.post("/environments/{environment}/orders/{identifier}/process")
    def process(environment: Environment, identifier: str, body: Process):
        check_order_id(identifier)
        return service.mutate("process", environment, body.model_dump(mode="json"), identifier)

    @routes.post("/environments/{environment}/scenario/load")
    def load(environment: Environment, body: Scenario):
        return service.mutate("load", environment, body.model_dump(mode="json"))

    @routes.post("/environments/{environment}/scenario/reset")
    def reset(environment: Environment):
        return service.mutate("reset", environment, {})

    @routes.get("/cases")
    def cases(environment: Environment = "demo"):
        return redact(service.backend.catalog("cases", environment))

    @routes.get("/cases/{case_id}")
    def case(case_id: UUID, environment: Environment = "demo"):
        rows = service.backend.catalog("cases", environment)
        found = next((row for row in rows if row.get("case_id") == str(case_id)), None)
        if found is None:
            raise ApiFault("case_not_found", 404)
        return redact(found)

    @routes.get("/cases/{case_id}/events")
    def events(case_id: UUID, after: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)):
        return redact(service.records.events(case_id, after, limit))

    @routes.post("/runs", status_code=202)
    def start(body: Start):
        return service.start(body.model_dump(mode="json"))

    @routes.get("/runs/{run_id}")
    def status(run_id: UUID):
        return service.status(run_id)

    @routes.post("/runs/{run_id}/cancel", status_code=202)
    def cancel(run_id: UUID):
        return service.cancel(run_id)

    @routes.post("/runs/{run_id}/resume", status_code=202)
    def resume(run_id: UUID, body: Resume):
        return service.resume(run_id, body.approval_id)

    @routes.post("/runs/{run_id}/approve")
    def approve(run_id: UUID, body: Decision):
        return service.decide(run_id, "approved", body.model_dump(mode="json"))

    @routes.post("/runs/{run_id}/reject")
    def reject(run_id: UUID, body: Decision):
        return service.decide(run_id, "rejected", body.model_dump(mode="json"))

    @routes.get("/runs/{run_id}/findings")
    def findings(run_id: UUID):
        return service.views(run_id)["findings"]

    @routes.get("/runs/{run_id}/plan")
    def plan(run_id: UUID):
        view = service.views(run_id)
        return {"plan": view["plan"], "diff": view["diff"], "review": view["review"], "decision": view["decision"]}

    @routes.get("/runs/{run_id}/evidence")
    def evidence(run_id: UUID):
        return service.views(run_id)["evidence"]

    @routes.get("/runs/{run_id}/validation")
    def validation(run_id: UUID):
        view = service.views(run_id)
        return {key: view[key] for key in ("validation", "execution", "post_checks", "journal")}

    @routes.get("/runs/{run_id}/export")
    def export(run_id: UUID, format: Literal["json", "csv"] = "json"):
        view = service.views(run_id)
        cursor, items = 0, []
        while True:
            page = service.records.events(view["run"]["case_id"], cursor, 500)
            if not page["events"]:
                break
            items.extend(page["events"])
            cursor = page["next_cursor"]
        payload = redact({**view, "events": items})
        if format == "json":
            text, media = json.dumps(payload), "application/json"
        else:
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerow(["section", "sequence", "record_json"])
            for section, value in payload.items():
                if section != "events":
                    writer.writerow([section, "", json.dumps(value)])
            for event in payload["events"]:
                writer.writerow(["events", event["sequence"], json.dumps(event)])
            text, media = stream.getvalue(), "text/csv"
        return Response(text, media_type=media, headers={"Content-Disposition": f'attachment; filename="carecontinuity-{run_id}.{format}"', "Cache-Control": "no-store"})

    return routes


def check_order_id(identifier):
    import re
    if not re.fullmatch(r"cc-order-[a-f0-9]{32}", identifier):
        raise ApiFault("invalid_order_id", 422)
