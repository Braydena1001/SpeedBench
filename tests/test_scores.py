import unittest

from app.core.scores import overall_category_score, percentile_rank


class ScoreTests(unittest.TestCase):
    def test_higher_is_better_percentile(self):
        self.assertEqual(percentile_rank(20, [10, 20, 30]), 50.0)

    def test_lower_is_better_percentile(self):
        self.assertEqual(
            percentile_rank(10, [10, 20, 30], higher_is_better=False),
            83.33333333333333,
        )

    def test_overall_score_is_average(self):
        self.assertEqual(
            overall_category_score([100, 80, 60]),
            80.0,
        )


if __name__ == "__main__":
    unittest.main()
