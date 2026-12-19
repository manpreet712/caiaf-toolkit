# Review delegated reads from a sanitized OpenTelemetry export

A planner delegates a read through an intermediate agent. What can a gateway denial tell you if a trace is missing? Compare gateway spans with a separate backend observer and a plan that fixes how many observations to expect.

## Try the same trace with three outcomes

From the repository root with Python 3.11 or newer, run the following commands separately. The last two intentionally return nonzero statuses. The [synthetic export](gateway.json) contains six gateway checks in two planned cycles. Each cycle covers the original grants, a missing intermediate grant and its restoration.

```sh
python3 -I -B examples/otel/review.py examples/join/plan.csv examples/otel/gateway.json examples/join/complete.csv --json
python3 -I -B examples/otel/review.py examples/join/plan.csv examples/otel/gateway.json examples/join/difference.csv --json
python3 -I -B examples/otel/review.py examples/join/plan.csv examples/otel/gateway.json examples/join/gap.csv --json
```

| Backend file | Evidence for cycle b during the denied phase | Complete cycles | Result | Exit |
| --- | --- | --- | --- | ---: |
| [complete.csv](../join/complete.csv) | Observer confirms no read | 2/2 | Match | 0 |
| [difference.csv](../join/difference.csv) | Observer confirms a read | 2/2 | Difference | 1 |
| [gap.csv](../join/gap.csv) | Observer cannot determine the outcome | 1/2 | Incomplete | 2 |

The gateway decision stays the same. The third case has zero differences in the one fully observed cycle. The missing evidence in the second cycle prevents a pass. To try sampling loss, remove a span from a private copy of the JSON. The corresponding planned observation remains in the denominator and `missing_gateway` increases.

## Prepare a small export

Use only authorized, sanitized records from a bounded trial. Keep the [plan and backend CSV contracts](../join/README.md) unchanged. Supply the plan first, the gateway JSON second and the independent backend summary last. Establish phase order, scope and observation coverage before export.

The reader accepts a deliberately narrow subset of a single [OTLP/JSON trace export request](https://github.com/open-telemetry/opentelemetry-proto/blob/main/opentelemetry/proto/collector/trace/v1/trace_service.proto). See the [JSON encoding rules](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding) and [span schema](https://github.com/open-telemetry/opentelemetry-proto/blob/main/opentelemetry/proto/trace/v1/trace.proto).

1. Project only the gateway checks into `resourceSpans[]` → `scopeSpans[]` → `spans[]`. Strip resource and scope metadata, links, events, status, prompts, tool arguments, URLs and all other fields. Keep the arrays explicit, even when empty. The reader also accepts the empty objects `resource: {}`, `scope: {}` and `status: {}` at their respective resource, scope and span levels. The OpenTelemetry Collector’s pdata v1.73.0 JSON writer emitted these defaults in a local round trip. Nonempty objects in these fields remain outside this profile.
2. Replace real IDs with opaque, nonzero hexadecimal `traceId` and `spanId` strings of 32 and 16 characters. Preserve uniqueness of each pair. Set `name` to `caiaf.gateway.check` and `kind` to integer `1` for an internal check. Use positive, rebased decimal strings for `startTimeUnixNano` and `endTimeUnixNano`. The end must be at or after the start. Neither timestamps nor trace IDs establish a backend outcome.
3. Each span carries exactly the five **custom application attributes** below. Each attribute has a `key` and a `value` containing one `stringValue`. These labels belong to this example. OpenTelemetry provides the transport format.

| Attribute | Meaning |
| --- | --- |
| `caiaf.cycle` | Opaque cycle label from the plan |
| `caiaf.resource` | Matching opaque resource label |
| `caiaf.phase` | `present`, `absent` or `restored` |
| `caiaf.grants` | Ordered permission bits from origin to executor |
| `caiaf.decision` | `allow`, `deny` or `error` |

The adapter projects the five attributes into the gateway columns in memory and reuses the existing join. The plan fixes the required cycles and phases. The checker rejects duplicate or unplanned observations, unknown attributes, extra fields and malformed inputs with exit 2. Only an independent observer with complete coverage can confirm `no_read`. Use `unknown` for inconclusive evidence. A missing backend row stays missing.

The example runs locally from source without installing an SDK or contacting a collector, cluster or service. It prints aggregate counts and writes no joined records. Keep results private if the counts themselves are sensitive. The example checks this specific export profile and cannot certify a live gateway, collector or access policy.

Run `python3 -B -m unittest -v test_otel_review` to compare the three trace results against the original CSV examples and check missing evidence and rejected inputs.
