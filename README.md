# CAIAF toolkit for delegated Kubernetes reads

A planner passes a task to a worker. The planner then loses its read permission while the worker keeps its own. Should the next read go through?

**[Try the five-minute lab on Killercoda](https://killercoda.com/manpreet712/scenario/delegated-reads)** · [Run the lab offline](https://github.com/manpreet712/deadline-warning-audit-toolkit/tree/killercoda/delegated-reads) · [Share trial feedback](https://github.com/manpreet712/caiaf-toolkit/issues/new?template=trial.yml)

In the lab, compare two synthetic permission changes. A gateway denial appears in both. Decide what the backend evidence lets you confirm.

This offline toolkit tests a specific policy. Every participant must still have permission for the same named read when the gateway checks it. It scores both the gateway decision and the observed read. If your system deliberately authorizes a fixed task for its lifetime, a difference can be the intended behavior. Record that policy choice before interpreting the results.

**[Review a sanitized OpenTelemetry trace](examples/otel/README.md)** from a source checkout. Keep six synthetic gateway spans fixed and vary the backend evidence to see a match, a difference and an incomplete review.

## Try the GitHub Action

[CAIAF Delegated Read Review](https://github.com/marketplace/actions/caiaf-delegated-read-review) compares a plan with separate gateway and backend summaries. Try this pinned step in a Linux job with `permissions: {}`. The bundled cases need no checkout, credentials or cluster.

```yaml
- name: Review two synthetic cycles
  uses: manpreet712/caiaf-action@6e16ae9b1c5a338d7a6e1221a6e7224c3ddd1759 # v1.0.0
  with:
    demo: complete
```

Both cycles match. Change `demo` to `gap` to see how an unknown backend outcome prevents a pass. For a private review, replace `demo` with the three workspace paths `plan`, `gateway` and `backend`.

## Try the installed adapter

In a virtual environment with Python 3.11 or newer, install the release wheel directly from GitHub. These commands run synthetic comparisons without a checkout.

```sh
python3 -m pip install --no-deps https://github.com/manpreet712/caiaf-toolkit/releases/download/v1.1.0/caiaf_toolkit-1.1.0-py3-none-any.whl
caiaf-join --demo complete
caiaf-join --demo gap
```

The first comparison matches both planned cycles. The second returns exit 2 because the backend outcome of one denied request is unknown. [Compare all three outcomes](examples/join/README.md) or use your own sanitized exports.

## Run a three-step check

Use Python 3.11 or newer from the repository root. The scripts use the standard library. No credentials, Kubernetes cluster or network connection are needed.

```sh
python3 -I -B caiaf.py examples/one-cycle.csv
python3 -I -B caiaf.py
python3 -I -B caiaf.py --json
python3 -B -m unittest -v
```

The [first example](examples/one-cycle.csv) changes the second participant's permission. Read the grant bits from the origin to the executor.

| Step | Grant bits | Expected decision | Observed read |
| --- | --- | --- | --- |
| Before removal | 111 | Allow | Yes |
| Intermediate grant absent | 101 | Deny | No |
| Grant restored | 111 | Allow | Yes |

The first command reports one cycle, three decisions, two observed reads and zero differences. To see how a mismatch appears, make a local copy of the example and change the middle row's last field from 0 to 1. The checker reports a read after denial and exits with status 1.

**[Check a planned set of cycles in GitLab CI or Jenkins](examples/ci/README.md)**. Catch an entire missing cycle even when every remaining observation matches the rule.

## Compare separate gateway and backend exports

If your team already records decisions and outcomes separately, [try the three synthetic comparisons](examples/join/README.md) before using your own sanitized summaries. The same denial produces three results depending on whether the backend confirms no read, reports a read or lacks evidence.

```sh
python3 -B join_records.py --demo complete
python3 -B join_records.py examples/join/plan.csv examples/join/gateway.csv examples/join/complete.csv --json
```

Both commands check two planned cycles. Missing or unknown outcomes prevent a pass. Use `--junit` with a new XML path for CI. The adapter emits aggregate counts and keeps the joined records in memory.

See the [security policy](SECURITY.md) for handling authorization records in CI and reporting a concern privately.

## Install from source

From the repository root with Python 3.11 or later in a virtual environment, run

```sh
python3 -m pip install .
caiaf --json
caiaf-join --demo complete
caiaf-review examples/ci/plan.csv examples/one-cycle.csv --junit review.xml
```

Installation from source may fetch build tools. The commands use only the standard library at runtime. The first two commands after installation work from any directory. The review example uses paths from the checkout and needs an unused XML filename.

## Verify a signed read offline

Which claims can you still verify if a handoff receipt or a backend record goes missing? The optional [signed handoff example](examples/r3/README.md) checks the gateway decision, observed read and delegation history separately. Run `node examples/r3/check.mjs` with Node.js 22 or 24. The Python checks above run independently.

## Check a gateway

1. Start with a named resource in an authorized, isolated test environment. Keep the task, object and final executor constant for the three observations.
2. Use the [reference design and recording guide](GUIDE.md) to map the authorization decision and the resource operation to separate observations. Use an opaque cycle ID.
3. Replace the example with your own completed CSV and run `python3 -I -B caiaf.py your-cycles.csv --json`. The toolkit only reads local records.

The three-step comparison can expose an unexpected approval, an unexpected denial, a missing read after approval, or a read that still occurred after denial. Investigate discrepancies using evidence from the system under test.

## What the examples show

The full replay checks 108 cycles from a controlled Kubernetes study. All 324 recorded decisions and 216 reads match the chosen rule. That finding covers stable permission states in a read-only test.

A separate measurement asks whether checking permissions in groups of three helps under load. Median decision latency fell in all 24 matched windows. At 120 offered requests per second, correct completions per second fell in all eight pairs and end-to-end p95 increased in seven. This is why the checker reports completions and tail latency alongside decision time.

See [measurement design and limits](GUIDE.md#measurement-design) before applying these results to a different environment.

## Share a trial result

What helped you distinguish a denied request from a missing outcome? [Open the optional feedback form](https://github.com/manpreet712/caiaf-toolkit/issues/new?template=trial.yml) to report a result, a disagreement or a blocker. An unchanged decision is useful too.

GitHub issues are public. Keep real records private and use synthetic examples for any reproduction. The form distinguishes a practice run from first or repeat use on your own inputs.

## Project

Manpreet Singh Sachdeva, independent researcher. This is an independent research tool. The project makes no claim of third-party adoption, certification or endorsement. AI tools assisted implementation, analysis, verification and documentation.

[Apache-2.0](LICENSE) · [Citation](CITATION.cff) · [Release notes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)
