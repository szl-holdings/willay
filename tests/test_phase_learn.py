import json
import unittest

import willay as willay_module
from phase_learn import ingest_phase_learn_receipt, propose_two_rep_run
from willay import Measured, ReceiptChain, Synthetic, Unavailable


# Synthetic fixtures only; no estate weights, credentials, or live run data.
RECEIPT = {
    "status": "MEASURED",
    "phase_learn": "phase_learn/1.0.1",
    "run_dir": "/runs/phase_learn_test",
    "mix_sha256": "9c7786f4cd0899b448247035ab16481aa17d614c58e84c183855fa3f15f87e0d",
    "reps": [
        {"rep": 1, "adapter_dir": "/runs/rep1", "adapter_digest": "c4cf3660", "steps": 33},
        {"rep": 2, "adapter_dir": "/runs/rep2", "adapter_digest": "4b33dfc6", "steps": 33},
    ],
}


class PhaseLearnTests(unittest.TestCase):
    def setUp(self):
        willay_module.CHAIN = willay_module.ReceiptChain()

    def test_ingest_preserves_reported_claims(self):
        outcome = ingest_phase_learn_receipt(RECEIPT)
        self.assertIsInstance(outcome, Measured)
        self.assertEqual(outcome.value["rep_count"], 2)
        self.assertEqual(outcome.value["training_claims"], "REPORTED")
        self.assertTrue(all(rep["claim_status"] == "REPORTED" for rep in outcome.value["reps"]))
        evidence = json.loads(outcome.evidence)
        self.assertEqual(evidence["source_sha256"], outcome.value["source_sha256"])
        self.assertTrue(ReceiptChain.verify(willay_module.CHAIN.export(),
                                            willay_module.CHAIN.head))

    def test_non_measured_status_is_unavailable(self):
        bad = dict(RECEIPT, status="REPORTED")
        outcome = ingest_phase_learn_receipt(bad)
        self.assertIsInstance(outcome, Unavailable)
        self.assertIn("not MEASURED", outcome.reason)

    def test_missing_rep_fields_are_unavailable(self):
        bad = dict(RECEIPT, reps=[{"rep": 1}])
        outcome = ingest_phase_learn_receipt(bad)
        self.assertIsInstance(outcome, Unavailable)
        self.assertIn("missing", outcome.reason)

    def test_propose_two_rep_plan_is_synthetic_and_gated(self):
        outcome = propose_two_rep_run(RECEIPT)
        self.assertIsInstance(outcome, Synthetic)
        self.assertEqual(outcome.value["reps"], [1, 2])
        self.assertFalse(outcome.value["resume_from_existing_adapters"])
        self.assertTrue(outcome.value["owner_named_yes_required"])
        self.assertFalse(outcome.value["live_training_changed"])

    def test_resume_requires_receipted_evidence(self):
        outcome = propose_two_rep_run(RECEIPT, resume_supported=True)
        self.assertIsInstance(outcome, Unavailable)
        self.assertIn("evidence", outcome.reason)


if __name__ == "__main__":
    unittest.main()
