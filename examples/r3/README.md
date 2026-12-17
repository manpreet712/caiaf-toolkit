# What can you still verify after one record goes missing?

A worker has permission to read a named ConfigMap. A gateway records its decision, a separate backend records the completed read, and two issuers sign the handoffs from origin to planner to worker. Remove a single record from a copy. Which claims can an auditor still support?

This is an offline example of the missing-evidence check proposed in [section 6a, R3](https://github.com/cncf/toc/pull/2369#issuecomment-7756375912). It uses synthetic statements and test keys. It makes no cluster calls and requires no credentials or package install.

## Run from the repository root

Use Node.js 22 or 24 with its built-in crypto and test modules.

```sh
node examples/r3/check.mjs
node --test examples/r3/claims.test.mjs
```

The demo starts each case from the same intact record. Tests cover all 16 ways to retain or omit the four sources, plus invalid signatures and conflicting bindings.

| Change to the copy | Gateway decision | Backend read | Handoff history |
| --- | --- | --- | --- |
| None | allow | observed | complete |
| Remove the planner receipt | allow | observed | incomplete |
| Remove the backend record | allow | unknown | complete |
| Remove the decision | unknown | observed | complete |
| Substitute a signed read from another attempt | allow | refused | complete |
| Substitute a signed receipt naming the wrong parent | allow | observed | refused |

An absent backend record leaves the read unknown. It cannot establish that a read failed or never happened. A refusal means the supplied evidence does not support the expected claim. The two substitutions carry valid signatures. They refer to the wrong attempt or the wrong predecessor.

## Try a change yourself

Copy [evidence.json](evidence.json) to a local file named trial.json in the repository root. Delete the top-level `effect` member, keeping the JSON valid. Predict the three results, then run the command below.

```sh
node examples/r3/check.mjs trial.json
```

Restore the original file, remove `second` instead, and compare. Try removing both. For a file argument, exit 0 means all three claims verify, 1 means at least one input is missing, and 2 indicates refused evidence or an input error. A refusal takes precedence across claims. If either handoff is absent the chain is incomplete, and the verifier makes no statement about the remaining link. The no-argument demonstration prints the six comparisons and exits normally.

## What is trusted

[trust.json](trust.json) supplies the expected task, attempt, request tuple, policy tuple and four Ed25519 public keys. Treat it as fixed and separate from the copy under test. The request lists verb, cluster label, API version, namespace, resource and name. In this exercise the trusted participant list supports the gateway's decision independently of receipt retention.

Each signature covers the UTF-8 bytes of a compact JSON array of strings. The sample uses JavaScript JSON.stringify with no indentation. Its fixed prefix binds the format, task, attempt and SHA-256 digests of the request and policy arrays. Each source signs its own claim fields. The planner names the SHA-256 digest of the array containing the first payload and its Base64 signature. The verifier checks a fixed successful-read scenario using the expected signer for each slot. [alternatives.json](alternatives.json) holds the two signed negative controls.

The gateway and backend statements are simulated. Separate signing roles in a fixture do not establish independent custody or prove what happened on a real cluster. The checker verifies retained statements after a call. It does not authorize requests, recheck current grants, detect entirely missing calls, implement a general JSON signature standard or demonstrate conformance with other requirements. The [Python toolkit](../../README.md) separately checks permission changes. This example was developed independently with AI assistance.
