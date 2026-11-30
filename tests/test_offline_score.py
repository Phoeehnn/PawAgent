import json
from pathlib import Path
import subprocess
import sys
import unittest

from eval.offline.score import exact, score


class OfflineScoreTests(unittest.TestCase):
    def test_clean_checkout_entry_and_frozen_denominators(self):
        script = Path(__file__).resolve().parents[1] / "eval/offline/score.py"
        output = subprocess.check_output([sys.executable, "-I", "-B", str(script)])
        result = json.loads(output)
        self.assertEqual(result["memory"]["arms"]["G2"]["correct"], 10)
        self.assertEqual(result["long"]["arms"]["three"]["file_ok"], 11)
        stock = result["stock"]
        self.assertEqual(stock["first_attempts"]["pairs"], 32)
        self.assertEqual(stock["completed_pairs"]["pairs"], 31)
        self.assertIn("A1Q5", stock["first_attempts"]["gain"])
        self.assertNotIn("A1Q5", stock["completed_pairs"]["gain"])
        self.assertEqual(stock["arms"]["baseline"]["control"]["any_invoked"], 11)
        self.assertEqual(stock["arms"]["candidate"]["control"]["any_invoked"], 1)

    def test_exact_answers_and_unpaired_data(self):
        self.assertFalse(exact([True], [1]))
        self.assertFalse(exact(["b", "a"], ["a", "b"]))
        self.assertTrue(exact({"a": 1, "b": 2}, {"b": 2, "a": 1}))
        with self.assertRaises(ValueError):
            score("stock", [{"id": "x", "trials": {"candidate": {}}}])
