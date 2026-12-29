"""Metrics, review-budget policy and plots for frozen evaluation periods."""
from pathlib import Path
import numpy as np
from sklearn.metrics import (average_precision_score, roc_auc_score, precision_score, recall_score,
    f1_score, confusion_matrix, precision_recall_curve, roc_curve, auc)
from calibrate import quality

SEED = 42


def budget_threshold(p, alerts_per_1000=10):
    if not len(p):
        raise ValueError("Empty policy period")
    k = max(1, int(len(p)*alerts_per_1000/1000))
    # Strict > prevents tied scores from exceeding the budget.
    return float(np.sort(p)[-min(k+1, len(p))])


def metrics(y, p, threshold, amount=None, probability=True):
    y, p = np.asarray(y), np.asarray(p)
    pred = p > threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    both = len(np.unique(y)) == 2
    precision, recall, _ = precision_recall_curve(y, p)
    return dict(precision=float(precision_score(y, pred, zero_division=0)),
        recall=float(recall_score(y, pred, zero_division=0)), f1=float(f1_score(y, pred, zero_division=0)),
        confusion_matrix=[[int(tn), int(fp)], [int(fn), int(tp)]],
        average_precision=float(average_precision_score(y, p)) if both else None,
        pr_auc=float(auc(recall, precision)) if both else None,
        roc_auc=float(roc_auc_score(y, p)) if both else None,
        false_positive_rate=float(fp/max(1, fp+tn)), false_negative_rate=float(fn/max(1, fn+tp)),
        alerts_per_1000=float(pred.mean()*1000), legitimate_hold_rate=float(fp/max(1, fp+tn)),
        fraud_amount_missed=float(np.asarray(amount)[(y==1)&~pred].sum()) if amount is not None else None,
        **(quality(y, p) if probability else dict(brier=None, log_loss=None)))


def plots(y, p, threshold, features, importance, dest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.calibration import calibration_curve
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    def save(name):
        plt.tight_layout()
        plt.savefig(dest / (name+".png"), dpi=130)
        plt.close()
    if len(np.unique(y)) == 2:
        pr, rc, ts = precision_recall_curve(y, p)
        plt.plot(rc, pr); plt.xlabel("Recall"); plt.ylabel("Precision"); save("precision_recall")
        fpr, tpr, _ = roc_curve(y, p)
        plt.plot(fpr, tpr); plt.xlabel("False positive rate"); plt.ylabel("True positive rate"); save("roc")
        obs, pred = calibration_curve(y, p, n_bins=10, strategy="quantile")
        plt.plot(pred, obs, marker="o"); plt.plot([0, 1], [0, 1], "--"); save("calibration")
        plt.plot(ts, pr[:-1], label="Precision"); plt.plot(ts, rc[:-1], label="Recall")
        plt.legend(); plt.xlabel("Threshold"); save("threshold")
    cm = confusion_matrix(y, p > threshold, labels=[0, 1])
    plt.imshow(cm); plt.colorbar(); plt.xlabel("Predicted"); plt.ylabel("Actual"); save("confusion")
    if importance is not None:
        order = np.argsort(importance)[-15:]
        plt.barh(np.array(features)[order], np.asarray(importance)[order]); save("feature_importance")
        from behaviour_features import BEHAVIOUR, CONTEXT
        behaviour = [i for i,c in enumerate(features) if c in BEHAVIOUR + CONTEXT]
        if behaviour:
            order = sorted(behaviour, key=lambda i: importance[i])[-15:]
            plt.barh(np.array(features)[order], np.asarray(importance)[order])
            plt.xlabel("Global model importance")
            save("behavioural_feature_impact")
