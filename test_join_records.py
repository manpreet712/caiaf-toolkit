# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

import join_records as adapter


ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "examples" / "join"


class JoinTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="private-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.files = [self.root / ("private-" + name + ".csv")
                      for name in ("plan", "gateway", "complete")]
        for path in self.files:
            contents = (DEMO / path.name.removeprefix("private-")).read_text(encoding="utf-8")
            self.save(path, contents.replace("objectA", "private-object"))
        self.plan, self.gateway, self.backend = self.files

    def save(self, path, text):
        path.write_text(text, encoding="utf-8")

    def edit(self, path, before, after):
        text = path.read_text(encoding="utf-8")
        self.assertIn(before, text)
        self.save(path, text.replace(before, after, 1))

    def check(self, code, **expected):
        actual, result = adapter.review(*self.files)
        self.assertEqual(actual, code, result)
        self.assertNotIn("private-", json.dumps(result) + adapter.describe(result))
        for key, value in expected.items():
            self.assertEqual(result[key], value, result)

    def run_cli(self, *args):
        result = subprocess.run([sys.executable, "-B", ROOT / "join_records.py", *args],
                                cwd=self.root, capture_output=True, text=True)
        self.assertNotIn("private-", result.stdout + result.stderr)
        return result

    def test_exact_join_is_order_independent(self):
        original = adapter.review(*self.files)
        for path in self.files:
            header, *rows = path.read_text(encoding="utf-8").splitlines()
            self.save(path, "\n".join([header, *reversed(rows)]))
        self.assertEqual(adapter.review(*self.files), original)
        self.check(0, complete_cycles=2, planned_phases=6, confirmed_reads=4, confirmed_no_read=2)

    def test_difference_counts_only_complete_cycles(self):
        self.edit(self.backend, "no_read", "read")
        self.check(1, differences_in_complete_cycles=1)
        self.edit(self.backend, "no_read", "unknown")
        self.check(2, status="incomplete", differences_in_complete_cycles=1,
                   unknown_backend=1, confirmed_no_read=0, complete_cycles=1)

    def test_no_observations_preserves_denominator(self):
        for path in [self.backend, self.gateway]:
            self.save(path, path.read_text(encoding="utf-8").splitlines()[0] + "\n")
        self.check(2, missing_gateway=6, missing_backend=6, complete_cycles=0,
                   planned_cycles=2, differences_in_complete_cycles=None, confirmed_no_read=0)

    def test_absent_entire_cycle(self):
        for path in [self.backend, self.gateway]:
            self.save(path, "".join(line for line in path.read_text(encoding="utf-8").splitlines(True)
                                    if not line.startswith("b,")))
        self.check(2, missing_backend=3, missing_gateway=3, planned_cycles=2, complete_cycles=1)

    def test_missing_backend_is_never_a_negative(self):
        self.edit(self.backend, "b,objectB,absent,no_read\n", "")
        self.check(2, missing_backend=1, unknown_backend=0, confirmed_no_read=1)
        self.edit(self.gateway, "1101", "1111")
        self.check(2, reason="grant_mismatch")

    def test_gateway_error(self):
        self.edit(self.gateway, "deny", "error")
        self.check(2, gateway_errors=1, confirmed_no_read=2, complete_cycles=1)

    def test_invalid_inputs(self):
        for path, before, after, reason in [
            (self.plan, "2,3", "3,3", "unreadable_or_invalid_csv"),
            (self.plan, "objectB", "object B", "invalid_label"),
            (self.gateway, "deny", "DENY", "invalid_decision"),
            (self.gateway, "b,", "private-unplanned,", "unplanned_key"),
            (self.gateway, "101", "0101", "grant_mismatch"),
            (self.backend, "present", "other", "unplanned_key"),
            (self.backend, "outcome", "private-data", "unreadable_or_invalid_csv"),
            (self.backend, "no_read", "0", "invalid_outcome"),
            (self.backend, "objectB", "private-other", "resource_mismatch"),
            (self.gateway, "objectB", "private-other", "resource_mismatch"),
        ]:
            with self.subTest(before=before, after=after):
                previous = path.read_bytes()
                self.edit(path, before, after)
                self.check(2, reason=reason)
                path.write_bytes(previous)

    def test_duplicate_and_conflicting_keys(self):
        for path in [self.gateway, self.backend]:
            previous = path.read_text(encoding="utf-8")
            row = previous.splitlines()[1]
            self.save(path, previous + row)
            self.check(2, reason="duplicate_key")
            self.save(path, previous + row.replace("allow", "deny").replace("no_read", "read"))
            self.check(2, reason="conflicting_key")
            self.save(path, previous)

    def test_junit_and_json(self):
        for demo, code, status, tag in [("complete", 0, "match", "system-out"),
                                        ("difference", 1, "difference", "failure"),
                                        ("gap", 2, "incomplete", "error")]:
            path = self.root / (demo + ".xml")
            result = self.run_cli("--demo", demo, "--json", "--junit", path)
            self.assertEqual(result.returncode, code)
            self.assertEqual(json.loads(result.stdout)["status"], status)
            self.assertIsNotNone(ET.parse(path).find(".//" + tag))

    def test_cli_privacy_and_no_overwrite(self):
        report = self.root / "private-report.xml"
        self.edit(self.backend, "no_read", "private-invalid")
        result = self.run_cli(*self.files, "--junit", report)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("private-", report.read_text(encoding="utf-8"))
        original = report.read_bytes()
        self.assertEqual(self.run_cli("--demo", "complete", "--junit", report).returncode, 2)
        self.assertEqual(report.read_bytes(), original)
        self.assertEqual(self.run_cli("--demo", "complete", *self.files).returncode, 2)
        self.assertEqual(self.run_cli("--private-option").returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)
