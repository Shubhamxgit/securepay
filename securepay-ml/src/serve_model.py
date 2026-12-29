"""Load a trusted, locally exported bundle and score the shared wallet contract."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from behaviour_features import encode, GROUPS
from train import predict, VERSION
from calibrate import calibrated
from explain import observations
from risk_policy import action as policy_action

LABELS = {
    "log_amount": "payment amount", "log_history": "number of earlier payments",
    "log_mean_ratio": "amount relative to earlier average",
    "log_median_ratio": "amount relative to earlier median",
    "log_mean": "earlier average amount", "log_median": "earlier median amount",
    "log_std": "variation in earlier amounts", "log_mad": "median amount deviation",
    "log_gap": "time since the last payment", "count10m": "payments in ten minutes",
    "count1h": "payments in one hour", "count24h": "payments in one day",
    "count7d": "payments in seven days", "count30d": "payments in thirty days",
    "new_recipient": "first payment to this recipient", "log_prior_recipient": "prior recipient payments",
    "log_distinct": "number of earlier recipients", "unusual_hour": "usual payment hour",
    "cold_start": "limited history", "missing_history": "missing history",
}


class Scorer:
    def __init__(self, path):
        # joblib can execute code. Only load artifacts produced and controlled locally.
        self.bundle = joblib.load(Path(path))
        b = self.bundle
        if (b["feature_version"] != VERSION or b["dataset"] != "handbook"
                or b["columns"] not in [GROUPS["B"], GROUPS["C"]]
                or "policy" not in b or not b["model_version"].startswith("securepay-behaviour-v2-")):
            raise ValueError("Incompatible model bundle")
        self.tree_explainer = None
        if b["kind"] == "forest":
            import shap
            self.tree_explainer = shap.TreeExplainer(b["model"])

    def assess(self, h):
        if h.get("featureVersion") != VERSION or h.get("timestamp") is None:
            raise ValueError("wallet-v2 aggregate features required")
        b = self.bundle
        d = encode(h["amount"], h["timestamp"], h)
        x = pd.DataFrame([d])
        raw = float(predict(b, x)[0])
        probability = float(calibrated(b["calibrator"], [raw])[0]) if b["probability_ok"] else None
        score = probability if probability is not None else raw
        threshold = b["threshold"]
        if "policy" not in b:
            raise ValueError("Model policy has not been finalized")
        action = policy_action(score, b["policy"])
        high = action in ("ON_HOLD", "REJECTED")
        very_high = action == "REJECTED"
        cols = b["columns"]
        xx = x[cols].copy()
        model = b["model"]
        if b.get("anomaly") is not None:
            xx["isolation_score"] = b["anomaly"].decision_function(xx)
        names = list(xx.columns)
        contribution = None
        if hasattr(model, "steps"):
            scaled = model.steps[0][1].transform(xx)
            contribution = np.asarray(model.steps[-1][1].coef_)[0] * scaled[0]
        elif b["kind"] in ("xgboost", "hybrid"):
            from xgboost import DMatrix
            contribution = model.get_booster().predict(DMatrix(xx), pred_contribs=True)[0][:-1]
        elif b["kind"] == "lightgbm":
            contribution = model.booster_.predict(xx, pred_contrib=True)[0][:-1]
        elif b["kind"] == "forest":
            v = self.tree_explainer.shap_values(xx)
            contribution = v[0, :, 1] if isinstance(v, np.ndarray) and v.ndim == 3 else v[-1][0] if isinstance(v, list) else v[0]
        reasons = []
        if contribution is not None:
            for i in np.argsort(contribution)[::-1][:3]:
                if contribution[i] > 0:
                    label = LABELS.get(names[i], names[i].replace("_", " "))
                    reasons.append(f"Model signal increasing the score: {label}.")
        if not reasons:
            reasons = ["No positive contribution identified for this score."]
        return dict(modelVersion=b["model_version"], featureVersion=VERSION,
                    riskIndex=int(round(100*score)), fraudProbabilityPct=None if probability is None else round(100*probability, 2),
                    riskLevel="VERY_HIGH" if very_high else "HIGH" if high else "MEDIUM" if action=="VERIFY" else "LOW",
                    recommendedAction=action, historyCount=h["historyCount"], reasons=reasons,
                    observations=observations(h["amount"], h))
