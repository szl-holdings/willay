"""Synthetic, offline fixtures for the Willay readable source boundary."""
import json
import subprocess
import sys
import unittest
from fractions import Fraction

from evidence_flow import MAX_BYTES, SCHEMA, check_flow
from readable_flow import MAX_LINE_BYTES, MAX_LINES, check_readable, lower_readable


EXAMPLE = (b"source record is Reported\nsource missing is Unavailable\n"
           b"link idea from record\njoin page from idea and missing\nshow page\n")
DIRECT = {
    "schema": SCHEMA,
    "inputs": [{"id": "record", "label": "Reported"}, {"id": "missing", "label": "Unavailable"}],
    "nodes": [{"id": "idea", "op": "alias", "refs": ["record"], "effects": []},
              {"id": "page", "op": "combine", "refs": ["idea", "missing"], "effects": []}],
    "outputs": ["page"],
}


class ReadableFlowTests(unittest.TestCase):
    def hold(self, raw, reason, line=None):
        result = check_readable(raw)
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["line"], line)
        self.assertIsNone(result["ir_sha256"])
        self.assertEqual(result["outputs"], [])
        for key in ("measurement_verified", "proof_verified", "production_authority"):
            self.assertIs(result[key], False)

    def test_direct_ir_parity(self):
        result = check_readable(EXAMPLE)
        self.assertEqual(json.loads(lower_readable(EXAMPLE)), DIRECT)
        self.assertEqual(result, dict(check_flow(json.dumps(DIRECT).encode()), line=None))
        self.assertEqual(result["outputs"][0]["source_labels"], ["Reported", "Unavailable"])
        self.assertTrue(result["outputs"][0]["contains_unavailable"])
        self.assertFalse(result["measurement_verified"])

    def test_deterministic_whitespace(self):
        variant = b"\r\n" + EXAMPLE.replace(b"\n", b"  \r\n")
        self.assertEqual(lower_readable(EXAMPLE), lower_readable(variant))
        self.assertEqual(check_readable(EXAMPLE), check_readable(variant))

    def test_all_declared_labels(self):
        for label in ("Reported", "Synthetic", "Measured", "Unavailable"):
            result = check_readable(f"source item is {label}\nshow item\n".encode())
            self.assertEqual(result["outputs"][0]["source_labels"], [label])
            self.assertIs(result["measurement_verified"], False)
            self.assertIs(result["proof_verified"], False)

    def test_shared_paths(self):
        raw = b"source a is Reported\nlink b from a\njoin c from a and b\nshow c"
        self.assertEqual(check_readable(raw)["outputs"][0]["source_labels"], ["Reported"])

    def test_semantics_delegated(self):
        examples = [
            (b"source a is Reported\nsource a is Synthetic\nshow a", "DUPLICATE_DEFINITION"),
            (b"source a is Reported\nlink b from future\nshow b", "UNRESOLVED_REFERENCE"),
            (b"source a is Reported\njoin b from a and a\nshow b", "DUPLICATE_REFERENCE"),
            (b"source a is Reported\nshow b", "UNRESOLVED_OUTPUT"),
            (b"source a is Reported\nshow a\nshow a", "DUPLICATE_REFERENCE"),
            (b"source a is Reported", "INVALID_LIST_SIZE"),
        ]
        for raw, reason in examples:
            with self.subTest(reason=reason):
                self.hold(raw, reason)

    def test_phase_ordering(self):
        self.hold(b"source a is Reported\nlink b from a\nsource c is Reported\nshow b",
                  "SOURCE_AFTER_DEFINITION", 3)
        self.hold(b"source a is Reported\nshow a\nlink b from a",
                  "DEFINITION_AFTER_SHOW", 3)

    def test_closed_grammar_and_redaction(self):
        for line, reason in [
            (b"execute hidden_value", "INVALID_STATEMENT"),
            (b"source item is Trusted", "INVALID_LABEL"),
            (b"join item from a", "JOIN_ARITY"),
            (b"join item from a and b.extra", "INVALID_JOIN_REFERENCE"),
            (b"import anything", "INVALID_STATEMENT"),
        ]:
            self.hold(b"source a is Reported\n" + line, reason, 2)
            self.assertNotIn("hidden_value", str(check_readable(line)))

    def test_input_bounds_and_encoding(self):
        self.hold(b"", "INVALID_DOCUMENT_SIZE")
        self.hold(b" " * (MAX_BYTES + 1), "INVALID_DOCUMENT_SIZE")
        self.hold(b"\xff", "INVALID_ENCODING")
        self.hold(b"source a is Reported\rb", "INVALID_CONTROL_CHARACTER")
        self.hold(b"source\ta is Reported", "INVALID_CONTROL_CHARACTER")
        self.hold(b"\n" * (MAX_LINES + 1), "LINE_LIMIT")
        self.hold(b" " * (MAX_LINE_BYTES + 1), "LINE_BYTE_LIMIT", 1)

    def test_cardinality_limits(self):
        self.hold(b"\n".join(f"source s{i} is Reported".encode()
                             for i in range(129)), "INPUT_LIMIT", 129)
        self.hold(b"source a is Reported\n" + b"\n".join(
            f"link n{i} from a".encode() for i in range(257)), "NODE_LIMIT", 258)
        self.hold(b"source a is Reported\n" + b"show a\n" * 129, "OUTPUT_LIMIT", 130)
        self.hold(b"source a is Reported\njoin b from " + b" and ".join([b"a"] * 33),
                  "JOIN_ARITY", 2)

    def test_cli_entrypoint(self):
        flags = ["-O"] if not __debug__ else []
        proc = subprocess.run([sys.executable, *flags, "-B", "readable_flow.py"],
                              input=EXAMPLE, capture_output=True, check=False, timeout=5)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout), check_readable(EXAMPLE))
        bad = subprocess.run([sys.executable, *flags, "-B", "readable_flow.py"],
                             input=b"invalid secret stuff", capture_output=True, check=False, timeout=5)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["reason"], "INVALID_STATEMENT")
        self.assertNotIn(b"secret", bad.stdout)
        self.assertEqual(bad.stderr, b"")


