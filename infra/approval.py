"""Authenticated local review, immutable decisions, and verified demo execution.

Only this server-owned boundary can enter the broker's demo sequence. No
workload endpoint, client approval boolean, or arbitrary execution target exists.
"""

import json
from pathlib import Path
from uuid import UUID, uuid4, uuid5

import broker
import validation
from scenario_controller import Controller, operator_lock
from snapshot_controller import read_snapshot, freshness, preparation
from carecontinuity.domain.approval import BoundApproval
from carecontinuity.domain.contracts import utc_now
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.storage.approvals import ApprovalStore
from carecontinuity.storage.broker import BrokerStore
from carecontinuity.verification.contracts import Certificate, Check, MANDATORY, certifiable


def validated(source, evaluation_id):
    validation.registry(source)
    row = source._connection.execute("SELECT record FROM validation_reports WHERE evaluation_id=?", (str(UUID(str(evaluation_id))),)).fetchone()
    if not row:
        raise RuntimeError("validation_not_found")
    report = json.loads(row[0])
    checks = {key: Check(**value) for key, value in report["checks"].items()}
    if report["status"] != "passed" or not report["certificate"] or not certifiable(checks):
        raise RuntimeError("passing_validation_required")
    certificate = Certificate.model_validate(report["certificate"])
    stored = source._connection.execute("SELECT record FROM validation_certificates WHERE validation_id=?", (str(certificate.validation_id),)).fetchone()
    if not stored or json.loads(stored[0]) != certificate.model_dump(mode="json") or certificate.checks_hash != digest(report["checks"]):
        raise RuntimeError("certificate_evidence_mismatch")
    manual = validation.ManualPlan.model_validate(report["manual_plan"])
    if any(getattr(certificate, key) != getattr(manual.plan, key) for key in
           ("case_id", "environment_id", "source_revision", "policy_version", "plan_id", "plan_revision", "plan_hash")):
        raise RuntimeError("certificate_plan_mismatch")
    row = source._connection.execute("SELECT revision,plan_hash FROM manual_plans WHERE plan_id=? ORDER BY revision DESC LIMIT 1", (str(manual.plan.plan_id),)).fetchone()
    if not row or row[0] != manual.plan.plan_revision or row[1] != manual.plan.plan_hash:
        raise RuntimeError("validated_plan_superseded")
    return report, certificate, manual


def candidate_binding(source, report, certificate, file):
    with Controller("candidate") as candidate, candidate.mutation_guard():
        record = preparation(candidate)
        state, revision = broker.observed(candidate, file)
        if (not record or record["preparation_id"] != str(certificate.preparation_id)
                or candidate.status()["revision"] != certificate.evaluated_candidate_revision
                or revision != certificate.evaluated_runtime_revision
                or str(candidate.environment.environment_id) != str(certificate.evaluated_environment_id)
                or digest({"scenario": state, "probe": report["evidence"].get("workload"),
                           "submission": report["evidence"]["submission"]}) != certificate.candidate_state_hash
                or digest({key: state[key] for key in ("faults", "legacy_faults", "identity_permissions", "route_scopes", "broker_controls")}) != certificate.policy_hash
                or report["bound_plan"]["plan"]["plan_hash"] != certificate.broker_plan_hash):
            raise RuntimeError("validated_candidate_changed_retest_required")


def check_bindings(source, review, *, candidate=True):
    source.ensure_guard()
    report, certificate, manual = validated(source, review["evaluation_id"])
    file = read_snapshot(str(manual.snapshot_id))
    current = broker.remote(source, "gateway", "state")["runtime_revision"]
    freshness(source, file, current)
    state, revision = broker.observed(source, file)
    case = source.get_case(manual.plan.case_id)
    initial = report.get("broker", {}).get("journal", [])
    if not initial or digest(initial[0]["observation"]["before"]) != digest(state):
        raise RuntimeError("validated_candidate_baseline_differs_from_demo")
    if (certificate.snapshot_id != manual.snapshot_id or certificate.snapshot_hash != file.sha256
            or certificate.source_runtime_revision != revision
            or source.status()["revision"] != manual.plan.source_revision
            or case.policy_version != manual.plan.policy_version
            or source.get_environment(case.environment_id).policy_version != manual.plan.policy_version
            or case.revision != review["case_revision"]
            or digest(state) != review["demo_state_hash"]
            or digest(certificate.model_dump(mode="json")) != review["certificate_hash"]):
        raise RuntimeError("approval_binding_changed_fresh_snapshot_test_and_approval_required")
    if candidate:
        candidate_binding(source, report, certificate, file)
    return report, certificate, manual, file, state, revision


