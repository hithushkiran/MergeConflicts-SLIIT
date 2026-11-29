"""Block 14 offline role and deterministic-boundary checks. No network/Docker."""
import json
import threading
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infra"))
from carecontinuity.investigation.contracts import SharedCase
from carecontinuity.investigation.projection import assemble
from carecontinuity.investigation.runner import investigate
from carecontinuity.investigation.offline import OfflineInvestigators
from carecontinuity.investigation.store import Store
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault, ToolCall
from carecontinuity.models.gemini import Turn
from carecontinuity.models.tools import ToolContext
from carecontinuity.planning.runtime import findings_context, plan_once, verify_once, CandidateRegistry, NoTools, validate_proposal
from carecontinuity.planning.offline import OfflineResponseAgents, OfflineCandidate, StackCandidate, make_proposal
from carecontinuity.verification.contracts import MANDATORY
from carecontinuity.scenarios.snapshot_contract import digest


class Mutating(OfflineResponseAgents):
    def __init__(self, transform):
        self.transform = transform
    async def generate(self, payload, timeout):
        turn = await super().generate(payload, timeout)
        if turn.reply.text:
            request = json.loads(payload["input"][0]["content"][0]["text"])
            raw = json.loads(turn.reply.text)
            raw = self.transform(request["role"], raw)
            return Turn(turn.reply.model_copy(update={"text": raw if isinstance(raw, str) else json.dumps(raw)}), turn.steps)
        return turn


