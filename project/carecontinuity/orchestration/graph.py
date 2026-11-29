"""Offline LangGraph with durable references; resume messages carry no authority."""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
from typing import TypedDict
from uuid import UUID, uuid5

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import interrupt, Command
from langsmith import tracing_context

from carecontinuity.investigation.offline import OfflineInvestigators
from carecontinuity.investigation.runner import investigate_role
from carecontinuity.models.config import Limits
from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.gemini import Turn
from carecontinuity.planning.contracts import Proposal, Attempt, Measurement
from carecontinuity.planning.offline import OfflineResponseAgents, OfflineCandidate
from carecontinuity.planning.runtime import findings_context, plan_once, verify_once, validate_proposal
from carecontinuity.orchestration.effects import OfflineEffects
from carecontinuity.scenarios.snapshot_contract import digest


class State(TypedDict, total=False):
    run_id: str
    case_id: str
    evidence_hash: str
    status: str
    error: str
    security: dict
    workflow: dict
    context: dict
    proposal: dict
    attempt: dict
    plan_attempt: int
    review: dict
    approval_id: str
    approval_error: str
    execution: dict
    post_checks: dict


@contextmanager
def run_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0); handle.write(b"0"); handle.flush(); handle.seek(0)
        try:
            if __import__("os").name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ModelFault("orchestration_run_busy") from None
        try:
            yield
        finally:
            if __import__("os").name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class GraphAdapter(OfflineResponseAgents):
    def __init__(self, fixture):
        self.fixture = fixture
    async def generate(self, payload, timeout):
        turn = await super().generate(payload, timeout)
        request = json.loads(payload["input"][0]["content"][0]["text"])
        if self.fixture == "needs_revision" and request["role"] == "planner" and request["previous"] is None:
            value = json.loads(turn.reply.text)
            value["manual"]["actions"] = value["manual"]["actions"][:1]
            value["manual"]["plan"]["action_ids"] = [value["manual"]["actions"][0]["action_id"]]
            hashed = deepcopy(value["manual"]); hashed["plan"].pop("plan_hash")
            value["manual"]["plan"]["plan_hash"] = digest(hashed)
            turn = Turn(turn.reply.model_copy(update={"text": json.dumps(value)}), turn.steps)
        return turn


class DurableCandidate:
    def __init__(self, flow, run_id, backend):
        self.flow, self.run_id, self.backend = flow, run_id, backend
    def evaluate(self, manual, optional):
        key = "candidate:" + manual.plan.plan_hash
        old = self.flow.cached(self.run_id, key)
        if old:
            return Measurement.model_validate(old)
        if self.flow.cached(self.run_id, key + ":intent"):
            raise ModelFault("candidate_outcome_uncertain_requires_review")
        self.flow.save(self.run_id, key + ":intent", {"plan_hash": manual.plan.plan_hash})
        result = self.backend.evaluate(manual, optional)
        self.flow.save(self.run_id, key, result.model_dump(mode="json"))
        return result


