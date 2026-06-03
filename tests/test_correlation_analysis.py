import unittest

import pandas as pd

from quantsystem.domain.services.correlation_analysis import (
    build_aligned_returns,
    compute_correlation_matrix,
    compute_pairwise_correlations,
    compute_returns,
)


class CorrelationAnalysisTests(unittest.TestCase):
    def test_compute_returns_simple_and_log(self):
        index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
        prices = pd.Series([100.0, 110.0, 121.0, 133.1], index=index)

        simple_returns = compute_returns(prices, "simple")
        log_returns = compute_returns(prices, "log")

        self.assertEqual(len(simple_returns), 3)
        self.assertEqual(len(log_returns), 3)
        self.assertAlmostEqual(float(simple_returns.iloc[0]), 0.10, places=8)

    def test_correlation_matrix_perfect_positive(self):
        index = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
        series_a = pd.Series([100, 101, 102, 103, 104, 105], index=index)
        series_b = series_a * 2

        returns_a = compute_returns(series_a, "simple")
        returns_b = compute_returns(series_b, "simple")
        aligned = build_aligned_returns({"A": returns_a, "B": returns_b})
        matrix = compute_correlation_matrix(aligned, "pearson")

        self.assertAlmostEqual(float(matrix.loc["A", "B"]), 1.0, places=8)

    def test_pairwise_overlap_status(self):
        index_base = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
        index_other = pd.date_range("2024-01-03", periods=3, freq="D", tz="UTC")

        base_prices = pd.Series([100, 101, 102, 103, 104, 105], index=index_base)
        other_prices = pd.Series([200, 202, 204], index=index_other)

        returns_map = {
            "BTC": compute_returns(base_prices, "simple"),
            "SPX": compute_returns(other_prices, "simple"),
        }

        results = compute_pairwise_correlations(
            returns_map=returns_map,
            base_symbol="BTC",
            method="pearson",
            min_overlap=5,
        )

        self.assertEqual(results[0]["symbol"], "SPX")
        self.assertEqual(results[0]["status"], "insufficient_overlap")


if __name__ == "__main__":
    unittest.main()
