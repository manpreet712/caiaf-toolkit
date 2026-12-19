# SPDX-License-Identifier: Apache-2.0
"""Compare a predeclared CAIAF plan with recorded reads and write a new JUnit report."""

import argparse
import csv
from pathlib import Path
import sys
from time import perf_counter
from xml.etree import ElementTree as ET

if __package__:
    from . import caiaf
else:
    import caiaf


PLAN_FIELDS = "cycle resource position participants".split()


def read_plan(path):
    plan = {}
    for row in caiaf.rows(path, PLAN_FIELDS):
        cycle = row["cycle"]
        position, size = int(row["position"]), int(row["participants"])
        if cycle in plan or not 1 < position < size:
            raise ValueError("invalid plan")
        if row["position"] != str(position) or row["participants"] != str(size):
            raise ValueError("expected decimal counts")
        plan[cycle] = (row["resource"], row["position"], size)
    if not plan:
        raise ValueError("empty plan")
    return plan


def review(plan_path, observations):
    try:
        plan = read_plan(plan_path)
    except (OSError, ValueError, csv.Error):
        return 2, "No score. Check the plan header, unique cycles and participant positions."

    planned = f"{len(plan)} planned cycle{'s' if len(plan) != 1 else ''}"
    seen = set()
    try:
        records = list(caiaf.rows(observations, caiaf.FIELDS))
        for row in records:
            cycle = row["cycle"]
            if plan.get(cycle) != (row["resource"], row["position"], len(row["grants"])):
                return 2, "No score. A cycle, resource, position or chain size differs from the plan."
            seen.add(cycle)
        if len(seen) != len(plan):
            return 2, f"No score. Observations cover {len(seen)} of {planned}."
        result = caiaf.audit(records)
    except (OSError, ValueError, csv.Error):
        return 2, "No score. Check the observation file, ordered phases, grants and confirmed outcomes."

    if result["errors"]:
        return 2, "No score. The gateway reported an error during the planned checks."
    count = len(result["differences"])
    message = (f"Checked {result['cycles']} of {planned}. "
               f"{result['decisions']} decisions, {result['reads']} observed read{'s' if result['reads'] != 1 else ''}, "
               f"{count} difference{'s' if count != 1 else ''}.")
    return int(count > 0), message


def junit(code, message, duration):
    counts = dict(tests="1", failures=str(int(code == 1)), errors=str(int(code == 2)),
                  skipped="0", time=f"{duration:.6f}")
    root = ET.Element("testsuites", name="CAIAF", **counts)
    suite = ET.SubElement(root, "testsuite", name="CAIAF", **counts)
    case = ET.SubElement(suite, "testcase", classname="caiaf.review", file="review_ci.py",
                         name="Continued permission across planned reads", time=counts["time"])
    if code:
        tag, reason = ("failure", "PolicyDifference") if code == 1 else ("error", "IncompleteEvidence")
        ET.SubElement(case, tag, type=reason, message=message).text = message
    else:
        ET.SubElement(case, "system-out").text = message
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # An unexpected argument can include an input filename.
        self.print_usage(sys.stderr)
        self.exit(2, "Check the input and output arguments.\n")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--junit", required=True, type=Path, help="new XML path in an existing directory")
    args = parser.parse_args()
    if args.junit.suffix != ".xml":
        parser.error("expected .xml")
    start = perf_counter()
    code, message = review(args.plan, args.observations)
    report = junit(code, message, perf_counter() - start)
    try:
        if args.junit.resolve() in (args.plan.resolve(), args.observations.resolve()):
            raise ValueError("output matches an input")
        with args.junit.open("xb") as stream:
            stream.write(report)
    except (OSError, ValueError, RuntimeError):
        print("No new report. Choose an unused output file in a writable directory.", file=sys.stderr)
        return 2
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
