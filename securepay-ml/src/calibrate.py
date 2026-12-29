"""Chronological sigmoid calibration and explicit probability quality checks."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss


def logits(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1-1e-7)
    return np.log(p/(1-p)).reshape(-1, 1)


def fit_calibrator(raw, y):
    if len(np.unique(y)) < 2:
        raise ValueError("Calibration needs both classes")
    return LogisticRegression(C=1e3, random_state=42).fit(logits(raw), y)


def calibrated(calibrator, raw):
    return calibrator.predict_proba(logits(raw))[:, 1]


def quality(y, p):
    return dict(brier=float(brier_score_loss(y, p)), log_loss=float(log_loss(y, p, labels=[0, 1])))


def adequate(y, raw, calibrated_p):
    # Conservative gate on an independent policy period, relative to a constant baseline.
    baseline = np.full(len(y), np.mean(y))
    return (len(np.unique(y)) == 2 and quality(y, calibrated_p)["brier"] < quality(y, baseline)["brier"]
            and quality(y, calibrated_p)["log_loss"] <= quality(y, raw)["log_loss"])
