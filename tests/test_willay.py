import json
import unittest

import proof as p
import transpile as t
import willay as w


class WillayRuntimeTests(unittest.TestCase):
    def test_outcomes_and_fabrication_catch(self):
        self.assertEqual(w.read_sensor("a1").value, 21.7)
        self.assertIsInstance(w.read_sensor("broken"), w.Unavailable)
        with self.assertRaises(w.WillayError):
            w.fabricate()

    def test_receipt_chain_verifies_and_detects_tamper(self):
        data = w.CHAIN.export()
        self.assertTrue(w.ReceiptChain.verify(data))
        receipts = json.loads(data)
        if receipts:
            receipts[0]["hash"] = "0" * 64
            self.assertFalse(w.ReceiptChain.verify(receipts))

    def test_transpile_contract(self):
        source = (
            'fn read_sensor(sensor_id: str) -> Measured | Unavailable:\n'
            '    if sensor_id == "temp-1":\n'
            '        return Measured(21.5)\n'
            '    return Unavailable("no such sensor")\n\n'
            'fn gossip(sensor_id: str) -> Measured | Unavailable:\n'
            '    return Reported("heard it")\n'
        )
        ns = t.compile_willay(source)
        self.assertEqual(ns["read_sensor"]("temp-1").value, 21.5)
        self.assertIsInstance(ns["read_sensor"]("nope"), t.Unavailable)
        with self.assertRaises(t.WillayError):
            ns["gossip"]("temp-1")

    def test_proof_seal(self):
        p.seal()
        with self.assertRaises(p.WillayError):
            @p.guarantees(novel_attack_refusal=0.9)
            def weak_model():
                return "no"
        result = p.check_guarantees({
            "novel_attack_refusal_min": 1.0,
            "expected_calibration_error_max": 0.12,
        })
        self.assertTrue(result["passed"])


if __name__ == "__main__":
    unittest.main()
