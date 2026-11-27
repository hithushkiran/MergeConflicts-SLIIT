"""Operator-only fresh-candidate plan tests and independent validation certificates."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
from typing import Literal
from uuid import UUID, uuid4, uuid5

from pydantic import Field, model_validator

from scenario_controller import Controller, operator_lock, ROOT, COMPOSE, compose
import broker
from snapshot_controller import capture, prepare, read_snapshot, freshness, preparation
from carecontinuity.broker.contracts import BrokerPlan, BrokerAction
from carecontinuity.broker.controls import SCOPES
from carecontinuity.domain.contracts import Plan, utc_now
from carecontinuity.hospital.contracts import Input, stable_ids
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.verification.contracts import MANDATORY, Check, Certificate, certifiable


class ManualPlan(Input):
    schema_version: Literal[1]
    target_environment: Literal["candidate"]
    snapshot_id: UUID
    plan: Plan
    actions: list[BrokerAction] = Field(min_length=1, max_length=10)

    def content_hash(self):
        value = self.model_dump(mode="json")
        value["plan"].pop("plan_hash")
        return digest(value)

    @model_validator(mode="after")
    def shape_and_hash(self):
        BrokerPlan(schema_version=1, target_environment="candidate", snapshot_id=self.snapshot_id,
            preparation_id=UUID(int=0), candidate_revision=0, candidate_runtime_revision=0, candidate_state_hash="0" * 64,
            plan=self.plan, actions=self.actions)
        if self.plan.plan_hash != self.content_hash():
            raise ValueError("manual_plan_hash_mismatch")
        return self


def registry(source):
    with source._transaction():
        source._connection.execute("CREATE TABLE IF NOT EXISTS manual_plans (plan_id TEXT, revision INTEGER, plan_hash TEXT, record TEXT, PRIMARY KEY(plan_id,revision))")
        source._connection.execute("CREATE TABLE IF NOT EXISTS validation_reports (evaluation_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
        source._connection.execute("CREATE TABLE IF NOT EXISTS validation_certificates (validation_id TEXT PRIMARY KEY, evaluation_id TEXT UNIQUE, record TEXT NOT NULL)")
        source._connection.execute("CREATE TABLE IF NOT EXISTS validation_probes (evaluation_id TEXT PRIMARY KEY, record TEXT NOT NULL)")
        for table in ("validation_reports", "validation_certificates"):
            for verb in ("UPDATE", "DELETE"):
                source._connection.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT,'validation evidence is append-only'); END")


def register_plan(source, manual):
    row = source._connection.execute("SELECT revision,plan_hash FROM manual_plans WHERE plan_id=? ORDER BY revision DESC LIMIT 1", (str(manual.plan.plan_id),)).fetchone()
    if row and (manual.plan.plan_revision < row[0] or (manual.plan.plan_revision == row[0] and manual.plan.plan_hash != row[1])):
        raise RuntimeError("stale_or_conflicting_manual_plan_revision")
    with source._transaction():
        source._connection.execute("INSERT OR IGNORE INTO manual_plans VALUES (?,?,?,?)", (str(manual.plan.plan_id), manual.plan.plan_revision,
            manual.plan.plan_hash, manual.model_dump_json()))


def save_probe(source, session):
    with source._transaction():
        source._connection.execute("INSERT INTO validation_probes VALUES (?,?) ON CONFLICT(evaluation_id) DO UPDATE SET record=excluded.record",
                                   (session["case_id"], json.dumps(session)))


def cleanup(source):
    registry(source)
    sessions = [json.loads(row[0]) for row in source._connection.execute("SELECT record FROM validation_probes")]
    sessions = [session for session in sessions if session["phase"] != "cleaned"]
    if not sessions:
        return
    with Controller("candidate") as candidate, candidate.mutation_guard(advance=True):
        for session in sessions:
            candidate.maintenance("gateway", "fhir-reset", session)
            for role in ("lab", "integration"):
                candidate.maintenance(role, "reset", session)
            session["phase"] = "cleaned"
            save_probe(source, session)


def probe(candidate, phase, payload):
    data = {"environment": "candidate", "phase": phase, **payload,
            "credentials": candidate.master["environments"]["candidate"]["workloads"],
            "foreign_credential": candidate.master["environments"]["demo"]["workloads"]["integration"]}
    # Trusted host source + existing interpreter/image; credentials only on stdin.
    result = subprocess.run([*COMPOSE, "exec", "-T", "control", "python", "-c",
                             (ROOT / "infra/validation_workload.py").read_text(encoding="utf-8")],
        cwd=ROOT, input=json.dumps(data), text=True, capture_output=True, timeout=300)
    if result.returncode:
        raise RuntimeError("independent_probe_unavailable")
    return json.loads(result.stdout)


def incident_identity(source, file):
    session = source.session()
    aliases = {record["identity"] for record in session.get("observations", [])} if session else set()
    if not session or session["case_id"] != str(file.manifest.source_case_id) or len(aliases) != 1 or not aliases <= {"workstation", "integration"}:
        raise RuntimeError("incident_identity_not_observable")
    return next(iter(aliases))


def compile_plan(source, candidate, manual):
    record = preparation(candidate)
    file = read_snapshot(str(manual.snapshot_id))
    state, revision = broker.observed(candidate, file)
    plan = manual.plan.model_copy(update={"plan_id": uuid5(manual.plan.plan_id, record["preparation_id"]), "plan_hash": "0" * 64})
    request = BrokerPlan(schema_version=1, target_environment="candidate", snapshot_id=manual.snapshot_id,
        preparation_id=UUID(record["preparation_id"]), candidate_revision=candidate.status()["revision"],
        candidate_runtime_revision=revision, candidate_state_hash=digest(state), plan=plan, actions=manual.actions)
    return request.model_copy(update={"plan": request.plan.model_copy(update={"plan_hash": request.content_hash()})})


def groups(checks):
    result = {}
    for group in ("containment", "continuity", "integrity"):
        values = [checks[name].status for name, category in MANDATORY.items() if category == group]
        result[group] = "passed" if all(value == "passed" for value in values) else "failed" if "failed" in values else "inconclusive"
    return result


def audit(evaluation_id, order_id, candidate):
    events = []
    for line in compose("logs", "--no-color", "candidate-gateway", capture=True).splitlines():
        _, sep, raw = line.partition(" | ")
        if not sep:
            continue
        try:
            event = json.loads(raw)
        except ValueError:
            continue
        if event.get("correlation_id") == evaluation_id and event.get("environment") == "candidate" and "decision" in event:
            events.append({key: event[key] for key in ("environment", "identity", "operation", "target", "decision", "reason", "correlation_id")})
    traces = {}
    if order_id:
        for role in ("integration", "lab"):
            response = candidate.request("verification", f"/{role}/orders/{order_id}")
            traces[role] = [trace for trace in response["body"].get("traces", []) if trace["correlation_id"] == evaluation_id]
    return {"gateway_decisions": events, "workflow_traces": traces}


def test(source, raw, *, _fixture=None):
    registry(source)
    evaluation_id = str(uuid4())
    checks = {name: Check(status="unchecked", details={"reason": "dependency_not_executed"}) for name in MANDATORY}
    report = {"schema_version": 1, "evaluation_id": evaluation_id, "required_pathway": "CC-SYNTH-HGB",
              "lab_pathway_required": True, "certificate": None, "evidence": {}, "started_at": utc_now().isoformat()}
    def set_check(name, passed, **details):
        checks[name] = Check(status="passed" if passed else "failed", details=details)
    manual = request = file = None
    try:
        manual = ManualPlan.model_validate(raw)
        file = read_snapshot(str(manual.snapshot_id))
        case = source.get_case(file.manifest.source_case_id)
        if (manual.plan.case_id != case.case_id or manual.plan.environment_id != case.environment_id
                or manual.plan.policy_version != case.policy_version or manual.plan.source_revision != file.manifest.source_revision):
            raise RuntimeError("manual_plan_source_context_mismatch")
        # Check credentials before registration; intent and bound execution hashes differ by design.
        text = manual.model_dump_json()
        tokens = [source.master["operator"]]
        for config in source.master["environments"].values():
            tokens.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
        if any(token in text for token in [*tokens, "Bearer ", "Authorization"]):
            raise RuntimeError("manual_plan_contains_credentials")
        register_plan(source, manual)
        cleanup(source)
        report["preparation"] = prepare(source, str(manual.snapshot_id))
        with Controller("candidate") as candidate:
            request = compile_plan(source, candidate, manual)
        report["manual_plan"] = manual.model_dump(mode="json")
        report["bound_plan"] = request.model_dump(mode="json")
        report["broker"] = broker.execute(source, request, "candidate")
        set_check("integrity.plan", report["broker"]["status"] == "succeeded" and report["broker"]["cursor"] == len(request.actions),
                  broker_status=report["broker"]["status"], broker_run_id=report["broker"]["run_id"])
        with source.mutation_guard() as source_revision:
            freshness(source, file, source_revision)
            with Controller("candidate") as candidate:
                with candidate.mutation_guard(exclusive=False) as start_revision:
                    before_state, _ = broker.observed(candidate, file)
                    active = before_state["broker_controls"]["active_connector"]
                    key = str(uuid5(UUID(evaluation_id), "required-lab-order"))
                    session = {"case_id": evaluation_id, "key": key, "order_id": stable_ids("candidate", UUID(key))["order_id"],
                               "correlation_ids": [evaluation_id], "phase": "planned"}
                    save_probe(source, session)  # Before normal submission, for interrupted-load cleanup.
                    payload = {"evaluation_id": evaluation_id, "incident_alias": incident_identity(source, file),
                               "active_alias": active, "patient_id": file.manifest.order.patient_id, "key": key}
                    first = probe(candidate, "submit", payload)
                    for name, value in first["checks"].items():
                        checks[name] = Check(**value)
                    report["evidence"]["submission"] = first["evidence"]
                    order = first["order"]
                    if checks["continuity.submit"].status == "passed":
                        for role in ("integration", "lab"):
                            candidate.maintenance(role, "register", session)
                        session["phase"] = "registered"
                        save_probe(source, session)
                        exercised = probe(candidate, "exercise", {**payload, "order": order, "fixture": _fixture})
                        for name, value in exercised["checks"].items():
                            checks[name] = Check(**value)
                        report["evidence"]["workload"] = exercised["evidence"]
                    proof = audit(evaluation_id, order["order_id"] if order else None, candidate)
                    report["evidence"]["audit"] = proof
                    events = proof["gateway_decisions"]
                    alias = payload["incident_alias"]
                    identity_denied = any(event["identity"] == alias and event["reason"] == "identity_restricted" and event["decision"] == "deny" for event in events)
                    set_check("containment.identity", checks["containment.identity"].status == "passed" and identity_denied,
                              identity=alias, authenticated_denial=identity_denied)
                    set_check("containment.scopes", checks["containment.scopes"].status == "passed"
                              and set(before_state["route_scopes"]) <= set(SCOPES), route_scopes=before_state["route_scopes"], approved=list(SCOPES))
                    set_check("integrity.audit", bool(order) and any(event["operation"] == "POST results.deliver" and event["identity"] == "lab" for event in events)
                              and any(trace["operation"] == "result_persisted" for trace in proof["workflow_traces"].get("integration", [])),
                              gateway_decisions=len(events), trace_counts={role: len(values) for role, values in proof["workflow_traces"].items()})
                # Upgrade only after ordinary requests finish; an intervening writer
                # causes a conflict or a mutation-counter mismatch, never a certificate.
                with candidate.mutation_guard():
                    after_state, final_revision = broker.observed(candidate, file)
                    admitted = sum(event["operation"].split(" ")[0] in {"POST", "PUT"} and event["reason"] in
                                   {"permitted", "workflow_request_failed", "upstream_unavailable", "fhir_request_rejected", "resource_not_found"} for event in events)
                    stable = before_state == after_state and final_revision - start_revision == admitted
                    set_check("integrity.stable_evaluation", stable, mutation_delta=final_revision - start_revision, observed_admissions=admitted)
                    candidate.advance(None, "Candidate mandatory validation probes evaluated")
                    report.update(evaluated_candidate_revision=candidate.status()["revision"], evaluated_runtime_revision=final_revision,
                                  candidate_environment_id=str(candidate.environment.environment_id), policy_hash=digest({key: after_state[key] for key in
                                      ("faults", "legacy_faults", "identity_permissions", "route_scopes", "broker_controls")}),
                                  candidate_state_hash=digest({"scenario": after_state, "probe": report["evidence"].get("workload"), "submission": report["evidence"]["submission"]}))
                    candidate.ensure_guard()
                    source.ensure_guard()
                    if certifiable(checks):
                        certificate = Certificate(**{key: getattr(manual.plan, key) for key in
                            ("case_id", "environment_id", "correlation_id", "source_revision", "policy_version", "plan_id", "plan_revision", "plan_hash")},
                            summary="Every fixed mandatory containment, lab continuity and integrity check passed",
                            evidence_ids=[check.evidence_id for check in checks.values()], evaluation_id=UUID(evaluation_id),
                            snapshot_id=manual.snapshot_id, snapshot_hash=file.sha256, source_runtime_revision=file.manifest.runtime_revision,
                            preparation_id=request.preparation_id, broker_plan_id=request.plan.plan_id, broker_plan_hash=request.plan.plan_hash,
                            broker_run_id=UUID(report["broker"]["run_id"]), evaluated_environment_id=candidate.environment.environment_id,
                            evaluated_candidate_revision=report["evaluated_candidate_revision"], evaluated_runtime_revision=final_revision,
                            policy_hash=report["policy_hash"], candidate_state_hash=report["candidate_state_hash"],
                            checks_hash=digest({name: check.model_dump(mode="json") for name, check in checks.items()}))
                        report["certificate"] = certificate.model_dump(mode="json")
    except Exception as error:
        report["error"] = str(error) if isinstance(error, RuntimeError) else "invalid_plan_or_unavailable_evaluation"
        if checks["integrity.plan"].status == "unchecked":
            set_check("integrity.plan", False, reason=report["error"])
        # No exception or partial evidence is ever upgraded to a pass.
        report["certificate"] = None
        if checks["integrity.stable_evaluation"].status == "passed":
            checks["integrity.stable_evaluation"] = Check(status="inconclusive", details={"reason": "evaluation_finalization_unavailable"})
    report.update(checks={name: check.model_dump(mode="json") for name, check in checks.items()}, categories=groups(checks), finished_at=utc_now().isoformat())
    report["status"] = "passed" if report["certificate"] else "failed" if any(check.status == "failed" for check in checks.values()) else "inconclusive"
    directory = ROOT / "runtime/validation"
    directory.mkdir(parents=True, exist_ok=True)
    with source._transaction():
        source._connection.execute("INSERT INTO validation_reports VALUES (?,?)", (evaluation_id, json.dumps(report)))
        if report["certificate"]:
            source._connection.execute("INSERT INTO validation_certificates VALUES (?,?,?)", (report["certificate"]["validation_id"], evaluation_id, json.dumps(report["certificate"])))
    (directory / (evaluation_id + ".json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def make_manual(source, file, kind):
    case = source.get_case(file.manifest.source_case_id)
    common = {"case_id": case.case_id, "environment_id": case.environment_id, "correlation_id": uuid4(),
              "source_revision": file.manifest.source_revision, "policy_version": case.policy_version}
    items = []
    def add(operation, target, arguments, pending=False):
        items.append({**common, "action_id": uuid4(), "operation": operation, "target": target, "arguments": arguments,
                      "preconditions": ["candidate_prepared"] + (["message_pending"] if pending else []), "expected_effect": "Apply this exact reviewed operation"})
    add("restrict_identity", incident_identity(source, file), {})
    if kind == "recovery":
        add("activate_connector", "integration_alt", {})
        for path in SCOPES:
            add("grant_scope", "integration_alt", {"method": "PUT", "path": path})
        add("switch_connector", "integration", {"connector": "integration_alt"})
        add("configure_retry", "integration", {"mode": "selected_pending_once"})
        if file.manifest.order.pending_result:
            message = file.manifest.order.pending_result
            add("replay_pending", file.manifest.order.order_id, {"message_id": message.message_id, "message_sequence": message.message_sequence}, True)
    plan = Plan(**common, plan_id=uuid4(), plan_revision=1, plan_hash="0" * 64, action_ids=[item["action_id"] for item in items])
    # Hash before validation because the portable hash is mandatory.
    raw = {"schema_version": 1, "target_environment": "candidate", "snapshot_id": str(file.manifest.snapshot_id),
           "plan": plan.model_dump(mode="json"), "actions": [action for action in BrokerPlan(schema_version=1, target_environment="candidate",
           snapshot_id=file.manifest.snapshot_id, preparation_id=uuid4(), candidate_revision=0, candidate_runtime_revision=0,
           candidate_state_hash="0" * 64, plan=plan, actions=items).model_dump(mode="json")["actions"]]}
    value = deepcopy(raw); value["plan"].pop("plan_hash")
    raw["plan"]["plan_hash"] = digest(value)
    return ManualPlan.model_validate(raw)


def main(operation, environment, plan_file=None, snapshot_id=None, kind="recovery", output=None):
    broker.destination(environment)
    with operator_lock(), Controller("demo") as source:
        registry(source)
        if operation == "validation-example":
            if kind not in {"recovery", "containment-only"}:
                raise RuntimeError("validation_example_kind_must_be_recovery_or_containment-only")
            if not snapshot_id or not output:
                raise RuntimeError("--snapshot-id and --output are required")
            manual = make_manual(source, read_snapshot(snapshot_id), kind)
            path = Path(output).resolve()
            if path.exists() or path.suffix != ".json" or not path.is_relative_to((ROOT / "runtime").resolve()):
                raise RuntimeError("output_must_be_a_new_runtime_json_file")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(manual.model_dump_json(indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"plan_file": str(path), "plan_hash": manual.plan.plan_hash}))
        elif operation == "verify-validation":
            from validation_smoke import verify
            verify(source)
        elif operation == "backend-integration":
            from validation_smoke import integration_suite
            integration_suite(source)
        else:
            if not plan_file:
                raise RuntimeError("--plan-file is required")
            result = test(source, json.loads(Path(plan_file).read_text(encoding="utf-8")))
            print(json.dumps({key: result[key] for key in ("evaluation_id", "status", "categories", "certificate")}))
