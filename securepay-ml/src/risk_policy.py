"""Policy thresholds fitted on the independent policy period."""
from evaluate import budget_threshold
import numpy as np


def fit_policy(scores, budget=10, hold_fraction=.3, reject_fraction=.05):
    if not 0 < reject_fraction < hold_fraction < 1:
        raise ValueError("Require 0 < reject fraction < hold fraction < 1")
    return dict(verify=budget_threshold(scores, budget),
                hold=budget_threshold(scores, budget*hold_fraction),
                reject=budget_threshold(scores, budget*reject_fraction))


def action(score, policy):
    return ("REJECTED" if score > policy["reject"] else "ON_HOLD" if score > policy["hold"]
            else "VERIFY" if score > policy["verify"] else "APPROVED")


def policy_metrics(y, scores, policy):
    decisions = np.array([action(s, policy) for s in scores])
    y = np.asarray(y)
    return {a: dict(count=int((decisions == a).sum()),
                    legitimate=int(((decisions == a)&(y == 0)).sum()),
                    fraud=int(((decisions == a)&(y == 1)).sum()))
            for a in ["APPROVED","VERIFY","ON_HOLD","REJECTED"]}
