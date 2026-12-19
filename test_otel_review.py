# SPDX-License-Identifier: Apache-2.0
"""Check sanitized gateway traces against the toolkit's separate CSV path."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import join_records
from examples.otel.review import GatewayExport

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "examples/join/plan.csv"
DEMO = ROOT / "examples/otel"
JSON = DEMO / "gateway.json"
COMPLETE = PLAN.with_name("complete.csv")


class OTelReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.trace = self.tmp / "private-name.json"
        self.doc = json.loads(JSON.read_text(encoding="utf-8"))
        self.scopes = self.doc["resourceSpans"][0]["scopeSpans"]
        self.spans = self.scopes[0]["spans"]

    def review(self, backend=COMPLETE):
        self.trace.write_text(json.dumps(self.doc), encoding="utf-8")
        return join_records.review(PLAN, GatewayExport(self.trace), backend)

    def cli(self, trace, backend):
        return subprocess.run(
            [sys.executable, "-I", "-B", DEMO / "review.py", PLAN, trace, backend, "--json"],
            text=True, cwd=self.tmp, capture_output=True, timeout=10,
        )

    def test_all_three_cli_results_equal_csv(self):
        for example, expected in (("complete", 0), ("difference", 1), ("gap", 2)):
            backend = PLAN.with_name(example + ".csv")
            result = self.cli(JSON, backend)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual((result.returncode, json.loads(result.stdout)),
                             join_records.review(PLAN, PLAN.with_name("gateway.csv"), backend))
            self.assertNotIn("objectA", result.stdout)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_cross_scope_order_does_not_determine_outcome(self):
        self.spans.reverse()
        self.scopes.append({"spans": [self.spans.pop()]})
        self.assertEqual(self.review()[0], 0)

    def test_missing_gateway_or_backend_never_confirms_no_read(self):
        self.spans.pop(1)
        code, report = self.review()
        self.assertEqual((code, report["complete_cycles"], report["missing_gateway"]), (2, 1, 1))
        self.spans.clear()
        code, report = self.review()
        self.assertEqual((code, report["complete_cycles"], report["missing_gateway"]), (2, 0, 6))
        backend = self.tmp / "backend.csv"
        lines = COMPLETE.read_text(encoding="utf-8").splitlines()
        backend.write_text("\n".join(row for row in lines if "no_read" not in row), encoding="utf-8")
        code, report = join_records.review(PLAN, GatewayExport(JSON), backend)
        self.assertEqual((code, report["confirmed_no_read"], report["missing_backend"]), (2, 0, 2))

    def test_duplicate_trace_identity_or_phase_rejected(self):
        first, second = self.spans[:2]
        self.spans[1] = dict(second, traceId=first["traceId"], spanId=first["spanId"])
        self.assertEqual(self.review()[1]["status"], "invalid")
        self.spans[1] = dict(second, attributes=first["attributes"])
        self.assertEqual(self.review()[1]["reason"], "duplicate_key")

    def test_collector_defaults_only_accept_empty_objects_in_their_own_positions(self):
        base = self.review()
        group = self.doc["resourceSpans"][0]
        group["resource"] = {}
        self.scopes[0]["scope"] = {}
        for span in self.spans:
            span["status"] = {}
        self.assertEqual(self.review(), base)
        for obj, key in ((group, "resource"), (self.scopes[0], "scope"),
                         (self.spans[0], "status")):
            for value in (None, [], "", {"extra": 1}):
                with self.subTest(field=key, value=value):
                    obj[key] = value
                    self.assertEqual(self.review()[1]["status"], "invalid")
            obj[key] = {}
        group["status"] = {}
        self.assertEqual(self.review()[1]["status"], "invalid")

    def test_strict_wire_shape_and_attribute_set(self):
        first = self.spans[0]
        attrs = first["attributes"]
        for change in (dict(kind=True), dict(spanId="0" * 16), dict(traceId="short"),
                       dict(startTimeUnixNano=1000), dict(endTimeUnixNano="2"),
                       dict(events=[]), dict(name="other"), dict(attributes=attrs + attrs[:1]),
                       dict(attributes=attrs[1:]), dict(attributes=attrs + [{"key": "caiaf.outcome",
                            "value": {"stringValue": "no_read"}}])):
            self.spans[0] = dict(first, **change)
            code, report = self.review()
            self.assertEqual((code, report["status"]), (2, "invalid"))

    def test_reject_duplicate_json_keys_and_keep_details_private(self):
        for data in ('{"resourceSpans":[],"resourceSpans":[]}', '{"private-value":42}', '{'):
            self.trace.write_text(data, encoding="utf-8")
            result = self.cli(self.trace, COMPLETE)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "invalid")
            self.assertNotIn("private", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
