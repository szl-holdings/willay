"""Willay milestone 4: receipted ML semantics. Stdlib only."""
import hashlib
import json
import math
from dataclasses import dataclass

# Outcome classes are provided by milestones 1-3; standalone fallbacks keep this
# module runnable without the rest of the runtime.
try:
    from willay import Measured, Unavailable
except ImportError:
    @dataclass(frozen=True)
    class Measured:
        value: object
        evidence: object

    @dataclass(frozen=True)
    class Unavailable:
        reason: str


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def train(model_params, data, steps, lr):
    params = list(model_params)
    data = list(data)
    if not data:
        return Unavailable(reason="empty training data")
    if not isinstance(steps, int) or isinstance(steps, bool) or steps < 0:
        raise ValueError("steps must be a non-negative integer")
    if not math.isfinite(lr) or lr < 0:
        raise ValueError("lr must be finite and non-negative")
    receipt = {"previous": "0" * 64, "steps": []}
    for step in range(steps):
        gradient = [0.0] * len(params)
        loss = 0.0
        for features, target in data:
            error = sum(p * x for p, x in zip(params, features)) - target
            loss += error * error
            for i, x in enumerate(features):
                gradient[i] += 2.0 * error * x
        loss /= len(data)
        if not math.isfinite(loss):
            receipt["diverged_at"] = step
            receipt["loss"] = repr(loss)
            return Unavailable(reason="diverged at step %d" % step)
        for i, g in enumerate(gradient):
            params[i] -= lr * g / len(data)
        entry = {"step": step, "loss": loss, "params_hash": _hash(params),
                 "previous": receipt["previous"]}
        entry["hash"] = _hash(entry)
        receipt["steps"].append(entry)
        receipt["previous"] = entry["hash"]
    return Measured(params, evidence=receipt)


if __name__ == "__main__":
    data = [([1.0], 2.0), ([2.0], 4.0), ([3.0], 6.0)]
    converged = train([0.0], data, steps=30, lr=0.1)
    print("Converging receipts (first/last):")
    steps = converged.evidence["steps"]
    print(steps[0])
    print(steps[-1])
    print("Converged params:", converged.value)

    diverged = train([0.0], data, steps=30, lr=1e308)
    print("Diverging run:", diverged)