def review(source, evaluation_id):
    store = ApprovalStore(source)
    report, certificate, manual = validated(source, evaluation_id)
    file = read_snapshot(str(manual.snapshot_id))
    with source.mutation_guard() as revision:
        freshness(source, file, revision)
        state, _ = broker.observed(source, file)
        value = {"review_id": str(uuid4()), "evaluation_id": str(certificate.evaluation_id), "created_at": utc_now().isoformat(),
                 "case_revision": source.get_case(manual.plan.case_id).revision,
                 "demo_state_hash": digest(state), "certificate_hash": digest(certificate.model_dump(mode="json")),
                 "manual_plan": manual.model_dump(mode="json"), "certificate": certificate.model_dump(mode="json"),
                 "plan_diff": broker.preview_actions(manual, state),
                 "verification": {key: report[key] for key in ("checks", "categories", "evidence")}}
        check_bindings(source, value)
        store.save_review(value)
        return value


def decide(source, review_id, status):
    if status not in {"approved", "rejected"}:
        raise RuntimeError("unsupported_operator_decision")
    store = ApprovalStore(source)
    value = store.review(str(UUID(str(review_id))))
    if not value:
        raise RuntimeError("review_not_found")
    existing = store.decision(value["review_id"])
    if existing:
        if existing["status"] != status:
            raise RuntimeError("decision_is_final_create_a_new_review")
        return existing
    certificate = Certificate.model_validate(value["certificate"])
    approval = BoundApproval(**{key: getattr(certificate, key) for key in
        ("case_id", "environment_id", "correlation_id", "source_revision", "policy_version", "plan_id", "plan_revision", "plan_hash", "validation_id")},
        review_id=UUID(value["review_id"]), operator_id="local-operator", status=status,
        snapshot_id=certificate.snapshot_id, snapshot_hash=certificate.snapshot_hash,
        demo_runtime_revision=certificate.source_runtime_revision, demo_state_hash=value["demo_state_hash"],
        case_revision=value["case_revision"], certificate_hash=value["certificate_hash"])
    # Rejection grants no authority and remains possible after state changes.
    if status == "approved":
        with source.mutation_guard():
            check_bindings(source, value)
            store.save_decision(approval.model_dump(mode="json"))
    else:
        store.save_decision(approval.model_dump(mode="json"))
    return approval.model_dump(mode="json")


def approved_context(source, approval_id, plan_file=None):
    store = ApprovalStore(source)
    raw = store.approval(str(UUID(str(approval_id))))
    if not raw:
        raise RuntimeError("server_side_approval_required")
    approval = BoundApproval.model_validate(raw)
    if approval.status != "approved":
        raise RuntimeError("operator_rejected_execution")
    value = store.review(approval.review_id)
    manual = validation.ManualPlan.model_validate(value["manual_plan"])
    certificate = Certificate.model_validate(value["certificate"])
    if (approval.validation_id != certificate.validation_id or approval.snapshot_id != certificate.snapshot_id
            or approval.snapshot_hash != certificate.snapshot_hash or approval.demo_runtime_revision != certificate.source_runtime_revision
            or approval.certificate_hash != digest(certificate.model_dump(mode="json"))
            or approval.demo_state_hash != value["demo_state_hash"] or approval.case_revision != value["case_revision"]):
        raise RuntimeError("approval_certificate_or_snapshot_mismatch")
    if any(getattr(approval, key) != getattr(manual.plan, key) for key in
           ("case_id", "environment_id", "source_revision", "policy_version", "plan_id", "plan_revision", "plan_hash")):
        raise RuntimeError("approval_plan_mismatch")
    if plan_file:
        try:
            supplied = validation.ManualPlan.model_validate_json(Path(plan_file).read_text(encoding="utf-8"))
        except (ValueError, OSError):
            raise RuntimeError("approved_plan_mismatch") from None
        if supplied.model_dump() != manual.model_dump():
            raise RuntimeError("approved_plan_mismatch")
    return store, approval, value, manual


