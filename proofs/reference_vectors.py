"""Synthetic reference comparison with existing Willay checker, not prover execution."""
import itertools
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evidence_flow import check_flow, SCHEMA

LABELS = ("Measured", "Unavailable", "Reported", "Synthetic")


def powerset(xs):
    return tuple(frozenset(c) for n in range(len(xs) + 1)
                 for c in itertools.combinations(xs, n))


def lower_pair(left, right):
    """Encode nonempty finite sets independently as leaves/aggregate nodes."""
    inputs, nodes = [], []
    for side, values in (("a", left), ("b", right)):
        refs = []
        for i, value in enumerate(sorted(values)):
            name = f"{side}{i}"
            inputs.append({"id": name, "label": value})
            refs.append(name)
        nodes.append({"id": side, "op": "alias" if len(refs) == 1 else "combine",
                      "refs": refs, "effects": []})
    nodes.append({"id": "out", "op": "combine", "refs": ["a", "b"], "effects": []})
    return json.dumps({"schema": SCHEMA, "inputs": inputs, "nodes": nodes,
                       "outputs": ["out"]}, sort_keys=True).encode("ascii")


class ReferenceVectors(unittest.TestCase):
    def test_all_finite_set_pairs(self):
        for a, b in itertools.product(powerset(LABELS), repeat=2):
            with self.subTest(a=a, b=b):
                # Independently compute both formulations: concatenated leaf
                # membership vs disjunctive reachability.
                union = frozenset(tuple(a) + tuple(b))
                for l in LABELS:
                    self.assertEqual(l in union, l in a or l in b)
                if a and b:  # Current IR cannot encode an empty label set.
                    result = check_flow(lower_pair(a, b))
                    self.assertEqual(result["status"], "STATIC_CHECKED_UNQUALIFIED")
                    self.assertEqual(result["outputs"], [{"id": "out",
                        "source_labels": sorted(union),
                        "contains_unavailable": "Unavailable" in union}])
                    for key in ("measurement_verified", "proof_verified",
                                "production_authority"):
                        self.assertIs(result[key], False)

    def test_shared_shape(self):
        # Shared subgraph with repeated path to the same declared source.
        raw = json.dumps({"schema": SCHEMA,
            "inputs": [{"id":"a","label":"Reported"},
                       {"id":"b","label":"Unavailable"}],
            "nodes": [{"id":"c","op":"alias","refs":["a"],"effects":[]},
                      {"id":"d","op":"combine","refs":["c","b"],"effects":[]},
                      {"id":"e","op":"combine","refs":["d","a"],"effects":[]}],
            "outputs":["e"]}).encode("ascii")
        result = check_flow(raw)
        self.assertEqual(result["status"], "STATIC_CHECKED_UNQUALIFIED")
        self.assertEqual(result["outputs"], [{"id":"e",
            "source_labels":["Reported","Unavailable"],"contains_unavailable":True}])
        self.assertIs(result["measurement_verified"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
