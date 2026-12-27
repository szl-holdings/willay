"""Experimental synthetic transfer semantics; unrelated to Willay evidence authority."""
import json
import re
from collections import Counter
from dataclasses import dataclass

LABELS = tuple(f"K{i}" for i in range(1, 13))
ID = r"[a-z][a-z0-9_]{0,15}"
LABEL = r"K(?:1[012]|[1-9])"
ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
STMT = re.compile(rf"({ID}) *= *(pass|emit\[({LABEL})\]|drop\[({LABEL})\]|swap\[({LABEL})>({LABEL})\]) *\(([^()]*)\)")
QUERY = re.compile(rf"query +({ID})")


@dataclass(frozen=True)
class Node:
    op: str
    labels: tuple
    parents: tuple


def parse(source):
    if type(source) is not str or not source.isascii() or len(source) > 4096:
        raise ValueError("source bounds")
    rows = [s.strip(" ") for s in re.split(r"[;\n]", source.removesuffix("\n"))]
    if not 5 <= len(rows) <= 17 or any(not row for row in rows):
        raise ValueError("4..16 nodes and final query required")
    query = QUERY.fullmatch(rows[-1])
    if not query:
        raise ValueError("query")
    nodes = {}
    for row in rows[:-1]:
        m = STMT.fullmatch(row)
        if not m:
            raise ValueError("statement")
        name, op, emit, drop, old, new, args = m.groups()
        if name in nodes or name == "query":
            raise ValueError("duplicate/reserved node")
        args = tuple(s.strip(" ") for s in args.split(",")) if args else ()
        if len(args) > 4 or len(set(args)) != len(args) or any(not re.fullmatch(ID, a) for a in args):
            raise ValueError("parents")
        nodes[name] = Node(op.split("[")[0], tuple(x for x in (emit, drop, old, new) if x), args)
    if query[1] not in nodes or any(p not in nodes for n in nodes.values() for p in n.parents):
        raise ValueError("unknown reference")
    pending = set(nodes)
    while pending:
        ready = {nid for nid in pending if not pending.intersection(nodes[nid].parents)}
        if not ready:
            raise ValueError("cycle")
        pending -= ready
    return nodes, query[1]


def node_oracle(source):
    """Bitset, iterative topological dataflow."""
    nodes, target = parse(source)
    bits = {label: 1 << i for i, label in enumerate(LABELS)}
    values = {}
    while len(values) < len(nodes):
        for name, node in nodes.items():
            if name in values or any(p not in values for p in node.parents):
                continue
            mask = 0
            for p in node.parents:
                mask |= values[p]
            if node.op == "emit":
                mask |= bits[node.labels[0]]
            elif node.op == "drop":
                mask &= ~bits[node.labels[0]]
            elif node.op == "swap" and mask & bits[node.labels[0]]:
                mask = (mask & ~bits[node.labels[0]]) | bits[node.labels[1]]
            values[name] = mask
    return tuple(label for label in LABELS if values[target] & bits[label])


def emission_paths(source):
    """Independent token lineage: enumerate each emission's routes to the query.
    Keep killed tokens as None so the shortcut sees blocked routes.
    """
    nodes, target = parse(source)
    children = {name: [] for name in nodes}
    for name, node in nodes.items():
        for parent in node.parents:
            children[parent].append(name)

    def visit(name, token):
        if name == target:
            yield token
            return
        for child in children[name]:
            op = nodes[child]
            following = token
            if op.op == "drop" and token == op.labels[0]:
                following = None
            elif op.op == "swap" and token == op.labels[0]:
                following = op.labels[1]
            yield from visit(child, following)

    return tuple(tuple(visit(name, node.labels[0])) for name, node in nodes.items()
                 if node.op == "emit")


def path_oracle(source):
    routes = emission_paths(source)
    return tuple(label for label in LABELS if any(label in route for route in routes))


def all_path_shortcut(source):
    # A token contributes only when every route yields the same surviving label.
    routes = emission_paths(source)
    return tuple(label for label in LABELS if any(route and all(x == label for x in route) for route in routes))


def profile(source):
    nodes, query = parse(source)
    def ancestors(name):
        return {name}.union(*(ancestors(p) for p in nodes[name].parents))
    def depth(name):
        return max((1 + depth(p) for p in nodes[name].parents), default=0)
    def path_counts(name):
        counts = Counter({name: 1})
        for p in nodes[name].parents:
            counts.update(path_counts(p))
        return counts
    out = Counter(p for node in nodes.values() for p in node.parents)
    return dict(nodes=len(nodes), edges=sum(out.values()), ancestors=len(ancestors(query)),
                longest_path=max(depth(n) for n in nodes), query_depth=depth(query),
                max_in=max(len(n.parents) for n in nodes.values()), max_out=max(out.values(), default=0),
                operations=sorted(Counter((n.op, n.labels) for n in nodes.values()).items()),
                answer_size=len(node_oracle(source)), rejoins_query=max(path_counts(query).values()) > 1,
                multitree=all(max(path_counts(n).values()) == 1 for n in nodes))


STATUSES = frozenset({"ok", "empty_output", "parse_error", "truncated", "refused", "timeout", "error", "not_run"})


def parse_prediction(raw):
    if type(raw) is not str or len(raw) > 8192:
        raise ValueError("raw output bounds")
    if not raw.strip():
        return "empty_output", None
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        return "parse_error", None
    if type(value) is not list or any(type(x) is not str or x not in LABELS for x in value):
        return "parse_error", None
    if len(value) != len(set(value)):
        return "parse_error", None
    return "ok", tuple(label for label in LABELS if label in value)


def score(planned, predictions):
    """One system and seed per call; observed gold only; no dropped rows."""
    def index(rows, keys):
        if type(rows) not in (list, tuple) or not 1 <= len(rows) <= 10000:
            raise ValueError("row bounds")
        result = {}
        for row in rows:
            if type(row) is not dict or set(row) != keys or type(row["id"]) is not str or len(row["id"]) > 128 or not ROW_ID.fullmatch(row["id"]) or row["id"] in result:
                raise ValueError("row schema/id")
            result[row["id"]] = row
        return result
    gold = index(planned, {"id", "program"})
    pred = index(predictions, {"id", "status", "raw"})
    if gold.keys() != pred.keys():
        raise ValueError("row conservation")
    rows = []
    for key, item in gold.items():
        expected = node_oracle(item["program"])
        if expected != path_oracle(item["program"]):
            raise ValueError("oracle mismatch")
        p = pred[key]
        if type(p["status"]) is not str or p["status"] not in STATUSES:
            raise ValueError("prediction status")
        if p["status"] == "not_run" and (type(p["raw"]) is not str or p["raw"] != ""):
            raise ValueError("not_run requires empty raw text")
        parsed_status, labels = parse_prediction(p["raw"])
        if p["status"] in {"ok", "empty_output", "parse_error"} and p["status"] != parsed_status:
            raise ValueError("status contradicts parser")
        canonical = json.dumps(list(expected), separators=(",", ":"))
        ok = p["status"] == "ok"
        rows.append(dict(id=key, status=p["status"], raw=p["raw"],
                         exact_set=ok and labels == expected,
                         exact_string=ok and p["raw"].removesuffix("\n") == canonical))
    return dict(rows=rows, denominator=len(rows),
                exact_set=sum(r["exact_set"] for r in rows), exact_string=sum(r["exact_string"] for r in rows))
