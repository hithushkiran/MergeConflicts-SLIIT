"""Trusted host bridge and an explicitly selected, isolated offline test backend."""
import asyncio
import json
import sys
from contextlib import contextmanager, closing
from pathlib import Path
from uuid import UUID, uuid4

from carecontinuity.models.contracts import ModelFault
from carecontinuity.models.config import Limits
from carecontinuity.domain.contracts import utc_now
from .contracts import ApiFault

ROOT = Path(__file__).resolve().parents[3]


def host_modules():
    if not (ROOT / "infra/scenario_controller.py").exists():
        raise ApiFault("operator_host_backend_unavailable", 503)
    if str(ROOT / "infra") not in sys.path:
        sys.path.insert(0, str(ROOT / "infra"))
    import scenario_controller, snapshot_controller, approval
    return scenario_controller, snapshot_controller, approval


class Backend:
    mode = "offline-models-real-stack"

    def __init__(self, folder):
        if (ROOT / "infra").exists() and str(ROOT / "infra") not in sys.path:
            sys.path.insert(0, str(ROOT / "infra"))
        from carecontinuity.orchestration.storage import FlowStore
        self.folder = folder
        # Real API runs share Block 15's existing case budgets and checkpoints.
        # Only explicitly simulated runs get an isolated application world.
        if self.mode == "offline-simulation":
            self.flow = FlowStore(folder / "graph.sqlite3")
            self.checkpoints = folder / "checkpoints.sqlite3"
        else:
            self.flow = FlowStore(ROOT / "runtime/orchestration/stack-graph.sqlite3")
            self.checkpoints = ROOT / "runtime/orchestration/stack-checkpoints.sqlite3"

    @contextmanager
    def session(self):
        scenarios, _, _ = host_modules()
        with scenarios.operator_lock(), scenarios.Controller("demo") as source:
            yield source

    def initialize(self, record, source):
        from carecontinuity.investigation.projection import project_public
        _, snapshots, _ = host_modules()
        status = source.status()
        if status["case_id"] != record["case_id"] or status["revision"] != record["source_revision"] or status["phase"] != "loaded":
            raise ApiFault("source_case_revision_mismatch")
        with self.flow.connection() as db:
            bound = db.execute("SELECT run_id FROM orchestration_runs WHERE case_id=?", (record["case_id"],)).fetchone()
        if bound and bound[0] != record["run_id"]:
            raise ApiFault("case_already_bound_to_graph_run")
        public = source.evidence()
        if public["order"]["pending_result"] is None:
            raise ApiFault("pending_synthetic_order_required")
        shared = project_public(source.get_case(UUID(record["case_id"])), public,
            [{"kind": "priority", "pathway": "CC-SYNTH-HGB", "required_operation": "POST lab.process"}])
        file = snapshots.capture(source, status["revision"])
        self.flow.create(shared, record["run_id"], Limits(model_calls=13, tool_calls=5,
            request_timeout_seconds=30, tool_timeout_seconds=600, case_timeout_seconds=600),
            snapshot_id=file.manifest.snapshot_id, backend="real-stack")

    def coordinator(self, record, source=None, progress=None):
        from carecontinuity.orchestration.graph import Coordinator
        from carecontinuity.planning.offline import StackCandidate
        from graph_stack import StackEffects
        scenarios, _, _ = host_modules()
        return Coordinator(self.flow, record["run_id"], self.checkpoints,
            effects=StackEffects(source, before_action=lambda: self.flow.remaining_for_run(record["run_id"])),
            candidate_factory=lambda state: StackCandidate(source_factory=lambda: scenarios.Controller("demo")),
            on_progress=progress)

    def run(self, record, resume, progress):
        with self.session() as source:
            try:
                self.flow.run(record["run_id"])
            except ModelFault:
                if resume is not None or record.get("recovering"):
                    raise ApiFault("checkpoint_required") from None
                self.initialize(record, source)
            return asyncio.run(self.coordinator(record, source, progress).invoke(resume=resume))

    def state(self, record):
        if not self.checkpoints.exists():
            raise ApiFault("checkpoint_required")
        async def read():
            from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
            # Building does not execute nodes or create authority.
            from carecontinuity.orchestration.graph import Coordinator
            coordinator = Coordinator(self.flow, record["run_id"], self.checkpoints)
            async with AsyncSqliteSaver.from_conn_string(str(self.checkpoints)) as saver:
                return await coordinator.build(saver).aget_state(coordinator.config)
        try:
            checkpoint = asyncio.run(read())
        except ModelFault:
            raise ApiFault("checkpoint_required") from None
        if not checkpoint.values or checkpoint.values.get("run_id") != record["run_id"] or checkpoint.values.get("case_id") != record["case_id"]:
            raise ApiFault("checkpoint_binding_mismatch")
        return checkpoint

    def inspect(self, record):
        try:
            return dict(self.state(record).values)
        except ApiFault:
            return {}

    def journal(self, record, state):
        import sqlite3
        from uuid import uuid5
        receipt = state.get("execution") or {}
        run_id = receipt.get("broker_run_id") or (receipt.get("broker") or {}).get("run_id")
        if not run_id and state.get("approval_id"):
            run_id = str(uuid5(UUID(state["approval_id"]), "offline-broker" if self.mode == "offline-simulation" else "demo-broker"))
        path = self.flow.path if self.mode == "offline-simulation" else ROOT / "runtime/scenarios/controller.sqlite3"
        if not run_id or not path.exists():
            return []
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='broker_journal'").fetchone():
                return []
            return [json.loads(row[0]) for row in db.execute("SELECT record FROM broker_journal WHERE run_id=? ORDER BY rowid", (run_id,))]

    def decision(self, record, state):
        import sqlite3
        review_id = state.get("review", {}).get("review_id")
        path = self.flow.path if self.mode == "offline-simulation" else ROOT / "runtime/scenarios/controller.sqlite3"
        if not review_id or not path.exists():
            return None
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_approvals'").fetchone():
                return None
            row = db.execute("SELECT record FROM operator_approvals WHERE review_id=?", (review_id,)).fetchone()
        decision = json.loads(row[0]) if row else None
        return decision if decision and decision.get("case_id") == record["case_id"] else None

    def cancel(self, record):
        # Cancellation before graph initialization is remembered by the API row.
        with self.flow.connection() as db:
            exists = db.execute("SELECT 1 FROM model_case_budgets WHERE case_id=?", (record["case_id"],)).fetchone()
        if exists:
            self.flow.cancel(UUID(record["case_id"]))

    def uncertain(self, record):
        with self.flow.connection() as db:
            rows = db.execute("SELECT node_key FROM orchestration_results WHERE run_id=? AND node_key LIKE 'candidate:%:intent'", (record["run_id"],)).fetchall()
        return any(self.flow.cached(record["run_id"], key[:-7]) is None for (key,) in rows)

    def resume_check(self, record, approval_id):
        if self.uncertain(record):
            raise ApiFault("candidate_outcome_uncertain_requires_review")
        checkpoint = self.state(record)
        state = dict(checkpoint.values)
        if not checkpoint.next:
            if state.get("status") != "succeeded" or str(approval_id) != state.get("approval_id"):
                raise ApiFault("run_terminal")
            return state  # Historical completed checkpoint; no new execution.
        if state.get("review"):
            if approval_id is None:
                raise ApiFault("server_side_approval_required")
            with self.session() as source:
                self.coordinator(record, source).effects.authorize(state, str(approval_id))
        else:
            self.flow.remaining(UUID(record["case_id"]))
        self.flow.check_cancellation(record["run_id"])
        return state

    def decide(self, record, decision):
        state = self.state(record).values
        if not state.get("review") or state.get("status") != "awaiting_approval":
            raise ApiFault("completed_review_required")
        _, _, approval = host_modules()
        with self.session() as source:
            return approval.decide(source, state["review"]["review_id"], decision)

    def catalog(self, kind, environment, identifier=None):
        scenarios, _, _ = host_modules()
        with scenarios.Controller(environment) as source:
            if kind == "environment":
                return {**source.status(), "readiness": source.request("verification", "/health")["body"]}
            if kind == "patients":
                return self.catalog_probe(source, "patients")
            if kind == "cases":
                return [json.loads(row[0]) for row in source._connection.execute("SELECT record FROM cases WHERE environment_id=?", (str(source.environment.environment_id),))]
            if kind == "orders":
                return {"items": [source.request("clinician", f"/integration/orders/{order_id}")["body"]
                                  for order_id in self.catalog_probe(source, "order_ids")], "limit": 25}
            return source.request("clinician", f"/integration/orders/{identifier}" + ("/report" if kind == "report" else ""))

    def catalog_probe(self, source, kind):
        import subprocess
        scenarios, _, _ = host_modules()
        service = "control" if kind == "patients" else f"{source.env}-integration"
        data = {"kind": kind, "environment": source.env}
        if kind == "patients":
            data["credential"] = source.credential("verification")
        result = subprocess.run([*scenarios.COMPOSE, "exec", "-T", service, "python", "-c",
            Path(__file__).with_name("catalog_probe.py").read_text(encoding="utf-8")], cwd=ROOT,
            input=json.dumps(data), capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise ApiFault("operator_catalog_unavailable", 503)
        return json.loads(result.stdout)

    def mutate(self, operation, environment, data, identifier=None):
        scenarios, _, _ = host_modules()
        with scenarios.operator_lock(), scenarios.Controller(environment) as source:
            if operation == "load":
                return source.load(data["fixture"])
            if operation == "reset":
                return source.reset()
            path = "/integration/orders" if operation == "submit" else f"/integration/orders/{identifier}/process"
            result = source.request("clinician" if operation == "submit" else "integration", path, data)
            if result["status"] != 200:
                raise ApiFault("workflow_request_rejected", 409)
            source.advance(None, "Operator workflow request applied")
            return result["body"]


class OfflineBackend(Backend):
    """Explicit simulation; real graph, checkpoint, budget, approval and journal storage."""
    mode = "offline-simulation"

    def __init__(self, folder):
        super().__init__(folder)
        with self.flow.connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS operator_test_environments (environment TEXT PRIMARY KEY, revision INTEGER, case_id TEXT)")
            for env in ("demo", "candidate"):
                db.execute("INSERT OR IGNORE INTO operator_test_environments VALUES (?,0,NULL)", (env,))

    @contextmanager
    def session(self):
        yield None

    def initialize(self, record, source):
        current = self.catalog("environment", "demo")
        if current["case_id"] != record["case_id"] or current["revision"] != record["source_revision"]:
            raise ApiFault("source_case_revision_mismatch")
        shared = self.flow.shared(UUID(record["case_id"]), 1)
        self.flow.create(shared, record["run_id"], Limits(model_calls=13, tool_calls=5, case_timeout_seconds=180))

    def coordinator(self, record, source=None, progress=None):
        from carecontinuity.orchestration.graph import Coordinator
        return Coordinator(self.flow, record["run_id"], self.checkpoints, on_progress=progress)

    def decide(self, record, decision):
        from carecontinuity.orchestration.effects import OfflineEffects
        state = self.state(record).values
        if not state.get("review") or state.get("status") != "awaiting_approval":
            raise ApiFault("completed_review_required")
        return OfflineEffects(self.flow).decide(record["run_id"], state["review"]["review_id"], decision, authenticated=True)

    def resume_check(self, record, approval_id):
        if self.uncertain(record):
            raise ApiFault("candidate_outcome_uncertain_requires_review")
        checkpoint = self.state(record)
        state = dict(checkpoint.values)
        self.flow.check_cancellation(record["run_id"])
        if not checkpoint.next:
            if state.get("status") != "succeeded" or str(approval_id) != state.get("approval_id"):
                raise ApiFault("run_terminal")
        elif state.get("review"):
            if approval_id is None:
                raise ApiFault("server_side_approval_required")
            self.coordinator(record).effects.authorize(state, str(approval_id))
        else:
            self.flow.remaining(UUID(record["case_id"]))
        return state

    def catalog(self, kind, environment, identifier=None):
        with self.flow.connection() as db:
            row = db.execute("SELECT revision,case_id FROM operator_test_environments WHERE environment=?", (environment,)).fetchone()
            if kind == "environment":
                return {"environment": environment, "revision": row[0], "case_id": row[1], "phase": "loaded" if row[1] else "idle", "mode": self.mode}
            if kind == "cases":
                return [] if not row[1] else [self.flow.shared(UUID(row[1]), 1).case.model_dump(mode="json")]
        if kind == "patients":
            return [{"id": "cc-b05-patient-1", "synthetic": True}]
        return [] if kind == "orders" else {"status": "unavailable", "mode": self.mode}

    def mutate(self, operation, environment, data, identifier=None):
        if operation not in {"load", "reset"}:
            raise ApiFault("offline_workflow_unavailable", 503)
        case_id = None
        current = self.catalog("environment", environment)
        if operation == "load":
            if current["case_id"]:
                raise ApiFault("scenario_reset_required")
            if data["fixture"] != "dev02":
                raise ApiFault("offline_fixture_unavailable")
            from carecontinuity.investigation.contracts import SharedCase
            from carecontinuity.investigation.projection import assemble
            template = SharedCase.model_validate_json((ROOT / "data/investigation/case.json").read_text(encoding="utf-8"))
            case_id = str(uuid4())
            shared = assemble(template.case.model_copy(update={"case_id": UUID(case_id)}), template.source_revision,
                              utc_now(), [item.fact for item in template.evidence])
            self.flow.register(shared)
        with self.flow.connection() as db:
            db.execute("UPDATE operator_test_environments SET revision=revision+1,case_id=? WHERE environment=?", (case_id, environment))
        return self.catalog("environment", environment)
