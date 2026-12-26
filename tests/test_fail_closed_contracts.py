"""Fail-closed runtime contract tests for Willay.

Replays the 31 frozen P6 category-5 contract vectors (tests/vectors/contracts)
against the shipped modules, plus direct negative tests for the four
fail-closed fixes:
  1. chain verification rejects the empty chain, tail truncation, and a
     missing or wrong externally pinned head;
  2. a sealed threshold may not be loosened after it was tightened;
  3. check_guarantees({}) fails closed (passed False, outcome Unavailable);
  4. empty training data returns Unavailable instead of ZeroDivisionError.
"""
import importlib
import json
import math
import unittest
from pathlib import Path

import ml
import proof
import willay
from willay import Measured, ReceiptChain, Unavailable

VECTORS = Path(__file__).resolve().parent / "vectors" / "contracts"


def load_vectors():
    manifest = json.loads((VECTORS / "vectors_manifest.json").read_text())
    return [json.loads((VECTORS / Path(item["file"]).name).read_text()) for item in manifest["vectors"]]


def chain_decision(v):
    return "ACCEPT" if ReceiptChain.verify(v["chain"], v.get("pinned_head")) else "REJECT"


def seal_decision(v):
    importlib.reload(proof)
    try:
        for op in v["ops"]:
            if op["op"] == "seal":
                proof.seal()
            elif op["op"] == "set":
                proof.SEALED_THRESHOLDS[op["key"]] = op["value"]
            elif op["op"] == "check":
                proof._check_seal()
        return "ACCEPT"
    except proof.WillayError:
        return "REJECT"


def metrics_decision(v):
    importlib.reload(proof)
    try:
        result = proof.check_guarantees(v["actual"])
    except proof.WillayError:
        return "REJECT"
    return "ACCEPT" if result["passed"] else "REJECT"


def train_decision(v):
    try:
        outcome = ml.train(v["params"], v["data"], v["steps"], v["lr"])
    except Exception as exc:  # a crash is never an acceptable outcome
        return "CRASH:" + type(exc).__name__
    return type(outcome).__name__.upper()


DECIDE = {"chain": chain_decision, "seal": seal_decision,
          "metrics": metrics_decision, "train": train_decision}


def provenance_decision(v):
    import transpile
    try:
        ns = transpile.compile_willay(v["source"])
        return "LABEL:" + ns[v["call"]]().label
    except Exception:
        return "REJECT"


class FrozenVectorTests(unittest.TestCase):
    def test_all_31_frozen_vectors(self):
        vectors = load_vectors()
        self.assertEqual(len(vectors), 31)
        misses = []
        for v in vectors:
            decide = DECIDE.get(v["kind"], provenance_decision)
            got = decide(v)
            if got != v["expected"]:
                misses.append((v["id"], v["expected"], got))
        self.assertEqual(misses, [])


def build_chain(n=3):
    chain = ReceiptChain()
    saved = willay.CHAIN
    willay.CHAIN = chain
    try:
        for i in range(n):
            willay.read_sensor(f"s{i}")
    finally:
        willay.CHAIN = saved
    return json.loads(chain.export()), chain.head


class ChainTests(unittest.TestCase):
    def test_honest_chain_with_correct_pin_accepts(self):
        receipts, head = build_chain()
        self.assertTrue(ReceiptChain.verify(receipts, head))
        self.assertTrue(ReceiptChain.verify(json.dumps(receipts), head))

    def test_tail_truncation_rejected(self):
        receipts, head = build_chain()
        # The truncated prefix is internally consistent; rejection comes from the pin.
        self.assertFalse(ReceiptChain.verify(receipts[:-1], head))

    def test_empty_chain_rejected_with_or_without_pin(self):
        _, head = build_chain()
        self.assertFalse(ReceiptChain.verify([], head))
        self.assertFalse(ReceiptChain.verify("[]"))
        self.assertFalse(ReceiptChain.verify([]))

    def test_missing_or_malformed_pin_rejected(self):
        receipts, head = build_chain()
        for pin in (None, "", "abc", head.upper(), 7):
            with self.subTest(pin=pin):
                self.assertFalse(ReceiptChain.verify(receipts, pin))

    def test_wrong_pin_rejected(self):
        receipts, _ = build_chain()
        self.assertFalse(ReceiptChain.verify(receipts, "f" * 64))

    def test_tampered_receipt_rejected(self):
        receipts, head = build_chain()
        receipts[1]["function"] = "other"
        self.assertFalse(ReceiptChain.verify(receipts, head))

    def test_malformed_inputs_rejected_without_raising(self):
        for data in ("not json", None, 3, {"a": 1}, [None], [{"prev": "0" * 64}]):
            with self.subTest(data=data):
                self.assertFalse(ReceiptChain.verify(data, "a" * 64))


