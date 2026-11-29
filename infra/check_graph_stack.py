"""Focused offline-model graph check against the real local stack.

Prepare pauses at real operator approval; resume needs an existing approval ID.
This command never approves a plan or calls Gemini.
"""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from uuid import UUID, uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"project"))
from scenario_controller import Controller,operator_lock
from snapshot_controller import capture
from graph_stack import StackEffects
from carecontinuity.investigation.projection import project_public
from carecontinuity.orchestration.storage import FlowStore
from carecontinuity.orchestration.graph import Coordinator
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.planning.offline import StackCandidate


async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("prepare","resume"))
    parser.add_argument("--run-id")
    parser.add_argument("--approval-id")
    args=parser.parse_args()
    folder=ROOT/"runtime/orchestration"
    store=FlowStore(folder/"stack-graph.sqlite3")
    with operator_lock(),Controller("demo") as source:
        if args.operation=="prepare":
            status=source.status()
            if status["phase"]!="loaded": raise ModelFault("loaded_synthetic_scenario_required")
            public=source.evidence()
            if public["order"]["pending_result"] is None: raise ModelFault("pending_synthetic_order_required")
            shared=project_public(source.get_case(status["case_id"]),public,
                [{"kind":"priority","pathway":"CC-SYNTH-HGB","required_operation":"POST lab.process"}])
            file=capture(source,status["revision"])
            record=store.create(shared,args.run_id or uuid4(),Limits(model_calls=13,tool_calls=5,
                request_timeout_seconds=30,tool_timeout_seconds=600,case_timeout_seconds=600),snapshot_id=file.manifest.snapshot_id,backend="real-stack")
        else:
            if not args.run_id or not args.approval_id: raise ModelFault("run_and_stored_approval_id_required")
            record=store.run(args.run_id)
        coordinator=Coordinator(store,record["run_id"],folder/"stack-checkpoints.sqlite3",effects=StackEffects(source,
            before_action=lambda:store.remaining_for_run(record["run_id"])),
            candidate_factory=lambda state: StackCandidate(source_factory=lambda:Controller("demo")))
        state=await coordinator.invoke(resume={"approval_id":args.approval_id} if args.operation=="resume" else None)
        measurement=state.get("attempt",{}).get("measurement",{})
        report={"mode":"offline-models-real-stack","run_id":record["run_id"],"case_id":record["case_id"],
            "status":state["status"],"error":state.get("error"),"approval_error":state.get("approval_error"),
            "review_id":state.get("review",{}).get("review_id"),"review":state.get("review"),"plan_hash":state.get("proposal",{}).get("manual",{}).get("plan",{}).get("plan_hash"),
            "candidate_evaluation_id":measurement.get("evaluation_id"),"candidate_checks":measurement.get("checks",{}),
            "execution":state.get("execution"),"post_checks":state.get("post_checks"),"telemetry":store.report(UUID(record["case_id"])),"block13_live":"pending"}
        (folder/"latest-stack-graph.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(json.dumps({k:report[k] for k in ("mode","run_id","case_id","status","error","approval_error","review_id","plan_hash","candidate_evaluation_id","block13_live")},indent=2))
        return 0 if state["status"] in {"succeeded","awaiting_approval"} else 1


if __name__=="__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except ModelFault as error:
        raise SystemExit(str(error).split(":")[0]) from None