def execute(source, approval_id, plan_file=None, *, _fixture=None, _before_action=None):
    store, approval, value, manual = approved_context(source, approval_id, plan_file)
    previous = store.execution(approval.approval_id)
    if previous and previous["status"] in {"succeeded", "escalated"}:
        return {**previous, "cached": True}  # Historical receipt; no new demo authority.
    file = read_snapshot(str(approval.snapshot_id))
    pending = file.manifest.order.pending_result
    run_id = str(uuid5(approval.approval_id, "demo-broker"))
    scope = {"approval_id": str(approval.approval_id), "correlation_id": run_id,
             **{key: getattr(file.manifest.order, key) for key in ("order_id", "result_id", "report_id")},
             "message_id": pending.message_id if pending else "", "message_sequence": pending.message_sequence if pending else 1}
    execution = previous or {"approval_id": str(approval.approval_id), "case_id": str(approval.case_id),
        "target_environment": "demo", "status": "running", "stage": "actions", "started_at": utc_now().isoformat(),
        "manual_plan_hash": approval.plan_hash, "validation_id": str(approval.validation_id), "post_checks": None}
    broker_store = BrokerStore(source)
    with source.mutation_guard(broker_scope=scope):
        state, revision = broker.observed(source, file)
        if previous:
            # A lost response is never a licence to repeat a mutation. Reconcile
            # the one uncertain intent, then require a new operator review.
            run = broker_store.run(run_id)
            history = broker_store.journal(run_id)
            if run and history and history[-1]["journal"]["status"] == "running":
                action = manual.actions[run["cursor"]]
                before = history[-1]["observation"]["before"]
                success = broker.achieved(action, before, state)
                outcome = broker.entry(manual, action, run_id, "succeeded" if success else "interrupted",
                    "Read-back after interrupted demo execution; no automatic continuation", before, state, reconciled=True)
                run.update(status="interrupted", cursor=run["cursor"] + int(success))
                broker_store.save(run, outcome)
            execution.update(status="escalated", reason="interrupted_execution_requires_review", broker=broker.result(broker_store, run, cached=True) if run else None)
            execution.update(finished_at=utc_now().isoformat(), restrictions_retained=state["faults"]["restricted_aliases"])
            store.save_execution(execution)
            return {**execution, "cached": False}
        check_bindings(source, value)  # The last authority check, under demo EX guard.
        broker.preview_actions(manual, state)
        broker_store.register(manual)
        store.save_execution(execution)  # Consume authority durably before intent/effect.
        # Shared Plan/Action records retain the exact approved portable hash.
        run = {"run_id": run_id, "approval_id": str(approval.approval_id), "target_environment": "demo",
               "preparation_id": str(approval.approval_id), "plan_id": str(manual.plan.plan_id),
               "plan_revision": manual.plan.plan_revision, "plan_hash": manual.plan.plan_hash,
               "status": "running", "cursor": 0, "state_hash": digest(state), "candidate_revision": source.status()["revision"],
               "runtime_revision": revision, "actions": [{"action_id": str(action.action_id), "operation": action.operation, "target": action.target} for action in manual.actions]}
        broker_store.save(run)
        try:
            execution["broker"] = broker.execute_sequence(source, source, manual, file, run, broker_store, state, revision,
                                                           _before_action=_before_action)
        except Exception:
            run = broker_store.run(run_id)
            execution["broker"] = broker.result(broker_store, run, cached=False)
            execution["broker"]["status"] = "interrupted"
            execution["broker"]["error"] = "action_sequence_interrupted_requires_review"
        execution["stage"] = "post_checks"
        store.save_execution(execution)
    checks = {name: Check(status="unchecked", details={"reason": "not_executed"}) for name in MANDATORY}
    complete = execution["broker"]["status"] == "succeeded"
    checks["integrity.plan"] = Check(status="passed" if complete else "failed", details={"broker_run_id": run_id})
    post = {"evaluation_id": str(uuid4()), "evidence": {}, "required_pathway": "CC-SYNTH-HGB"}
    try:
        # Normal requests must acquire their ordinary shared locks. Fence the
        # EX -> SH handoff with the broker checkpoint, and reconcile every
        # admitted write against the gateway revision during verification.
        validation.evaluate_workload(source, source, file, checks, post, _fixture=_fixture, expected=execution["broker"])
    except Exception:
        post["error"] = "post_change_checks_unavailable_or_state_changed"
    post.update(checks={name: check.model_dump(mode="json") for name, check in checks.items()}, categories=validation.groups(checks))
    for old, new in (("evaluated_candidate_revision", "evaluated_demo_revision"), ("candidate_environment_id", "demo_environment_id"),
                     ("candidate_state_hash", "demo_state_hash")):
        if old in post:
            post[new] = post.pop(old)
    execution.update(status="succeeded" if certifiable(checks) else "escalated", post_checks=post,
                     finished_at=utc_now().isoformat(), reason="all_mandatory_checks_passed" if certifiable(checks) else "mandatory_post_change_check_failed_or_inconclusive")
    try:
        with source.mutation_guard():
            state, revision = broker.observed(source, file)
            # Fence the final receipt too: no writer between the independent
            # verifier's final observation and receipt persistence may pass.
            if (post.get("evaluated_runtime_revision") != revision
                    or post.get("evaluated_demo_revision") != source.status()["revision"]):
                post["checks"]["integrity.stable_evaluation"] = Check(status="inconclusive",
                    details={"reason": "state_changed_or_unobserved_before_receipt"}).model_dump(mode="json")
                post["categories"] = validation.groups({name: Check(**check) for name, check in post["checks"].items()})
                execution.update(status="escalated", reason="demo_changed_or_unobserved_after_post_checks")
            execution.update(restrictions_retained=state["faults"]["restricted_aliases"], final_demo_revision=source.status()["revision"], final_runtime_revision=revision)
            source.ensure_guard()
            store.save_execution(execution)
    except Exception:
        execution.update(status="escalated", reason="final_demo_readback_unavailable", restrictions_retained=None)
        store.save_execution(execution)
    return {**execution, "cached": False}


