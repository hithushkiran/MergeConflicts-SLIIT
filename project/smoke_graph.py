"""Block 15: actual SQLite checkpoints/ledgers, offline models and effect fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"infra"))
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.investigation.projection import assemble
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.orchestration.graph import Coordinator
from carecontinuity.orchestration.storage import FlowStore
from carecontinuity.orchestration.effects import OfflineEffects


class ProcessLoss(BaseException):
    pass


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root=ROOT/"runtime/orchestration"
        root.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(prefix="offline-check-",dir=root)
        self.folder=Path(self.temp.name).resolve()
        assert self.folder.is_relative_to(root.resolve())
        self.patches=[patch("socket.create_connection",side_effect=AssertionError("network_forbidden")),
            patch("urllib.request.OpenerDirector.open",side_effect=AssertionError("network_forbidden")),
            patch("carecontinuity.models.gemini.Gemini._post",side_effect=AssertionError("provider_forbidden")),
            patch("subprocess.run",side_effect=AssertionError("docker_forbidden"))]
        for item in self.patches: item.start()
        self.store=FlowStore(self.folder/"application.sqlite3")
        self.checkpoints=self.folder/"checkpoints.sqlite3"
        self.source=SharedCase.model_validate_json((ROOT/"data/investigation/case.json").read_text(encoding="utf-8"))

    def tearDown(self):
        for item in self.patches: item.stop()
        self.temp.cleanup()

    def create(self,fixture="normal",limits=None):
        shared=assemble(self.source.case.model_copy(update={"case_id":uuid4()}),self.source.source_revision,
                        self.source.captured_at,[item.fact for item in self.source.evidence])
        record=self.store.create(shared,uuid4(),limits or Limits(model_calls=13,tool_calls=5,case_timeout_seconds=180),fixture)
        return Coordinator(self.store,record["run_id"],self.checkpoints)

    def reopen(self,coordinator,**options):
        return Coordinator(FlowStore(self.store.path),coordinator.run_id,self.checkpoints,**options)

    def approve(self,state,status="approved"):
        return OfflineEffects(self.store).decide(state["run_id"],state["review"]["review_id"],status,authenticated=True)

    def effects_count(self,run_id):
        with self.store.connection() as db:
            return db.execute("SELECT revision FROM orchestration_world WHERE run_id=?",(run_id,)).fetchone()[0]

    async def test_approval_pause_restart_resume_and_duplicate(self):
        coordinator=self.create()
        paused=await coordinator.invoke()
        self.assertEqual(paused["status"],"awaiting_approval")
        self.assertIn("__interrupt__",paused)
        self.assertIn("security",paused);self.assertIn("workflow",paused)
        self.assertEqual(paused["plan_attempt"],1)
        self.assertEqual(self.effects_count(coordinator.run_id),0)
        counts=self.store.report(coordinator.shared.case.case_id)
        decision=self.approve(paused)
        final=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(final["status"],"succeeded")
        self.assertEqual(len(final["post_checks"]["checks"]),15)
        self.assertEqual(self.effects_count(coordinator.run_id),8)
        repeated=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(repeated["status"],"succeeded")
        self.assertEqual(self.effects_count(coordinator.run_id),8)
        self.assertEqual(self.store.report(coordinator.shared.case.case_id),counts)

    async def test_approval_wait_excluded_without_resetting_case_counts(self):
        coordinator=self.create(); state=await coordinator.invoke()
        counts=self.store.report(coordinator.shared.case.case_id)
        with self.store.connection() as db:
            deadline=db.execute("SELECT deadline FROM model_case_budgets WHERE case_id=?",(state["case_id"],)).fetchone()[0]
        decision=self.approve(state)
        with patch("carecontinuity.models.ledger.time.time",return_value=deadline+30):
            denied=await self.reopen(coordinator).invoke(resume={"approval_id":str(uuid4())})
            self.assertEqual(denied["status"],"awaiting_approval")
            self.assertEqual(self.effects_count(coordinator.run_id),0)
            final=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
            self.assertEqual(final["status"],"succeeded")
        self.assertEqual(self.store.report(coordinator.shared.case.case_id),counts)
        with self.store.connection() as db:
            self.assertEqual(db.execute("SELECT deadline FROM model_case_budgets WHERE case_id=?",(state["case_id"],)).fetchone()[0],deadline)
        phase=self.store.cached(coordinator.run_id,"execution_phase")
        with patch("carecontinuity.models.ledger.time.time",return_value=phase["deadline"]+1):
            with self.assertRaisesRegex(ModelFault,"execution_deadline_exhausted"):
                self.store.begin_execution(coordinator.run_id,decision["approval_id"])
        self.assertEqual(self.store.cached(coordinator.run_id,"execution_phase"),phase)

    async def test_resume_cannot_supply_approval_boolean_or_wrong_case(self):
        coordinator=self.create(); paused=await coordinator.invoke()
        denied=await self.reopen(coordinator).invoke(resume={"approved":True})
        self.assertEqual(denied["status"],"awaiting_approval")
        self.assertEqual(self.effects_count(coordinator.run_id),0)
        with self.assertRaisesRegex(ModelFault,"operator_authentication_required"):
            OfflineEffects(self.store).decide(coordinator.run_id,paused["review"]["review_id"],"approved")
        other=self.create(); other_state=await other.invoke(); other_decision=self.approve(other_state)
        denied=await self.reopen(coordinator).invoke(resume={"approval_id":other_decision["approval_id"]})
        self.assertEqual(denied["status"],"awaiting_approval")
        self.assertEqual(self.effects_count(coordinator.run_id),0)
        decision=self.approve(paused)
        final=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(final["status"],"succeeded")

    async def test_rejection_and_stale_approval_do_not_execute(self):
        coordinator=self.create(); state=await coordinator.invoke(); decision=self.approve(state,"rejected")
        result=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(result["status"],"rejected")
        self.assertEqual(self.effects_count(coordinator.run_id),0)
        coordinator=self.create(); state=await coordinator.invoke(); decision=self.approve(state)
        with self.store.connection() as db:
            db.execute("UPDATE orchestration_world SET revision=revision+1 WHERE run_id=?",(coordinator.run_id,))
        result=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(result["status"],"awaiting_approval")
        self.assertEqual(result["approval_error"],"approval_stale_state")
        self.assertEqual(self.effects_count(coordinator.run_id),1)
        modified=deepcopy(state);modified["proposal"]["manual"]["plan"]["plan_hash"]="0"*64
        with self.assertRaisesRegex(ModelFault,"approval_binding_mismatch"):
            OfflineEffects(self.store).authorize(modified,decision["approval_id"])

    async def test_revision_and_three_attempt_escalation(self):
        coordinator=self.create("needs_revision"); state=await coordinator.invoke()
        self.assertEqual(state["status"],"awaiting_approval")
        self.assertEqual(state["plan_attempt"],2)
        self.assertTrue(state["proposal"]["addressed_objections"])
        coordinator=self.create("always_fail"); state=await coordinator.invoke()
        self.assertEqual(state["status"],"escalated")
        self.assertEqual(state["plan_attempt"],3)
        self.assertEqual(self.store.report(coordinator.shared.case.case_id)["model_calls"],13)
        self.assertEqual(self.store.report(coordinator.shared.case.case_id)["tool_calls"],5)

    async def test_budget_cancellation_deadline_and_binding_survive_reopen(self):
        coordinator=self.create(limits=Limits(model_calls=6,tool_calls=3,case_timeout_seconds=180))
        state=await coordinator.invoke()
        self.assertEqual(state["status"],"budget_exhausted")
        self.assertEqual(state["error"],"model_budget_exhausted")
        counts=self.store.report(coordinator.shared.case.case_id)
        self.assertEqual((await self.reopen(coordinator).invoke())["status"],"budget_exhausted")
        self.assertEqual(self.store.report(coordinator.shared.case.case_id),counts)
        tool_limited=self.create(limits=Limits(model_calls=13,tool_calls=2,case_timeout_seconds=180))
        limited=await tool_limited.invoke()
        self.assertEqual(limited["status"],"budget_exhausted")
        self.assertEqual(limited["error"],"tool_budget_exhausted")
        self.assertEqual(self.store.report(tool_limited.shared.case.case_id)["tool_calls"],2)
        with self.assertRaisesRegex(ModelFault,"run_binding_conflict"):
            self.store.create(coordinator.shared,coordinator.run_id,Limits(model_calls=13,tool_calls=5))
        coordinator=self.create(); state=await coordinator.invoke()
        self.store.cancel(coordinator.shared.case.case_id)
        state=await self.reopen(coordinator).invoke(resume={"approval_id":str(uuid4())})
        self.assertEqual(state["status"],"cancelled")
        self.assertEqual(self.effects_count(coordinator.run_id),0)
        coordinator=self.create()
        with self.store.connection() as db:
            db.execute("UPDATE model_case_budgets SET deadline=0 WHERE case_id=?",(str(coordinator.shared.case.case_id),))
        state=await self.reopen(coordinator).invoke()
        self.assertEqual(state["status"],"budget_exhausted")
        self.assertEqual(state["error"],"case_deadline_exhausted")

    async def test_crash_after_commit_reconciles_without_repeating_effect(self):
        coordinator=self.create();state=await coordinator.invoke();decision=self.approve(state)
        def crash(): raise ProcessLoss("simulated process exit after broker receipt")
        with self.assertRaises(ProcessLoss):
            await self.reopen(coordinator,after_execution=crash).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(self.effects_count(coordinator.run_id),8)
        state=await self.reopen(coordinator).invoke()
        self.assertEqual(state["status"],"succeeded")
        self.assertEqual(self.effects_count(coordinator.run_id),8)
        with self.store.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM broker_journal").fetchone()[0],16)
            record=json.loads(db.execute("SELECT record FROM broker_runs WHERE run_id=?",(state["execution"]["broker_run_id"],)).fetchone()[0])
            self.assertEqual(record["status"],"succeeded")

    async def test_post_failure_escalates_with_restrictions_retained(self):
        coordinator=self.create("post_failure");state=await coordinator.invoke();decision=self.approve(state)
        state=await self.reopen(coordinator).invoke(resume={"approval_id":decision["approval_id"]})
        self.assertEqual(state["status"],"escalated")
        self.assertIn("integration",state["post_checks"]["restrictions_retained"])
        self.assertEqual(state["post_checks"]["checks"]["integrity.first_result"]["status"],"failed")

    async def test_stack_approval_bridge_reuses_authority_and_cached_receipt(self):
        import approval
        from graph_stack import StackEffects
        case_id=uuid4(); plan_hash="f"*64
        state={"case_id":str(case_id),"proposal":{"manual":{"plan":{"plan_hash":plan_hash}}},"review":{"review_id":"review-one"}}
        decision=SimpleNamespace(case_id=case_id,plan_hash=plan_hash,model_dump=lambda **kwargs:{"status":"approved"})
        ledger=SimpleNamespace(execution=lambda identifier:{"status":"succeeded"})
        source=SimpleNamespace(mutation_guard=lambda:nullcontext())
        effects=StackEffects(source)
        with patch.object(approval,"approved_context",return_value=(ledger,decision,{"review_id":"review-one"},None)), \
             patch.object(approval,"check_bindings") as binding, \
             patch.object(approval,"execute",return_value={"status":"succeeded","cached":True}) as execute:
            effects.authorize(state,"approval-one")
            self.assertTrue(effects.execute(state,"approval-one")["cached"])
            binding.assert_called_once()
            execute.assert_called_once_with(source,"approval-one")
            wrong=deepcopy(state);wrong["case_id"]=str(uuid4())
            with self.assertRaisesRegex(ModelFault,"approval_binding_mismatch"):
                effects.authorize(wrong,"approval-one")
        def exhausted(): raise ModelFault("execution_deadline_exhausted")
        import broker
        with patch.object(broker,"apply") as setter, patch.object(broker,"remote") as remote:
            with self.assertRaisesRegex(ModelFault,"execution_deadline_exhausted"):
                broker.execute_sequence(None,None,SimpleNamespace(actions=[object()]),None,
                    {"cursor":0,"run_id":"bounded"},None,None,0,_before_action=exhausted)
            setter.assert_not_called(); remote.assert_not_called()
        for code in ("server_side_approval_required","operator_rejected_execution"):
            with patch.object(approval,"approved_context",side_effect=RuntimeError(code)):
                with self.assertRaisesRegex(ModelFault,"^"+code+"$"):
                    effects.authorize(state,"approval-one")

    async def test_real_snapshot_reference_is_immutable(self):
        shared=assemble(self.source.case.model_copy(update={"case_id":uuid4()}),self.source.source_revision,
                        self.source.captured_at,[item.fact for item in self.source.evidence])
        identifier,snapshot=uuid4(),uuid4()
        limits=Limits(model_calls=13,tool_calls=5,case_timeout_seconds=180)
        self.store.create(shared,identifier,limits,snapshot_id=snapshot,backend="real-stack")
        coordinator=Coordinator(self.store,identifier,self.checkpoints)
        state=await coordinator.invoke()
        self.assertEqual(state["proposal"]["manual"]["snapshot_id"],str(snapshot))
        with self.assertRaisesRegex(ModelFault,"run_binding_conflict"):
            self.store.create(shared,identifier,limits,snapshot_id=uuid4(),backend="real-stack")


if __name__=="__main__":
    unittest.main(verbosity=2)
