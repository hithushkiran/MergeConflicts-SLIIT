"""Block 16: offline ASGI requests, actual graph/checkpoints/approvals/journals."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4
import httpx

ROOT = Path(__file__).resolve().parents[1]
with patch.dict(os.environ, {"CARECONTINUITY_OPERATOR_API": "0"}):
    from carecontinuity.api import create_app
from carecontinuity.operator.backend import Backend, OfflineBackend
from carecontinuity.operator.service import Service
from carecontinuity.operator.contracts import ApiFault
from carecontinuity.models.config import Limits
from types import SimpleNamespace
from uuid import UUID

TOKEN = "o" * 43
ADMIN = "a" * 43
HEADERS = {"Authorization": "Bearer " + TOKEN}


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = ROOT / "runtime/operator-tests"
        root.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.folder = Path(self.temp.name)
        self.patches = [patch("carecontinuity.security.load_credentials", return_value={"operator": TOKEN}),
            patch("carecontinuity.security.logger.info"),
            patch("carecontinuity.models.gemini.Gemini._post", side_effect=AssertionError("provider_forbidden")),
            patch("socket.create_connection", side_effect=AssertionError("network_forbidden")),
            patch("subprocess.run", side_effect=AssertionError("docker_forbidden"))]
        for p in self.patches:
            p.start()
        self.service = None
        await self.open()

    async def open(self, backend=None):
        self.backend = backend or OfflineBackend(self.folder)
        self.service = Service(self.folder, self.backend)
        self.app = create_app(self.service, enabled=True)
        self.life = self.app.router.lifespan_context(self.app)
        await self.life.__aenter__()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://offline.test", headers=HEADERS)

    async def close(self):
        await self.client.aclose()
        await asyncio.to_thread(lambda: self.service.executor.shutdown(wait=True))
        await self.life.__aexit__(None, None, None)
        self.service = None

    async def asyncTearDown(self):
        if self.service:
            await self.close()
        for p in reversed(self.patches):
            p.stop()
        self.temp.cleanup()

    async def load(self):
        result = await self.client.post("/operator/environments/demo/scenario/load", json={"fixture": "dev02"})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    async def start(self):
        source = await self.load()
        result = await self.client.post("/operator/runs", json={"case_id": source["case_id"], "source_revision": source["revision"]})
        self.assertEqual(result.status_code, 202, result.text)
        return result.json()

    async def wait(self, run_id, statuses):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            result = (await self.client.get(f"/operator/runs/{run_id}")).json()
            if result["status"] in statuses:
                return result
            if result["status"] in {"escalated", "interrupted", "cancelled", "budget_exhausted", "rejected"}:
                self.fail("unexpected terminal status: " + str(result))
            await asyncio.sleep(0.02)
        self.fail("run did not progress: " + str(result))

    async def review(self, run_id):
        await self.wait(run_id, {"awaiting_approval"})
        result = await self.client.get(f"/operator/runs/{run_id}/plan")
        self.assertEqual(result.status_code, 200, result.text)
        data = result.json()
        plan = data["plan"]["manual"]["plan"]
        return {"review_id": data["review"]["review_id"], "plan_hash": plan["plan_hash"], "plan_revision": plan["plan_revision"]}

    async def test_prompt_start_progress_cancel_and_conflicting_routes(self):
        entered, release = threading.Event(), threading.Event()
        original = self.backend.run
        def blocked(record, resume, progress):
            entered.set()
            release.wait(5)
            return original(record, resume, progress)
        self.backend.run = blocked
        source = await self.load()
        request = {"case_id": source["case_id"], "source_revision": source["revision"]}
        try:
            start = time.monotonic()
            response = await self.client.post("/operator/runs", json=request)
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 0.5)
            self.assertEqual(response.status_code, 202)
            run = response.json()
            await self.wait(run["run_id"], {"running"})
            for path, body in [("/operator/runs", request), ("/operator/environments/candidate/scenario/reset", {}),
                ("/operator/environments/demo/scenario/load", {"fixture": "dev02"}),
                ("/operator/environments/demo/orders", {"patient_id": "cc-b05-patient-1", "idempotency_key": str(uuid4())}),
                ("/operator/environments/demo/orders/cc-order-" + "0" * 32 + "/process", {"message_sequence": 1})]:
                conflict = await self.client.post(path, json=body)
                self.assertEqual(conflict.status_code, 409, conflict.text)
                self.assertEqual(conflict.json()["error"], "mutation_conflict")
            self.assertEqual((await self.client.post(f"/operator/runs/{run['run_id']}/cancel")).status_code, 202)
            release.set()
            await self.wait(run["run_id"], {"cancelled"})
            self.assertEqual((await self.client.post("/operator/environments/demo/scenario/reset")).status_code, 200)
            print(f"observed start latency {elapsed:.4f}s while graph worker blocked", flush=True)
        finally:
            release.set()

    async def test_cancel_racing_worker_start_is_not_lost(self):
        entered, release = threading.Event(), threading.Event()
        original = self.service.records.get
        first = True
        def delayed(identifier):
            nonlocal first
            value = original(identifier)
            if first and threading.current_thread().name.startswith("carecontinuity-operator"):
                first = False
                entered.set(); release.wait(5)
            return value
        self.service.records.get = delayed
        try:
            with patch.object(self.backend, "run", side_effect=AssertionError("cancelled_before_start")) as work:
                run = await self.start()
                self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                await self.client.post(f"/operator/runs/{run['run_id']}/cancel")
                release.set()
                await self.wait(run["run_id"], {"cancelled"})
                work.assert_not_called()
        finally:
            release.set()

    async def test_success_auth_review_journal_duplicate_export_and_cursor(self):
        run = await self.start(); identifier = run["run_id"]
        binding = await self.review(identifier)
        overview = (await self.client.get('/operator/status')).json()
        self.assertEqual(overview['backend_mode'], 'offline-simulation')
        self.assertTrue(overview['mutation_busy'])
        self.assertEqual(overview['active_run']['run_id'], identifier)
        findings = (await self.client.get(f"/operator/runs/{identifier}/findings")).json()
        self.assertTrue(findings["security"]); self.assertTrue(findings["workflow"])
        evidence = (await self.client.get(f'/operator/runs/{identifier}/evidence')).json()
        self.assertTrue(evidence)
        self.assertTrue(set(findings['security']['finding']['evidence_ids']) <= {e['evidence_id'] for e in evidence})
        measured = (await self.client.get(f"/operator/runs/{identifier}/validation")).json()["validation"]
        self.assertEqual(len(measured["checks"]), 15)
        self.assertTrue(all(c["status"] == "passed" for c in measured["checks"].values()))
        self.assertEqual((await self.client.post(f"/operator/runs/{identifier}/resume", json={})).status_code, 409)
        wrong = {**binding, "plan_hash": "0" * 64}
        self.assertEqual((await self.client.post(f"/operator/runs/{identifier}/approve", json=wrong)).status_code, 409)
        self.assertEqual((await self.client.post(f"/operator/runs/{identifier}/approve", json=binding, headers={"Authorization": "Bearer invalid"})).status_code, 401)
        approved = await self.client.post(f"/operator/runs/{identifier}/approve", json=binding)
        self.assertEqual(approved.status_code, 200, approved.text)
        approval_id = approved.json()["approval_id"]
        self.assertEqual((await self.client.get(f'/operator/runs/{identifier}/plan')).json()['decision']['approval_id'], approval_id)
        result = await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": approval_id})
        self.assertEqual(result.status_code, 202, result.text)
        await self.wait(identifier, {"succeeded"})
        with self.backend.flow.connection() as db:
            before = db.execute("SELECT COUNT(*) FROM broker_journal").fetchone()[0]
        counts = self.backend.flow.report(run["case_id"])
        self.assertEqual(before, 16)
        self.assertEqual(len((await self.client.get(f"/operator/runs/{identifier}/validation")).json()["journal"]), 16)
        self.assertEqual((await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": approval_id})).status_code, 202)
        with self.backend.flow.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM broker_journal").fetchone()[0], before)
        self.assertEqual(self.backend.flow.report(run["case_id"]), counts)
        cursor, events = 0, []
        while True:
            page = (await self.client.get(f"/operator/cases/{run['case_id']}/events", params={"after": cursor, "limit": 2})).json()
            if not page["events"]:
                self.assertEqual(page["next_cursor"], cursor); break
            self.assertTrue(all(e["sequence"] > cursor for e in page["events"]))
            events.extend(page["events"]); cursor = page["next_cursor"]
        self.assertEqual([e["sequence"] for e in events], sorted({e["sequence"] for e in events}))
        self.assertIn("node", [e["kind"] for e in events])
        original = self.backend.inspect
        def tainted(record):
            state = original(record)
            state["security"]["admin_credentials"] = ADMIN
            state["security"]["evaluator_only"] = {"feasibility": "private-answer"}
            state["security"]["summary"] = "untrusted Bearer " + ADMIN
            state["security"][ADMIN] = "credential used as an untrusted object key"
            return state
        self.backend.inspect = tainted
        for format in ("json", "csv"):
            export = await self.client.get(f"/operator/runs/{identifier}/export", params={"format": format})
            self.assertEqual(export.status_code, 200, export.text)
            for forbidden in (ADMIN, TOKEN, "private-answer", "admin_credentials", "evaluator_only", "Bearer "):
                self.assertNotIn(forbidden, export.text)
            self.assertIn("[REDACTED]", export.text)
        self.assertEqual((await self.client.get(f"/operator/runs/{identifier}/export", headers={"Authorization": ""})).status_code, 401)
        # Simulate process loss after graph/journal commit, before the API receipt.
        self.service.records.update(identifier, status="running", phase="simulated_lost_api_receipt")
        await self.close(); await self.open()
        self.assertEqual((await self.client.get(f"/operator/runs/{identifier}")).json()["status"], "interrupted")
        replay = await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": approval_id})
        self.assertEqual(replay.status_code, 202, replay.text)
        await self.wait(identifier, {"succeeded"})
        with self.backend.flow.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM broker_journal").fetchone()[0], 16)
        self.assertEqual(self.backend.flow.report(run["case_id"]), counts)

    async def test_rejection_catalog_and_case_reads(self):
        run = await self.start(); identifier = run["run_id"]
        binding = await self.review(identifier)
        for path in ("/operator/environments", "/operator/environments/demo/patients", "/operator/environments/demo/orders",
                     "/operator/cases", f"/operator/cases/{run['case_id']}"):
            result = await self.client.get(path)
            self.assertEqual(result.status_code, 200, result.text)
        result = await self.client.post(f"/operator/runs/{identifier}/reject", json=binding)
        self.assertEqual(result.status_code, 200, result.text)
        refused = await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": result.json()["approval_id"]})
        self.assertEqual(refused.status_code, 409)
        with self.backend.flow.connection() as db:
            self.assertEqual(db.execute("SELECT revision FROM orchestration_world WHERE run_id=?", (identifier,)).fetchone()[0], 0)
        self.assertEqual((await self.client.post("/operator/environments/demo/scenario/reset")).status_code, 200)

    async def test_restart_reconciles_and_cannot_bypass_stored_approval(self):
        run = await self.start(); identifier = run["run_id"]
        binding = await self.review(identifier)
        self.service.records.update(identifier, status="running", phase="simulated_process_loss")
        counts = self.backend.flow.report(run["case_id"])
        await self.close(); await self.open()
        self.assertEqual((await self.client.get(f"/operator/runs/{identifier}")).json()["status"], "interrupted")
        self.assertEqual((await self.client.post("/operator/environments/demo/scenario/reset")).status_code, 409)
        denied = await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": str(uuid4())})
        self.assertEqual(denied.status_code, 409, denied.text)
        self.assertEqual((await self.client.post(f"/operator/runs/{identifier}/resume", json={"approved": True})).status_code, 422)
        self.assertEqual((await self.client.get(f"/operator/runs/{identifier}", headers={"Authorization": ""})).status_code, 401)
        decision = await self.client.post(f"/operator/runs/{identifier}/approve", json=binding)
        self.assertEqual(decision.status_code, 200, decision.text)
        resumed = await self.client.post(f"/operator/runs/{identifier}/resume", json={"approval_id": decision.json()["approval_id"]})
        self.assertEqual(resumed.status_code, 202, resumed.text)
        await self.wait(identifier, {"succeeded"})
        self.assertEqual(self.backend.flow.report(run["case_id"]), counts)
        events = (await self.client.get(f"/operator/cases/{run['case_id']}/events")).json()["events"]
        self.assertIn("recovered", [e["kind"] for e in events])

    async def test_missing_checkpoint_uncertain_intent_errors_and_second_worker(self):
        source = await self.load()
        record = self.service.records.create({"case_id": source["case_id"], "source_revision": source["revision"], "environment": "demo"})
        await self.close(); await self.open()
        result = await self.client.post(f"/operator/runs/{record['run_id']}/resume", json={})
        self.assertEqual(result.status_code, 409, result.text)
        self.assertEqual(result.json()["error"], "checkpoint_required")
        second = Service(self.folder, self.backend)
        try:
            with self.assertRaises(Exception):
                second.startup()
        finally:
            second.executor.shutdown(wait=True)
        self.assertEqual((await self.client.post(f"/operator/runs/{record['run_id']}/cancel")).status_code, 202)
        await self.client.post("/operator/environments/demo/scenario/reset")
        run = await self.start(); await self.review(run["run_id"])
        self.backend.flow.save(run["run_id"], "candidate:synthetic-unknown:intent", {"plan_hash": "0" * 64})
        self.service.records.update(run["run_id"], status="interrupted")
        result = await self.client.post(f"/operator/runs/{run['run_id']}/resume", json={})
        self.assertEqual(result.json()["error"], "candidate_outcome_uncertain_requires_review")
        await self.client.post(f"/operator/runs/{run['run_id']}/cancel")
        self.assertEqual((await self.client.post("/operator/environments/demo/scenario/reset")).status_code, 409)
        invalid = await self.client.post("/operator/runs", json={"api_key": ADMIN})
        self.assertEqual(invalid.status_code, 422); self.assertNotIn(ADMIN, invalid.text)
        self.assertEqual(invalid.json()["correlation_id"], invalid.headers["X-Correlation-ID"])
        missing = await self.client.get("/operator/does-not-exist")
        self.assertEqual(missing.json()["error"], "route_not_found")
        with patch.object(self.backend, "catalog", side_effect=RuntimeError(ADMIN)):
            error = await self.client.get("/operator/environments")
            self.assertEqual(error.status_code, 503); self.assertNotIn(ADMIN, error.text)
        # Denied requests are stopped before a backend read/write.
        with patch.object(self.backend, "catalog", side_effect=AssertionError("must_not_read")):
            self.assertEqual((await self.client.get("/operator/environments", headers={"Authorization": "Bearer " + ADMIN})).status_code, 401)

    async def test_host_bridge_reuses_case_budget_and_checkpoint_paths(self):
        source = await self.load()
        shared = self.backend.flow.shared(UUID(source["case_id"]), 1)
        isolated_root = self.folder / "isolated-host"
        with patch("carecontinuity.operator.backend.ROOT", isolated_root):
            real = Backend(self.folder / "api-only")
            self.assertEqual(real.flow.path, isolated_root / "runtime/orchestration/stack-graph.sqlite3")
            self.assertEqual(real.checkpoints, isolated_root / "runtime/orchestration/stack-checkpoints.sqlite3")
            real.flow.create(shared, uuid4(), Limits(model_calls=13, tool_calls=5, case_timeout_seconds=180))
            with real.flow.connection() as db:
                before = db.execute("SELECT * FROM model_case_budgets").fetchall()
            fake = SimpleNamespace(status=lambda:{"case_id":source["case_id"], "revision":source["revision"], "phase":"loaded"})
            with patch("carecontinuity.operator.backend.host_modules", return_value=(None,None,None)):
                with self.assertRaisesRegex(ApiFault,"case_already_bound_to_graph_run"):
                    real.initialize({"run_id":str(uuid4()),"case_id":source["case_id"],"source_revision":source["revision"]},fake)
            with real.flow.connection() as db:
                self.assertEqual(db.execute("SELECT * FROM model_case_budgets").fetchall(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
