# SPDX-License-Identifier: Apache-2.0
"""Review a sanitized OTLP/JSON gateway export alongside independent backend outcomes."""

import csv
import io
import json
from pathlib import Path
import re
import sys

# Isolated source command. Reuse the checkout's existing CSV validation and scoring.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import join_records as join


def require(condition):
    if not condition:
        raise join.InvalidEvidence("invalid_gateway_trace_profile")


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def only(obj, *fields, empty=None):
    require(isinstance(obj, dict))
    expected = set(fields)
    # Collector JSON writers may emit these otherwise absent message fields.
    if empty is not None and empty in obj:
        require(obj[empty] == {})
        expected.add(empty)
    require(obj.keys() == expected)


def children(obj, field, empty=None):
    only(obj, field, empty=empty)
    require(isinstance(obj[field], list))
    return obj[field]


def span_id(value, digits):
    require(isinstance(value, str) and len(value) == digits
            and re.fullmatch(r"[a-fA-F0-9]+", value) and int(value, 16) != 0)
    return value.lower()


def nanos(value):
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,19}", value)
            and int(value) < 2**64)
    return int(value)


def gateway_rows(data):
    seen = set()
    attributes = {"caiaf." + field: field for field in join.GATEWAY}
    for resource in children(data, "resourceSpans"):
        for scope in children(resource, "scopeSpans", empty="resource"):
            for span in children(scope, "spans", empty="scope"):
                only(span, "traceId", "spanId", "name", "kind", "startTimeUnixNano",
                     "endTimeUnixNano", "attributes", empty="status")
                require(span["name"] == "caiaf.gateway.check" and type(span["kind"]) is int
                        and span["kind"] == 1 and isinstance(span["attributes"], list))
                require(nanos(span["startTimeUnixNano"]) <= nanos(span["endTimeUnixNano"]))
                key = span_id(span["traceId"], 32), span_id(span["spanId"], 16)
                require(key not in seen)
                seen.add(key)
                row = {}
                for attr in span["attributes"]:
                    only(attr, "key", "value")
                    only(attr["value"], "stringValue")
                    name, value = attr["key"], attr["value"]["stringValue"]
                    require(isinstance(name, str) and name in attributes and
                            attributes[name] not in row and isinstance(value, str))
                    row[attributes[name]] = value
                only(row, *join.GATEWAY)
                yield row


class GatewayExport:
    """Expose a read-only, in-memory CSV projection to join_records.review."""

    name = "gateway"

    def __init__(self, path):
        self.path = path

    def open(self, *, encoding, newline):
        try:
            document = json.loads(self.path.read_text(encoding=encoding),
                                  object_pairs_hook=unique_fields)
        except (OSError, RecursionError, ValueError) as exc:
            raise join.InvalidEvidence("invalid_gateway_trace_profile") from exc
        stream = io.StringIO(newline=newline)
        writer = csv.DictWriter(stream, fieldnames=join.GATEWAY)
        writer.writeheader()
        writer.writerows(gateway_rows(document))
        stream.seek(0)
        return stream


def main():
    parser = join.review_ci.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("gateway_json", type=Path)
    parser.add_argument("backend", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    code, result = join.review(args.plan, GatewayExport(args.gateway_json), args.backend)
    print(json.dumps(result, sort_keys=True) if args.json else join.describe(result))
    return code


if __name__ == "__main__":
    sys.exit(main())
