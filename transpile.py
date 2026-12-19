# transpile.py
"""WILLAY milestone 2: the transpile subset (propose-only).

A tiny line-based language where a function declares its outcome contract:
    fn name(args) -> Measured | Unavailable:
        <body lines, already Python-compatible>

The transpiler emits Python source: each WILLAY function wrapped in @willay,
the declared outcomes enforced at runtime. This is a subset, not a grammar:
no nesting, no expressions in headers, bodies are trusted Python. The check
is against the four outcome classes only ΓÇö it catches contract violations
(declared Measured|Unavailable but returned Reported), not wrong measurements.
"""
import hashlib
import json
import re
import time
from functools import wraps


class WillayError(Exception):
    pass


class Outcome:
    label = "Outcome"

    def __init__(self, value=None):
        self.value = value


class Measured(Outcome):
    label = "Measured"


class Unavailable(Outcome):
    label = "Unavailable"


class Reported(Outcome):
    label = "Reported"


class Synthetic(Outcome):
    label = "Synthetic"


OUTCOMES = {c.label: c for c in (Measured, Unavailable, Reported, Synthetic)}
_CHAIN = []


def _receipt(kind, payload):
    prev = _CHAIN[-1]["hash"] if _CHAIN else "0" * 64
    blob = json.dumps({"kind": kind, "payload": payload, "prev": prev,
                       "ts": time.time()}, sort_keys=True, default=str)
    _CHAIN.append({"hash": hashlib.sha256(blob.encode()).hexdigest(),
                   "kind": kind, "payload": payload})


def willay(fn):
    """Milestone-1 decorator: hash-chained receipt per call, fabrication catch
    left to the contract wrapper below (a bare decorator cannot know intent)."""
    @wraps(fn)
    def wrapper(*a, **kw):
        try:
            out = fn(*a, **kw)
        except Exception as exc:
            _receipt("raise", {"fn": fn.__name__, "err": repr(exc)})
            raise
        if not isinstance(out, Outcome):
            _receipt("fabrication", {"fn": fn.__name__, "got": repr(out)})
            raise WillayError(f"{fn.__name__} returned non-outcome {out!r}")
        _receipt("call", {"fn": fn.__name__, "out": out.label})
        return out
    return wrapper


_HEADER = re.compile(
    r"fn\s+(\w+)\s*\(([^)]*)\)\s*->\s*([A-Za-z| \t]+):\s*$")


def _contract(allowed):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            out = fn(*a, **kw)
            if out.label not in allowed:
                raise WillayError(
                    f"contract: {fn.__name__} declared {sorted(allowed)}, "
                    f"returned {out.label}")
            return out
        return wrapper
    return deco


def transpile(source):
    """WILLAY subset source -> Python source string. Raises WillayError on
    malformed headers or unknown outcome names; bodies pass through as-is."""
    lines, out, i = source.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = _HEADER.match(line.strip())
        if not m:
            raise WillayError(f"line {i + 1}: expected fn header: {line!r}")
        name, args, declared = m.group(1), m.group(2), m.group(3)
        labels = [s.strip() for s in declared.split("|")]
        unknown = [s for s in labels if s not in OUTCOMES]
        if unknown:
            raise WillayError(f"line {i + 1}: unknown outcomes {unknown}")
        out.append(f"@_contract({set(labels)!r})")
        out.append("@willay")
        out.append(f"def {name}({args}):")
        i += 1
        body = 0
        while i < len(lines) and (not lines[i].strip()
                                  or lines[i][:1] in " \t"):
            if lines[i].strip():
                body += 1
            out.append(lines[i] if lines[i].strip() else "")
            i += 1
        if not body:
            raise WillayError(f"{name}: empty body")
    return "\n".join(out) + "\n"


def compile_willay(source):
    """Transpile and exec into a fresh namespace; returns the namespace."""
    ns = dict(globals())
    exec(compile(transpile(source), "<willay>", "exec"), ns)
    return ns


if __name__ == "__main__":
    SRC = '''
fn read_sensor(sensor_id: str) -> Measured | Unavailable:
    if sensor_id == "temp-1":
        return Measured(21.5)
    return Unavailable("no such sensor")

fn gossip(sensor_id: str) -> Measured | Unavailable:
    return Reported("heard it was 22")
'''
    ns = compile_willay(SRC)
    print("transpiled:\n" + transpile(SRC))
    reading = ns["read_sensor"]("temp-1")
    print("measured path:", reading.label, reading.value)
    print("unavailable path:", ns["read_sensor"]("nope").label)
    try:
        ns["gossip"]("temp-1")
    except WillayError as exc:
        print("contract violation caught:", exc)
    print("receipts:", len(_CHAIN), "chain head:", _CHAIN[-1]["hash"][:16])