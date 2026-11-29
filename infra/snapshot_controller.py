"""Block 08 operator-only capture and repeatable candidate preparation."""

import json
from pathlib import Path
import subprocess
from uuid import UUID, uuid4

from pydantic import ValidationError

from scenario_controller import Controller, operator_lock, ROOT, COMPOSE, BASELINE
from carecontinuity.hospital.contracts import timestamp
from carecontinuity.scenarios.snapshot_contract import Snapshot, SnapshotFile, digest


def remote(controller: Controller, role: str, action: str, **arguments) -> dict:
    service = "control" if role == "control" else f"{controller.env}-{role}"
    data = {"action": action, "environment": controller.env, **arguments}
    if role == "gateway":
        data["administrator"] = controller.master["environments"][controller.env]["administrator"]
    interpreter = ["python", "-c", (ROOT / "project/carecontinuity/scenarios/snapshot_runtime.py").read_text(encoding="utf-8")] if action == "business-prepare" else ["python", "-m", "carecontinuity.scenarios.snapshot_runtime"]
    result = subprocess.run([*COMPOSE, "exec", "-T", service, *interpreter],
                            cwd=ROOT, input=json.dumps(data), text=True, capture_output=True, timeout=180)
    if result.returncode:
        raise RuntimeError(f"snapshot_{action}_rejected: incomplete state, ownership conflict, or unavailable service")
    return json.loads(result.stdout)


def collect(controller: Controller, reference: Snapshot | None = None) -> dict:
    session = controller.session()
    if reference is None:
        if not session or session["phase"] != "loaded" or "workload" not in session:
            raise RuntimeError("snapshot_requires_a_complete_loaded_scenario")
        owner, key, order_id = session["case_id"], session["key"], session["order_id"]
        workload = dict(session["workload"])
    else:
        owner, key, order_id = str(reference.source_case_id), str(reference.order.idempotency_key), reference.order.order_id
        workload = reference.workload.model_dump(mode="json")
    arguments = {"owner": owner, "key": key, "order_id": order_id}
    integration = remote(controller, "integration", "business-read", **arguments)
    lab = remote(controller, "lab", "business-read", **arguments)
    order = integration["order"]
    if order is None or integration["outbox"] or lab["order"] is not None:
        raise RuntimeError("snapshot_incomplete_business_state")
    resources = remote(controller, "control", "fhir-read", order=order, credential=controller.credential("verification"))
    inventory = remote(controller, "gateway", "inventory")
    if sorted(inventory["identity_permissions"]) != inventory["aliases"]:
        raise RuntimeError("snapshot_incomplete_identity_inventory")
    health = controller.request("verification", "/health")
    availability = {"physical_status": health["status"],
                    "targets": {role: {k: v for k, v in target.items() if k in {"status", "fhirVersion"}}
                                for role, target in health["body"].get("targets", {}).items()},
                    "identity_status": {alias: controller.request(alias, "/integration/health")["status"]
                                        for alias in ("workstation", "integration_alt")}}
    workload["processing_requests"] = order["attempts"]
    workload["message_sequence"] = max(1, order["requested_sequence"])
    return {"order": order, "outbox": lab["outbox"], "resources": resources,
            "identity_permissions": inventory["identity_permissions"], "availability": availability,
            "faults": json.loads(controller.policy_path.read_text(encoding="utf-8")),
            "legacy_faults": json.loads((controller.policy_path.parent / "policy.json").read_text(encoding="utf-8")),
            "workload": workload}


def business(manifest: Snapshot) -> dict:
    return {key: value for key, value in manifest.model_dump(mode="json").items() if key in
            {"order", "outbox", "resources", "identity_permissions", "availability", "faults", "legacy_faults", "workload"}}


def snapshot_path(identifier: str) -> Path:
    return ROOT / "runtime/snapshots" / (str(UUID(identifier)) + ".json")


def read_snapshot(identifier: str) -> SnapshotFile:
    try:
        result = SnapshotFile.model_validate_json(snapshot_path(identifier).read_text(encoding="utf-8"))
        if str(result.manifest.snapshot_id) != str(UUID(identifier)):
            raise ValueError()
        return result
    except (OSError, ValueError):
        raise RuntimeError("snapshot_incomplete_or_hash_mismatch") from None


