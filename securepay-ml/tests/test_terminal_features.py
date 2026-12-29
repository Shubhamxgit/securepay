import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from terminal_features import terminal_features


class TerminalFeatureTests(unittest.TestCase):
    def test_terminal_history_excludes_ties_and_future(self):
        frame = pd.DataFrame({"recipient": [1, 1, 1, 2, 1],
                              "time": [100, 200, 200, 150, 1000],
                              "amount": [10., 20., 30., 500., 50.]})
        features = terminal_features(frame)
        self.assertEqual(features.loc[0, "terminal_history"], 0)
        self.assertTrue(np.isclose(features.loc[1, "terminal_history"], np.log(2)))
        self.assertEqual(features.loc[1, "terminal_history"], features.loc[2, "terminal_history"])
        self.assertEqual(features.loc[3, "terminal_history"], 0)
        self.assertTrue(np.isclose(features.loc[4, "terminal_history"], np.log(4)))
        changed = frame.copy()
        changed.loc[4, "amount"] = 999999
        pd.testing.assert_frame_equal(features.iloc[:4], terminal_features(changed).iloc[:4])


    def test_terminal_features_ignore_labels(self):
        frame = pd.DataFrame({"recipient": [1, 1], "time": [1, 2], "amount": [5., 8.]})
        first = terminal_features(frame.assign(label=[0, 1], scenario=[0, 2]))
        second = terminal_features(frame.assign(label=[1, 0], scenario=[3, 0]))
        pd.testing.assert_frame_equal(first, second)
