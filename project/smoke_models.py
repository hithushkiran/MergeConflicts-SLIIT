"""Focused Block 12 offline tests. A network tripwire covers every test."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from carecontinuity.domain.contracts import CaseStatus
from carecontinuity.models.config import Limits, Settings, load_settings
from carecontinuity.models.contracts import ModelFault, ToolCall, Usage
from carecontinuity.models.gemini import Gemini, Turn, parse_response, ENDPOINT
from carecontinuity.models.ledger import Ledger
from carecontinuity.models.offline import Offline
from carecontinuity.models.runtime import Runtime
from carecontinuity.models.synthetic import smoke_case
from carecontinuity.models.tools import ToolContext
from carecontinuity.storage.repository import Repository

ROOT = Path(__file__).resolve().parents[1]


class AdapterDiagnosticsTests(unittest.TestCase):
    """Pure parser fixtures: no credentials or provider connection required."""

    def body(self, **updates):
        return {"model": "offline-parser-test", "status": "completed",
                "steps": [{"type": "model_output", "content": [{"type": "text", "text": "synthetic text"}]}],
                "usage": {"total_input_tokens": 9371, "total_output_tokens": 908,
                          "total_thought_tokens": 3184, "total_tokens": 13463}, **updates}

    def test_parser_rejection_categories(self):
        call = {"type": "function_call", "id": "call-1", "name": "read_evidence", "arguments": {}}
        fixtures = [
            ("invalid_envelope", [], ""),
            ("credential_echo", self.body(extra="PRIVATE_FIXTURE_KEY"), "PRIVATE_FIXTURE_KEY"),
            ("invalid_usage", self.body(usage={"total_tokens": -1}), ""),
            ("model_mismatch", self.body(model="different-model"), ""),
            ("unsupported_status", self.body(status="incomplete", finish_reason="MAX_TOKENS"), ""),
            ("invalid_steps", self.body(steps=[]), ""),
            ("invalid_step", self.body(steps=[None]), ""),
            ("invalid_tool_call", self.body(status="requires_action", steps=[{**call, "arguments": "not-an-object"}]), ""),
            ("invalid_output_content", self.body(steps=[{"type": "model_output", "content": [{"type": "image"}]}]), ""),
            ("unsupported_step_type", self.body(steps=[{"type": "unknown"}]), ""),
            ("status_tool_mismatch", self.body(steps=[call]), ""),
            ("invalid_text", self.body(steps=[{"type": "model_output", "content": [{"type": "text", "text": 12}]}]), ""),
            ("unsafe_output_marker", self.body(steps=[{"type": "model_output", "content": [{"type": "text", "text": "Bearer TEST_ONLY"}]}]), ""),
            ("empty_model_reply", self.body(steps=[{"type": "thought", "signature": "PRIVATE_OPAQUE_SIGNATURE"}]), ""),
            ("text_limit", self.body(steps=[{"type": "model_output", "content": [{"type": "text", "text": "x" * 8001}]}]), ""),
            ("too_many_tool_calls", self.body(status="requires_action", steps=[{**call, "id": str(i)} for i in range(5)]), ""),
            ("duplicate_tool_call_ids", self.body(status="requires_action", steps=[call, call]), ""),
        ]
        for category, body, secret in fixtures:
            with self.subTest(category=category):
                with self.assertRaisesRegex(ModelFault, "^invalid_provider_output$") as caught:
                    parse_response(body, "offline-parser-test", secret, diagnostics=True)
                diagnostic = caught.exception.provider_diagnostic
                self.assertEqual(diagnostic.category, category)
                self.assertEqual(set(diagnostic.model_dump()),
                                 {"category", "provider_status", "finish_reason", "has_text", "has_tool_calls", "has_provider_errors"})
                safe = diagnostic.model_dump_json()
                for forbidden in ("PRIVATE_FIXTURE_KEY", "PRIVATE_OPAQUE_SIGNATURE", "Bearer ", "synthetic text", "TEST_ONLY"):
                    self.assertNotIn(forbidden, safe)
                if category not in {"invalid_envelope", "credential_echo", "invalid_usage"}:
                    self.assertEqual(caught.exception.usage.total_tokens, 13463)
        with self.assertRaises(ModelFault) as caught:
            parse_response(self.body(status="incomplete"), "offline-parser-test")
        self.assertIsNone(caught.exception.provider_diagnostic)

    def test_finish_reason_presence_redaction_and_valid_boundaries(self):
        for finish, expected in (("MAX_TOKENS", "MAX_TOKENS"), (None, None), ("PRIVATE_FINISH_DETAIL", "unrecognized")):
            with self.subTest(finish=expected):
                with self.assertRaises(ModelFault) as caught:
                    parse_response(self.body(status="incomplete", finish_reason=finish), "offline-parser-test", diagnostics=True)
                diagnostic = caught.exception.provider_diagnostic
                self.assertEqual(diagnostic.finish_reason, expected)
                self.assertTrue(diagnostic.has_text)
                self.assertFalse(diagnostic.has_tool_calls)
                self.assertNotIn("PRIVATE_FINISH_DETAIL", diagnostic.model_dump_json())
        body = self.body(status="PRIVATE_STATUS_DETAIL", steps=[{"type": "function_call"}], finish_reason={"secret": "PRIVATE"})
        with self.assertRaises(ModelFault) as caught:
            parse_response(body, "offline-parser-test", diagnostics=True)
        self.assertEqual(caught.exception.provider_diagnostic.provider_status, "unrecognized")
        self.assertEqual(caught.exception.provider_diagnostic.finish_reason, "unrecognized")
        self.assertTrue(caught.exception.provider_diagnostic.has_tool_calls)
        self.assertFalse(caught.exception.provider_diagnostic.has_text)
        body = self.body(steps=[{"type": "model_output", "finish_reason": "STOP", "content": [{"type": "text", "text": "x" * 8000}]}])
        self.assertEqual(len(parse_response(body, "offline-parser-test", diagnostics=True).reply.text), 8000)
        # The diagnostic switch never changes success/failure or tool parsing.
        body = self.body(status="requires_action", steps=[{"type": "function_call", "id": "one", "name": "read_evidence", "arguments": {}}])
        self.assertEqual(parse_response(body, "offline-parser-test", diagnostics=True).reply,
                         parse_response(body, "offline-parser-test").reply)

    def test_documented_errors_presence_without_inferred_reason(self):
        for fields, expected in (({}, None), ({"errors": []}, False),
                ({"errors": [{"code": "PRIVATE_ERROR_URI", "message": "Bearer PRIVATE_ERROR_MESSAGE"}]}, True),
                ({"errors": "PRIVATE_MALFORMED_ERRORS"}, None)):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(ModelFault, "^invalid_provider_output$") as caught:
                    parse_response(self.body(status="incomplete", **fields), "offline-parser-test", diagnostics=True)
                diagnostic = caught.exception.provider_diagnostic
                self.assertEqual(diagnostic.category, "unsupported_status")
                self.assertEqual(diagnostic.provider_status, "incomplete")
                self.assertIsNone(diagnostic.finish_reason)
                self.assertEqual(diagnostic.has_provider_errors, expected)
                self.assertNotIn("PRIVATE", diagnostic.model_dump_json())
                self.assertNotIn("Bearer ", diagnostic.model_dump_json())
                with self.assertRaises(ModelFault) as disabled:
                    parse_response(self.body(status="incomplete", **fields), "offline-parser-test")
                self.assertIsNone(disabled.exception.provider_diagnostic)


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = ROOT / "runtime/models"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="offline-check-", dir=self.directory)
        self.path = Path(self.temp.name).resolve()
        assert self.path.is_relative_to(self.directory.resolve())
        self.db = self.path / "application.sqlite3"
        self.context, self.registry = smoke_case(self.db)
        self.ledger = Ledger(self.db)
        self.patches = [patch("socket.create_connection", side_effect=AssertionError("network_forbidden")),
                        patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("network_forbidden"))]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        assert self.path.is_relative_to(self.directory.resolve())
        self.temp.cleanup()

    def runtime(self, adapter=None, limits=None):
        return Runtime(adapter or Offline(), self.registry, self.context, self.ledger, limits or Limits())

    def call(self, **updates):
        data = {"call_id": "test-call", "name": self.registry.name,
                "arguments": {"case_id": str(self.context.case_id), "case_revision": 0}}
        return ToolCall(**{**data, **updates})

    async def test_offline_roundtrip_typed_and_unknown_usage(self):
        result = await self.runtime().round_trip()
        self.assertEqual(result.evidence_ids, [self.registry.reader.evidence.evidence_id])
        report = self.ledger.report(self.context.case_id)
        self.assertEqual((report["model_calls"], report["tool_calls"]), (2, 1))
        self.assertIsNone(report["usage"]["total_tokens"])
        self.assertIsNone(report["cost_usd"])
        self.assertTrue(all(call["duration_ms"] >= 0 for call in report["calls"]))
        self.assertTrue(all(call["model_id"] == "offline-test" for call in report["calls"]))

    async def test_invalid_arguments_and_unauthorized_tools(self):
        runtime = self.runtime(limits=Limits(tool_calls=10))
        for args in ({"case_id": "not-a-uuid", "case_revision": 0},
                     {"case_id": str(self.context.case_id), "case_revision": True},
                     {"case_id": str(self.context.case_id), "case_revision": 0, "url": "https://example.invalid"}):
            with self.assertRaisesRegex(ModelFault, "invalid_tool_arguments"):
                await runtime.tool(self.call(arguments=args))
        for name in ("approve", "execute_demo", "shell", "candidate_plan_test"):
            with self.assertRaisesRegex(ModelFault, "tool_not_authorized"):
                await runtime.tool(self.call(name=name))
        denied = ToolContext(self.context.case_id, 0, frozenset())
        self.assertEqual(self.registry.declarations(denied), [])
        with self.assertRaisesRegex(ModelFault, "tool_not_authorized"):
            self.registry.invoke(self.call(), denied)

    async def test_other_case_and_stale_evidence_rejected(self):
        runtime = self.runtime(limits=Limits(tool_calls=2))
        with self.assertRaisesRegex(ModelFault, "tool_case_scope_mismatch"):
            await runtime.tool(self.call(arguments={"case_id": str(uuid4()), "case_revision": 0}))
        with Repository(self.db) as repository:
            repository.transition_case(self.context.case_id, CaseStatus.INVESTIGATING, expected_revision=0)
        with self.assertRaisesRegex(ModelFault, "stale_case_evidence"):
            await runtime.tool(self.call())

    async def test_model_and_tool_budget_exhaustion(self):
        runtime = self.runtime(limits=Limits(model_calls=1, tool_calls=0))
        with self.assertRaisesRegex(ModelFault, "tool_budget_exhausted"):
            await runtime.round_trip()
        with self.assertRaisesRegex(ModelFault, "model_budget_exhausted"):
            await runtime.model({})
        self.assertEqual(self.ledger.report(self.context.case_id)["model_calls"], 1)

    async def test_atomic_shared_budgets_reopen_and_other_case(self):
        limits = Limits(model_calls=3, tool_calls=2)
        self.ledger.start(self.context.case_id, limits)
        def reserve(index):
            ledger = Ledger(self.db)
            try:
                ledger.reserve(self.context.case_id, "model" if index % 2 else "tool", "offline-test")
                return True
            except ModelFault:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            accepted = list(pool.map(reserve, range(40)))
        self.assertEqual(sum(accepted), 5)
        self.assertEqual((self.ledger.report(self.context.case_id)["model_calls"], self.ledger.report(self.context.case_id)["tool_calls"]), (3, 2))
        with self.assertRaisesRegex(ModelFault, "case_limits_cannot_be_reset"):
            self.ledger.start(self.context.case_id, Limits())
        other, _ = smoke_case(self.db)
        self.ledger.start(other.case_id, limits)
        self.assertEqual(Ledger(self.db).report(other.case_id)["model_calls"], 0)

    async def test_missing_configuration_and_no_fallback(self):
        with self.assertRaisesRegex(ModelFault, "live_configuration_missing"):
            load_settings(self.path / "missing.json", environ={})
        with self.assertRaisesRegex(ModelFault, "live_configuration_missing"):
            Gemini(Settings())
        secret = "secret-that-must-not-appear"
        config = self.path / "config.json"
        config.write_text(json.dumps({"api_key": secret, "model_id": "bad/path"}))
        with self.assertRaises(ModelFault) as caught:
            load_settings(config, environ={})
        self.assertNotIn(secret, str(caught.exception))

    async def test_request_timeout_discards_late_result(self):
        class Slow(Offline):
            async def generate(self, payload, timeout):
                await asyncio.sleep(1)
                return await super().generate(payload, timeout)
        runtime = self.runtime(Slow(), Limits(request_timeout_seconds=0.03))
        with self.assertRaisesRegex(ModelFault, "request_timeout"):
            await runtime.round_trip()
        report = self.ledger.report(self.context.case_id)
        self.assertEqual((report["model_calls"], report["tool_calls"]), (1, 0))
        self.assertEqual(report["calls"][0]["status"], "request_timeout")

    async def test_separate_tool_timeout_keeps_model_deadline_and_old_limits(self):
        limits=Limits(request_timeout_seconds=0.02,tool_timeout_seconds=0.2)
        runtime=self.runtime(limits=limits)
        read=self.registry.reader.read
        def slower(args):
            time.sleep(0.05)
            return read(args)
        with patch.object(self.registry.reader,"read",side_effect=slower):
            result=await runtime.tool(self.call())
        self.assertEqual(result.case_id,self.context.case_id)
        class Slow(Offline):
            async def generate(self,payload,timeout):
                await asyncio.sleep(0.06)
                return await super().generate(payload,timeout)
        runtime=Runtime(Slow(),self.registry,self.context,self.ledger,limits)
        with self.assertRaisesRegex(ModelFault,"request_timeout"):
            await runtime.model({})
        other,_=smoke_case(self.db)
        legacy=Limits()
        self.ledger.start(other.case_id,legacy)
        with self.ledger.connection() as db:
            stored=db.execute("SELECT limits FROM model_case_budgets WHERE case_id=?",(str(other.case_id),)).fetchone()[0]
        self.assertNotIn("tool_timeout_seconds",stored)
        self.ledger.start(other.case_id,Limits.model_validate_json(stored))

    async def test_blocking_io_does_not_delay_cli_shutdown(self):
        # Measure a complete inner asyncio.run, including executor shutdown,
        # not merely the await timeout. No HTTP connection is made.
        release = threading.Event()
        adapter = Gemini(Settings(api_key="offline-private-sentinel"))
        def blocked(*args):
            release.wait(3)
            return {}
        runtime = self.runtime(adapter, Limits(request_timeout_seconds=0.03))
        try:
            with patch.object(adapter, "_post", side_effect=blocked):
                started = time.monotonic()
                with self.assertRaisesRegex(ModelFault, "request_timeout"):
                    await asyncio.to_thread(lambda: asyncio.run(runtime.round_trip()))
                self.assertLess(time.monotonic() - started, 1)
        finally:
            release.set()
        self.assertEqual(self.ledger.report(self.context.case_id)["tool_calls"], 0)
        context, registry = smoke_case(self.db)
        runtime = Runtime(Offline(), registry, context, self.ledger, Limits(request_timeout_seconds=0.03))
        release = threading.Event()
        read = registry.reader.read
        def blocked_tool(args):
            release.wait(3)
            return read(args)
        call = ToolCall(call_id="late-read", name=registry.name,
                        arguments={"case_id": str(context.case_id), "case_revision": 0})
        try:
            with patch.object(registry.reader, "read", side_effect=blocked_tool):
                started = time.monotonic()
                with self.assertRaisesRegex(ModelFault, "request_timeout"):
                    await asyncio.to_thread(lambda: asyncio.run(runtime.tool(call)))
                self.assertLess(time.monotonic() - started, 1)
        finally:
            release.set()
        self.assertEqual(self.ledger.report(context.case_id)["model_calls"], 0)

    async def test_case_deadline_and_shared_cancellation(self):
        class Slow(Offline):
            async def generate(self, payload, timeout):
                await asyncio.sleep(1)
        runtime = self.runtime(Slow(), Limits(case_timeout_seconds=0.03))
        with self.assertRaisesRegex(ModelFault, "case_deadline_exhausted"):
            await runtime.round_trip()
        other, registry = smoke_case(self.db)
        runtime = Runtime(Slow(), registry, other, self.ledger, Limits())
        task = asyncio.create_task(runtime.round_trip())
        await asyncio.sleep(0.01)
        Ledger(self.db).cancel(other.case_id)
        with self.assertRaisesRegex(ModelFault, "case_cancelled"):
            await task
        self.assertEqual(self.ledger.report(other.case_id)["tool_calls"], 0)

    async def test_malformed_provider_output_no_retry_and_usage_recorded(self):
        class Bad(Offline):
            async def generate(self, payload, timeout):
                return parse_response({"model": self.model_id, "status": "incomplete", "steps": [],
                    "usage": {"total_input_tokens": 5, "total_output_tokens": 2, "total_tokens": 7}}, self.model_id)
        with self.assertRaisesRegex(ModelFault, "invalid_provider_output"):
            await self.runtime(Bad()).round_trip()
        report = self.ledger.report(self.context.case_id)
        self.assertEqual(report["model_calls"], 1)
        self.assertEqual(report["usage"]["total_tokens"], 7)
        self.assertEqual(report["tool_calls"], 0)

    async def test_opt_in_provider_diagnostics_through_runtime(self):
        for enabled in (False, True):
            context, registry = smoke_case(self.db)
            adapter = Gemini(Settings(api_key="offline-private-sentinel"), diagnostics=enabled)
            body = {"model": adapter.model_id, "status": "incomplete", "finish_reason": "MAX_TOKENS",
                    "steps": [{"type": "model_output", "content": [{"type": "text", "text": "DO_NOT_SAVE_PARTIAL_TEXT"}]}],
                    "usage": {"total_input_tokens": 9371, "total_output_tokens": 908,
                              "total_thought_tokens": 3184, "total_tokens": 13463}}
            runtime = Runtime(adapter, registry, context, self.ledger, Limits())
            with patch.object(adapter, "_post", return_value=body) as post:
                with self.assertRaisesRegex(ModelFault, "^invalid_provider_output$") as caught:
                    await runtime.round_trip()
                self.assertEqual(post.call_count, 1)
            diagnostic = caught.exception.provider_diagnostic
            self.assertEqual(diagnostic is not None, enabled)
            if enabled:
                self.assertEqual(diagnostic.category, "unsupported_status")
                self.assertEqual(diagnostic.finish_reason, "MAX_TOKENS")
            report = self.ledger.report(context.case_id)
            self.assertEqual((report["model_calls"], report["tool_calls"]), (1, 0))
            self.assertEqual(report["usage"]["total_tokens"], 13463)
            self.assertNotIn("DO_NOT_SAVE_PARTIAL_TEXT", json.dumps(report))

    async def test_final_invalid_json_and_invented_evidence(self):
        for text in ("not-json", json.dumps({"case_id": str(self.context.case_id), "evidence_ids": [str(uuid4())], "summary": "unsupported reference"})):
            context, registry = smoke_case(self.db)
            class BadFinal(Offline):
                async def generate(self, payload, timeout):
                    turn = await super().generate(payload, timeout)
                    return Turn(turn.reply.model_copy(update={"text": text}), turn.steps) if turn.reply.text else turn
            runtime = Runtime(BadFinal(), registry, context, self.ledger, Limits())
            with self.assertRaisesRegex(ModelFault, "invalid_final_model_output"):
                await runtime.round_trip()
            self.assertEqual(self.ledger.report(context.case_id)["model_calls"], 2)

    async def test_gemini_wire_roundtrip_signatures_and_safe_telemetry(self):
        key, signature = "test-private-key-never-log", "opaque-signature-never-log"
        adapter = Gemini(Settings(api_key=key))
        captured = []
        evidence = self.registry.reader.evidence
        thought = {"type": "thought", "signature": signature}
        def open_request(request, timeout):
            self.assertEqual(request.full_url, ENDPOINT)
            self.assertEqual(request.get_header("X-goog-api-key"), key)
            payload = json.loads(request.data)
            self.assertNotIn(key, json.dumps(payload))
            captured.append(payload)
            if len(captured) == 1:
                steps = [thought, {"type": "function_call", "id": "call-1", "name": self.registry.name,
                    "arguments": {"case_id": str(self.context.case_id), "case_revision": 0}}]
            else:
                self.assertEqual(payload["response_format"]["mime_type"], "application/json")
                self.assertEqual(payload["response_format"]["schema"]["properties"]["evidence_ids"]["items"]["enum"], [str(evidence.evidence_id)])
                self.assertEqual(payload["input"][1], thought)
                self.assertEqual(payload["input"][-1]["call_id"], "call-1")
                steps = [{"type": "model_output", "content": [{"type": "text", "text": json.dumps({
                    "case_id": str(self.context.case_id), "evidence_ids": [str(evidence.evidence_id)], "summary": "Synthetic observations read."})}]}]
            return io.BytesIO(json.dumps({"model": adapter.model_id, "status": "requires_action" if len(captured) == 1 else "completed",
                "steps": steps, "usage": {"total_input_tokens": 4, "total_output_tokens": 2, "total_thought_tokens": 1, "total_tokens": 7}}).encode())
        class Opener:
            open = staticmethod(open_request)
        with patch("carecontinuity.models.gemini.build_opener", return_value=Opener()):
            await self.runtime(adapter).round_trip()
        report = self.ledger.report(self.context.case_id)
        self.assertEqual(report["usage"]["total_tokens"], 14)
        self.assertEqual(len(captured), 2)
        self.assertNotIn(key, json.dumps(report))
        self.assertNotIn(signature, json.dumps(report))
        self.assertNotIn("Authorization", json.dumps(report))

    async def test_provider_error_and_key_echo_suppressed(self):
        key = "private-credential-sentinel"
        adapter = Gemini(Settings(api_key=key))
        class Broken:
            def open(self, *args, **kwargs):
                raise RuntimeError(key + " Authorization raw-response")
        with patch("carecontinuity.models.gemini.build_opener", return_value=Broken()):
            with self.assertRaisesRegex(ModelFault, "provider_request_failed"):
                await self.runtime(adapter).round_trip()
        self.assertNotIn(key, json.dumps(self.ledger.report(self.context.case_id)))
        with self.assertRaisesRegex(ModelFault, "invalid_provider_output") as caught:
            parse_response({"diagnostic": key}, adapter.model_id, key)
        self.assertNotIn(key, str(caught.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