def independent_rational_score(candidate, expected, unit, expected_unit):
    """Synthetic fixture oracle, not a Willay runtime or measurement verifier."""
    if candidate is None or expected is None:
        return "ABSTAIN"
    if unit is None or expected_unit is None or unit != expected_unit:
        return "ABSTAIN_UNIT"
    try:
        return "PASS_EXACT" if Fraction(candidate) == Fraction(expected) else "FAIL_EXACT"
    except (ValueError, ZeroDivisionError, TypeError):
        return "ABSTAIN_INVALID"

class StaticOracleSeparationTests(unittest.TestCase):
    def check_static(self, label):
        declaration = (f"source candidate is {label}\nsource oracle is Synthetic\n"
                       "join result from candidate and oracle\nshow result\n").encode("ascii")
        result = check_readable(declaration)
        self.assertEqual(result["status"], "STATIC_CHECKED_UNQUALIFIED")
        for key in ("measurement_verified", "proof_verified", "production_authority"):
            self.assertIs(result[key], False)
        return result

    def test_same_static_ir_does_not_imply_same_truth(self):
        correct = self.check_static("Reported")
        wrong = self.check_static("Reported")
        self.assertEqual(correct["ir_sha256"], wrong["ir_sha256"])
        self.assertEqual(independent_rational_score("1.25", "5/4", "m", "m"), "PASS_EXACT")
        self.assertEqual(independent_rational_score("1.20", "5/4", "m", "m"), "FAIL_EXACT")

    def test_missing_prediction_is_not_certified_by_oracle(self):
        result = self.check_static("Unavailable")
        self.assertTrue(result["outputs"][0]["contains_unavailable"])
        self.assertEqual(independent_rational_score(None, "5/4", "m", "m"), "ABSTAIN")

    def test_numeric_agreement_without_unit_agreement_abstains(self):
        self.check_static("Synthetic")
        self.assertEqual(independent_rational_score("5/4", "1.25", "m", "s"), "ABSTAIN_UNIT")
        self.assertEqual(independent_rational_score("5/4", "1.25", None, "m"), "ABSTAIN_UNIT")

    def test_absent_oracle_cannot_be_inferred_from_synthetic_prediction(self):
        self.check_static("Synthetic")
        self.assertEqual(independent_rational_score("5/4", None, "m", "m"), "ABSTAIN")

    def test_invalid_rational_abstains(self):
        self.check_static("Reported")
        self.assertEqual(independent_rational_score("1/0", "5/4", "m", "m"), "ABSTAIN_INVALID")


if __name__ == "__main__":
    unittest.main()
