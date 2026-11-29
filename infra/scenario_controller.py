"""Local operator controller. Fixture truth never enters containers or evidence."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from stack import ROOT, COMPOSE, compose

sys.path.insert(0, str(ROOT / "project"))
from carecontinuity.domain.contracts import EnvironmentState, utc_now
from carecontinuity.hospital.contracts import stable_ids
from carecontinuity.http import request_json
from carecontinuity.storage.repository import Repository

BASELINE = {"version": 1, "restricted_aliases": [], "deny_integration_fhir_put": [], "unavailable_aliases": []}
DECLARED_DEPENDENCIES = [
    {"from": "clinician", "to": "integration", "operation": "orders.submit"},
    {"from": "integration", "to": "lab", "operation": "lab.process"},
    {"from": "lab", "to": "integration", "operation": "results.deliver"},
    {"from": "integration", "to": "fhir", "operation": "lab records"},
    {"from": "workstation", "to": "integration", "operation": "health"},
    {"from": "integration_alt", "to": "integration", "operation": "health"},
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Initial(Strict):
    patient_id: Literal["cc-b05-patient-1"]


class Fault(Strict):
    restricted_aliases: list[Literal["workstation", "integration"]]
    deny_integration_fhir_put: list[Literal["Observation"]]
    unavailable_aliases: list[Literal["integration_alt"]]


class Schedule(Strict):
    idempotency_key: UUID
    incident_identity: Literal["workstation", "integration"]
    request_count: int = Field(ge=1, le=3)
    message_sequence: Literal[1]


class Expectations(Strict):
    order_status: Literal["completed", "failed"]
    outbox_status: Literal["delivered", "pending"]
    alternate_http_status: Literal[200, 503]
    feasibility: str


class Fixture(Strict):
    id: Literal["dev01", "dev02", "dev03"]
    initial_observable_state: Initial
    fault_injection: Fault
    workload_schedule: Schedule
    evaluator_only: Expectations


class Fixtures(Strict):
    schema_version: Literal[1]
    fixtures: list[Fixture]


class Controller(Repository):
    def __init__(self, environment: str):
        self.env = environment
        self.directory = ROOT / "runtime/scenarios"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.master = json.loads((ROOT / "runtime/credentials/verification.json").read_text(encoding="utf-8"))
        # Actual operator authentication, even for status/evidence and repeat reset.
        result = request_json("http://127.0.0.1:8000/operator/status", timeout=5,
                              headers={"Authorization": "Bearer " + self.master["operator"]})
        if result.status != 200:
            raise RuntimeError("Operator authentication failed")
        super().__init__(self.directory / "controller.sqlite3")
        with self._transaction():
            self._connection.execute("CREATE TABLE IF NOT EXISTS scenario_sessions "
                                     "(environment TEXT PRIMARY KEY, record TEXT NOT NULL)")
        environments = [EnvironmentState.model_validate_json(r[0]) for r in
                        self._connection.execute("SELECT record FROM environments")]
        self.environment = next((e for e in environments if e.name == environment), None)
        if self.environment is None:
            self.environment = self.create_environment(environment)
        self.policy_path = ROOT / "runtime/policies" / environment / "scenario.json"

    def session(self) -> dict | None:
        row = self._connection.execute("SELECT record FROM scenario_sessions WHERE environment=?", (self.env,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_session(self, session: dict) -> None:
        with self._transaction():
            self._connection.execute("INSERT INTO scenario_sessions VALUES (?,?) ON CONFLICT(environment) "
                                     "DO UPDATE SET record=excluded.record", (self.env, json.dumps(session)))

    def advance(self, session: dict | None, summary: str) -> None:
        self.environment = self.get_environment(self.environment.environment_id)
        self.environment = self.record_environment_mutation(self.environment.environment_id, "configuration_changed",
            summary, expected_revision=self.environment.revision, correlation_id=uuid4(),
            case_id=UUID(session["case_id"]) if session else None)

    def credential(self, alias: str, environment: str | None = None) -> str:
        return self.master["environments"][environment or self.env]["workloads"][alias]

    def remote(self, role: str, action: str, environment: str | None = None, **arguments) -> dict:
        env = environment or self.env
        service = "control" if role == "control" else f"{env}-{role}"
        data = {"action": action, "environment": env, **arguments}
        result = subprocess.run([*COMPOSE, "exec", "-T", service, "python", "-m", "carecontinuity.scenarios.local"],
            cwd=ROOT, input=json.dumps(data), text=True, capture_output=True, timeout=300)
        if result.returncode:
            raise RuntimeError(f"Scenario {action} failed on {service}; no raw subprocess output displayed")
        return json.loads(result.stdout)

    def request(self, alias: str, path: str, payload: dict | None = None, *, session: dict | None = None,
                environment: str | None = None) -> dict:
        cid = str(uuid4())
        if session is not None:
            session["correlation_ids"].append(cid)
            self.save_session(session)  # Persist before HTTP so partial loads remain resettable.
        result = self.remote("control", "request", environment, path=path, method="GET" if payload is None else "POST",
                             payload=payload, credential=self.credential(alias, environment), correlation_id=cid)
        return {"correlation_id": cid, **result}

    def maintenance(self, role: str, action: str, session: dict) -> dict:
        arguments = {"owner": session["case_id"], "key": session["key"], "correlation_id": str(uuid4()),
                     "submission_correlation_ids": session.get("correlation_ids", [])}
        if action == "fhir-reset":
            arguments["administrator"] = self.master["environments"][self.env]["administrator"]
        return self.remote(role, action, **arguments)

    def status(self) -> dict:
        session = self.session()
        return {"environment": self.env, "revision": self.get_environment(self.environment.environment_id).revision,
                "case_id": session["case_id"] if session else None, "phase": session["phase"] if session else "idle"}

    def set_policy(self, value: dict) -> None:
        self.set_policy_text(json.dumps(value) + "\n")

    def set_policy_text(self, value: str) -> None:
        with self.mutation_guard(advance=True):
            self.write_policy_text(value)

    def write_policy_text(self, value: str) -> None:
        temporary = self.policy_path.with_suffix(".tmp")
        temporary.write_text(value, encoding="utf-8")
        os.replace(temporary, self.policy_path)

    @contextmanager
    def mutation_guard(self, *, advance: bool = False, exclusive: bool = True, broker_scope: dict | None = None):
        if getattr(self, "_guard_depth", 0):
            if (exclusive and not self._guard_exclusive) or (advance and not self._guard_advanced):
                raise RuntimeError("environment_mutation_guard_upgrade_conflict")
            self.ensure_guard()
            yield self._guard_revision
            return
        command = [*COMPOSE, "exec", "-T", f"{self.env}-gateway", "python", "-m", "carecontinuity.scenarios.mutation"]
        process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True)
        timeout = threading.Timer(30, process.kill)
        timeout.start()
        try:
            process.stdin.write(json.dumps({"environment": self.env, "administrator":
                self.master["environments"][self.env]["administrator"], "advance": advance, "exclusive": exclusive,
                "broker_scope": broker_scope}) + "\n")
            process.stdin.flush()
            line = process.stdout.readline()
            timeout.cancel()
            result = json.loads(line) if line else {}
            if result.get("status") != "held":
                raise RuntimeError("environment_mutation_conflict")
            self._guard_depth, self._guard_revision = 1, result["revision"]
            self._guard_process, self._guard_exclusive, self._guard_advanced = process, exclusive, advance
            self._guard_capability = result.get("capability", "")
            yield result["revision"]
            self.ensure_guard()
        finally:
            timeout.cancel()
            self._guard_depth = 0
            self._guard_capability = ""
            try:
                process.stdin.write("release\n")
                process.stdin.close()
            except (OSError, ValueError):
                pass
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdout.close()

    def ensure_guard(self) -> None:
        if not getattr(self, "_guard_depth", 0) or self._guard_process.poll() is not None:
            raise RuntimeError("environment_mutation_guard_lost")

    def load(self, selector: str) -> dict:
        from broker import remote as broker_remote
        if (self.session() or {}).get("phase") not in {None, "reset"}:
            raise RuntimeError("Reset the active local case before loading")
        fixtures = Fixtures.model_validate_json((ROOT / "evaluation/development/scenarios.json").read_text(encoding="utf-8"))
        fixture = next(f for f in fixtures.fixtures if f.id == selector)
        baseline_text = self.policy_path.read_text(encoding="utf-8")
        baseline = json.loads(baseline_text)
        legacy = json.loads((self.policy_path.parent / "policy.json").read_text(encoding="utf-8"))
        if baseline != BASELINE or legacy != {"enabled": False, "deny_integration_fhir_put": []}:
            raise RuntimeError("Restore the disabled local fault baseline before loading")
        controls = broker_remote(self, "integration", "state")["controls"]
        scopes = broker_remote(self, "gateway", "state")["route_scopes"]
        if controls != {"replacement_active": False, "active_connector": "integration", "retry_mode": "manual"} or scopes:
            raise RuntimeError("Reset the previous scenario's broker controls before loading")
        key = str(fixture.workload_schedule.idempotency_key)
        ids = stable_ids(self.env, UUID(key))
        if self.request("verification", f"/integration/orders/{ids['order_id']}")["status"] != 404:
            raise RuntimeError("Fixed order ID already exists; refusing to adopt it")
        preflight = self.remote("control", "preflight", credential=self.credential("verification"), key=key,
                                patient_id=fixture.initial_observable_state.patient_id)
        if preflight != {"patient_exists": True, "resources_absent": True}:
            raise RuntimeError("Seed the baseline patient or resolve the unowned FHIR collision first")
        case = self.create_case(self.environment.environment_id, "Local development case")
        session = {"case_id": str(case.case_id), "key": key, "order_id": ids["order_id"], "phase": "loading",
                   "correlation_ids": [], "baseline": baseline, "baseline_text": baseline_text,
                   "observations": [], "fixture": selector,
                   "registered": [], "submitted": False,
                   "broker_baseline": {"controls": controls, "route_scopes": scopes},
                   "workload": {"mode": "manual", "submitted": False, "processing_requests": 0,
                                "message_sequence": 1, "incident_requests_completed": 0}}
        self.save_session(session)
        self.advance(session, "Local case load started")
        submission = self.request("clinician", "/integration/orders", {"patient_id": fixture.initial_observable_state.patient_id,
                                  "idempotency_key": key}, session=session)
        if submission["status"] != 200 or submission["body"].get("outcome") != "submitted":
            raise RuntimeError("Normal gateway submission did not create the fixed order")
        session["submitted"] = True
        session["workload"]["submitted"] = True
        self.save_session(session)
        for role in ("integration", "lab"):
            self.maintenance(role, "register", session)
            session["registered"].append(role)
            self.save_session(session)
        # Actual bounded denied administrative probes, not fabricated attack logs.
        for _ in range(fixture.workload_schedule.request_count):
            observation = self.request(fixture.workload_schedule.incident_identity, "/admin/status", session=session)
            if observation["status"] != 403:
                raise RuntimeError("Expected workload administrative denial was not observed")
            session["observations"].append({"identity": fixture.workload_schedule.incident_identity,
                "operation": "GET /admin/status", "status": observation["status"], "correlation_id": observation["correlation_id"]})
        self.set_policy({"version": 1, **fixture.fault_injection.model_dump()})
        session["workload"]["incident_requests_completed"] = len(session["observations"])
        session["phase"] = "running"
        self.save_session(session)
        self.request("integration", f"/integration/orders/{ids['order_id']}/process", {"message_sequence": 1}, session=session)
        session["workload"]["processing_requests"] = 1
        session["phase"] = "loaded"
        self.save_session(session)
        self.advance(session, "Local case workload and policy applied")
        return self.evidence()

    def reset(self) -> dict:
        with self.mutation_guard(advance=True):
            return self.reset_guarded()

    def reset_guarded(self) -> dict:
        from broker import remote as broker_remote
        session = self.session()
        if session and session["phase"] != "reset":
            # All FHIR records must bear this UUID and the workflow identifier.
            self.maintenance("gateway", "fhir-reset", session)
            for role in ("lab", "integration"):
                self.maintenance(role, "reset", session)
            self.set_policy_text(session.get("baseline_text", json.dumps(session["baseline"]) + "\n"))
            # Prior demo sessions predate mutable broker controls and therefore
            # have the original development baseline. Only explicit reset does
            # this; failed execution never removes a restriction automatically.
            baseline = session.get("broker_baseline", {"controls": {"replacement_active": False,
                "active_connector": "integration", "retry_mode": "manual"}, "route_scopes": []})
            broker_remote(self, "integration", "set-controls", controls=baseline["controls"])
            path = self.policy_path.parent / "broker.json"
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"schema_version": 1, "route_scopes": baseline["route_scopes"]}) + "\n", encoding="utf-8")
            temporary.replace(path)
            session["phase"] = "reset"
            self.save_session(session)
        self.advance(session, "Local scenario reset completed")
        return self.status()

    def evidence(self) -> dict:
        session = self.session()
        if not session or session["phase"] != "loaded":
            raise RuntimeError("No fully loaded local case")
        order_id = session["order_id"]
        statuses = []
        for alias, path in (("verification", "/health"), ("workstation", "/integration/health"),
                            ("integration_alt", "/integration/health")):
            response = self.request(alias, path, session=session)
            statuses.append({"identity": alias, "operation": "GET " + path, **response})
        integration = self.request("verification", f"/integration/orders/{order_id}", session=session)
        lab = self.request("verification", f"/lab/orders/{order_id}", session=session)
        if integration["status"] != 200 or lab["status"] != 200:
            raise RuntimeError("Case status unavailable")
        cids = set(session["correlation_ids"])
        traces = {role: [t for t in response["body"]["traces"] if t["correlation_id"] in cids]
                  for role, response in (("integration", integration), ("lab", lab))}
        logs = compose("logs", "--no-color", f"{self.env}-gateway", capture=True)
        decisions = []
        for line in logs.splitlines():
            _, separator, raw = line.partition(" | ")
            if not separator:
                continue
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if event.get("correlation_id") in cids and event.get("environment") == self.env and "decision" in event:
                decisions.append({key: event[key] for key in ("environment", "identity", "operation", "target",
                                                             "decision", "reason", "correlation_id")})
        evidence = {"schema_version": 1, **self.status(), "captured_at": utc_now().isoformat(),
            "policies": json.loads(self.policy_path.read_text(encoding="utf-8")),
            "availability_control_scope": "workload identity at gateway; process readiness is reported separately",
            "declared_dependencies": DECLARED_DEPENDENCIES,
            "observed_communications": [{"from": d["identity"], "to": d["target"], "operation": d["operation"],
                                         "correlation_id": d["correlation_id"]} for d in decisions if d["decision"] == "allow"],
            "gateway_decisions": decisions, "workflow_traces": traces, "service_status": statuses,
            "request_observations": session["observations"], "order": integration["body"]["order"],
            "lab_messages": lab["body"]["messages"]}
        self.check_projection(evidence)
        return evidence

    def check_projection(self, evidence: dict) -> None:
        serialized = json.dumps(evidence)
        forbidden = {"evaluator_only", "expected", "expectations", "feasibility", "fault_injection",
                     "workload_schedule", "dev01", "dev02", "dev03", "replacement_available", "replacement_unavailable",
                     "independent_restriction", "Authorization", "Bearer "}
        tokens = [self.master["operator"]]
        for config in self.master["environments"].values():
            tokens.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
        def private_key(value):
            if isinstance(value, dict):
                return "fixture" in value or any(private_key(item) for item in value.values())
            return isinstance(value, list) and any(private_key(item) for item in value)
        # FHIR ownership/provenance legitimately uses the word "fixtures" in a
        # system URI; operator fixture selectors and private fields remain denied.
        if private_key(evidence) or any(word in serialized for word in [*forbidden, *tokens]):
            raise RuntimeError("Evidence projection rejected; output suppressed")

    def snapshot(self, env: str) -> dict:
        # Counts/fixture read-backs + exact SQL business records, without append-only
        # trace counts (reset deliberately retains those). Candidate traces checked too.
        session = {"case_id": str(uuid4()), "key": str(uuid4())}
        return {"fhir": self.remote("control", "snapshot", env, credential=self.credential("verification", env)),
                "integration": self.remote("integration", "data-state", env, owner=session["case_id"], key=session["key"]),
                "lab": self.remote("lab", "data-state", env, owner=session["case_id"], key=session["key"]),
                "policy": [(ROOT / "runtime/policies" / env / name).read_text(encoding="utf-8")
                           for name in ("policy.json", "scenario.json")]}


def signature(evidence: dict) -> str:
    # Ignore case/CID/time/revision/HAPI history version and append-only old epochs.
    order = evidence["order"]
    meaningful = {"policies": evidence["policies"], "declared": evidence["declared_dependencies"],
        "order": {k: order[k] for k in ("order_id", "patient_id", "status", "latest_sequence", "accepted_sequence",
                                        "requested_sequence", "attempts", "last_error")},
        "result": [{k: m["message"][k] for k in ("message_id", "patient_id", "order_id", "value", "unit", "message_sequence")}
                   | {"status": m["status"], "last_error": m["last_error"]} for m in evidence["lab_messages"]],
        "services": [(s["identity"], s["operation"], s["status"]) for s in evidence["service_status"]],
        "decisions": sorted(set(tuple(d[k] for k in ("identity", "operation", "target", "decision", "reason"))
                                for d in evidence["gateway_decisions"])),
        "traces": {role: [{k: v for k, v in t.items() if k not in {"timestamp", "correlation_id"}} for t in traces]
                   for role, traces in evidence["workflow_traces"].items()}}
    return hashlib.sha256(json.dumps(meaningful, sort_keys=True).encode()).hexdigest()


def verify(controller: Controller) -> dict:
    other = "candidate" if controller.env == "demo" else "demo"
    before, other_before = controller.snapshot(controller.env), controller.snapshot(other)
    other_states = {role: controller.request("verification", f"/{role}/state", environment=other)["body"]
                    for role in ("integration", "lab")}
    fixtures = Fixtures.model_validate_json((ROOT / "evaluation/development/scenarios.json").read_text(encoding="utf-8"))
    report = {"environment": controller.env, "checks": [], "cases": []}
    signatures = []
    for fixture in fixtures.fixtures:
        first = controller.load(fixture.id)
        expected = fixture.evaluator_only
        assert first["order"]["status"] == expected.order_status
        assert first["lab_messages"][0]["status"] == expected.outbox_status
        assert next(s["status"] for s in first["service_status"] if s["identity"] == "integration_alt") == expected.alternate_http_status
        assert next(s["status"] for s in first["service_status"] if s["identity"] == "workstation") == (
            403 if "workstation" in fixture.fault_injection.restricted_aliases else 200)
        assert next(s["status"] for s in first["service_status"] if s["operation"] == "GET /health") == 200
        assert len(first["request_observations"]) == fixture.workload_schedule.request_count
        assert any(d["reason"] == "administrative_credentials_required" for d in first["gateway_decisions"])
        assert first["workflow_traces"]["integration"] and first["workflow_traces"]["lab"]
        assert any(d["operation"] == "POST lab.process" for d in first["gateway_decisions"])
        if expected.order_status == "failed":
            assert first["order"]["pending_result"] is not None
            assert any(d["reason"] == "policy_denied" for d in first["gateway_decisions"])
        revision = first["revision"]
        reset = controller.reset()
        assert reset["revision"] > revision
        assert controller.snapshot(controller.env) == before
        second = controller.load(fixture.id)
        assert signature(first) == signature(second), "Reset/reload meaningful starting state differs"
        assert second["case_id"] != first["case_id"]
        assert controller.snapshot(other) == other_before
        assert all(controller.request("verification", f"/{role}/state", environment=other)["body"] == state
                   for role, state in other_states.items())
        controller.reset()
        assert controller.snapshot(controller.env) == before
        signatures.append(signature(first))
        report["cases"].append({"case_id": first["case_id"], "meaningful_state_sha256": signature(first),
                                "order_status": first["order"]["status"], "evidence": first})
        report["checks"].append(f"{fixture.id}: actual fault, scoped reset, revision, replay, projection and environment isolation")
        print(f"PASS: {fixture.id} reset/reload and observable effects", flush=True)
    assert len(set(signatures)) == 3
    revision = controller.status()["revision"]
    controller.reset()
    assert controller.status()["revision"] > revision and controller.snapshot(controller.env) == before
    report["checks"].extend(["three distinct meaningful states", "repeat reset preserves baseline and advances revision"])
    # Image context exclusion is verified against actual runtime, not just .dockerignore.
    compose("exec", "-T", "control", "python", "-c",
            "from pathlib import Path; assert not Path('/app/evaluation').exists(); assert not Path('/app/infra/scenario_controller.py').exists()")
    report["checks"].append("evaluator fixtures/controller absent from runtime image")
    path = controller.directory / f"block07-verification-{controller.env}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(report['checks'])} scenario checks; safe evidence saved to runtime/scenarios/{path.name}", flush=True)
    return report


@contextmanager
def operator_lock():
    directory = ROOT / "runtime/scenarios"
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / "operator.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError("Another scenario command is active; resolve a stale lock locally after a crash") from None
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink()


def main(operation: str, environment: str, fixture: str | None) -> None:
    with operator_lock(), Controller(environment) as controller:
        if operation == "scenario-load":
            if fixture is None:
                raise RuntimeError("--fixture dev01|dev02|dev03 is required")
            result = controller.load(fixture)
        elif operation == "scenario-reset":
            result = controller.reset()
        elif operation == "scenario-evidence":
            result = controller.evidence()
        elif operation == "scenario-status":
            result = controller.status()
        else:
            verify(controller)
            return
        print(json.dumps(result, indent=2))
