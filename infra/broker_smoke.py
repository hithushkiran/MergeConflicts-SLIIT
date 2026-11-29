"""Focused real-stack broker checks, including a real second-action delivery failure."""

import json
import sqlite3
from uuid import uuid4

from pydantic import ValidationError

from broker import example, validate, execute, observed, BrokerPlan, BrokerStore, ROOT, Controller
from snapshot_controller import capture, prepare
from scenario_controller import compose


def rehash(request):
    return request.model_copy(update={"plan": request.plan.model_copy(update={"plan_hash": request.content_hash()})})


class SimulatedResponseLoss(BaseException):
    pass


def verify(source):
    if source.status()["phase"] in {"idle", "reset"}:
        source.load("dev02")
    file = capture(source, source.status()["revision"])
    if not file.manifest.order.pending_result:
        raise RuntimeError("broker_smoke_requires_a_pending_demo_delivery")
    before = source.snapshot("demo")
    report = {"snapshot_id": str(file.manifest.snapshot_id), "checks": []}
    directory = ROOT / "runtime/broker"
    directory.mkdir(parents=True, exist_ok=True)
    def passed(label):
        report["checks"].append(label)
        print("PASS: " + label, flush=True)
    def reject(call, label):
        try:
            call()
        except (RuntimeError, ValidationError) as error:
            report.setdefault("rejections", []).append({"check": label, "reason": str(error) if isinstance(error, RuntimeError) else "typed_schema_rejection"})
            passed(label)
        else:
            raise AssertionError("Expected rejection: " + label)
    def reset():
        return prepare(source, str(file.manifest.snapshot_id))
    reset()
    recovery = example(source, "recovery")
    (directory / "recovery-plan.json").write_text(recovery.model_dump_json(indent=2) + "\n", encoding="utf-8")
    preview = validate(source, recovery, "candidate")
    assert len(preview["preview"]) == 8
    completed = execute(source, recovery, "candidate")
    assert completed["status"] == "succeeded" and completed["cursor"] == 8
    assert [item["journal"]["status"] for item in completed["journal"]] == [s for _ in range(8) for s in ("running", "succeeded")]
    with Controller("candidate") as candidate:
        state, revision = observed(candidate, file)
        assert state["order"]["accepted_result"] == file.manifest.order.pending_result.model_dump(mode="json")
        assert state["broker_controls"]["active_connector"] == "integration_alt"
        assert "integration" in state["faults"]["restricted_aliases"]
    passed("valid ordered plan contains primary identity and completes the retained message through the replacement")
    duplicate = execute(source, recovery, "candidate")
    assert duplicate["cached"] and duplicate["journal"] == completed["journal"]
    with Controller("candidate") as candidate:
        state_after, revision_after = observed(candidate, file)
        assert state_after == state and revision_after == revision
    passed("duplicate request reuses the journal with no additional gateway mutation or workflow attempt")
    assert source.snapshot("demo") == before
    passed("candidate execution leaves demo business hashes, FHIR counts/read-backs and policy unchanged")
    report["recovery"] = completed
    report["preview"] = preview

    raw = recovery.model_dump(mode="json")
    unknown = json.loads(json.dumps(raw)); unknown["actions"][0]["operation"] = "shell"
    reject(lambda: BrokerPlan.model_validate(unknown), "unknown action rejected")
    excessive = json.loads(json.dumps(raw)); excessive["actions"][2]["arguments"]["path"] = "/fhir/*"
    reject(lambda: BrokerPlan.model_validate(excessive), "wildcard/excessive permission rejected")
    arbitrary = json.loads(json.dumps(raw)); arbitrary["actions"][0]["target"] = "http://demo-fhir:8080"
    reject(lambda: BrokerPlan.model_validate(arbitrary), "arbitrary URL target rejected")
    reject(lambda: execute(source, recovery, "demo"), "demo execution refused before cached or new actions")

    reset()
    lower = example(source, "retry-only")
    validate(source, lower, "candidate")
    higher = rehash(lower.model_copy(update={"plan": lower.plan.model_copy(update={"plan_revision": 2})}))
    validate(source, higher, "candidate")
    reject(lambda: validate(source, lower, "candidate"), "superseded plan revision rejected")
    stale = example(source, "retry-only")
    with Controller("candidate") as candidate:
        candidate.set_policy(file.manifest.faults.model_dump(mode="json"))
    reject(lambda: validate(source, stale, "candidate"), "changed candidate mutation revision rejected")
    reset()
    reject(lambda: execute(source, stale, "candidate"), "old preparation id rejected after repeat preparation")

    partial = example(source, "partial")
    (directory / "partial-plan.json").write_text(partial.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate(source, partial, "candidate")
    failed = execute(source, partial, "candidate")
    assert failed["status"] == "failed" and failed["cursor"] == 1
    assert [item["journal"]["status"] for item in failed["journal"]] == ["running", "succeeded", "running", "failed"]
    assert failed["not_started"] == [{"action_id": str(partial.actions[2].action_id), "operation": "restrict_identity", "target": "workstation"}]
    first = failed["journal"][1]["observation"]
    second = failed["journal"][3]["observation"]
    assert first["changes"] == [{"path": "broker_controls.retry_mode", "before": "manual", "after": "selected_pending_once"}]
    assert second["after"]["order"]["attempts"] == second["before"]["order"]["attempts"] + 1
    assert second["after"]["order"]["pending_result"] == second["before"]["order"]["pending_result"]
    assert second["after"]["order"]["last_error"] == "fhir_http_403"
    with Controller("candidate") as candidate:
        state, revision = observed(candidate, file)
        assert state["broker_controls"]["retry_mode"] == "selected_pending_once"
        assert "workstation" not in state["faults"]["restricted_aliases"]
        assert state["outbox"][0]["status"] == "pending"
    passed("action one succeeds, action two really fails, action three never starts; exact before/after changes retained")
    repeated = execute(source, partial, "candidate")
    assert repeated["cached"] and repeated["journal"] == failed["journal"]
    with Controller("candidate") as candidate:
        again, again_revision = observed(candidate, file)
        assert again == state and again_revision == revision
    passed("failed sequence is not replayed and its original restriction/fault state is retained")
    report["partial_failure"] = failed

    reset()
    uncertain = example(source, "retry-only")
    validate(source, uncertain, "candidate")
    def lose_response(index):
        raise SimulatedResponseLoss()
    try:
        execute(source, uncertain, "candidate", _after_effect=lose_response)
    except SimulatedResponseLoss:
        pass
    with Controller("candidate") as candidate:
        applied_state, applied_revision = observed(candidate, file)
    reconciled = execute(source, uncertain, "candidate")
    assert reconciled["status"] == "succeeded" and len(reconciled["journal"]) == 2
    assert reconciled["journal"][-1]["observation"]["reconciled"]
    with Controller("candidate") as candidate:
        after_reconcile, after_revision = observed(candidate, file)
        assert after_reconcile == applied_state and after_revision == applied_revision
    passed("lost outcome reconciles a committed setter from persistent intent without executing it twice")
    report["uncertain_reconciled"] = reconciled
    store = BrokerStore(source)
    try:
        with source._transaction():
            source._connection.execute("UPDATE broker_journal SET record=record WHERE run_id=?", (failed["run_id"],))
    except sqlite3.IntegrityError as error:
        assert "append-only" in str(error)
        passed("journal append-only trigger rejects changes to completed evidence")
    else:
        raise AssertionError("Journal history was mutable")
    assert source.snapshot("demo") == before
    report["demo_unchanged"] = True
    report["final_preparation"] = reset()
    report["journal_rows"] = sum(len(store.journal(run["run_id"])) for run in (completed, failed, reconciled))
    logs = compose("logs", "--no-color", capture=True)
    tokens = [source.master["operator"]]
    for config in source.master["environments"].values():
        tokens.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
    serialized = json.dumps(report)
    assert not any(token in logs + serialized for token in tokens)
    assert "Bearer " not in logs + serialized and "Authorization:" not in logs + serialized and '"capability"' not in serialized
    passed("journals/reports and stack logs exclude credentials, authorization headers and guard capabilities")
    (directory / "block09-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(report['checks'])} broker checks; runtime/broker/block09-verification.json", flush=True)