def rehash(raw):
    manual = deepcopy(raw["manual"])
    manual["plan"].pop("plan_hash")
    raw["manual"]["plan"]["plan_hash"] = digest(manual)
    return raw


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = ROOT / "runtime/planning"
        root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="offline-check-", dir=root)
        self.path = Path(self.temp.name).resolve()
        assert self.path.is_relative_to(root.resolve())
        self.patches = [patch("socket.create_connection", side_effect=AssertionError("network_forbidden")),
            patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("network_forbidden")),
            patch("carecontinuity.models.gemini.Gemini._post", side_effect=AssertionError("provider_forbidden")),
            patch("subprocess.run", side_effect=AssertionError("docker_or_process_forbidden"))]
        for item in self.patches:
            item.start()
        source = SharedCase.model_validate_json((ROOT / "data/investigation/case.json").read_text(encoding="utf-8"))
        self.shared = assemble(source.case.model_copy(update={"case_id": uuid4()}), source.source_revision, source.captured_at,
                               [item.fact for item in source.evidence])
        self.store = Store(self.path / "offline.sqlite3")
        self.limits = Limits(model_calls=10, tool_calls=4, case_timeout_seconds=180)
        self.report = await investigate(OfflineInvestigators(), self.store, self.shared, self.limits, "offline")
        self.context = findings_context(self.shared, self.report, uuid4())
        self.adapter = OfflineResponseAgents()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        assert self.path.is_relative_to((ROOT / "runtime/planning").resolve())
        self.temp.cleanup()

    async def test_valid_first_attempt_passes_without_forced_revision(self):
        proposal = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context)
        backend = OfflineCandidate(self.context)
        result = await verify_once(self.adapter, self.store, self.shared, self.limits, proposal, backend)
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.objections, [])
        self.assertEqual(set(result.measurement.checks), set(MANDATORY))
        self.assertTrue(all(check.status == "passed" for check in result.measurement.checks.values()))
        self.assertIsNone(result.measurement.certificate)
        self.assertEqual(backend.calls, 1)
        self.assertEqual(self.store.report(self.shared.case.case_id)["model_calls"], 7)
        self.assertEqual(self.store.report(self.shared.case.case_id)["tool_calls"], 3)
        self.assertTrue(all(action.evidence_ids and action.expected_effect and action.preconditions for action in proposal.manual.actions))
        with self.assertRaisesRegex(ModelFault, "bounded_revision_requires_operator_review"):
            await plan_once(self.adapter, self.store, self.shared, self.limits, self.context, result)

    async def test_invalid_action_demo_and_excessive_scope_rejected(self):
        base = make_proposal(self.context).model_dump(mode="json")
        for change in (lambda r: r["manual"]["actions"][0].update(operation="approve_demo"),
                       lambda r: r["manual"].update(target_environment="demo"),
                       lambda r: r["manual"]["actions"][2]["arguments"].update(path="/fhir/{anything}"),
                       lambda r: r.update(recovery={"operation": "rollback_restrictions"})):
            raw = deepcopy(base); change(raw)
            with self.assertRaisesRegex(ModelFault, "invalid_response_plan"):
                validate_proposal(rehash(raw), self.context)

    async def test_failed_check_objections_consumed_by_explicit_revision(self):
        def restrict_only(role, raw):
            if role == "planner":
                raw["manual"]["actions"] = raw["manual"]["actions"][:1]
                raw["manual"]["plan"]["action_ids"] = [raw["manual"]["actions"][0]["action_id"]]
                return rehash(raw)
            return raw
        bad = await plan_once(Mutating(restrict_only), self.store, self.shared, self.limits, self.context)
        backend = OfflineCandidate(self.context)
        first = await verify_once(self.adapter, self.store, self.shared, self.limits, bad, backend)
        self.assertEqual(first.status, "revise")
        self.assertEqual(first.measurement.checks["containment.identity"].status, "passed")
        self.assertEqual(first.measurement.checks["continuity.delivery"].status, "failed")
        self.assertTrue(any(o.check == "continuity.delivery" and o.evidence_id == first.measurement.checks[o.check].evidence_id for o in first.objections))
        revised = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context, first)
        self.assertEqual(set(revised.addressed_objections), {o.objection_id for o in first.objections})
        self.assertEqual(revised.previous_plan_hash, bad.manual.plan.plan_hash)
        self.assertGreater(len(revised.manual.actions), len(bad.manual.actions))
        second = await verify_once(self.adapter, self.store, self.shared, self.limits, revised, backend)
        self.assertEqual(second.status, "passed")
        self.assertEqual(backend.calls, 2)
        self.assertEqual(self.store.report(self.shared.case.case_id)["model_calls"], 10)
        self.assertEqual(self.store.report(self.shared.case.case_id)["tool_calls"], 4)
        raw = revised.model_dump(mode="json"); raw["addressed_objections"] = []
        with self.assertRaisesRegex(ModelFault, "revision_must_address_measured_objections"):
            validate_proposal(raw, self.context, first)

    async def test_verifier_cannot_override_failed_or_omitted_mandatory_check(self):
        proposal = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context)
        class Omitted(OfflineCandidate):
            def evaluate(inner, manual, optional):
                value = super().evaluate(manual, optional)
                return value.model_copy(update={"checks": {k:v for k,v in value.checks.items() if k != "integrity.stale"}})
        result = await verify_once(self.adapter, self.store, self.shared, self.limits, proposal, Omitted(self.context))
        self.assertEqual(result.status, "revise")
        self.assertEqual(result.measurement.checks["integrity.stale"].status, "unchecked")
        def forge(role, raw):
            if role == "verifier": raw.update(decision="passed", objection_ids=[])
            return raw
        with self.assertRaisesRegex(ModelFault, "verifier_cannot_override_mandatory_checks"):
            await verify_once(Mutating(forge), self.store, self.shared, self.limits, proposal, OfflineCandidate(self.context, incorrect_result=True))

    async def test_replacement_unavailable_escalates_and_stops_actions(self):
        proposal = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context)
        backend = OfflineCandidate(self.context, replacement_available=False)
        result = await verify_once(self.adapter, self.store, self.shared, self.limits, proposal, backend)
        self.assertEqual(result.status, "escalate")
        self.assertEqual([row["status"] for row in backend.journal], ["succeeded", "failed"])
        self.assertEqual(result.measurement.checks["containment.identity"].status, "passed")
        self.assertIsNone(result.measurement.certificate)

    async def test_permissions_binding_and_findings_revalidation(self):
        proposal = make_proposal(self.context)
        registry = CandidateRegistry(proposal, OfflineCandidate(self.context), self.shared.case.case_id)
        context = ToolContext(self.shared.case.case_id, self.shared.case.revision, frozenset({"candidate.test"}))
        args = {"plan_hash": proposal.manual.plan.plan_hash, "plan_revision": 1, "optional_checks": []}
        for name in ("approve", "execute_demo", "shell", "change_priority", "set_result"):
            with self.assertRaisesRegex(ModelFault, "tool_not_authorized"):
                registry.invoke(ToolCall(call_id="deny", name=name, arguments=args), context)
        with self.assertRaisesRegex(ModelFault, "tool_not_authorized"):
            NoTools().invoke(ToolCall(call_id="deny", name="test_candidate_plan", arguments=args), context)
        with self.assertRaisesRegex(ModelFault, "invalid_candidate_test_arguments"):
            registry.invoke(ToolCall(call_id="deny", name=registry.name, arguments={**args,"mandatory_checks": []}), context)
        report = deepcopy(self.report)
        next(row for row in report["outcomes"] if row["kind"] == "finding")["record"]["finding"]["evidence_hash"] = "0" * 64
        with self.assertRaisesRegex(ModelFault, "finding_context_mismatch"):
            findings_context(self.shared, report, uuid4())

    async def test_unvalidated_plan_invalid_citations_and_budgets_rejected(self):
        proposal = make_proposal(self.context)
        backend = OfflineCandidate(self.context)
        with self.assertRaisesRegex(ModelFault, "validated_planner_output_required"):
            await verify_once(self.adapter, self.store, self.shared, self.limits, proposal, backend)
        self.assertEqual(backend.calls, 0)
        raw = proposal.model_dump(mode="json")
        raw["manual"]["plan"]["evidence_ids"] = [str(uuid4())]
        with self.assertRaisesRegex(ModelFault, "response_plan_evidence_invalid"):
            validate_proposal(rehash(raw), self.context)
        raw = proposal.model_dump(mode="json")
        raw["manual"]["actions"][0]["preconditions"] = []
        with self.assertRaisesRegex(ModelFault, "invalid_response_plan"):
            validate_proposal(rehash(raw), self.context)
        for _ in range(6):
            self.store.reserve(self.shared.case.case_id, "model", self.adapter.model_id)
        with self.assertRaisesRegex(ModelFault, "model_budget_exhausted"):
            await plan_once(self.adapter, self.store, self.shared, self.limits, self.context)
        self.assertEqual(backend.calls, 0)

    async def test_stack_bridge_calls_existing_verifier_without_authority(self):
        import validation
        from carecontinuity.broker.contracts import ManualPlan
        self.assertIs(validation.ManualPlan, ManualPlan)
        proposal = make_proposal(self.context)
        measured = OfflineCandidate(self.context).evaluate(proposal.manual, [])
        raw = {"evaluation_id": str(measured.evaluation_id), "checks": {k:v.model_dump(mode="json") for k,v in measured.checks.items()},
               "broker": {"status": "succeeded", "cursor": len(proposal.manual.actions)}, "certificate": {"operator_only": True}}
        source = object()
        with patch.object(validation, "test", return_value=raw) as test:
            result = StackCandidate(source).evaluate(proposal.manual, ["broker_journal"])
        test.assert_called_once_with(source, proposal.manual.model_dump(mode="json"))
        self.assertEqual(set(result.checks), set(MANDATORY))
        self.assertIsNone(result.certificate)

    async def test_failed_revision_escalates_with_durable_objections(self):
        proposal = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context)
        backend = OfflineCandidate(self.context, incorrect_result=True)
        first = await verify_once(self.adapter, self.store, self.shared, self.limits, proposal, backend)
        self.assertEqual(first.status, "revise")
        revised = await plan_once(self.adapter, self.store, self.shared, self.limits, self.context, first)
        second = await verify_once(self.adapter, self.store, self.shared, self.limits, revised, backend)
        self.assertEqual(second.status, "escalate")
        self.assertTrue(any(o.check == "integrity.first_result" for o in second.objections))
        with self.assertRaisesRegex(ModelFault, "bounded_revision_requires_operator_review"):
            await plan_once(self.adapter, self.store, self.shared, self.limits, self.context, second)
        with Store(self.store.path).connection() as db:
            records = [json.loads(row[0]) for row in db.execute("SELECT record FROM investigation_outcomes WHERE kind='objections'")]
        self.assertEqual(len(records), 2)
        self.assertTrue(all(record["objections"] for record in records))

    async def test_stack_controller_factory_owns_worker_sqlite_connection(self):
        import validation
        from carecontinuity.storage.repository import Repository
        main_thread=threading.get_ident();opened=[]
        @contextmanager
        def factory():
            opened.append(threading.get_ident())
            with Repository(self.path/"worker.sqlite3") as source:
                yield source
        proposal=await plan_once(self.adapter,self.store,self.shared,self.limits,self.context)
        measured=OfflineCandidate(self.context).evaluate(proposal.manual,[])
        def evaluate(source,raw):
            self.assertEqual(source._connection.execute("SELECT 1").fetchone()[0],1)
            return {"evaluation_id":str(measured.evaluation_id),"checks":{k:v.model_dump(mode="json") for k,v in measured.checks.items()},
                    "broker":{"status":"succeeded","cursor":len(proposal.manual.actions)}}
        with patch.object(validation,"test",side_effect=evaluate):
            result=await verify_once(self.adapter,self.store,self.shared,self.limits,proposal,StackCandidate(source_factory=factory))
        self.assertEqual(result.status,"passed")
        self.assertEqual(len(opened),1)
        self.assertNotEqual(opened[0],main_thread)


if __name__ == "__main__":
    unittest.main(verbosity=2)
