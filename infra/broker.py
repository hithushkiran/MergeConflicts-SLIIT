"""Small operator-only candidate broker. Structural checks are not Block 10 verification."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from pydantic import ValidationError

from scenario_controller import Controller, operator_lock, ROOT, COMPOSE
from snapshot_controller import read_snapshot, collect, freshness, preparation, prepare, capture
from carecontinuity.broker.contracts import BrokerPlan
from carecontinuity.broker.controls import SCOPES
from carecontinuity.domain.contracts import ExecutionJournal, Plan, utc_now
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.storage.broker import BrokerStore


def destination(environment):
    if environment != "candidate":
        raise RuntimeError("demo_execution_requires_approval_not_enabled")


def safe_input(source, request):
    text = request.model_dump_json()
    tokens = [source.master["operator"]]
    for config in source.master["environments"].values():
        tokens.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
    if any(value in text for value in [*tokens, "Bearer ", "Authorization"]):
        raise RuntimeError("plan_contains_credentials_or_headers")
    if request.content_hash() != request.plan.plan_hash:
        raise RuntimeError("plan_hash_mismatch")


def load(path):
    try:
        return BrokerPlan.model_validate_json(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RuntimeError("invalid_typed_broker_plan") from None


def remote(candidate, role, action, **arguments):
    data = {"environment": candidate.env, "action": action, **arguments}
    if role == "gateway":
        data["administrator"] = candidate.master["environments"][candidate.env]["administrator"]
    result = subprocess.run([*COMPOSE, "exec", "-T", f"{candidate.env}-{role}", "python", "-m", "carecontinuity.broker.runtime"],
        cwd=ROOT, input=json.dumps(data), text=True, capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError("trusted_broker_operation_unavailable")
    return json.loads(result.stdout)


def observed(candidate, file):
    state = collect(candidate, file.manifest)
    gateway = remote(candidate, "gateway", "state")
    integration = remote(candidate, "integration", "state")
    state.update(broker_controls=integration["controls"], route_scopes=gateway["route_scopes"],
                 replacement_configured=integration["replacement_configured"])
    return state, gateway["runtime_revision"]


def differences(before, after, path=""):
    if isinstance(before, dict) and isinstance(after, dict):
        result = []
        for key in sorted(set(before) | set(after)):
            result.extend(differences(before.get(key), after.get(key), f"{path}.{key}" if path else key))
        return result
    return [] if before == after else [{"path": path, "before": before, "after": after}]


def projected(state, action):
    value = deepcopy(state)
    controls = value["broker_controls"]
    pending = value["order"]["pending_result"]
    if "message_pending" in action.preconditions and pending is None:
        raise RuntimeError("message_pending_precondition_failed")
    if "replacement_active" in action.preconditions and not controls["replacement_active"]:
        raise RuntimeError("replacement_active_precondition_failed")
    if action.operation == "restrict_identity":
        value["faults"]["restricted_aliases"] = sorted(set(value["faults"]["restricted_aliases"]) | {action.target})
        if action.target == "workstation":
            value["availability"]["identity_status"]["workstation"] = 403
    elif action.operation == "activate_connector":
        if not value["replacement_configured"] or value["availability"]["identity_status"]["integration_alt"] != 200:
            raise RuntimeError("replacement_unavailable")
        controls["replacement_active"] = True
    elif action.operation == "grant_scope":
        if not controls["replacement_active"]:
            raise RuntimeError("replacement_must_be_active")
        value["route_scopes"] = sorted(set(value["route_scopes"]) | {action.arguments.path})
    elif action.operation == "switch_connector":
        if not controls["replacement_active"] or set(value["route_scopes"]) != set(SCOPES):
            raise RuntimeError("replacement_or_exact_scopes_not_ready")
        controls["active_connector"] = "integration_alt"
    elif action.operation == "configure_retry":
        controls["retry_mode"] = action.arguments.mode
    elif action.operation == "replay_pending":
        if (controls["retry_mode"] != "selected_pending_once" or pending is None or action.target != value["order"]["order_id"]
                or pending["message_id"] != action.arguments.message_id or pending["message_sequence"] != action.arguments.message_sequence
                or controls["active_connector"] in value["faults"]["restricted_aliases"]
                or not any(entry["status"] == "pending" and entry["message"] == pending for entry in value["outbox"])):
            raise RuntimeError("selected_pending_message_precondition_failed")
    return value


def binding(source, candidate, file, request, state, revision):
    record = preparation(candidate)
    plan = request.plan
    if (not record or record.get("preparation_id") != str(request.preparation_id) or record["snapshot_id"] != str(request.snapshot_id)
            or record["phase"] != "prepared" or record["snapshot_hash"] != file.sha256):
        raise RuntimeError("stale_candidate_preparation")
    if (candidate.status()["revision"] != request.candidate_revision or revision != request.candidate_runtime_revision
            or digest(state) != request.candidate_state_hash or not record["ready"]
            or record["candidate_runtime_revision"] != revision
            or digest({key: value for key, value in state.items() if key not in
                       {"broker_controls", "route_scopes", "replacement_configured"}}) != record["candidate_state_hash"]
            or state["route_scopes"] or state["broker_controls"] !=
               {"replacement_active": False, "active_connector": "integration", "retry_mode": "manual"}):
        raise RuntimeError("stale_candidate_state")
    case = source.get_case(file.manifest.source_case_id)
    if (plan.case_id != case.case_id or plan.environment_id != case.environment_id or plan.source_revision != file.manifest.source_revision
            or plan.policy_version != case.policy_version):
        raise RuntimeError("plan_source_context_mismatch")


def preview_actions(request, state):
    result = []
    for index, action in enumerate(request.actions):
        next_state = projected(state, action)
        result.append({"position": index + 1, "action_id": str(action.action_id), "operation": action.operation,
                       "target": action.target, "arguments": action.arguments.model_dump(), "changes": differences(state, next_state),
                       "note": "attempts the specified existing message; success is observed at runtime" if action.operation == "replay_pending" else "exact setter"})
        state = next_state
    return result


def validate(source, request, environment):
    destination(environment)
    safe_input(source, request)
    file = read_snapshot(str(request.snapshot_id))
    with source.mutation_guard() as revision:
        freshness(source, file, revision)
        with Controller("candidate") as candidate, candidate.mutation_guard() as current:
            store = BrokerStore(source)
            store.check_revision(request)
            state, actual = observed(candidate, file)
            binding(source, candidate, file, request, state, actual)
            preview = preview_actions(request, state)
            store.register(request)
            return {"valid": True, "plan_id": str(request.plan.plan_id), "plan_revision": request.plan.plan_revision,
                    "plan_hash": request.plan.plan_hash, "preparation_id": str(request.preparation_id), "preview": preview,
                    "independent_verification": "deferred to Block 10"}


def apply(candidate, action, state, run_id):
    expected = projected(state, action)  # Recheck runtime preconditions immediately before the operation.
    if action.operation == "restrict_identity":
        candidate.set_policy(expected["faults"])
    elif action.operation == "grant_scope":
        path = candidate.policy_path.parent / "broker.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"schema_version": 1, "route_scopes": expected["route_scopes"]}) + "\n", encoding="utf-8")
        temporary.replace(path)
    elif action.operation in {"activate_connector", "switch_connector", "configure_retry"}:
        if action.operation == "activate_connector":
            response = candidate.request("integration_alt", "/integration/health")
            if response["status"] != 200:
                raise RuntimeError("replacement_unavailable")
        remote(candidate, "integration", "set-controls", controls=expected["broker_controls"])
    else:
        alias = state["broker_controls"]["active_connector"]
        return candidate.remote("control", "request", path=f"/integration/orders/{action.target}/process", method="POST",
            payload={"message_sequence": action.arguments.message_sequence, "expected_message_id": action.arguments.message_id},
            credential=candidate.credential(alias), correlation_id=run_id, capability=candidate._guard_capability)
    return {"status": 200}


def achieved(action, before, after):
    if action.operation != "replay_pending":
        return after == projected(before, action)
    message = before["order"]["pending_result"]
    return bool(after["order"]["status"] == "completed" and after["order"]["accepted_result"] == message
                and after["order"]["pending_result"] is None and after["order"]["accepted_sequence"] == message["message_sequence"]
                and any(entry["message"] == message and entry["status"] == "delivered" for entry in after["outbox"]))


def entry(request, action, run_id, status, summary, before, after=None, **details):
    evidence_id = uuid4()
    journal = ExecutionJournal(**{key: getattr(request.plan, key) for key in
        ("case_id", "environment_id", "source_revision", "policy_version", "plan_id", "plan_revision", "plan_hash")},
        correlation_id=UUID(run_id), action_id=action.action_id, idempotency_key=uuid5(UUID(run_id), str(action.action_id)),
        status=status, summary=summary, evidence_ids=[evidence_id])
    return {"journal": journal.model_dump(mode="json"), "observation": {"evidence_id": str(evidence_id),
            "observed_at": utc_now().isoformat(), "before": before, "after": after,
            "changes": differences(before, after) if after is not None else None, **details}}


def execution_id(request):
    return str(uuid5(NAMESPACE_URL, f"carecontinuity:broker:{request.plan.plan_id}:{request.plan.plan_revision}:{request.plan.plan_hash}:{request.preparation_id}"))


def execute(source, request, environment, *, _after_effect=None):
    destination(environment)  # Refuse demo even before looking for cached runs.
    safe_input(source, request)
    store = BrokerStore(source)
    store.check_revision(request)
    run_id = execution_id(request)
    file = read_snapshot(str(request.snapshot_id))
    with source.mutation_guard() as source_revision:
        freshness(source, file, source_revision)
        with Controller("candidate") as candidate:
            record = preparation(candidate)
            if not record or record.get("preparation_id") != str(request.preparation_id):
                raise RuntimeError("stale_candidate_preparation")
            run = store.run(run_id)
            if run and run["status"] in {"succeeded", "failed", "interrupted"}:
                return result(store, run, cached=True)
            pending = file.manifest.order.pending_result
            scope = {"correlation_id": run_id, **{key: getattr(file.manifest.order, key) for key in ("order_id", "result_id", "report_id")},
                     "message_id": pending.message_id if pending else "", "message_sequence": pending.message_sequence if pending else 1}
            with candidate.mutation_guard(broker_scope=scope) as candidate_revision:
                state, runtime_revision = observed(candidate, file)
                if run is None:
                    binding(source, candidate, file, request, state, runtime_revision)
                    preview_actions(request, state)
                    store.register(request)
                    run = {"run_id": run_id, "preparation_id": str(request.preparation_id), "plan_id": str(request.plan.plan_id),
                           "plan_revision": request.plan.plan_revision, "plan_hash": request.plan.plan_hash,
                           "status": "running", "cursor": 0, "state_hash": digest(state), "candidate_revision": candidate.status()["revision"],
                           "runtime_revision": runtime_revision,
                           "actions": [{"action_id": str(action.action_id), "operation": action.operation, "target": action.target}
                                       for action in request.actions]}
                    store.save(run)
                while run["cursor"] < len(request.actions):
                    index = run["cursor"]
                    action = request.actions[index]
                    history = store.journal(run_id)
                    unresolved = history and history[-1]["journal"]["status"] == "running"
                    if unresolved:
                        before = history[-1]["observation"]["before"]
                        success = achieved(action, before, state)
                        status = "succeeded" if success else "interrupted"
                        outcome = entry(request, action, run_id, status, "Uncertain outcome reconciled by read-back" if success else
                                        "Uncertain outcome unresolved; no retry performed", before, state, reconciled=True)
                    else:
                        if (digest(state) != run["state_hash"] or runtime_revision != run["runtime_revision"]
                                or candidate.status()["revision"] != run["candidate_revision"]):
                            raise RuntimeError("candidate_changed_during_broker_sequence")
                        # This transaction commits before the first setter or HTTP mutation.
                        store.save(run, entry(request, action, run_id, "running", "Action intent persisted", state))
                        before = state
                        try:
                            remote(candidate, "gateway", "tick")
                            candidate._guard_advanced = True
                            response = apply(candidate, action, before, run_id)
                            if _after_effect:
                                _after_effect(index)
                            state, runtime_revision = observed(candidate, file)
                            status = "succeeded" if response["status"] in {200, 201} and achieved(action, before, state) else "failed"
                            outcome = entry(request, action, run_id, status, "Observed action effect" if status == "succeeded" else
                                "Action did not complete its requested effect; sequence stopped", before, state, http_status=response["status"])
                        except Exception as error:
                            try:
                                state, runtime_revision = observed(candidate, file)
                            except Exception:
                                state = None
                            status = "interrupted"
                            outcome = entry(request, action, run_id, status, "Outcome uncertain; no automatic retry", before, state,
                                            error="operation_or_readback_unavailable")
                    candidate.ensure_guard()
                    source.ensure_guard()
                    candidate.advance(None, "Candidate broker action outcome recorded")
                    if status == "succeeded":
                        run["cursor"] += 1
                    run.update(status=("succeeded" if run["cursor"] == len(request.actions) else "running") if status == "succeeded" else status,
                               state_hash=digest(state) if state is not None else None, runtime_revision=runtime_revision,
                               candidate_revision=candidate.status()["revision"])
                    store.save(run, outcome)
                    if status != "succeeded":
                        break
                return result(store, run, cached=False)


def result(store, run, *, cached):
    history = store.journal(run["run_id"])
    started = {item["journal"]["action_id"] for item in history}
    return {**run, "cached": cached, "journal": history,
            "not_started": [item for item in run["actions"] if item["action_id"] not in started]}


def example(source, kind):
    with Controller("candidate") as candidate, candidate.mutation_guard():
        record = preparation(candidate)
        if not record or not record.get("preparation_id"):
            raise RuntimeError("prepare_candidate_before_building_plan")
        file = read_snapshot(record["snapshot_id"])
        state, revision = observed(candidate, file)
        case = source.get_case(file.manifest.source_case_id)
        common = {"case_id": case.case_id, "environment_id": case.environment_id, "correlation_id": uuid4(),
                  "source_revision": file.manifest.source_revision, "policy_version": case.policy_version}
        items = []
        def add(operation, target, arguments, preconditions=None):
            items.append({**common, "action_id": uuid4(), "operation": operation, "target": target, "arguments": arguments,
                          "preconditions": preconditions or ["candidate_prepared"], "expected_effect": "Apply the bounded operation and observe its result"})
        if kind == "recovery":
            add("restrict_identity", "integration", {})
            add("activate_connector", "integration_alt", {})
            for scope in SCOPES:
                add("grant_scope", "integration_alt", {"method": "PUT", "path": scope})
            add("switch_connector", "integration", {"connector": "integration_alt"})
        add("configure_retry", "integration", {"mode": "selected_pending_once"})
        if kind != "retry-only":
            message = file.manifest.order.pending_result
            add("replay_pending", file.manifest.order.order_id, {"message_id": message.message_id, "message_sequence": message.message_sequence},
                ["candidate_prepared", "message_pending"])
        if kind == "partial":
            add("restrict_identity", "workstation", {})
        plan = Plan(**common, plan_id=uuid4(), plan_revision=1, plan_hash="0" * 64, action_ids=[item["action_id"] for item in items])
        request = BrokerPlan(schema_version=1, target_environment="candidate", snapshot_id=UUID(record["snapshot_id"]),
            preparation_id=UUID(record["preparation_id"]), candidate_revision=candidate.status()["revision"],
            candidate_runtime_revision=revision, candidate_state_hash=digest(state), plan=plan, actions=items)
        return request.model_copy(update={"plan": request.plan.model_copy(update={"plan_hash": request.content_hash()})})


def main(operation, environment, plan_file=None, kind="recovery", output=None, run_id=None):
    destination(environment)
    with operator_lock(), Controller("demo") as source:
        if operation == "broker-example":
            if kind not in {"recovery", "partial", "retry-only"}:
                raise RuntimeError("unsupported_broker_example_kind")
            request = example(source, kind)
            if not output:
                raise RuntimeError("--output is required")
            path = Path(output).resolve()
            if path.suffix != ".json" or not path.is_relative_to((ROOT / "runtime").resolve()) or path.exists():
                raise RuntimeError("example_output_must_be_a_new_runtime_json_file")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as stream:
                stream.write(request.model_dump_json(indent=2) + "\n")
            print(json.dumps({"plan_file": str(path), "plan_id": str(request.plan.plan_id), "plan_hash": request.plan.plan_hash}))
            return
        if operation == "broker-journal":
            if not run_id and plan_file:
                request = load(plan_file)
                safe_input(source, request)
                run_id = execution_id(request)
            if not run_id:
                raise RuntimeError("--run-id or --plan-file is required")
            store = BrokerStore(source)
            run = store.run(str(UUID(run_id)))
            if run is None:
                raise RuntimeError("broker_run_not_found")
            row = store.connection.execute("SELECT record FROM broker_plans WHERE plan_id=? AND revision=?",
                                           (run["plan_id"], run["plan_revision"])).fetchone()
            result = {"run": run, "plan": json.loads(row[0]), "journal": store.journal(str(UUID(run_id)))}
        elif operation == "verify-broker":
            from broker_smoke import verify
            verify(source)
            return
        else:
            if not plan_file:
                raise RuntimeError("--plan-file is required")
            request = load(plan_file)
            result = validate(source, request, environment) if operation == "broker-validate" else execute(source, request, environment)
        print(json.dumps(result, indent=2))