def capture(controller: Controller, expected_revision: int | None) -> SnapshotFile:
    if controller.env != "demo" or expected_revision is None:
        raise RuntimeError("capture_requires_demo_and_expected_revision")
    with controller.mutation_guard() as runtime_revision:
        status = controller.status()
        if status["revision"] != expected_revision:
            raise RuntimeError("snapshot_source_revision_conflict")
        state = collect(controller)
        try:
            manifest = Snapshot(schema_version=1, snapshot_id=uuid4(), source_environment="demo",
                source_case_id=status["case_id"], source_revision=status["revision"], runtime_revision=runtime_revision,
                captured_at=timestamp(), **state)
        except ValidationError:
            raise RuntimeError("snapshot_incomplete_state") from None
        if collect(controller) != state or controller.status()["revision"] != expected_revision:
            raise RuntimeError("snapshot_concurrent_source_change")
        file = SnapshotFile(manifest=manifest, sha256=digest(manifest.model_dump(mode="json")))
        controller.check_projection(file.model_dump(mode="json"))
        controller.ensure_guard()
        path = snapshot_path(str(manifest.snapshot_id))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(file.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return file


def freshness(source: Controller, file: SnapshotFile, runtime_revision: int) -> None:
    manifest = file.manifest
    status = source.status()
    if (status["phase"] != "loaded" or status["case_id"] != str(manifest.source_case_id)
            or status["revision"] != manifest.source_revision or runtime_revision != manifest.runtime_revision):
        raise RuntimeError("snapshot_stale_source_revision")
    if collect(source) != business(manifest):
        raise RuntimeError("snapshot_stale_source_state")


def preparation(controller: Controller) -> dict | None:
    with controller._transaction():
        controller._connection.execute("CREATE TABLE IF NOT EXISTS candidate_preparations (environment TEXT PRIMARY KEY, record TEXT NOT NULL)")
    row = controller._connection.execute("SELECT record FROM candidate_preparations WHERE environment=?", (controller.env,)).fetchone()
    return json.loads(row[0]) if row else None


def save_preparation(controller: Controller, record: dict) -> None:
    with controller._transaction():
        controller._connection.execute("INSERT INTO candidate_preparations VALUES (?,?) ON CONFLICT(environment) "
                                     "DO UPDATE SET record=excluded.record", (controller.env, json.dumps(record)))


def prepare(source: Controller, identifier: str) -> dict:
    file = read_snapshot(identifier)
    source.check_projection(file.model_dump(mode="json"))
    with source.mutation_guard() as runtime_revision:
        freshness(source, file, runtime_revision)
        with Controller("candidate") as candidate, candidate.mutation_guard(advance=True) as candidate_revision:
            existing = preparation(candidate)
            if existing and existing["phase"] == "preparing" and existing["snapshot_id"] != identifier:
                raise RuntimeError("candidate_incomplete_preparation_retry_same_snapshot")
            previous = (existing.get("previous") or existing["manifest"]) if existing else None
            manifest = file.manifest.model_dump(mode="json")
            record = {"snapshot_id": identifier, "snapshot_hash": file.sha256, "manifest": manifest,
                      "previous": previous, "phase": "preparing", "ready": False, "preparation_id": str(uuid4())}
            save_preparation(candidate, record)  # Persist the cleanup scope before any write.
            arguments = {"manifest": manifest, "previous": previous, "correlation_id": str(uuid4())}
            remote(candidate, "gateway", "fhir-prepare", **arguments)
            for role in ("integration", "lab"):
                remote(candidate, role, "business-prepare", **arguments)
            candidate.set_policy(manifest["faults"])
            broker_path = candidate.policy_path.parent / "broker.json"
            broker_temporary = broker_path.with_suffix(".tmp")
            broker_temporary.write_text(json.dumps({"schema_version": 1, "route_scopes": []}) + "\n", encoding="utf-8")
            broker_temporary.replace(broker_path)
            legacy_path = candidate.policy_path.parent / "policy.json"
            temporary = legacy_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(manifest["legacy_faults"]) + "\n", encoding="utf-8")
            temporary.replace(legacy_path)
            actual = collect(candidate, file.manifest)
            if actual != business(file.manifest):
                raise RuntimeError("candidate_baseline_mismatch_not_ready")
            source.ensure_guard()
            candidate.ensure_guard()
            candidate.advance(None, "Candidate snapshot baseline prepared")
            record.update(phase="prepared", ready=True, previous=None, candidate_runtime_revision=candidate_revision,
                          candidate_state_hash=digest(actual), prepared_at=timestamp())
            save_preparation(candidate, record)
            return {key: record[key] for key in ("snapshot_id", "snapshot_hash", "preparation_id", "phase", "ready", "candidate_runtime_revision", "candidate_state_hash")}


