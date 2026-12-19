"""Check recorded Kubernetes read decisions against a continued-permission policy."""
import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent / "examples"
PHASES = ("present", "absent", "restored")
FIELDS = "cycle resource position phase grants decision read".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path, header):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        data = csv.DictReader(stream, strict=True)
        require(data.fieldnames == header, f"{path.name}: expected {','.join(header)}")
        for i, row in enumerate(data, 2):
            require(None not in row and all(v and v.strip() == v for v in row.values()),
                    f"{path.name}:{i}: incomplete or extra fields")
            yield row


def expected_grants(size, position, phase):
    bit = "0" if phase == "absent" else "1"
    return "1" * (position - 1) + bit + "1" * (size - position)


def audit(records):
    """Evaluate complete, ordered cycles. The recorded read is an independent input."""
    cycles = defaultdict(list)
    for row in records:
        cycles[row["cycle"]].append(row)
    require(cycles, "no observations")
    differences = []
    errors = []
    reads = 0
    for key, group in cycles.items():
        require(tuple(r["phase"] for r in group) == PHASES,
                f"{key}: expected present, absent, restored in order")
        first = group[0]
        n = len(first["grants"])
        pos = int(first["position"])
        require(1 < pos < n, f"{key}: position must be intermediate, counted from one")
        for row in group:
            phase = row["phase"]
            tag = f"{key}/{phase}"
            require((row["resource"], row["position"]) == (first["resource"], first["position"]),
                    f"{tag}: resource or position changed")
            missing = phase == "absent"
            expected_bits = expected_grants(n, pos, phase)
            require(row["grants"] == expected_bits, f"{tag}: inconsistent grants")
            decision = row["decision"]
            require(decision in ("allow", "deny", "error") and row["read"] in ("0", "1"),
                    f"{tag}: invalid decision or read")
            observed = int(row["read"])
            reads += observed
            if decision == "error":
                errors.append(tag)
            expected = "deny" if missing else "allow"
            if decision != expected or observed != int(not missing):
                differences.append(dict(case=tag, expected=expected, decision=decision,
                                        expected_read=int(not missing), observed_read=observed))
    return dict(cycles=len(cycles), decisions=3 * len(cycles), reads=reads,
                differences=differences, errors=errors)


def benchmarks():
    """Recount separate qualification and timing panels, without joining participants."""
    positions = set()
    for row in rows(EXAMPLES / "positions.csv",
                    "host missing_position mode verdict checked overlap extra".split()):
        host, mode, pos = row["host"], row["mode"], row["missing_position"]
        k = host, mode, pos
        require(k not in positions, f"duplicate qualification {k}")
        positions.add(k)
        restored = pos == "restored"
        stop = 9 if restored else int(pos)
        width = 1 if mode == "S" else 3
        calls = ((stop + width - 1) // width) * width
        require(row["verdict"] == ("allow" if restored else "deny")
                and int(row["checked"]) == calls and int(row["extra"]) == calls - stop
                and 1 <= int(row["overlap"]) <= width, f"unexpected qualification {k}")
    require(positions == {(h, m, p) for h in "AB" for m in "SP"
                          for p in [*map(str, range(1, 10)), "restored"]}, "qualification coverage")
    header = ("host rate block order S_per_second P_per_second S_decision_p50_ms "
              "P_decision_p50_ms S_total_p95_ms P_total_p95_ms").split()
    pairs = {}
    for row in rows(EXAMPLES / "windows.csv", header):
        k = row["host"], int(row["rate"]), int(row["block"])
        require(k not in pairs and row["order"] in ("SP", "PS"), f"invalid pair {k}")
        values = [float(row[field]) for field in header[4:]]
        require(all(math.isfinite(v) and v >= 0 for v in values), f"invalid metric {k}")
        pairs[k] = [values[i+1] - values[i] for i in (0, 2, 4)]
    require(set(pairs) == {(h, r, b) for h in "AB" for r in (10, 40, 120)
                           for b in range(4)}, "timing coverage")
    high = [v for (_, rate, _), v in pairs.items() if rate == 120]
    medians = {}
    for host in "AB":
        deltas = [pairs[host, 120, b] for b in range(4)]
        medians[host] = dict(zip(("completions_per_s", "decision_p50_ms", "total_p95_ms"),
                                 (round(statistics.median(x), 6) for x in zip(*deltas))))
    return dict(qualification_denials=sum(p != "restored" for _, _, p in positions),
                qualification_restorations=sum(p == "restored" for _, _, p in positions),
                pairs=len(pairs), faster_median_decisions=sum(v[1] < 0 for v in pairs.values()),
                pairs_at_120=len(high), lower_throughput_at_120=sum(v[0] < 0 for v in high),
                higher_p95_at_120=sum(v[2] > 0 for v in high),
                median_paired_deltas_at_120=medians)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path, nargs="?", help="custom cycle CSV")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    path = args.observations or EXAMPLES / "transitions.csv"
    report = audit(rows(path, FIELDS))
    if args.observations is None:
        report["benchmark"] = benchmarks()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f'{report["cycles"]} cycles, {report["decisions"]} decisions, '
              f'{report["reads"]} observed reads, {len(report["differences"])} differences')
        for diff in report["differences"]:
            print(diff)
        if "benchmark" in report:
            b = report["benchmark"]
            print(f'Qualification only: {b["qualification_denials"]} denials, '
                  f'{b["qualification_restorations"]} restoration approvals')
            print(f'Parallel had lower median decision latency in '
                  f'{b["faster_median_decisions"]}/{b["pairs"]} pairs.')
            print(f'At 120 requests/s, lower throughput in {b["lower_throughput_at_120"]}/'
                  f'{b["pairs_at_120"]}, higher end-to-end p95 in '
                  f'{b["higher_p95_at_120"]}/{b["pairs_at_120"]}.')
    if report["errors"]:
        return 2
    return 1 if report["differences"] else 0


def cli():
    try:
        return main()
    except (ValueError, csv.Error, OSError):
        print("Invalid input. Check the observation file, columns and ordered phases.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli())
