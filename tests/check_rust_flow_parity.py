"""Compare the independent Rust finite join table to Python's checked IR."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evidence_flow import check_flow, SCHEMA

LABELS = ["Measured", "Unavailable", "Reported", "Synthetic"]


def verify(executable):
    output = subprocess.run([executable], capture_output=True, text=True, check=True, timeout=10).stdout
    expected = []
    for i, a in enumerate(LABELS):
        for j, b in enumerate(LABELS):
            doc = {"schema": SCHEMA,
                   "inputs": [{"id": "a", "label": a}, {"id": "b", "label": b}],
                   "nodes": [{"id": "joined", "op": "combine", "refs": ["a", "b"], "effects": []}],
                   "outputs": ["joined"]}
            result = check_flow(json.dumps(doc).encode())
            if result["status"] != "STATIC_CHECKED_UNQUALIFIED":
                raise RuntimeError("Python IR refused a valid fixture")
            mask = sum(1 << LABELS.index(label) for label in result["outputs"][0]["source_labels"])
            expected.append(f"{i},{j},{mask}")
    if output.splitlines() != expected:
        raise RuntimeError("Rust/Python label table mismatch")
    print("16/16 Rust/Python provenance joins match")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_rust_flow_parity.py <compiled fixture>")
    verify(sys.argv[1])
