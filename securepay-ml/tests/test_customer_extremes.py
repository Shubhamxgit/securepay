import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from customer_extremes import customer_extremes


class CustomerExtremeTests(unittest.TestCase):
    def test_past_only_ties_and_expiration(self):
        frame = pd.DataFrame(dict(customer=[1, 1, 1, 1, 2],
            time=[0, 10, 10, 90000, 90000], amount=[10., 20., 30., 60., 5.]))
        x = customer_extremes(frame)
        self.assertAlmostEqual(float(x.loc[1, "customer_max_ratio_86400"]), np.log1p(2), places=6)
        self.assertAlmostEqual(float(x.loc[2, "customer_max_ratio_86400"]), np.log1p(3), places=6)
        self.assertAlmostEqual(float(x.loc[3, "customer_max_86400"]), 0, places=6)
        self.assertAlmostEqual(float(x.loc[3, "customer_max_604800"]), np.log1p(30), places=6)
        self.assertEqual(float(x.loc[4, "customer_all_max_ratio"]), np.float32(np.log1p(5)))
        changed = frame.copy()
        changed.loc[3, "amount"] = 99999
        pd.testing.assert_frame_equal(x.iloc[:3], customer_extremes(changed).iloc[:3])
