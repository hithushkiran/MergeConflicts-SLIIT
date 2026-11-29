"""One sequential investigator pair over an explicit, frozen synthetic development case."""

import argparse
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "project"))
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.investigation.offline import OfflineInvestigators
from carecontinuity.investigation.runner import investigate
from carecontinuity.investigation.store import Store
from carecontinuity.investigation.diagnostic import DiagnosticStore
from carecontinuity.models.config import Limits, load_settings
from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.gemini import Gemini


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("offline", "live"), required=True)
    parser.add_argument("--case-file", type=Path, required=True)
    parser.add_argument("--allow-provider-call", action="store_true")
    parser.add_argument("--risk-diagnostics", action="store_true",
                        help="Persist safe provider-output and typed workflow-risk rejection details; never raw output.")
    parser.add_argument("--test-workflow-final-output-tokens", type=int, choices=(6144,),
                        help="Test-only cap override for the workflow final response; default remains 4096.")
    parser.add_argument("--workflow-only-from-run", help="Opt-in diagnostic: revalidate this stored run's security finding for the exact case; preserve its budget.")
    parser.add_argument("--diagnostic-attempt", help="Explicit single-use workflow diagnostic budget UUID: two model calls/one read; source history preserved.")
    parser.add_argument("--config", type=Path, default=ROOT / "runtime/config/investigation-model.json")
    args = parser.parse_args()
    try:
        if args.mode == "live" and not args.allow_provider_call:
            raise ModelFault("live_mode_requires_explicit_--allow-provider-call")
        if args.diagnostic_attempt and (not args.workflow_only_from_run or not args.risk_diagnostics
                                       or args.test_workflow_final_output_tokens != 6144):
            raise ModelFault("diagnostic_requires_source_diagnostics_and_6144_override")
        try:
            if args.case_file.stat().st_size > 128 * 1024:
                raise ValueError()
            shared = SharedCase.model_validate_json(args.case_file.read_text(encoding="utf-8"))
        except Exception:
            raise ModelFault("invalid_or_unavailable_shared_case_file") from None
        if args.mode == "live":
            settings = load_settings(args.config)
            if settings.limits.model_calls < 4 or settings.limits.tool_calls < 2:
                raise ModelFault("investigator_pair_requires_budget_for_four_model_and_two_tool_attempts")
            adapter, limits = Gemini(settings, diagnostics=args.risk_diagnostics), settings.limits
        else:
            adapter = OfflineInvestigators()
            limits = Limits(model_calls=4, tool_calls=2, case_timeout_seconds=180)
        path = ROOT / "runtime/investigations" / (args.mode + ".sqlite3")
        if args.diagnostic_attempt:
            limits = limits.model_copy(update={"model_calls": 2, "tool_calls": 1})
            store = DiagnosticStore(path, args.diagnostic_attempt, shared, args.workflow_only_from_run,
                                    adapter.model_id, args.mode, limits)
        else:
            store = Store(path)
        report = asyncio.run(investigate(adapter, store, shared, limits, args.mode, risk_diagnostics=args.risk_diagnostics,
            test_workflow_final_output_tokens=args.test_workflow_final_output_tokens,
            workflow_only_from_run=args.workflow_only_from_run))
    except ModelFault as error:
        report = {"status": "failed", "mode": args.mode, "error": str(error)}
    directory = ROOT / "runtime/investigations"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ("latest-" + args.mode + ".json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
