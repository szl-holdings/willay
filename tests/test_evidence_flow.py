import copy
import itertools
import json
import unittest

from evidence_flow import check_flow, LABELS, MAX_BYTES, SCHEMA


def raw(doc):
    return json.dumps(doc).encode("utf-8")


def graph(a="Reported", b="Synthetic"):
    return {"schema": SCHEMA, "inputs": [{"id": "a", "label": a}, {"id": "b", "label": b}],
            "nodes": [{"id": "c", "op": "combine", "refs": ["a", "b"], "effects": []},
                      {"id": "d", "op": "alias", "refs": ["c"], "effects": []}],
            "outputs": ["d"]}


class FlowTests(unittest.TestCase):
    def hold(self, doc, reason):
        result = check_flow(doc if type(doc) is bytes else raw(doc))
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], reason)
        self.assertIsNone(result["ir_sha256"])
        self.assertEqual(result["outputs"], [])
        self.assertFalse(result["production_authority"])

    def test_all_label_pairs_preserved(self):
        for a, b in itertools.product(LABELS, repeat=2):
            with self.subTest(a=a, b=b):
                result = check_flow(raw(graph(a, b)))
                self.assertEqual(result["status"], "STATIC_CHECKED_UNQUALIFIED")
                self.assertEqual(result["outputs"], [{"id": "d", "source_labels": sorted({a, b}),
                    "contains_unavailable": "Unavailable" in {a, b}}])
                self.assertFalse(result["measurement_verified"])
                self.assertFalse(result["proof_verified"])
                self.assertFalse(result["production_authority"])

    def test_canonical_order_whitespace(self):
        doc = graph()
        a = check_flow(raw(doc))
        b = check_flow(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())
        self.assertEqual(a, b)
        self.assertNotEqual(a["ir_sha256"], check_flow(raw(graph("Measured", "Synthetic")))["ir_sha256"])

    def test_duplicate_key(self):
        self.hold(b'{"schema":"x","schema":"y"}', "DUPLICATE_KEY")

    def test_duplicate_definition(self):
        doc = graph()
        doc["nodes"][0]["id"] = "a"
        self.hold(doc, "DUPLICATE_DEFINITION")

    def test_forward_reference(self):
        doc = graph()
        doc["nodes"][0]["refs"] = ["a", "d"]
        self.hold(doc, "UNRESOLVED_REFERENCE")

    def test_effect_and_unknown_operation(self):
        doc = graph()
        doc["nodes"][0]["effects"] = ["clock"]
        self.hold(doc, "EFFECTS_NOT_SUPPORTED")
        doc = graph()
        doc["nodes"][0]["op"] = "other"
        self.hold(doc, "OP_NOT_SUPPORTED")

    def test_no_value_or_claim_fields(self):
        doc = graph()
        doc["inputs"][0]["evidence"] = "unverified"
        self.hold(doc, "INVALID_FIELDS")

    def test_no_declared_output_label(self):
        doc = graph()
        doc["nodes"][0]["label"] = "Measured"
        self.hold(doc, "INVALID_FIELDS")

    def test_reference_shape_and_duplicates(self):
        doc = graph()
        doc["nodes"][0]["refs"] = ["a", "a"]
        self.hold(doc, "DUPLICATE_REFERENCE")
        doc = graph()
        doc["nodes"][1]["refs"] = ["a", "b"]
        self.hold(doc, "INVALID_LIST_SIZE")

    def test_unresolved_output(self):
        doc = graph()
        doc["outputs"] = ["unknown"]
        self.hold(doc, "UNRESOLVED_OUTPUT")

    def test_bad_label(self):
        doc = graph()
        doc["inputs"][0]["label"] = ["Measured"]
        self.hold(doc, "INVALID_LABEL")

    def test_limits_and_parse_failures(self):
        self.hold(b"x" * (MAX_BYTES+1), "INVALID_DOCUMENT_SIZE")
        self.hold(b"not-json", "INVALID_JSON")
        self.hold(b'{"n":NaN}', "NUMBER_NOT_SUPPORTED")
        self.hold(b'{"n":1}', "NUMBER_NOT_SUPPORTED")
        doc = graph()
        doc["inputs"] = [{"id": "i"+str(i), "label": "Reported"} for i in range(129)]
        self.hold(doc, "INVALID_LIST_SIZE")


if __name__ == "__main__":
    unittest.main()
