import importlib.util
import sys
import unittest
from pathlib import Path

import ml
from willay import Measured, Unavailable


DATA = [([1.0], 2.0), ([2.0], 4.0), ([3.0], 6.0)]


class MlTests(unittest.TestCase):
    def test_converges_with_receipted_steps(self):
        result = ml.train([0.0], DATA, steps=30, lr=0.1)
        self.assertIsInstance(result, Measured)
        self.assertAlmostEqual(result.value[0], 2.0, places=6)
        self.assertEqual(len(result.evidence["steps"]), 30)
        self.assertEqual(result.evidence["steps"][-1]["loss"], 0.0)

    def test_divergence_is_unavailable(self):
        result = ml.train([0.0], DATA, steps=30, lr=1e308)
        self.assertIsInstance(result, Unavailable)
        self.assertIn("diverged", result.reason)

    def test_empty_data_is_unavailable(self):
        result = ml.train([0.0], [], steps=1, lr=0.1)
        self.assertIsInstance(result, Unavailable)
        self.assertEqual(result.reason, "empty training data")

    def test_invalid_controls_raise_value_error(self):
        for steps in (-1, True, 1.5):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                ml.train([0.0], DATA, steps=steps, lr=0.1)
        for lr in (float("nan"), float("inf"), -0.1):
            with self.subTest(lr=lr), self.assertRaises(ValueError):
                ml.train([0.0], DATA, steps=1, lr=lr)

    def test_generator_input_matches_list_input(self):
        expected = ml.train([0.0], DATA, steps=2, lr=0.1)
        actual = ml.train([0.0], (row for row in DATA), steps=2, lr=0.1)
        self.assertEqual(actual.value, expected.value)
        self.assertEqual(actual.evidence["steps"], expected.evidence["steps"])

    def test_zero_steps_returns_params_unchanged(self):
        result = ml.train([0.0], DATA, steps=0, lr=0.1)
        self.assertIsInstance(result, Measured)
        self.assertEqual(result.value, [0.0])
        self.assertEqual(result.evidence["steps"], [])

    def test_zero_lr_is_noop(self):
        result = ml.train([0.0], DATA, steps=2, lr=0.0)
        self.assertEqual(result.value, [0.0])
        self.assertEqual(len(result.evidence["steps"]), 2)

    def test_standalone_fallback_returns_outcome_object(self):
        path = Path(__file__).resolve().parents[1] / "ml.py"
        previous = sys.modules.get("willay")
        sys.modules["willay"] = None
        try:
            spec = importlib.util.spec_from_file_location("willay_ml_standalone_test", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            result = module.train([0.0], [([1.0], 2.0)], steps=1, lr=0.1)
            self.assertTrue(hasattr(result, "value"))
            self.assertTrue(hasattr(result, "evidence"))
            self.assertAlmostEqual(result.value[0], 0.4, places=6)
        finally:
            if previous is None:
                sys.modules.pop("willay", None)
            else:
                sys.modules["willay"] = previous


if __name__ == "__main__":
    unittest.main()
