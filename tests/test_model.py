"""F02 to F07 and F10: splits, baseline, leakage, scoring."""
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from dinecast import data, model

ROOT = Path(__file__).resolve().parents[1]
START = date(2026, 1, 1)


def series(values, item="x"):
    return data.Series("A", item, START, np.array(values, dtype=float))


def day(number):
    return START + timedelta(days=number - 1)


class ModelTests(unittest.TestCase):
    def test_F03_baseline_repeats_last_week(self):
        s = series([9] * 77 + [1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(model.predict_baseline([s], s.end)["forecast"].tolist(), [1, 2, 3, 4, 5, 6, 7])

    def test_F03_constant_fixture_has_zero_error(self):
        eligible, _ = data.assess(data.read_orders(ROOT / "fixtures/constant_orders.csv"))
        summary, forecast, _ = model.train(eligible, {})
        self.assertEqual(summary["selected_model"], model.BASELINE)  # exact tie
        self.assertEqual(forecast["forecast"].tolist(), [5.0] * 7)
        self.assertEqual(summary["holdout_overall"][0]["mae"], 0)

    def test_F05_split_dates(self):
        s = series(np.arange(140) % 11)
        summary, _, predictions = model.train([s], {})
        got = [((date.fromisoformat(b["first"]) - START).days + 1,
                (date.fromisoformat(b["last"]) - START).days + 1) for b in summary["splits"]]
        self.assertEqual(got, [(113, 119), (120, 126), (127, 133), (134, 140)])
        final = predictions[(predictions["block"] == "holdout") & (predictions["model"] == model.BASELINE)]
        self.assertEqual(final["date"].tolist(), [day(n) for n in range(134, 141)])

    def test_F04_values_after_the_cutoff_change_nothing(self):
        rng = np.random.default_rng(1)
        values = rng.integers(0, 40, 140)
        changed = values.copy()
        changed[112:] = 9999
        results = [model.predict_candidate([series(v)], day(112), {}) for v in (values, changed)]
        pd.testing.assert_frame_equal(*results)
        baseline = [model.predict_baseline([series(v)], day(112)) for v in (values, changed)]
        pd.testing.assert_frame_equal(*baseline)

    def test_F04_labels_and_features_stay_inside_the_fold(self):
        seen = {}
        original = model.make_pipeline

        def spy(*steps):
            pipeline = original(*steps)
            fit = pipeline.fit
            pipeline.fit = lambda x, y: (seen.update(y=y, x=x), fit(x, y))[1]
            return pipeline

        with patch("dinecast.model.make_pipeline", spy):  # units[i] == i, so a label reveals its own day
            model.predict_candidate([series(np.arange(140))], day(112), {})
        self.assertEqual(seen["y"].max(), 111)
        first = seen["x"].iloc[0]
        self.assertEqual((first["lag0"], first["lag6"], first["lag13"], first["mean7"], first["mean28"]),
                         (27, 21, 14, 24, 13.5))

    def test_F06_metric_oracle(self):
        self.assertEqual(model.metrics([0, 10], [2, 8]), {"rows": 2, "mae": 2, "rmse": 2, "wape_percent": 40})
        self.assertIsNone(model.metrics([0, 0], [1, 1])["wape_percent"])

    def test_F06_baseline_wins_ties(self):
        self.assertEqual(model.choose(2.0, 2.0), model.BASELINE)
        self.assertEqual(model.choose(2.0, 2.1), model.BASELINE)
        self.assertEqual(model.choose(2.0, 1.9), model.CANDIDATE)
        self.assertEqual(model.choose(2.0, None), model.BASELINE)

    def test_F07_clip_closure_and_rounding(self):
        frame = pd.DataFrame({"date": [day(1), day(2), day(3)], "outlet_id": "A", "forecast": [-2.0, 2.5, 8.0]})
        result = model.apply_rules(frame, {(day(3), "A"): False})
        self.assertEqual(result["forecast"].tolist(), [0.0, 2.5, 0.0])
        self.assertEqual([model.planning_units(v) for v in result["forecast"]], [0, 3, 0])

    def test_F10_candidate_crash_is_failed_not_lost(self):
        with patch("dinecast.model.predict_candidate", side_effect=MemoryError("simulated")):
            summary, _, _ = model.train([series(np.arange(84) % 5)], {})
        self.assertEqual(summary["candidate"], {"status": "failed", "error": "MemoryError"})
        self.assertEqual(summary["selected_model"], model.BASELINE)
        self.assertEqual([m["model"] for m in summary["validation_overall"]], [model.BASELINE])

    def test_F02_training_is_blocked_without_series(self):
        with self.assertRaises(model.NoEligibleSeries):
            model.train([], {})


if __name__ == "__main__":
    unittest.main()