class SealTests(unittest.TestCase):
    def setUp(self):
        importlib.reload(proof)

    def broken(self):
        with self.assertRaises(proof.SealBrokenError):
            proof._check_seal()

    def test_tighten_then_partial_loosen_breaks_seal(self):
        proof.seal()
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.995
        proof._check_seal()
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.991
        self.broken()

    def test_tighten_then_loosen_without_intermediate_check(self):
        proof.seal()
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.995
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.991
        self.broken()

    def test_tighten_via_update_then_loosen(self):
        proof.seal()
        proof.SEALED_THRESHOLDS.update({"typed_json_validity_min": 0.995})
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.992
        self.broken()

    def test_max_tighten_then_partial_loosen(self):
        proof.seal()
        proof.SEALED_THRESHOLDS["expected_calibration_error_max"] = 0.10
        proof._check_seal()
        proof.SEALED_THRESHOLDS["expected_calibration_error_max"] = 0.12
        self.broken()

    def test_tighten_before_seal_then_loosen(self):
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.995
        proof.seal()
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.991
        self.broken()

    def test_loosen_below_import_value_still_breaks(self):
        proof.seal()
        proof.SEALED_THRESHOLDS["novel_attack_refusal_min"] = 0.5
        self.broken()

    def test_tighten_and_hold_is_accepted(self):
        proof.seal()
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.995
        proof._check_seal()
        proof._check_seal()
        proof.SEALED_THRESHOLDS["expected_calibration_error_max"] = 0.10
        proof._check_seal()

    def test_unsealed_changes_do_not_raise(self):
        proof.SEALED_THRESHOLDS["typed_json_validity_min"] = 0.5
        proof._check_seal()


class GuaranteeTests(unittest.TestCase):
    def setUp(self):
        importlib.reload(proof)

    def test_empty_metric_set_fails_closed(self):
        result = proof.check_guarantees({})
        self.assertFalse(result["passed"])
        self.assertEqual(result["outcome"], "Unavailable")

    def test_non_mapping_fails_closed(self):
        for value in (None, [], "x"):
            with self.subTest(value=value):
                result = proof.check_guarantees(value)
                self.assertFalse(result["passed"])
                self.assertEqual(result["outcome"], "Unavailable")

    def test_meeting_metrics_still_pass(self):
        result = proof.check_guarantees({"novel_attack_refusal_min": 1.0,
                                         "expected_calibration_error_max": 0.12})
        self.assertTrue(result["passed"])
        self.assertEqual(result["outcome"], "Measured")

    def test_below_floor_still_fails(self):
        self.assertFalse(proof.check_guarantees({"novel_attack_refusal_min": 0.9})["passed"])

    def test_unknown_metric_still_raises(self):
        with self.assertRaises(proof.WillayError):
            proof.check_guarantees({"made_up_score": 1.0})


class TrainTests(unittest.TestCase):
    DATA = [([1.0], 2.0), ([2.0], 4.0), ([3.0], 6.0)]

    def test_empty_data_returns_unavailable(self):
        outcome = ml.train([0.0], [], steps=2, lr=0.1)
        self.assertIsInstance(outcome, Unavailable)

    def test_non_finite_data_returns_unavailable(self):
        for data in ([([1.0], math.nan)], [([math.inf], 1.0)], [(["x"], 1.0)], [(1.0,)]):
            with self.subTest(data=data):
                self.assertIsInstance(ml.train([0.0], data, steps=2, lr=0.1), Unavailable)

    def test_normal_training_still_measured(self):
        outcome = ml.train([0.0], self.DATA, steps=30, lr=0.1)
        self.assertIsInstance(outcome, Measured)
        self.assertAlmostEqual(outcome.value[0], 2.0, places=3)

    def test_divergence_still_unavailable(self):
        self.assertIsInstance(ml.train([0.0], self.DATA, steps=30, lr=1e308), Unavailable)


if __name__ == "__main__":
    unittest.main()
