"""Offline approval fixture using existing ledgers and atomic SQLite broker effects.

These records are explicitly simulated, in an offline application DB; they
cannot authorize the real Block 11 demo path.
"""
from copy import deepcopy
import json
from uuid import UUID, uuid5

from carecontinuity.domain.contracts import ExecutionJournal
from carecontinuity.models.contracts import ModelFault
from carecontinuity.planning.contracts import Attempt
from carecontinuity.scenarios.snapshot_contract import digest
from carecontinuity.storage.repository import Repository
from carecontinuity.storage.approvals import ApprovalStore
from carecontinuity.storage.broker import BrokerStore
from carecontinuity.verification.contracts import certifiable
from carecontinuity.verification.contracts import MANDATORY, Check
from carecontinuity.broker.controls import SCOPES


class OfflineEffects:
    def __init__(self, flow):
        self.flow = flow

    def _world(self, repo, state):
        row = repo._connection.execute("SELECT revision,record FROM orchestration_world WHERE run_id=?", (state["run_id"],)).fetchone()
        if row:
            return row[0], json.loads(row[1])
        pending = next(i["fact"] for i in state["context"]["evidence"] if i["fact"]["kind"] == "pending_work")
        message = {"message_id": pending["message_id"], "message_sequence": pending["sequence"]}
        world = {"broker_controls": {"replacement_active": False, "active_connector": "integration", "retry_mode": "manual"},
            "faults": {"restricted_aliases": []}, "availability": {"identity_status": {"integration_alt": 200}},
            "replacement_configured": True, "route_scopes": [], "order": {"order_id": pending["order_id"], "pending_result": message},
            "outbox": [{"status": "pending", "message": message}]}
        with repo._transaction():
            repo._connection.execute("INSERT OR IGNORE INTO orchestration_world VALUES (?,0,?)", (state["run_id"],json.dumps(world)))
        return 0, world

    def review(self, state):
        import broker
        result = Attempt.model_validate(state["attempt"])
        if result.status != "passed" or not certifiable(result.measurement.checks):
            raise ModelFault("passing_mandatory_validation_required")
        review_id = str(uuid5(UUID(state["run_id"]), "review:" + result.proposal.manual.plan.plan_hash))
        with Repository(self.flow.path) as repo:
            ledger = ApprovalStore(repo)
            previous = ledger.review(review_id)
            if previous:
                return previous
            revision, world = self._world(repo, state)
            record = {"review_id": review_id, "run_id": state["run_id"], "case_id": state["case_id"],
                "offline_simulation": True, "plan_hash": result.proposal.manual.plan.plan_hash,
                "proposal_hash": result.proposal.content_hash(), "evidence_hash": state["evidence_hash"],
                "evaluation_id": str(result.measurement.evaluation_id), "checks_hash": digest(state["attempt"]["measurement"]["checks"]),
                "world_revision": revision, "world_hash": digest(world),
                "plan_diff": broker.preview_actions(result.proposal.manual, world)}
            ledger.save_review(record)
            return record

    def decide(self, run_id, review_id, status, *, authenticated=False):
        if not authenticated or status not in {"approved", "rejected"}:
            raise ModelFault("operator_authentication_required")
        with Repository(self.flow.path) as repo:
            ledger = ApprovalStore(repo)
            review = ledger.review(review_id)
            if not review or review["run_id"] != run_id or not review.get("offline_simulation"):
                raise ModelFault("review_binding_mismatch")
            old = ledger.decision(review_id)
            if old:
                if old["status"] != status:
                    raise ModelFault("operator_decision_is_final")
                return old
            record = {**review, "approval_id": str(uuid5(UUID(review_id), status)), "status": status,
                      "operator_id": "authenticated-offline-test-operator"}
            ledger.save_decision(record)
            return record

    def _authorize(self, repo, state, approval_id, *, allow_completed=False):
        ledger = ApprovalStore(repo)
        approval = ledger.approval(str(approval_id))
        review = ledger.review(state["review"]["review_id"])
        if not approval or not review or approval.get("review_id") != review["review_id"]:
            raise ModelFault("server_side_approval_required")
        if approval["status"] != "approved":
            raise ModelFault("operator_rejected_execution")
        if (approval["run_id"] != state["run_id"] or approval["case_id"] != state["case_id"]
                or approval["plan_hash"] != state["proposal"]["manual"]["plan"]["plan_hash"]
                or approval["proposal_hash"] != digest(state["proposal"])
                or approval["evidence_hash"] != state["evidence_hash"]
                or approval["evaluation_id"] != state["attempt"]["measurement"]["evaluation_id"]
                or approval["checks_hash"] != digest(state["attempt"]["measurement"]["checks"])):
            raise ModelFault("approval_binding_mismatch")
        if allow_completed and ledger.execution(approval["approval_id"]):
            return approval
        revision, world = self._world(repo, state)
        if revision != review["world_revision"] or digest(world) != review["world_hash"]:
            raise ModelFault("approval_stale_state")
        return approval

    def authorize(self, state, approval_id):
        with Repository(self.flow.path) as repo:
            return self._authorize(repo, state, approval_id)

    def execute(self, state, approval_id, *, after_commit=None):
        import broker
        result = Attempt.model_validate(state["attempt"])
        with Repository(self.flow.path) as repo:
            approvals, journal = ApprovalStore(repo), BrokerStore(repo)
            # The persisted receipt is authoritative even if a graph checkpoint
            # was lost after commit. Never repeat a completed action.
            old = approvals.execution(approval_id)
            self._authorize(repo, state, approval_id, allow_completed=bool(old))
            if old:
                return old
            run_id = str(uuid5(UUID(approval_id), "offline-broker"))
            run = journal.run(run_id) or {"run_id": run_id, "cursor": 0, "status": "running", "offline_simulation": True}
            revision, world = self._world(repo, state)
            for index, action in enumerate(result.proposal.manual.actions):
                if index < run["cursor"]:
                    continue
                self.flow.remaining_for_run(state["run_id"])
                common = {key: getattr(action, key) for key in ("case_id", "environment_id", "correlation_id", "source_revision", "policy_version")}
                entry = ExecutionJournal(**common, plan_id=result.proposal.manual.plan.plan_id,
                    plan_revision=result.proposal.manual.plan.plan_revision, plan_hash=result.proposal.manual.plan.plan_hash,
                    action_id=action.action_id, idempotency_key=uuid5(UUID(run_id), str(action.action_id)),
                    status="running", summary="Offline approved action intent")
                journal.save(run, {"journal": entry.model_dump(mode="json"), "observation": {"before": world}})
                after = broker.projected(world, action)
                if action.operation == "replay_pending":
                    after["order"]["pending_result"] = None
                    after["outbox"][0]["status"] = "delivered"
                entry = entry.model_copy(update={"status": "succeeded", "summary": "Offline action committed atomically"})
                run = {**run, "cursor": index + 1,
                       "status": "succeeded" if index + 1 == len(result.proposal.manual.actions) else "running"}
                # State mutation and successful broker outcome share one local
                # transaction. Checkpoints cannot create/retract these effects.
                with repo._transaction():
                    repo._connection.execute("UPDATE orchestration_world SET revision=?,record=? WHERE run_id=?", (revision+1,json.dumps(after),state["run_id"]))
                    repo._connection.execute("INSERT INTO broker_journal(run_id,action_id,record) VALUES (?,?,?)",
                        (run_id,str(action.action_id),json.dumps({"journal": entry.model_dump(mode="json"), "changes": broker.differences(world,after)})))
                    repo._connection.execute("INSERT INTO broker_runs VALUES (?,?) ON CONFLICT(run_id) DO UPDATE SET record=excluded.record", (run_id,json.dumps(run)))
                revision, world = revision + 1, after
            receipt = {"approval_id": approval_id, "run_id": state["run_id"], "broker_run_id": run_id,
                       "status": "succeeded", "cursor": run["cursor"], "offline_simulation": True,
                       "final_revision": revision, "world_hash": digest(world)}
            approvals.save_execution(receipt)
            if after_commit:
                after_commit()
            return receipt

    def post_check(self, state):
        with Repository(self.flow.path) as repo:
            revision, world = self._world(repo, state)
        stable = revision == state["execution"]["final_revision"] and digest(world) == state["execution"]["world_hash"]
        continuity = (world["order"]["pending_result"] is None and world["broker_controls"]["active_connector"] == "integration_alt"
                      and set(world["route_scopes"]) == set(SCOPES))
        containment = "integration" in world["faults"]["restricted_aliases"]
        checks = {name: Check(status="passed" if stable and continuity and containment else "failed",
                              details={"source": "offline-sqlite-effect-fixture"}) for name in MANDATORY}
        if self.flow.run(state["run_id"])["fixture"] == "post_failure":
            checks["integrity.first_result"] = Check(status="failed", details={"reason": "controlled_offline_post_failure"})
        return {"mode": "offline-simulation", "passed": certifiable(checks),
                "checks": {name: check.model_dump(mode="json") for name, check in checks.items()},
                "restrictions_retained": world["faults"]["restricted_aliases"]}