class Coordinator:
    def __init__(self, store, run_id, checkpoint_path, *, effects=None, candidate_factory=None, after_execution=None, on_progress=None):
        self.store = store
        self.record = store.run(run_id)
        self.run_id = self.record["run_id"]
        self.shared = store.shared(UUID(self.record["case_id"]), self.record["evidence_revision"])
        self.limits = Limits.model_validate(self.record["limits"])
        self.path = Path(checkpoint_path)
        self.effects = effects or OfflineEffects(store)
        self.adapter = GraphAdapter(self.record["fixture"])
        self.candidate_factory = candidate_factory
        self.after_execution = after_execution
        self.on_progress = on_progress
        self.config = {"configurable": {"thread_id": f"carecontinuity:{self.record['case_id']}:{self.run_id}"}, "recursion_limit": 60}

    def failure(self, error):
        code = str(error).split(":")[0] if isinstance(error, ModelFault) else "orchestration_node_failed"
        status = "cancelled" if code == "case_cancelled" else "budget_exhausted" if "budget_exhausted" in code or "deadline" in code else "escalated"
        return {"status": status, "error": code}

    async def guarded(self, state, key, operation):
        try:
            self.store.remaining_for_run(self.run_id)
            previous = self.store.cached(self.run_id, key)
            if previous is not None:
                return previous
            result = await operation()
            self.store.save(self.run_id, key, result)
            if self.on_progress:
                self.on_progress(key, result.get("status", "running"))
            return result
        except Exception as error:
            return self.failure(error)

    async def read_case(self, state):
        async def operation():
            if self.shared.content_hash() != self.record["evidence_hash"]:
                raise ModelFault("case_evidence_changed")
            return {"run_id": self.run_id, "case_id": str(self.shared.case.case_id), "evidence_hash": self.shared.content_hash(), "status": "running"}
        return await self.guarded(state, "read_case", operation)

    async def investigator(self, state, role):
        async def operation():
            outputs = [row for row in self.store.outcomes(self.run_id) if row["role"] == role and row["kind"] == "finding"]
            if not outputs:
                run = {"run_id": self.run_id, "model_id": "offline-investigators-test", "risk_diagnostics": True}
                await investigate_role(OfflineInvestigators(), self.store, self.shared, role, self.limits, run)
                outputs = [row for row in self.store.outcomes(self.run_id) if row["role"] == role and row["kind"] == "finding"]
            return {role: outputs[0]["record"], "status": "running"}
        return await self.guarded(state, role, operation)

    async def planner(self, state):
        number = state.get("plan_attempt", 0) + 1
        async def operation():
            if number > 3:
                raise ModelFault("plan_attempt_budget_exhausted")
            report = {"status": "completed", "case_id": state["case_id"], "outcomes": self.store.outcomes(self.run_id)}
            context = findings_context(self.shared, report, UUID(self.record["snapshot_id"]) if self.record.get("snapshot_id")
                                       else uuid5(UUID(self.run_id), "offline-snapshot"))
            context["max_plan_attempts"] = 3
            previous = Attempt.model_validate(state["attempt"]) if state.get("attempt") else None
            proposal = None
            with self.store.connection() as db:
                rows = db.execute("SELECT record FROM investigation_outcomes WHERE role='planner' AND kind='plan'").fetchall()
            for row in rows:
                saved = json.loads(row[0])
                if saved["case_id"] == state["case_id"] and saved["proposal"]["manual"]["plan"]["plan_revision"] == number:
                    proposal = validate_proposal(saved["proposal"], context, previous, max_attempts=3)
                    break
            if proposal is None:
                proposal = await plan_once(self.adapter, self.store, self.shared, self.limits, context, previous, max_attempts=3)
            return {"context": context, "proposal": proposal.model_dump(mode="json"), "plan_attempt": number, "status": "running"}
        return await self.guarded(state, "plan:" + str(number), operation)

    async def verify(self, state):
        async def operation():
            proposal = Proposal.model_validate(state["proposal"])
            with self.store.connection() as db:
                for row in db.execute("SELECT record FROM investigation_outcomes WHERE role='verifier' AND kind='attempt'"):
                    saved = Attempt.model_validate_json(row[0])
                    if saved.proposal.content_hash() == proposal.content_hash():
                        return {"attempt": saved.model_dump(mode="json"), "status": "running" if saved.status != "escalate" else "escalated"}
            fixture = self.record["fixture"]
            backend = self.candidate_factory(state) if self.candidate_factory else OfflineCandidate(state["context"],
                replacement_available=fixture != "unavailable", incorrect_result=fixture == "always_fail")
            result = await verify_once(self.adapter, self.store, self.shared, self.limits, proposal,
                DurableCandidate(self.store, self.run_id, backend), max_attempts=3)
            return {"attempt": result.model_dump(mode="json"), "status": "escalated" if result.status == "escalate" else "running"}
        return await self.guarded(state, "verify:" + str(state["plan_attempt"]), operation)

    async def review(self, state):
        async def operation():
            return {"review": self.effects.review(state), "status": "awaiting_approval"}
        return await self.guarded(state, "review", operation)

    async def approval(self, state):
        try:
            self.store.pause_for_approval(self.run_id)
        except ModelFault as error:
            return self.failure(error)
        # Keep the interrupt outside generic exception handling and effects.
        response = interrupt({"run_id": self.run_id, "case_id": state["case_id"], "review_id": state["review"]["review_id"],
            "plan_hash": state["proposal"]["manual"]["plan"]["plan_hash"], "required": "stored_operator_approval_id"})
        try:
            self.store.check_cancellation(self.run_id)
            if not isinstance(response, dict) or set(response) != {"approval_id"}:
                raise ModelFault("server_side_approval_required")
            identifier = str(UUID(str(response["approval_id"])))
            self.effects.authorize(state, identifier)
            self.store.begin_execution(self.run_id, identifier)
            return {"approval_id": identifier, "status": "approved"}
        except ModelFault as error:
            if str(error) == "operator_rejected_execution":
                return {"status": "rejected", "error": str(error)}
            if "exhausted" in str(error) or str(error) == "case_cancelled":
                return self.failure(error)
            return {"status": "awaiting_approval", "approval_error": str(error)}
        except Exception:
            return {"status": "awaiting_approval", "approval_error": "invalid_approval_reference"}

    async def execute(self, state):
        async def operation():
            result = self.effects.execute(state, state["approval_id"], after_commit=self.after_execution)
            return {"execution": result, "status": "executed"}
        return await self.guarded(state, "execution", operation)

    async def post(self, state):
        async def operation():
            result = self.effects.post_check(state)
            return {"post_checks": result, "status": "succeeded" if result["passed"] else "escalated"}
        return await self.guarded(state, "post", operation)

    def build(self, saver):
        graph = StateGraph(State)
        graph.add_node("read_case", self.read_case)
        async def security(state):
            return await self.investigator(state, "security")
        async def workflow(state):
            return await self.investigator(state, "workflow")
        graph.add_node("security", security)
        graph.add_node("workflow", workflow)
        for name, node in (("plan",self.planner),("verify",self.verify),("review",self.review),("approval",self.approval),("execute",self.execute),("post",self.post)):
            graph.add_node(name,node)
        graph.add_edge(START,"read_case")
        for origin,target in (("read_case","security"),("security","workflow"),("workflow","plan"),("plan","verify"),("review","approval"),("execute","post")):
            graph.add_conditional_edges(origin, lambda state, target=target: target if state.get("status") in {"running","awaiting_approval","executed"} else END)
        graph.add_conditional_edges("verify", lambda state: END if state["status"] != "running" else "review" if state["attempt"]["status"] == "passed" else "plan")
        graph.add_conditional_edges("approval", lambda state: "execute" if state["status"] == "approved" else "approval" if state["status"] == "awaiting_approval" else END)
        graph.add_edge("post",END)
        return graph.compile(checkpointer=saver)

    async def invoke(self, *, resume=None):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with run_lock(self.path.parent / (self.run_id + ".lock")), tracing_context(enabled=False):
            async with AsyncSqliteSaver.from_conn_string(str(self.path)) as saver:
                graph = self.build(saver)
                checkpoint = await graph.aget_state(self.config)
                if checkpoint.values and not checkpoint.next:
                    return dict(checkpoint.values)
                value = Command(resume=resume) if resume is not None else None if checkpoint.values else {"run_id":self.run_id}
                return await graph.ainvoke(value, self.config, durability="sync")
