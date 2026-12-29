import sys
from pathlib import Path
import unittest
import tempfile
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from behaviour_features import build_features, History, encode, median_distance
from data_loader import splits, load
from calibrate import fit_calibrator, calibrated
from evaluate import budget_threshold


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.f = pd.DataFrame(dict(customer=["a","a","a","a","b"],
            recipient=["x","x","y","y","z"], time=[0,60,60,120,120], amount=[100,200,300,1000,10],
            label=[0,1,0,1,0]))

    def test_ties_cold_and_personalisation(self):
        x = build_features(self.f)
        self.assertEqual(x.iloc[0].missing_history, 1)
        self.assertEqual(x.iloc[1].log_history, x.iloc[2].log_history)
        self.assertAlmostEqual(x.iloc[3].log_mean, np.log1p(200))
        self.assertAlmostEqual(x.iloc[3].log_mean_ratio, np.log1p(5))
        self.assertEqual(x.iloc[4].missing_history, 1)

    def test_future_and_labels_do_not_leak(self):
        old = build_features(self.f)
        f = self.f.copy()
        f.loc[3, "amount"] = 999999
        f["label"] = 1-f.label
        f["scenario"] = 99
        new = build_features(f)
        pd.testing.assert_frame_equal(old.iloc[:3], new.iloc[:3])

    def test_shared_encoder(self):
        h = History()
        h.update(0, 100, "x", None)
        h.update(60, 200, "x", None)
        actual = encode(300, 120, h.snapshot(120, "y", None))
        expected = build_features(pd.DataFrame(dict(customer=[1,1,1], recipient=["x","x","y"],
            time=[0,60,120], amount=[100,200,300]))).iloc[2]
        np.testing.assert_allclose(list(actual.values()), expected.to_numpy())

    def test_mad(self):
        for a in [[1], [1,2], [1,2,8,20], [1,1,1,10], [0,1,3,8,10]]:
            med = np.median(a)
            self.assertAlmostEqual(median_distance(a, med), np.median(np.abs(np.array(a)-med)))

    def test_daily_has_no_intraday(self):
        x = build_features(self.f, intraday=False)
        self.assertTrue((x.missing_intraday == 1).all())
        self.assertTrue((x.count10m == 0).all())

    def test_budget_ties_and_calibration(self):
        p = np.array([.1,.2,.3,.3,.9])
        self.assertLessEqual((p > budget_threshold(p, 400)).sum(), 2)
        c = fit_calibrator(p, [0,0,0,1,1])
        q = calibrated(c, p)
        self.assertTrue(((q >= 0)&(q <= 1)).all())

    def test_missing_amount_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bank.csv"
            pd.DataFrame(dict(customer=["a"], merchant=["b"], step=[1],
                              amount=[np.nan], fraud=[0])).to_csv(p, index=False)
            with self.assertRaises(ValueError):
                load(p, "banksim")


if __name__ == "__main__":
    unittest.main()
