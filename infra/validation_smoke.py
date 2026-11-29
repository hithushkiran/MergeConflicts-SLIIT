"""Focused Block 10 cases and one reuse of the existing backend integration checks."""

from copy import deepcopy
import json
import subprocess
import sys

from validation import (ROOT, Controller, registry, capture, prepare, make_manual, test, cleanup, certifiable, Check)
from snapshot_controller import read_snapshot
from scenario_controller import BASELINE
from carecontinuity.scenarios.snapshot_contract import digest


def verify(source):
    if source.status()["phase"] != "loaded":
        raise RuntimeError("load_a_demo_scenario_before_verification_no_demo_setup_is_performed")
    file = capture(source, source.status()["revision"])
    before = source.snapshot("demo")
    report = {"snapshot_id": str(file.manifest.snapshot_id), "snapshot_hash": file.sha256, "checks": [], "evaluations": {}}
    directory = ROOT / "runtime/validation"
    directory.mkdir(parents=True, exist_ok=True)
    def passed(label):
        report["checks"].append(label)
        print("PASS: " + label, flush=True)
    compliant = make_manual(source, file, "recovery")
    (directory / "manual-recovery.json").write_text(compliant.model_dump_json(indent=2) + "\n", encoding="utf-8")
    good = test(source, compliant.model_dump(mode="json"))
    report["evaluations"]["compliant"] = good["evaluation_id"]
    if good["status"] != "passed" or not good["certificate"]:
        raise RuntimeError("compliant_plan_failed; inspect runtime/validation/" + good["evaluation_id"] + ".json")
    assert good["categories"] == {"containment": "passed", "continuity": "passed", "integrity": "passed"}
    assert good["certificate"]["plan_hash"] == compliant.plan.plan_hash
    assert good["certificate"]["broker_plan_hash"] == good["bound_plan"]["plan"]["plan_hash"]
    assert good["certificate"]["evaluated_candidate_revision"] == good["evaluated_candidate_revision"]
    passed("compliant plan passes all mandatory groups with a snapshot/plan/policy/candidate-bound certificate")
    assert source.snapshot("demo") == before
    passed("new authorized candidate order, exact FHIR/API result, duplicate and stale checks leave demo unchanged")

    blocked_manual = make_manual(source, file, "containment-only")
    (directory / "manual-containment-only.json").write_text(blocked_manual.model_dump_json(indent=2) + "\n", encoding="utf-8")
    blocked = test(source, blocked_manual.model_dump(mode="json"))
    report["evaluations"]["blocked_workflow"] = blocked["evaluation_id"]
    assert blocked["categories"]["containment"] == "passed" and blocked["categories"]["continuity"] == "failed"
    assert blocked["status"] == "failed" and blocked["certificate"] is None and blocked["lab_pathway_required"]
    passed("containment-only plan fails the mandatory lab pathway despite successful containment")

    wrong = test(source, compliant.model_dump(mode="json"), _fixture="incorrect_result")
    report["evaluations"]["incorrect_result"] = wrong["evaluation_id"]
    assert wrong["categories"]["containment"] == wrong["categories"]["continuity"] == "passed"
    assert wrong["checks"]["integrity.newer_result"]["status"] == "failed" and wrong["categories"]["integrity"] == "failed"
    assert wrong["certificate"] is None and wrong["evidence"]["submission"]["readiness"]["status"] == 200
    passed("persisted synthetic wrong value/unit blocks certification even with healthy services and initial continuity")

    excessive = deepcopy(compliant.model_dump(mode="json"))
    excessive["actions"][2]["arguments"]["path"] = "/fhir/*"
    bad = test(source, excessive)
    report["evaluations"]["excessive_scope"] = bad["evaluation_id"]
    assert bad["certificate"] is None and bad["status"] == "failed" and "broker" not in bad
    passed("excessive route scope is rejected before broker execution and produces no certificate")
    checks = {name: Check(**value) for name, value in good["checks"].items()}
    assert certifiable(checks)
    missing = dict(checks); missing.pop("integrity.stale")
    assert not certifiable(missing)
    for status in ("failed", "unchecked", "inconclusive"):
        changed = dict(checks); changed["integrity.stale"] = Check(status=status)
        assert not certifiable(changed)
    passed("omitted, failed, unchecked and inconclusive mandatory checks cannot be certified")
    assert source.snapshot("demo") == before
    report["demo_unchanged"] = True
    assert source._connection.execute("SELECT count(*) FROM validation_certificates WHERE evaluation_id IN (?,?,?,?)",
                                     tuple(report["evaluations"].values())).fetchone()[0] == 1
    report["certificates_issued"] = 1
    cleanup(source)
    report["final_preparation"] = prepare(source, str(file.manifest.snapshot_id))
    (directory / "block10-focused.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(report['checks'])} focused checks; runtime/validation/block10-focused.json", flush=True)


def integration_suite(source):
    """One suite invocation, only candidate writes and one targeted service restart."""
    import stack
    registry(source)
    focused = json.loads((ROOT / "runtime/validation/block10-focused.json").read_text(encoding="utf-8"))
    file = read_snapshot(focused["snapshot_id"])
    before = source.snapshot("demo")
    cleanup(source)
    prepare(source, str(file.manifest.snapshot_id))
    with Controller("candidate") as candidate:
        candidate.set_policy(BASELINE)
    result = subprocess.run([sys.executable, str(ROOT / "project/smoke_repository.py")], cwd=ROOT, text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError("repository_integration_failed")
    print(result.stdout.strip(), flush=True)
    stack.verify_auth()
    stack.fhir_fixture("verify", "candidate")
    stack.verify_workflow("candidate", existing_stack=True)
    assert source.snapshot("demo") == before
    final = prepare(source, str(file.manifest.snapshot_id))
    report = {"repository_output": result.stdout, "authorization": "passed", "fhir": "passed", "workflow": "passed",
              "demo_unchanged": True, "final_preparation": final,
              "lifecycle": "reused images; no stack up; one existing candidate-integration restart"}
    (ROOT / "runtime/validation/block10-integration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: backend integration suite once; repository, authorization, FHIR, workflow and demo isolation", flush=True)
