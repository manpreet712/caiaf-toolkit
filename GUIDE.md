# Testing continued permission

## Reference design

The gateway receives a trusted ordered list of task participants, an identified executor and a scoped action. It checks the incoming operation against that scope. For each participant it asks whether the same operation is permitted. Only a successful decision can forward the read. A separate observation records whether the requested object was actually returned.

```mermaid
flowchart TD
    T[Task and caller] --> B{Scope and identity valid?}
    B -->|No| S[Stop]
    B -->|Yes| P{Every participant permitted?}
    P -->|No or unknown| S
    P -->|Yes| G[Read as executor]
    S --> D[Record verdict and outcome]
    G --> D
```

Use the same cluster, API group, namespace, resource, name and verb for each check and for the read. A Kubernetes [SubjectAccessReview](https://kubernetes.io/docs/reference/kubernetes-api/definitions/subject-access-review-v1-authorization/) evaluates the supplied subject and action. The requirement to check each participant is an additional application policy. Sequential observations can see changes at different times. The check and the read are not atomic.

Treat an unavailable decision as an error. For an observed read, confirm the expected object's identity from the response. For an observed absence, use a complete independent record of the operation interval. A gap in a log is insufficient to conclude that a read did not occur. Keep incomplete cycles out of the scored set and report their count and reason separately.

## CSV contract

Copy [one-cycle.csv](examples/one-cycle.csv). Save UTF-8 with the exact header. Rows for each cycle must appear in the stated order.

| Column | Meaning |
| --- | --- |
| cycle | Opaque identifier for one fixed task, object, executor and test sequence. Use a new ID for each repetition. |
| resource | Resource label kept constant within a cycle. |
| position | One-based index of the participant whose grant changes. Exclude the first and last participants. |
| phase | present, absent, restored. Exactly one observation each. |
| grants | A string of at least three bits in participant order. Only the selected bit changes from 1 to 0 and back. |
| decision | allow, deny or error from the gateway. Do not infer this field from the grant vector. |
| read | 1 for a confirmed successful read, 0 for a confirmed absence. Leave unknown outcomes unscored. |

Exit 0 means agreement on every recorded row. Exit 1 means a difference. Exit 2 means malformed input or an error decision. An error takes precedence over differences. The checker validates the CSV structure and comparison. It cannot establish provenance, verify real identities or detect requests missing entirely from the input.

## Measurement design

The examples are selected columns from two distinct controlled experiments with synthetic service accounts. No original request payloads, service account identifiers or cluster connections are included. The data support an offline recount. They do not recreate the live experiments.

### Intermediate grant changes

[transitions.csv](examples/transitions.csv) contains the roster-based gateway with evidence retention from CAIAF 0.6. Two disposable kind clusters each tested three named resource types, three intermediate positions across two chain lengths and six repetitions. That yields 2 × 3 × 3 × 6 = 108 cycles. ConfigMaps, zero-replica Deployments and suspended Jobs were read under stable grants. The caller and participant mapping were supplied by the harness. Each successful GET returned the expected object identifier. The cycle IDs encode runner, block, resource, participant count and one-based position.

### Sequential and bounded parallel checks

CAIAF 0.8 used nine participants on two new virtual machines. S checks one at a time and stops at the first denial. P waits for each batch of up to three checks before starting another. It preserves roster order and can issue additional checks within the final batch. Permission checks must succeed before an approval in either mode.

* [positions.csv](examples/positions.csv) contains 40 qualification decisions. Each test removes one of nine grants or restores them all. There are 18 denials and two restoration approvals per mode. No reads were forwarded in qualification. The checked, overlap and extra columns count total calls, peak simultaneous calls and excess calls relative to sequential stopping.
* [windows.csv](examples/windows.csv) has one row per paired comparison. Match on host, offered rate and block. The order column records the first and second modes. Four blocks per rate per runner used 10 or 40 requests/s for 10 seconds, or 120 requests/s for 20 seconds. Each window scheduled 90% permitted reads and 10% denials. Grants were stable.
* The per_second metric counts correct reads and denials completed by the end of the window per scheduled second. Unprocessed arrivals contribute no completions. Latencies in milliseconds include processed requests through drain. Decision time covers verification and reviews. Total time starts at scheduled arrival and includes queueing, the local evidence commit and the approved read when applicable. Skipped arrivals have no latency.

At 120 requests/s the median paired differences below subtract S from P inside each block, then take the median of four differences per runner.

| Runner | Decision p50 change (ms) | Total p95 change (ms) | Correct completions/s change |
| --- | ---: | ---: | ---: |
| A | −3.647 | +8.928 | −2.950 |
| B | −4.433 | +15.197 | −3.825 |

A joint improvement required higher throughput and lower p95 on both runners. This comparison failed that criterion. Eight workers shared a 16-request outstanding limit, a local store and a host with the load generator and cluster. Scheduling, client overhead and queueing can all affect these outcomes. The comparison cannot isolate a cause, establish production capacity or demonstrate behavior during concurrent revocation, writes, streaming or credential compromise.
