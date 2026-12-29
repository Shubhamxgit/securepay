import importlib.util
import sys
from pathlib import Path
import unittest
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch is optional")
class SequenceTests(unittest.TestCase):
    def test_customer_and_timestamp_boundaries(self):
        from neural import sequence_indices
        f = pd.DataFrame(dict(customer=["a","a","a","a","b"], time=[0,60,60,120,120]))
        ix = sequence_indices(f, 10)
        self.assertEqual(ix[1, -1], 0)
        self.assertEqual(ix[2, -1], 0)
        self.assertEqual(list(ix[3, -3:]), [0,1,2])
        self.assertTrue((ix[4] == -1).all())
