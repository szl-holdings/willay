"""Willay milestone 4: receipted ML semantics. Stdlib only."""
import hashlib
import json
import math

# Outcome classes are provided by milestones 1-3; standalone fallbacks keep this
# module runnable without the rest of the runtime.
try:
    from willay import Measured, Unavailable
except ImportError:
    Measured = lambda value, evidence: ("Measured", value, evidence)
    Unavailable = lambda reason: ("Unavailable", reason)


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _finite_rows(data):
    try:
        for features, target in data:
            if not math.isfinite(float(target)):
                return False
            if not all(math.isfinite(float(x)) for x in features):
                return False
    except Exception:
        return False
    return True


def train(model_params, data, steps, lr):
    params = list(model_params)
    try:
        data = list(data)
    except TypeError:
        return Unavailable(reason="empty or non-finite training data")
    if not data or not _finite_rows(data):
        return Unavailable(reason="empty or non-finite training data")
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
