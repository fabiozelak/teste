import unittest

import numpy as np
import pandas as pd

from comparison import _dtw_alignment, compare_sequences


class ComparisonTests(unittest.TestCase):
    def test_dtw_alignment_covers_tail(self):
        a = np.array([0.0, 1.0, 2.0], dtype=float)
        b = np.array([0.0, 1.0, 2.0, 3.0], dtype=float)
        aligned_a, aligned_b, score = _dtw_alignment(a, b)

        self.assertGreaterEqual(len(aligned_a), max(len(a), len(b)))
        self.assertEqual(len(aligned_a), len(aligned_b))
        self.assertGreaterEqual(score, 0.0)

    def test_compare_sequences_axis_validation(self):
        data = pd.DataFrame(
            {
                "frame": [0, 1],
                "landmark": [24, 24],
                "x": [0.0, 0.1],
                "y": [1.0, 1.2],
                "z": [2.0, 2.1],
            }
        )

        with self.assertRaises(ValueError):
            compare_sequences(data, data, landmark_id=24, axis="w")

    def test_compare_sequences_success(self):
        candidate = pd.DataFrame(
            {
                "frame": [0, 1, 2],
                "landmark": [24, 24, 24],
                "x": [0.0, 0.1, 0.2],
                "y": [1.0, 1.1, 1.2],
                "z": [2.0, 2.1, 2.2],
            }
        )
        reference = pd.DataFrame(
            {
                "frame": [0, 1, 2],
                "landmark": [24, 24, 24],
                "x": [0.0, 0.12, 0.25],
                "y": [1.0, 1.05, 1.18],
                "z": [2.0, 2.0, 2.3],
            }
        )

        result = compare_sequences(candidate, reference, landmark_id=24, axis="y")
        self.assertGreaterEqual(result.score, 0.0)
        self.assertEqual(len(result.aligned_candidate), len(result.aligned_reference))


if __name__ == "__main__":
    unittest.main()
