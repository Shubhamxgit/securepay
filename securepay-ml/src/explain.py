"""Model contributions and factual, separately labelled behavioural observations."""
import numpy as np


def contributions(model, x, names):
    if hasattr(model, "coef_"):
        return dict(zip(names, np.asarray(model.coef_)[0]*np.asarray(x)[0]))
    if hasattr(model, "feature_importances_"):
        import shap
        values = shap.TreeExplainer(model).shap_values(x)
        if isinstance(values, list):
            values = values[-1]
        values = np.asarray(values)
        if values.ndim == 3:
            values = values[:, :, -1]
        return dict(zip(names, values[0]))
    return {}


def observations(amount, h):
    reasons = []
    if not h.get("historyCount"):
        reasons.append("No earlier payments are available for a personal comparison.")
    elif h.get("meanAmount", 0) and amount > 2*h["meanAmount"]:
        reasons.append(f"Amount is {amount/h['meanAmount']:.1f} times the earlier average.")
    if h.get("priorRecipient") == 0:
        reasons.append("No earlier payment to this recipient is recorded.")
    if h.get("recent10m", 0) >= 3:
        reasons.append(f"{h['recent10m']} earlier payments occurred in ten minutes.")
    return reasons