def status(source: Controller, identifier: str) -> dict:
    file = read_snapshot(identifier)
    with source.mutation_guard() as current:
        freshness(source, file, current)
        with Controller("candidate") as candidate, candidate.mutation_guard() as candidate_revision:
            record = preparation(candidate)
            ready = bool(record and record["ready"] and record["phase"] == "prepared" and
                         record["snapshot_id"] == identifier and record["candidate_runtime_revision"] == candidate_revision and
                         collect(candidate, file.manifest) == business(file.manifest))
            return {"snapshot_id": identifier, "ready": ready, "source_revision": file.manifest.source_revision,
                    "runtime_revision": current, "candidate_runtime_revision": candidate_revision}


def verify(source: Controller) -> dict:
    if source.status()["phase"] in {"idle", "reset"}:
        source.load("dev02")
    file = capture(source, source.status()["revision"])
    assert file.manifest.order.pending_result and file.manifest.outbox[0].status == "pending"
    identifier = str(file.manifest.snapshot_id)
    report = {"checks": [], "initial_snapshot_id": identifier, "source_order": file.manifest.order.model_dump(mode="json"),
              "pending_message": file.manifest.outbox[0].model_dump(mode="json")}
    def passed(label):
        report["checks"].append(label)
        print("PASS: " + label, flush=True)
    baseline = business(file.manifest)
    demo_before = source.snapshot("demo")
    report["demo_before"] = demo_before
    prepared = prepare(source, identifier)
    assert prepared["ready"] and status(source, identifier)["ready"]
    passed("pending order, retained message and sequences survive demo-to-candidate preparation")
    with Controller("candidate") as candidate:
        order_id = file.manifest.order.order_id
        outcome = candidate.request("integration", f"/integration/orders/{order_id}/process", {"message_sequence": 1})
        assert outcome["status"] == 200 and outcome["body"]["order"]["status"] == file.manifest.order.status
        assert outcome["body"]["order"]["last_error"] == file.manifest.order.last_error
        assert outcome["body"]["order"]["pending_result"] == file.manifest.order.pending_result.model_dump(mode="json")
        assert not status(source, identifier)["ready"]
        passed("candidate reproduces demo's denied-write behavior with its own credentials; mutation invalidates readiness")
        candidate.set_policy(BASELINE)  # Test-only local fault removal, no action broker.
        outcome = candidate.request("integration", f"/integration/orders/{order_id}/process", {"message_sequence": 1})
        assert outcome["status"] == 200 and outcome["body"]["order"]["status"] == "completed"
        result = outcome["body"]["order"]["accepted_result"]
        assert result == file.manifest.order.pending_result.model_dump(mode="json")
        portal = candidate.request("clinician", f"/integration/orders/{order_id}/report")
        assert portal["status"] == 200
        assert portal["body"]["observation"]["valueQuantity"]["value"] == result["value"]
        assert portal["body"]["observation"]["valueQuantity"]["unit"] == result["unit"]
        assert collect(source) == baseline
        assert source.snapshot("demo") == demo_before
        report["candidate_completed_readback"] = portal["body"]
        passed("copied pending delivery completes via real gateway HTTP and FHIR; demo remains unchanged")
    assert prepare(source, identifier)["ready"]
    with Controller("candidate") as candidate:
        assert collect(candidate, file.manifest) == baseline
    passed("repeat preparation restores exact pending order/outbox and removes candidate-only result records")

    def rejected(call, label):
        try:
            call()
        except RuntimeError as error:
            report.setdefault("rejections", []).append({"check": label, "reason": str(error)})
            passed(label)
        else:
            raise AssertionError("Expected rejection: " + label)
    rejected(lambda: capture(source, file.manifest.source_revision - 1), "stale expected capture revision rejected")
    invalid = file.model_dump(mode="json")
    invalid_id = str(uuid4())
    invalid["manifest"]["snapshot_id"] = invalid_id
    invalid["manifest"]["outbox"] = []
    invalid["sha256"] = digest(invalid["manifest"])
    snapshot_path(invalid_id).write_text(json.dumps(invalid), encoding="utf-8")
    rejected(lambda: prepare(source, invalid_id), "incomplete snapshot missing the pending delivery rejected")
    corrupted_id = str(uuid4())
    corrupted = file.model_dump(mode="json")
    corrupted["manifest"]["snapshot_id"] = corrupted_id
    snapshot_path(corrupted_id).write_text(json.dumps(corrupted), encoding="utf-8")
    rejected(lambda: prepare(source, corrupted_id), "snapshot hash mismatch rejected")
    with source.mutation_guard(), Controller("demo") as competing:
        rejected(lambda: capture(competing, competing.status()["revision"]), "conflicting capture rejected under exclusive guard")
        rejected(lambda: competing.reset(), "scenario reset rejected during capture guard")
        rejected(lambda: competing.set_policy(BASELINE), "policy mutation rejected during capture guard")
        blocked = competing.request("integration", f"/integration/orders/{file.manifest.order.order_id}/process", {"message_sequence": 1})
        assert blocked["status"] == 409
        passed("real workflow processing rejected HTTP 409 during capture guard")
    with source.mutation_guard(exclusive=False), Controller("demo") as competing:
        rejected(lambda: capture(competing, competing.status()["revision"]), "capture rejected while gateway mutation guard is active")
    assert collect(source) == baseline
    # Even a same-value supported policy write advances the runtime revision.
    source.set_policy(file.manifest.faults.model_dump(mode="json"))
    rejected(lambda: prepare(source, identifier), "stale snapshot rejected after source mutation revision advances")
    refreshed = capture(source, source.status()["revision"])
    report["final_preparation"] = prepare(source, str(refreshed.manifest.snapshot_id))
    report["final_snapshot_id"] = str(refreshed.manifest.snapshot_id)
    report["final_snapshot_hash"] = refreshed.sha256
    assert status(source, str(refreshed.manifest.snapshot_id))["ready"]
    assert source.snapshot("demo") == demo_before
    source.check_projection(refreshed.model_dump(mode="json"))
    report["source_revision"] = refreshed.manifest.source_revision
    report["runtime_revision"] = refreshed.manifest.runtime_revision
    passed("fresh capture is ready after re-preparation; snapshot excludes credentials and evaluator truth")
    (ROOT / "runtime/snapshots/block08-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(report['checks'])} snapshot checks; runtime/snapshots/block08-verification.json", flush=True)
    return report


def main(operation: str, environment: str, identifier: str | None, expected_revision: int | None) -> None:
    if environment != "demo":
        raise RuntimeError("snapshot_commands_require_demo_source")
    with operator_lock(), Controller("demo") as source:
        if operation == "snapshot-capture":
            file = capture(source, expected_revision)
            result = {"snapshot_id": str(file.manifest.snapshot_id), "sha256": file.sha256,
                      "source_revision": file.manifest.source_revision, "runtime_revision": file.manifest.runtime_revision,
                      "pending_deliveries": sum(entry.status == "pending" for entry in file.manifest.outbox)}
        elif operation == "verify-snapshot":
            verify(source)
            return
        elif identifier is None:
            raise RuntimeError("--snapshot-id is required")
        elif operation == "candidate-prepare":
            result = prepare(source, str(UUID(identifier)))
        else:
            result = status(source, str(UUID(identifier)))
        print(json.dumps(result, indent=2))
