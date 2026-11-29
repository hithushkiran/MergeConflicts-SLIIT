"""Offline models against the real isolated candidate; never calls Gemini/demo execution."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "project"))
from carecontinuity.investigation.projection import project_public
from carecontinuity.investigation.offline import OfflineInvestigators
from carecontinuity.investigation.runner import investigate
from carecontinuity.investigation.store import Store
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.planning.runtime import findings_context, plan_once, verify_once
from carecontinuity.planning.offline import OfflineResponseAgents, StackCandidate


async def check():
    try:
        result = subprocess.run(["docker", "compose", "ps", "--format", "json"], cwd=ROOT,
                                capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "pending", "reason": "docker_runtime_unavailable", "checks_ran": []}
    if result.returncode:
        return {"status": "pending", "reason": "docker_engine_unavailable", "checks_ran": []}
    if not result.stdout.strip():
        return {"status": "pending", "reason": "compose_stack_not_running", "checks_ran": []}
    from scenario_controller import Controller, operator_lock
    from snapshot_controller import capture
    with operator_lock(), Controller("demo") as source:
        status = source.status()
        if status["phase"] != "loaded":
            return {"status": "pending", "reason": "loaded_synthetic_scenario_required", "checks_ran": []}
        case = source.get_case(status["case_id"])
        public = source.evidence()
        if public["order"]["pending_result"] is None:
            return {"status": "pending", "reason": "pending_synthetic_order_required", "checks_ran": []}
        shared = project_public(case, public, [{"kind": "priority", "pathway": "CC-SYNTH-HGB", "required_operation": "POST lab.process"}])
        snapshot = capture(source, status["revision"])
        store = Store(ROOT / "runtime/orchestration/candidate-check.sqlite3")
        limits = Limits(model_calls=10, tool_calls=4, request_timeout_seconds=30, tool_timeout_seconds=600, case_timeout_seconds=600)
        findings = await investigate(OfflineInvestigators(), store, shared, limits, "offline")
        context = findings_context(shared, findings, snapshot.manifest.snapshot_id)
        adapter = OfflineResponseAgents()
        proposal = await plan_once(adapter, store, shared, limits, context)
        attempt = await verify_once(adapter, store, shared, limits, proposal,
                                    StackCandidate(source_factory=lambda: Controller("demo")))
        return {"status": attempt.status, "case_id": str(case.case_id), "mode": "offline-models-real-candidate",
                "checks_ran": [name for name, check in attempt.measurement.checks.items() if check.status != "unchecked"],
                "checks": {name: check.model_dump(mode="json") for name, check in attempt.measurement.checks.items()},
                "plan_hash": proposal.manual.plan.plan_hash, "evaluation_id": str(attempt.measurement.evaluation_id)}


if __name__ == "__main__":
    try:
        report = asyncio.run(check())
    except ModelFault as error:
        report = {"status": "failed", "reason": str(error).split(":")[0], "checks_ran": [], "check_completion": "unknown_after_failure"}
    except FileNotFoundError:
        report = {"status": "pending", "reason": "local_operator_configuration_or_runtime_file_missing", "checks_ran": []}
    except Exception:
        report = {"status": "failed", "reason": "candidate_integration_unavailable", "checks_ran": [], "check_completion": "unknown_after_failure"}
    report["block13_live"] = "pending"
    directory = ROOT / "runtime/orchestration"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "candidate-check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["status"] == "passed" else 2 if report["status"] == "pending" else 1)
