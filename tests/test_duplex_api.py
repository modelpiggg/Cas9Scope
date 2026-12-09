from __future__ import annotations

import unittest
import json
import re
from pathlib import Path
from unittest.mock import patch
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend import main as backend_main
from backend.schemas import DuplexTargetInterval, GuideTargetDuplexError, GuideTargetDuplexRequest, GuideTargetDuplexResponse


def invoke_endpoint(payload):
    body = json.dumps(payload).encode()
    sent = False
    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.request", "body": b"", "more_body": False}
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http", "path": "/api/analysis/guide-target", "raw_path": b"/api/analysis/guide-target", "query_string": b"", "headers": [(b"content-type", b"application/json")], "client": ("test", 1), "server": ("test", 80), "root_path": ""}
    coroutine = backend_main.analyze_guide_target(Request(scope, receive))
    try:
        result = coroutine.send(None)
    except StopIteration as completed:
        result = completed.value
    else:
        coroutine.close()
        raise AssertionError(f"Endpoint unexpectedly awaited external I/O: {result!r}")
    if isinstance(result, JSONResponse):
        return result.status_code, json.loads(result.body)
    return 200, result


class GuideTargetDuplexApiTests(unittest.TestCase):
    def setUp(self):
        self.body = {
            "duplex_schema_version": "1.0", "request_id": "duplex-api-test",
            "guide": {"sequence_raw": "AUGC", "molecule_type": "RNA", "orientation": "5_to_3", "source": "user_supplied", "completeness": "complete"},
            "target": {"sequence_raw": "GCAT", "molecule_type": "DNA", "orientation": "5_to_3", "strand_role": "TS", "source": "user_supplied", "completeness": "complete", "interval": {"start": 1, "end": 4, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}},
        }

    def test_valid_request_uses_independent_contract(self):
        self.assertTrue(any(getattr(route, "path", None) == "/api/analysis/guide-target" and "POST" in getattr(route, "methods", set()) for route in backend_main.app.routes))
        status, payload = invoke_endpoint(self.body)
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["duplex_schema_version"], "1.0")
        self.assertEqual(payload["analysis_evidence_source"], "user_supplied")
        self.assertEqual([c["target_position_5_to_3"] for c in payload["candidates"][0]["alignment_columns"]], [4, 3, 2, 1])
        GuideTargetDuplexResponse.model_validate(payload)

    def test_invalid_sequence_and_partial_guide_return_stable_error(self):
        invalid = {**self.body, "guide": {**self.body["guide"], "sequence_raw": "AU?"}}
        status, error = invoke_endpoint(invalid)
        self.assertEqual(status, 422)
        self.assertEqual(error["error_code"], "invalid_input")
        self.assertEqual(error["duplex_schema_version"], "1.0")
        self.assertEqual(error["details"]["invalid_characters"][0]["raw_offset"], 3)
        GuideTargetDuplexError.model_validate(error)
        partial = {**self.body, "guide": {**self.body["guide"], "completeness": "partial"}}
        status, error = invoke_endpoint(partial)
        self.assertEqual(status, 422)
        self.assertEqual(error["error_code"], "unsupported_parameter")

    def test_interval_bounds_version_and_unknown_fields_are_rejected(self):
        bad_interval = {**self.body, "target": {**self.body["target"], "interval": {"start": 0, "end": 4, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}}}
        self.assertEqual(invoke_endpoint(bad_interval)[1]["error_code"], "invalid_input")
        bad_version = {**self.body, "duplex_schema_version": "9.0"}
        self.assertEqual(invoke_endpoint(bad_version)[1]["error_code"], "unsupported_version")
        bad_profile = {**self.body, "scoring_profile_version": "0.9"}
        self.assertEqual(invoke_endpoint(bad_profile)[1]["error_code"], "unsupported_parameter")
        extra = {**self.body, "guess_pam": True}
        self.assertEqual(invoke_endpoint(extra)[1]["error_code"], "invalid_input")

    def test_interval_requires_json_integer_without_pydantic_coercion(self):
        for field in ("start", "end"):
            for invalid in (True, False, "1", 1.0, None):
                with self.subTest(field=field, value=invalid):
                    interval = {**self.body["target"]["interval"], field: invalid}
                    bad = {**self.body, "target": {**self.body["target"], "interval": interval}}
                    status, error = invoke_endpoint(bad)
                    self.assertEqual(status, 422)
                    self.assertEqual(error["error_code"], "invalid_input")
                    self.assertIn("message_zh", error)
                    with self.assertRaises(Exception):
                        DuplexTargetInterval.model_validate({"start": invalid, "end": 4, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"})
        self.assertEqual(DuplexTargetInterval.model_validate({"start": 1, "end": 4, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}).start, 1)
        accepted = {**self.body, "target": {**self.body["target"], "interval": {**self.body["target"]["interval"], "start": 1, "end": 4}}}
        self.assertEqual(invoke_endpoint(accepted)[0], 200)

    def test_typescript_duplex_contract_covers_response_schema_fields(self):
        root = Path(__file__).resolve().parents[1]
        schema = json.loads((root / "schemas/guide-target-response-v1.0.schema.json").read_text(encoding="utf-8"))
        ts = (root / "frontend/src/workbench/duplexApi.ts").read_text(encoding="utf-8")
        # The explicit TS model must mention every response property and every
        # nested object property in the generated Pydantic JSON Schema.
        def walk(node):
            if isinstance(node, dict):
                for key, value in node.get("properties", {}).items():
                    self.assertRegex(ts, rf"\b{re.escape(key)}\??\s*:", f"TypeScript contract omits schema property {key}")
                    walk(value)
                if "items" in node:
                    walk(node["items"])
                for branch in node.get("anyOf", []):
                    walk(branch)
                for definition in node.get("$defs", {}).values():
                    walk(definition)
                if "$ref" in node:
                    name = node["$ref"].rsplit("/", 1)[-1]
                    walk(schema.get("$defs", {}).get(name, {}))
        walk(schema)
        self.assertIn("DuplexPositionMappings", ts)
        self.assertIn("candidate_id: string", ts)

    def test_overflow_is_not_partial_success(self):
        with patch("cas9scope_mapping.duplex.MAX_OPTIMAL_TRACEBACKS", 1):
            body = {**self.body, "guide": {**self.body["guide"], "sequence_raw": "AAAA"}, "target": {**self.body["target"], "sequence_raw": "AAA", "interval": {"start": 1, "end": 3, "coordinate_system": "target_ts_5_to_3_1_based_inclusive"}}}
            status, payload = invoke_endpoint(body)
        self.assertEqual(status, 422)
        self.assertEqual(payload["error_code"], "candidate_limit_exceeded")
        self.assertTrue(payload["details"]["overflow"])
        self.assertFalse(payload["details"]["returned_candidates_complete"])
        self.assertNotIn("candidates", payload)

    def test_json_schemas_match_pydantic_contracts(self):
        root = Path(__file__).resolve().parents[1] / "schemas"
        pairs = [
            ("guide-target-request-v1.0.schema.json", GuideTargetDuplexRequest),
            ("guide-target-response-v1.0.schema.json", GuideTargetDuplexResponse),
            ("guide-target-error-v1.0.schema.json", GuideTargetDuplexError),
        ]
        for filename, model in pairs:
            with self.subTest(schema=filename):
                saved = json.loads((root / filename).read_text(encoding="utf-8"))
                expected = model.model_json_schema()
                expected["$schema"] = "https://json-schema.org/draft/2020-12/schema"
                self.assertEqual(saved, expected)


if __name__ == "__main__":
    unittest.main()
