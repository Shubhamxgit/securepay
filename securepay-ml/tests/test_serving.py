import sys
from pathlib import Path
import tempfile
import unittest
import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from behaviour_features import GROUPS, encode
from calibrate import fit_calibrator
from risk_policy import fit_policy, action
from serve_model import Scorer


class ServingTests(unittest.TestCase):
    def test_versioned_scoring_and_explanation(self):
        cols = GROUPS["B"]
        rows = [encode(a, 1000, dict(historyCount=0)) for a in [1, 2, 10, 100, 200, 500]]
        x = pd.DataFrame(rows)[cols]
        model = make_pipeline(StandardScaler(), LogisticRegression()).fit(x, [0,0,0,1,1,1])
        raw = model.predict_proba(x)[:,1]
        cal = fit_calibrator(raw, [0,0,0,1,1,1])
        b = dict(model=model, anomaly=None, columns=cols, kind="logistic", calibrator=cal,
                 probability_ok=False, threshold=.6, policy=fit_policy(raw),
                 feature_version="wallet-v2", dataset="handbook",
                 model_version="securepay-behaviour-v2-fixture")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"model.joblib"
            joblib.dump(b, path)
            scorer = Scorer(path)
            result = scorer.assess(dict(amount=100, timestamp=1000, featureVersion="wallet-v2",
                historyCount=0, meanAmount=None, priorRecipient=0))
            self.assertTrue(0 <= result["riskIndex"] <= 100)
            self.assertIsNone(result["fraudProbabilityPct"])
            self.assertTrue(result["reasons"])
            self.assertTrue(result["observations"])
            with self.assertRaises(ValueError):
                scorer.assess(dict(amount=100, timestamp=1000, featureVersion="wallet-v1"))

    def test_policy_boundaries(self):
        p = dict(verify=.2, hold=.5, reject=.9)
        self.assertEqual([action(s, p) for s in [.2,.3,.7,.95]],
                         ["APPROVED","VERIFY","ON_HOLD","REJECTED"])


if __name__ == "__main__":
    unittest.main()
