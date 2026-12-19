# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "review_ci.py"
PLAN = ROOT / "examples/ci/plan.csv"
OBS = ROOT / "examples/one-cycle.csv"
HEADER = "cycle,resource,position,participants\n"
CYCLE = "private-cycle,private-resource,2,3\n"
ROWS = OBS.read_text(encoding="utf-8").replace(
    "A-0-deployments-3-2,deployments", "private-cycle,private-resource"
)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory(prefix="private-workspace-")
        self.addCleanup(workspace.cleanup)
        self.folder = Path(workspace.name)
        self.plan = self.folder / "private-plan.csv"
        self.observations = self.folder / "private-records.csv"
        self.xml = self.folder / "private-report.xml"

    def invoke(self, *args):
        result = subprocess.run([sys.executable, "-B", SCRIPT, *args],
                                cwd=self.folder, capture_output=True, text=True)
        self.assertNotIn("private-", result.stdout + result.stderr)
        return result

    def check_report(self, expected, plan=HEADER + CYCLE, observations=ROWS):
        self.plan.write_text(plan, encoding="utf-8")
        self.observations.write_text(observations, encoding="utf-8")
        self.xml.unlink(missing_ok=True)
        result = self.invoke(self.plan, self.observations, "--junit", self.xml)
        self.assertEqual(result.returncode, expected, result.stderr)
        text = self.xml.read_text(encoding="utf-8")
        self.assertNotIn("private-", text)
        root = ET.fromstring(text)
        self.assertEqual(root.tag, "testsuites")
        for element in (root, root.find("testsuite")):
            self.assertEqual(element.get("tests"), "1")
            self.assertEqual(element.get("errors"), str(int(expected == 2)))
            self.assertEqual(element.get("failures"), str(int(expected == 1)))
        case, = root.findall("./testsuite/testcase")
        for key in ("classname", "name", "file", "time"):
            self.assertTrue(case.get(key))
        detail, = list(case)
        self.assertEqual(detail.tag, ("system-out", "failure", "error")[expected])
        self.assertEqual(detail.text, result.stdout.strip())
        return detail.text

    def test_bundled_example(self):
        result = self.invoke(PLAN, OBS, "--junit", self.xml)
        self.assertEqual(result.returncode, 0)
        self.assertIn("3 decisions, 2 observed reads, 0 differences", result.stdout)
        self.assertEqual(ET.parse(self.xml).find(".//system-out").text, result.stdout.strip())

    def test_two_planned_cycles(self):
        plan = HEADER + CYCLE + CYCLE.replace("cycle", "other")
        extra = ROWS.partition("\n")[2].replace("private-cycle", "private-other")
        self.assertIn("2 of 2", self.check_report(0, plan, ROWS + extra))

    def test_missing_whole_cycle(self):
        plan = HEADER + CYCLE + CYCLE.replace("cycle", "other")
        self.assertIn("1 of 2", self.check_report(2, plan))

    def test_invalid_plan(self):
        for plan in ("", HEADER, HEADER + CYCLE * 2, HEADER + "A,R,1,3\n",
                     HEADER + "A,R,2,2\n", HEADER + "A,R,2,+3\n"):
            with self.subTest(plan=plan):
                self.check_report(2, plan)

    def test_observations_disagree_with_plan(self):
        for old, new in (("cycle", "other"), ("resource", "other"), (",2,", ",3,"), (",3\n", ",4\n")):
            with self.subTest(old=old):
                self.check_report(2, HEADER + CYCLE.replace(old, new))

    def test_incomplete_invalid_and_duplicate_rows(self):
        for rows in (ROWS.splitlines()[0] + "\n", ROWS.rsplit("\n", 2)[0],
                     ROWS + ROWS.partition("\n")[2], ROWS.replace("deny,0", "deny,"),
                     ROWS.replace("deny,0", "deny,unknown"), ROWS.replace("101", "111")):
            with self.subTest(rows=rows):
                self.check_report(2, observations=rows)

    def test_read_or_decision_difference(self):
        for change in ("deny,1", "allow,0"):
            with self.subTest(change=change):
                self.check_report(1, observations=ROWS.replace("deny,0", change))

    def test_gateway_error_takes_precedence(self):
        rows = ROWS.replace("deny,0", "deny,1").replace("allow,1", "error,1", 1)
        self.assertIn("gateway reported an error", self.check_report(2, observations=rows))

    def test_unreadable_input_or_invalid_arguments(self):
        result = self.invoke(PLAN, self.observations, "--junit", self.xml)
        self.assertEqual(result.returncode, 2)
        self.assertIsNotNone(ET.parse(self.xml).find(".//error"))
        self.assertEqual(self.invoke(PLAN, OBS, "--private-argument").returncode, 2)

    def test_never_replace_an_existing_report_or_create_a_missing_input(self):
        self.xml.write_text("previous", encoding="utf-8")
        self.assertEqual(self.invoke(PLAN, OBS, "--junit", self.xml).returncode, 2)
        self.assertEqual(self.xml.read_text(encoding="utf-8"), "previous")
        missing_xml = self.folder / "private-missing.xml"
        self.assertEqual(self.invoke(PLAN, missing_xml, "--junit", missing_xml).returncode, 2)
        self.assertFalse(missing_xml.exists())
        self.assertEqual(self.invoke(PLAN, self.plan, "--junit", self.plan).returncode, 2)
        self.assertFalse(self.plan.exists())


if __name__ == "__main__":
    unittest.main()
