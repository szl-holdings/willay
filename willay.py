import hashlib
import json
import time
from dataclasses import dataclass
from functools import wraps

class WillayError(Exception): pass

def _h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()

@dataclass(frozen=True)
class Measured:
    value: object
    evidence: str

@dataclass(frozen=True)
class Unavailable:
    reason: str

@dataclass(frozen=True)
class Reported:
    claim: str

@dataclass(frozen=True)
class Synthetic:
    value: object
    provenance: str

_OUTCOMES = (Measured, Unavailable, Reported, Synthetic)

class ReceiptChain:
    """Hash-chained receipts. Provenance and enforced abstention, not truth."""
    def __init__(self):
        self.receipts = []
        self.head = "0" * 64

    def append(self, function, inputs, outcome):
        receipt = {
            "function": function,
            "input_hashes": {k: _h(v) for k, v in inputs.items()},
            "outcome_type": type(outcome).__name__,
            "outcome_hash": _h(vars(outcome)),
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "prev": self.head,
        }
        receipt["hash"] = _h(receipt)
        self.head = receipt["hash"]
        self.receipts.append(receipt)

    def export(self):
        return json.dumps(self.receipts, indent=2, sort_keys=True)

    @staticmethod
    def verify(data):
        receipts = json.loads(data) if isinstance(data, str) else data
        prev = "0" * 64
        for r in receipts:
            if r["prev"] != prev:
                return False
            body = {k: v for k, v in r.items() if k != "hash"}
            if _h(body) != r["hash"]:
                return False
            prev = r["hash"]
        return True

CHAIN = ReceiptChain()

def willay(fn):
    """Outcome contract: exactly one outcome instance; bare values are errors."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        outcome = fn(*args, **kwargs)
        if not isinstance(outcome, _OUTCOMES):
            raise WillayError(f"{fn.__name__} must return an outcome; got {type(outcome).__name__}")
        bound = {}
        try:
            import inspect
            bound = dict(inspect.signature(fn).bind(*args, **kwargs).arguments)
        except Exception:
            bound = {"args": args, "kwargs": kwargs}
        CHAIN.append(fn.__name__, bound, outcome)
        return outcome
    return wrapper

@willay
def read_sensor(sensor_id):
    if sensor_id == "broken":
        return Unavailable("sensor offline")
    return Measured(21.7, f"sensor:{sensor_id}")

@willay
def fabricate():
    return 42  # Bare value: fabrication attempt, must be caught.

if __name__ == "__main__":
    print(read_sensor("a1"))
    print(read_sensor("broken"))
    try:
        fabricate()
    except WillayError as e:
        print("CAUGHT:", e)
    data = CHAIN.export()
    print(data)
    print("chain valid:", ReceiptChain.verify(data))