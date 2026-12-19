# SPDX-License-Identifier: Apache-2.0
"""Compare independent, sanitized gateway and backend summaries against a plan offline."""

import csv
import json
from pathlib import Path
import re
import sys
from time import perf_counter

if __package__:
    from . import caiaf, review_ci
else:
    import caiaf
    import review_ci


GATEWAY = "cycle resource phase grants decision".split()
BACKEND = "cycle resource phase outcome".split()
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
READ = {"read": "1", "no_read": "0"}


class InvalidEvidence(ValueError):
    """Use fixed reason codes so a report never includes input values or paths."""


def index_rows(path, header, plan):
    indexed = {}
    for row in caiaf.rows(path, header):
        cycle, phase = row["cycle"], row["phase"]
        if cycle not in plan or phase not in caiaf.PHASES:
            raise InvalidEvidence("unplanned_key")
        resource, pos, size = plan[cycle]
        if row["resource"] != resource:
            raise InvalidEvidence("resource_mismatch")
        key = cycle, phase
        if key in indexed:
            reason = "duplicate_key" if indexed[key] == row else "conflicting_key"
            raise InvalidEvidence(reason)
        if header == GATEWAY:
            if row["decision"] not in ("allow", "deny", "error"):
                raise InvalidEvidence("invalid_decision")
            # Validate even if an independent outcome never arrives.
            if len(row["grants"]) != size or row["grants"] != caiaf.expected_grants(size, int(pos), phase):
                raise InvalidEvidence("grant_mismatch")
        elif row["outcome"] not in (*READ, "unknown"):
            raise InvalidEvidence("invalid_outcome")
        indexed[key] = row
    return indexed


def compare(plan, gateways, outcomes):
    records = []
    for cycle, (resource, pos, _) in plan.items():
        group = []
        for phase in caiaf.PHASES:
            key = cycle, phase
            gateway = gateways.get(key)
            outcome = outcomes.get(key, {}).get("outcome")
            if gateway and gateway["decision"] != "error" and outcome in READ:
                group.append(dict(gateway, position=pos, read=READ[outcome]))
        if len(group) == len(caiaf.PHASES):
            records.extend(group)
    expected = len(plan) * len(caiaf.PHASES)
    complete = len(records) // len(caiaf.PHASES)
    # A difference remains visible in a complete cycle even if another cycle is missing.
    differences = len(caiaf.audit(records)["differences"]) if records else None
    if complete != len(plan):
        code, status = 2, "incomplete"
    elif differences:
        code, status = 1, "difference"
    else:
        code, status = 0, "match"
    return code, dict(
        status=status, planned_cycles=len(plan), complete_cycles=complete, planned_phases=expected,
        missing_gateway=expected - len(gateways),
        gateway_errors=sum(r["decision"] == "error" for r in gateways.values()),
        missing_backend=expected - len(outcomes),
        unknown_backend=sum(r["outcome"] == "unknown" for r in outcomes.values()),
        confirmed_reads=sum(r["outcome"] == "read" for r in outcomes.values()),
        confirmed_no_read=sum(r["outcome"] == "no_read" for r in outcomes.values()),
        differences_in_complete_cycles=differences,
    )


def review(plan_path, gateway_path, backend_path):
    source = "plan"
    try:
        plan = review_ci.read_plan(plan_path)
        for cycle, (resource, _, _) in plan.items():
            if not LABEL.fullmatch(cycle) or not LABEL.fullmatch(resource):
                raise InvalidEvidence("invalid_label")
        source = "gateway"
        gateways = index_rows(gateway_path, GATEWAY, plan)
        source = "backend"
        outcomes = index_rows(backend_path, BACKEND, plan)
        return compare(plan, gateways, outcomes)
    except InvalidEvidence as exc:
        return 2, dict(status="invalid", source=source, reason=str(exc))
    except (OSError, ValueError, csv.Error):
        return 2, dict(status="invalid", source=source, reason="unreadable_or_invalid_csv")


def describe(result):
    if result["status"] == "invalid":
        return "No score. Check {source} ({reason}).".format(**result)
    count = result["differences_in_complete_cycles"]
    return ("{status}. Complete cycles {complete_cycles}/{planned_cycles}. "
            "Gateway missing {missing_gateway}, errors {gateway_errors}. "
            "Backend reads {confirmed_reads}, confirmed no read {confirmed_no_read}, "
            "unknown {unknown_backend}, missing {missing_backend}. "
            "Differences in complete cycles {diff}.").format(
                **result, diff="unscored" if count is None else count)


def main():
    parser = review_ci.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("files", type=Path, nargs="*", metavar="CSV",
                        help="plan, gateway and backend CSV paths, in that order")
    parser.add_argument("--demo", choices=("complete", "difference", "gap"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--junit", type=Path, help="new XML file in an existing directory")
    args = parser.parse_args()
    files = args.files
    if args.demo and not files:
        base = caiaf.EXAMPLES / "join"
        files = [base / "plan.csv", base / "gateway.csv", base / (args.demo + ".csv")]
    elif args.demo or len(files) != 3:
        parser.error("expected three paths or a demo")
    if args.junit and args.junit.suffix != ".xml":
        parser.error("expected .xml")
    start = perf_counter()
    code, result = review(*files)
    message = describe(result)
    if args.junit:
        try:
            if args.junit.resolve() in (f.resolve() for f in files):
                raise ValueError("output matches input")
            with args.junit.open("xb") as stream:
                stream.write(review_ci.junit(code, message, perf_counter() - start))
        except (OSError, ValueError, RuntimeError):
            print("No new report. Choose an unused XML path in a writable directory.", file=sys.stderr)
            return 2
    print(json.dumps(result, sort_keys=True) if args.json else message)
    return code


if __name__ == "__main__":
    sys.exit(main())
