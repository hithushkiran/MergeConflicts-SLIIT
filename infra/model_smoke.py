"""Opt-in provider smoke; default execution never makes a provider call."""

import argparse
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "project"))
from carecontinuity.models.config import Limits, load_settings
from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.gemini import Gemini
from carecontinuity.models.ledger import Ledger
from carecontinuity.models.offline import Offline
from carecontinuity.models.runtime import Runtime
from carecontinuity.models.synthetic import smoke_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("offline", "live"), required=True)
    parser.add_argument("--allow-provider-call", action="store_true")
    parser.add_argument("--config", type=Path, default=ROOT / "runtime/config/model.json")
    args = parser.parse_args()
    context = ledger = None
    try:
        if args.mode == "live":
            if not args.allow_provider_call:
                raise ModelFault("live_mode_requires_explicit_--allow-provider-call")
            settings = load_settings(args.config)
            adapter, limits = Gemini(settings), settings.limits
        else:
            adapter, limits = Offline(), Limits()
        database = ROOT / "runtime/models/application.sqlite3"
        context, registry = smoke_case(database)
        ledger = Ledger(database)
        runtime = Runtime(adapter, registry, context, ledger, limits)
        result = asyncio.run(runtime.round_trip())
        report = {"mode": args.mode, "status": "passed", "result": result.model_dump(mode="json"), "telemetry": ledger.report(context.case_id)}
    except ModelFault as error:
        report = {"mode": args.mode, "status": "failed", "error": str(error)}
        if ledger and context:
            report["telemetry"] = ledger.report(context.case_id)
    directory = ROOT / "runtime/models"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (args.mode + "-smoke.json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
