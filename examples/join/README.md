# Match a gateway decision to independent evidence

A denial and a missing backend record can look the same in a dashboard. Only a complete observation can confirm that no read occurred. This offline adapter checks a predeclared plan against two separate CSV exports. It makes no requests and writes no joined records.

## Try the synthetic cases

From the repository root, run each command separately. The last two return nonzero statuses deliberately.

```sh
python3 -B join_records.py --demo complete
python3 -B join_records.py --demo difference
python3 -B join_records.py --demo gap --json
```

After installation, replace `python3 -B join_records.py` with `caiaf-join`. Each demo uses the same [plan](plan.csv) and [gateway](gateway.csv). Only the backend evidence for cycle `b` during the absent phase changes.

| Backend file | Outcome for the denied read | Complete cycles | Result | Exit |
| --- | --- | --- | --- | --- |
| [complete.csv](complete.csv) | Confirmed no read | 2/2 | Match | 0 |
| [difference.csv](difference.csv) | Confirmed read | 2/2 | One difference | 1 |
| [gap.csv](gap.csv) | Unknown | 1/2 | Incomplete | 2 |

## Prepare your own comparison

Use only authorized, sanitized summaries. Keep real labels, credentials, raw logs, timestamps and request contents out of the inputs. Select a stable window and one attempt per phase before exporting. Assign a fresh opaque cycle label for each three-phase sequence. Keep the resource, task, chain and executor fixed. Establish the order of phases in the source records before summarizing them.

Use UTF-8 CSV with these exact headers. Use the same case-sensitive labels in all three files. Cycle and resource labels must start with an ASCII letter or digit and contain at most 64 ASCII letters, digits, dots, underscores or hyphens. Empty values and surrounding whitespace are invalid.

1. **Plan** — `cycle,resource,position,participants`. Record this file before the trial. One row per cycle. Use decimal integers without leading zeros. The participant losing permission must be strictly between the first and last positions, counted from one.
2. **Gateway** — `cycle,resource,phase,grants,decision`. Each cycle has the phases `present`, `absent`, `restored`. Read one grant bit per participant from origin to executor. All grants are 1 except for the planned intermediate position during `absent`. Record `allow`, `deny` or `error` from the gateway.
3. **Backend** — `cycle,resource,phase,outcome`. Obtain this independently. Use `read` for a confirmed read and `no_read` only if independent observation covers the full window and confirms no read. Use `unknown` for inconclusive evidence. A missing observation may also be omitted. Never infer `no_read` from a denial, silence or a collection error.

For example, from the repository root with an unused report path, run

```sh
python3 -B join_records.py examples/join/plan.csv examples/join/gateway.csv examples/join/complete.csv --json --junit review.xml
```

The join uses exact cycle and phase labels and verifies the resource against the plan. Export row order may differ. There is no timestamp matching, deduplication or last-row preference. Duplicate or conflicting keys, unplanned rows, invalid values, and resource or grant mismatches invalidate the comparison. Fix the exports before interpreting the result.

## Interpret a result

The denominator is always three planned phases per cycle. Confirmed reads, confirmed no reads, unknown outcomes and missing backend rows add up to that denominator. A missing gateway row and a missing backend row can refer to the same phase.

The checker evaluates only complete cycles using the original continued-permission rule. A difference counts one phase even when both decision and outcome differ. The count is null if no cycle is complete. A gap or gateway error anywhere takes precedence over differences and prevents a pass. The optional JUnit file records a failure for exit 1 and an error for invalid or incomplete evidence. Use a fresh XML path and preserve the process exit code in CI. An argument or report-writing error also exits 2.

The adapter cannot establish that an export is truthful, independent or correctly ordered in time. It cannot recover omitted cycles if they were also omitted from the plan. Keep the original evidence private. When sharing a trial, use only synthetic reproductions and distinguish a demo from use with your own summaries.
