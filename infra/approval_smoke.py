"""Focused Block 11 checks, using real credentials, gateway traffic and FHIR."""

from copy import deepcopy
import json
from urllib.error import HTTPError
from uuid import UUID, uuid4

import approval
import broker
import validation
from scenario_controller import ROOT, BASELINE
from snapshot_controller import capture
from carecontinuity.http import request_json
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.storage.approvals import ApprovalStore


def verify(source, evaluation_id=None):
    directory = ROOT / "runtime/approval"
    directory.mkdir(parents=True, exist_ok=True)
    summary = {"checks": [], "executions": {}, "evaluations": {}}
    def passed(label):
        summary["checks"].append(label)
        (directory / "block11-focused.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print("PASS: " + label, flush=True)
    def denied(label, operation, expected):
        before = source.snapshot("demo")
        revision = broker.remote(source, "gateway", "state")["runtime_revision"]
        try:
            operation()
        except RuntimeError as error:
            assert str(error) == expected, str(error)
        else:
            raise AssertionError("denial_expected: " + label)
        assert source.snapshot("demo") == before
        assert broker.remote(source, "gateway", "state")["runtime_revision"] == revision
        passed(label)
    def validated_fixture(label):
        if label == "success" and evaluation_id:
            result, _, manual = approval.validated(source, evaluation_id)
            path = directory / "success-plan.json"
            assert json.loads(path.read_text(encoding="utf-8")) == manual.model_dump(mode="json")
            summary["evaluations"][label] = result["evaluation_id"]
            return result, manual, path
        file = capture(source, source.status()["revision"])
        manual = validation.make_manual(source, file, "recovery")
        path = directory / (label + "-plan.json")
        path.write_text(manual.model_dump_json(indent=2) + "\n", encoding="utf-8")
        result = validation.test(source, manual.model_dump(mode="json"))
        summary["evaluations"][label] = result["evaluation_id"]
        (directory / "block11-focused.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if result["status"] != "passed":
            raise RuntimeError("candidate_validation_failed: " + result["evaluation_id"])
        return result, manual, path
    if source.status()["phase"] != "loaded":
        raise RuntimeError("load_demo_dev02_before_focused_approval_checks")
    for token in ("", "invalid-local-operator", source.credential("clinician")):
        try:
            request_json("http://127.0.0.1:8000/operator/status", timeout=5, headers={"Authorization": "Bearer " + token})
        except HTTPError as error:
            assert error.code == 401
        else:
            raise AssertionError("operator_authentication_expected")
    passed("missing, invalid and workload credentials cannot authenticate as operator")
    good, manual, path = validated_fixture("success")
    reviewed = approval.review(source, good["evaluation_id"])
    assert reviewed["plan_diff"] and reviewed["verification"]["evidence"]
    assert reviewed["manual_plan"]["plan"]["plan_hash"] == manual.plan.plan_hash
    passed("authenticated review shows exact ordered diff and independent verification evidence")
    denied("unapproved request has no demo effect", lambda: approval.execute(source, str(uuid4())), "server_side_approval_required")
    rejected_review = approval.review(source, good["evaluation_id"])
    rejected = approval.decide(source, rejected_review["review_id"], "rejected")
    assert approval.decide(source, rejected_review["review_id"], "rejected") == rejected
    denied("operator rejection is final and denies execution", lambda: approval.execute(source, rejected["approval_id"]), "operator_rejected_execution")
    allowed = approval.decide(source, reviewed["review_id"], "approved")
    assert approval.decide(source, reviewed["review_id"], "approved") == allowed
    spare = approval.decide(source, approval.review(source, good["evaluation_id"])["review_id"], "approved")
    changed = deepcopy(manual.model_dump(mode="json"))
    changed["actions"][0]["expected_effect"] = "changed reviewed intent"
    changed["plan"].pop("plan_hash")
    changed["plan"]["plan_hash"] = digest(changed)
    changed_path = directory / "changed-plan.json"
    changed_path.write_text(json.dumps(changed), encoding="utf-8")
    denied("changed plan is rejected before any action", lambda: approval.execute(source, allowed["approval_id"], changed_path), "approved_plan_mismatch")
    with validation.Controller("candidate") as candidate:
        candidate_before = candidate.snapshot("candidate")
        candidate_revision = broker.remote(candidate, "gateway", "state")["runtime_revision"]
    executed = approval.execute(source, allowed["approval_id"], path)
    summary["executions"]["success"] = allowed["approval_id"]
    (directory / "success-execution.json").write_text(json.dumps(executed, indent=2) + "\n", encoding="utf-8")
    assert executed["status"] == "succeeded", executed.get("post_checks", {}).get("categories")
    assert executed["broker"]["cursor"] == len(manual.actions)
    assert all(check["status"] == "passed" for check in executed["post_checks"]["checks"].values())
    assert "integration" in executed["restrictions_retained"]
    passed("approved exact plan completes in demo and all 15 mandatory post-change checks pass")
    before = source.snapshot("demo")
    revision = broker.remote(source, "gateway", "state")["runtime_revision"]
    repeated = approval.execute(source, allowed["approval_id"], path)
    assert repeated["cached"] and repeated["broker"] == executed["broker"]
    assert source.snapshot("demo") == before and broker.remote(source, "gateway", "state")["runtime_revision"] == revision
    passed("duplicate execution reuses receipt with no action, probe, journal or revision change")
    denied("demo mutation after validation invalidates unused approval under the guard", lambda: approval.execute(source, spare["approval_id"]), "snapshot_stale_source_revision")
    with validation.Controller("candidate") as candidate:
        assert candidate.snapshot("candidate") == candidate_before
        assert broker.remote(candidate, "gateway", "state")["runtime_revision"] == candidate_revision
    passed("demo execution and post-checks leave evaluated candidate untouched")

    # Explicit operator fixture reset for the separate failure case, never an
    # automatic recovery/rollback following an execution failure.
    validation.cleanup(source, "demo")
    source.reset()
    with source.mutation_guard():
        assert broker.remote(source, "integration", "state")["controls"] == {"replacement_active": False, "active_connector": "integration", "retry_mode": "manual"}
        assert broker.remote(source, "gateway", "state")["route_scopes"] == []
    passed("explicit owned scenario reset restores connector controls and route grants for the next fixture")
    source.load("dev02")
    failure, failure_manual, failure_path = validated_fixture("post-failure")
    finish_failure(source, summary, directory, failure, failure_path, passed)


def finish_failure(source, summary, directory, failure, failure_path, passed):
    decision = approval.decide(source, approval.review(source, failure["evaluation_id"])["review_id"], "approved")
    failed = approval.execute(source, decision["approval_id"], failure_path, _fixture="incorrect_result")
    summary["executions"]["post_failure"] = decision["approval_id"]
    (directory / "post-failure-execution.json").write_text(json.dumps(failed, indent=2) + "\n", encoding="utf-8")
    assert failed["status"] == "escalated" and failed["broker"]["status"] == "succeeded"
    assert failed["post_checks"]["checks"]["integrity.newer_result"]["status"] == "failed"
    assert "integration" in failed["restrictions_retained"]
    assert source.request("integration", "/lab/health")["status"] == 403
    assert approval.execute(source, decision["approval_id"])["cached"]
    assert ApprovalStore(source).execution(decision["approval_id"])["status"] == "escalated"
    passed("controlled persisted wrong result escalates after completed actions and retains restriction without rollback")
    text = json.dumps(summary) + (directory / "success-execution.json").read_text(encoding="utf-8") + json.dumps(failed)
    tokens = [source.master["operator"]]
    for config in source.master["environments"].values():
        tokens.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
    assert not any(token in text for token in [*tokens, "Bearer ", "Authorization"])
    passed("review/execution evidence contains no credential values or authorization headers")
    print(f"PASS: {len(summary['checks'])} focused checks; runtime/approval/block11-focused.json", flush=True)


def resume_failure(source):
    """Resume only a preparation failure; never reset or rerun successful demo work."""
    directory = ROOT / "runtime/approval"
    summary = json.loads((directory / "block11-focused.json").read_text(encoding="utf-8"))
    if "post_failure" in summary["executions"]:
        raise RuntimeError("failure_check_already_completed")
    def passed(label):
        summary["checks"].append(label)
        (directory / "block11-focused.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print("PASS: " + label, flush=True)
    path = directory / "post-failure-plan.json"
    manual = validation.ManualPlan.model_validate_json(path.read_text(encoding="utf-8"))
    if source.session()["case_id"] != str(manual.plan.case_id):
        raise RuntimeError("failure_fixture_changed_do_not_resume")
    retry_id = summary["evaluations"].get("post-failure-retry")
    if retry_id:
        # A timeout during review must not cause another candidate preparation
        # or repeat successful workflow checks. Review rechecks live bindings.
        failure, _, stored_manual = approval.validated(source, retry_id)
        assert stored_manual == manual
    else:
        check_owned_preparation(source, summary, manual)
        passed("same-ID new-case preparation preserves pending state and rejects unowned SQL collisions in both roles")
        before = source.snapshot("demo")
        failure = validation.test(source, manual.model_dump(mode="json"))
        summary["evaluations"]["post-failure-retry"] = failure["evaluation_id"]
        (directory / "block11-focused.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if failure["status"] != "passed":
            raise RuntimeError("candidate_validation_failed: " + failure["evaluation_id"])
        assert source.snapshot("demo") == before
        pending = failure["broker"]["journal"][0]["observation"]["before"]["order"]["pending_result"]
        assert pending == validation.read_snapshot(str(manual.snapshot_id)).manifest.order.pending_result.model_dump(mode="json")
        passed("repaired live candidate preparation preserves the new case's pending message and leaves demo unchanged")
    finish_failure(source, summary, directory, failure, path, passed)


def check_owned_preparation(source, summary, manual):
    """Real temporary SQLite stores: known prior owner is permitted, unknown is not."""
    import os
    from unittest.mock import patch
    from carecontinuity.scenarios.snapshot_runtime import run
    from carecontinuity.storage.workflow import WorkflowStore
    report, _, old_manual = approval.validated(source, summary["evaluations"]["success"])
    old = validation.read_snapshot(str(old_manual.snapshot_id)).manifest
    new = validation.read_snapshot(str(manual.snapshot_id)).manifest
    assert old.order.order_id == new.order.order_id and old.source_case_id != new.source_case_id
    for role in ("integration", "lab"):
        path = ROOT / "runtime/approval" / ("ownership-" + role + "-" + str(uuid4()) + ".sqlite3")
        assert path.resolve().is_relative_to((ROOT / "runtime/approval").resolve())
        with patch.dict(os.environ, CARECONTINUITY_ROLE=role, CARECONTINUITY_ENVIRONMENT="candidate", CARECONTINUITY_DB_PATH=str(path)):
            payload = {"action": "business-prepare", "environment": "candidate", "correlation_id": str(uuid4())}
            run({**payload, "manifest": old.model_dump(mode="json"), "previous": None})
            run({**payload, "manifest": new.model_dump(mode="json"), "previous": old.model_dump(mode="json")})
            with WorkflowStore(path) as store:
                registered = store._connection.execute("SELECT owner FROM scenario_owned_orders WHERE order_id=?", (new.order.order_id,)).fetchone()
                assert registered == (str(new.source_case_id),)
                if role == "integration":
                    assert store.order(new.order.order_id).pending_result == new.order.pending_result
                else:
                    assert store.lab_messages(new.order.order_id) == [item.model_dump(mode="json") for item in new.outbox]
                with store._transaction():
                    store._connection.execute("UPDATE scenario_owned_orders SET owner=? WHERE order_id=?", (str(uuid4()), new.order.order_id))
            try:
                run({**payload, "manifest": new.model_dump(mode="json"), "previous": old.model_dump(mode="json")})
            except ValueError as error:
                assert str(error) == "unowned_candidate_sql_collision"
            else:
                raise AssertionError("unowned_sql_collision_not_rejected")
