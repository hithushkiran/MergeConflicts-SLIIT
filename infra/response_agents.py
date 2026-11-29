"""Block 14 offline-only one-attempt planner/verifier command."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from uuid import uuid4, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "project"))
sys.path.insert(0, str(ROOT / "infra"))
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.investigation.projection import assemble
from carecontinuity.investigation.runner import investigate
from carecontinuity.investigation.offline import OfflineInvestigators
from carecontinuity.investigation.store import Store
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.planning.runtime import findings_context, plan_once, verify_once
from carecontinuity.planning.offline import OfflineResponseAgents, OfflineCandidate


async def run(case_file):
    source = SharedCase.model_validate_json(case_file.read_text(encoding="utf-8"))
    shared = assemble(source.case.model_copy(update={"case_id": uuid4()}), source.source_revision, source.captured_at,
                      [item.fact for item in source.evidence], evidence_revision=source.evidence_revision)
    limits = Limits(model_calls=10, tool_calls=4, case_timeout_seconds=180)
    store = Store(ROOT / "runtime/planning/offline.sqlite3")
    investigators = await investigate(OfflineInvestigators(), store, shared, limits, "offline")
    context = findings_context(shared, investigators, uuid5(shared.case.case_id, "offline-candidate-snapshot"))
    adapter = OfflineResponseAgents()
    proposal = await plan_once(adapter, store, shared, limits, context)
    result = await verify_once(adapter, store, shared, limits, proposal, OfflineCandidate(context))
    return {"mode": "offline-simulation", "block13_live": "pending", "case_id": str(shared.case.case_id),
            "status": result.status, "attempts": 1, "result": result.model_dump(mode="json"), "telemetry": store.report(shared.case.case_id)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("offline",), required=True)
    parser.add_argument("--case-file", type=Path, default=ROOT / "data/investigation/case.json")
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args.case_file))
    except ModelFault as error:
        result = {"mode": "offline-simulation", "status": "failed", "error": str(error).split(":")[0]}
    except Exception:
        result = {"mode": "offline-simulation", "status": "failed", "error": "invalid_or_unavailable_offline_case"}
    directory = ROOT / "runtime/planning"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "latest-offline.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
