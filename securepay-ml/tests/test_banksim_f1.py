import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from banksim_f1 import make_features


class BankSimFeatureTests(unittest.TestCase):
    def test_unknown_category_and_labels_are_safe(self):
        frame = pd.DataFrame(dict(category=["food", "new"], label=[0, 1]))
        base = pd.DataFrame(dict(log_amount=[1., 2.], other=[3., 4.]))
        x = make_features(frame, base, ["food"], True)
        self.assertEqual(list(x.category_food), [1., 0.])
        y = make_features(frame.assign(label=[1, 0]), base, ["food"], True)
        pd.testing.assert_frame_equal(x, y)
