"""Offline-only persistent graph CLI. Operator simulation is explicit and separate."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from uuid import UUID,uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"project"))
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.investigation.projection import assemble
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.orchestration.storage import FlowStore
from carecontinuity.orchestration.graph import Coordinator
from carecontinuity.orchestration.effects import OfflineEffects


async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("start","resume","status","offline-decide","cancel"))
    parser.add_argument("--run-id")
    parser.add_argument("--approval-id")
    parser.add_argument("--decision",choices=("approved","rejected"))
    parser.add_argument("--operator-offline",action="store_true",help="Explicit trusted operator simulation; never real demo authority.")
    parser.add_argument("--fixture",choices=("normal","needs_revision","always_fail","unavailable","post_failure"),default="normal")
    parser.add_argument("--case-file",type=Path,default=ROOT/"data/investigation/case.json")
    args=parser.parse_args()
    folder=ROOT/"runtime/orchestration"
    store=FlowStore(folder/"application.sqlite3")
    if args.operation=="start":
        source=SharedCase.model_validate_json(args.case_file.read_text(encoding="utf-8"))
        case=source.case.model_copy(update={"case_id":uuid4()})
        shared=assemble(case,source.source_revision,source.captured_at,[item.fact for item in source.evidence])
        record=store.create(shared,args.run_id or uuid4(),Limits(model_calls=13,tool_calls=5,case_timeout_seconds=180),args.fixture)
    else:
        if not args.run_id:
            raise ModelFault("run_id_required")
        record=store.run(args.run_id)
    coordinator=Coordinator(store,record["run_id"],folder/"checkpoints.sqlite3")
    if args.operation=="cancel":
        store.cancel(UUID(record["case_id"]))
        result={"status":"cancelled"}
    elif args.operation=="offline-decide":
        # Reading current checkpoints never resumes or approves the graph.
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
        async with AsyncSqliteSaver.from_conn_string(str(coordinator.path)) as saver:
            graph=coordinator.build(saver)
            state=(await graph.aget_state(coordinator.config)).values
        result=OfflineEffects(store).decide(record["run_id"],state["review"]["review_id"],args.decision,authenticated=args.operator_offline)
    elif args.operation=="status":
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
        async with AsyncSqliteSaver.from_conn_string(str(coordinator.path)) as saver:
            state=(await coordinator.build(saver).aget_state(coordinator.config)).values
        result={"status":state.get("status","not_started"),"plan_attempt":state.get("plan_attempt",0),"review_id":state.get("review",{}).get("review_id")}
    else:
        if args.operation=="resume" and not args.approval_id:
            raise ModelFault("approval_id_required")
        state=await coordinator.invoke(resume={"approval_id":args.approval_id} if args.operation=="resume" else None)
        result={"status":state.get("status"),"plan_attempt":state.get("plan_attempt"),"review_id":state.get("review",{}).get("review_id"),
                "post_checks":state.get("post_checks"),"error":state.get("error"),"paused":bool(state.get("__interrupt__"))}
    report={"mode":"offline-simulation","block13_live":"pending",**record,**result,"telemetry":store.report(UUID(record["case_id"]))}
    (folder/"latest-graph.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    try:
        asyncio.run(main())
    except ModelFault as error:
        raise SystemExit(str(error).split(":")[0]) from None
    except Exception:
        raise SystemExit("offline_graph_operation_unavailable") from None
