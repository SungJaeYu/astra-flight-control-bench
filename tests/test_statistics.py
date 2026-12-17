"""Check that reliability and distribution formulas retain their denominators."""

import unittest
from analysis.analyze import metrics, distribution
from analysis.contrasts import contrast
from random import Random
from analysis.resources import describe


class Statistics(unittest.TestCase):
    def test_pass_all_uses_subsets(self):
        trials = [
            dict(
                result="pass" if i else "hard_touch",
                commands=25,
                wall_s=85,
                error_m=5,
                abs_cross_track_m=0.2,
                sink=0.95,
            )
            for i in range(10)
        ]
        cell = metrics(trials)
        self.assertAlmostEqual(cell["success"], 0.9)
        self.assertAlmostEqual(cell["pass_all_2"], 0.8)
        self.assertAlmostEqual(cell["pass_all_4"], 0.6)
        self.assertEqual(cell["pass_all_10"], 0)

    def test_quantiles_and_missing_measurement(self):
        stats = distribution([None, *range(1, 11)], "x")
        self.assertEqual(stats["x_n"], 10)
        self.assertEqual(stats["x_median"], 5.5)
        self.assertEqual(stats["x_p90"], 9)
        self.assertEqual(stats["x_worst"], 10)
        self.assertIsNone(distribution([None], "x")["x_sd"])

    def test_contrast_sign(self):
        self.assertEqual(contrast([10] * 10, [8] * 10, Random(2), 400), (-2, -2, -2))
        self.assertEqual(contrast([], [1], Random(2)), (None, None, None))

    def test_coverage(self):
        flights = [
            dict(
                case="A",
                wall_s="4",
                commands="3",
                input_tokens="",
                startup_to_first_action_s="",
                cached_input_tokens="",
                output_tokens="",
                reasoning_output_tokens="",
            )
        ]
        commands = [dict(case="A", decision_gap_s="") for _ in range(3)]
        d = describe(flights, commands, "A")
        self.assertEqual(d["n"], 1)
        self.assertEqual(d["token_flights"], 0)
        self.assertIsNone(d["gap_median_s"])


if __name__ == "__main__":
    unittest.main()