def main(operation, evaluation_id=None, review_id=None, approval_id=None, plan_file=None):
    with operator_lock(), Controller("demo") as source:
        if operation == "operator-review":
            if not evaluation_id:
                raise RuntimeError("--evaluation-id is required")
            result = review(source, evaluation_id)
        elif operation in {"operator-approve", "operator-reject"}:
            if not review_id:
                raise RuntimeError("--review-id is required")
            result = decide(source, review_id, "approved" if operation == "operator-approve" else "rejected")
        elif operation == "verify-approval":
            from approval_smoke import verify
            return verify(source, evaluation_id)
        elif operation == "verify-approval-failure":
            from approval_smoke import resume_failure
            return resume_failure(source)
        elif operation == "operator-execution":
            if not approval_id:
                raise RuntimeError("--approval-id is required")
            store, approval, _, _ = approved_context(source, approval_id)
            result = store.execution(approval.approval_id)
            if not result:
                raise RuntimeError("demo_execution_not_started")
            run = BrokerStore(source).run(str(uuid5(approval.approval_id, "demo-broker")))
            result = {**result, "broker": broker.result(BrokerStore(source), run, cached=True) if run else None}
        else:
            if not approval_id:
                raise RuntimeError("--approval-id is required")
            result = execute(source, approval_id, plan_file)
        print(json.dumps(result, indent=2))
