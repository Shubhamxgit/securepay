"""Strictly past-only terminal activity features for offline experiments."""
import numpy as np
import pandas as pd


def terminal_features(frame):
    f = frame.reset_index(drop=True)
    t = f.time.to_numpy(dtype=np.int64)
    a = f.amount.to_numpy(dtype=np.float64)
    ids = pd.factorize(f.recipient)[0]
    if (ids < 0).any() or not np.isfinite(a).all() or (a < 0).any():
        raise ValueError("Terminal IDs and nonnegative finite amounts are required")
    windows = [600, 3600, 21600, 86400, 604800, 2592000]
    names = [f"terminal_count_{w}" for w in windows] + [
        "terminal_history", "terminal_gap", "terminal_mean", "terminal_std",
        "terminal_amount_ratio", "terminal_recent_amount_ratio",
        "terminal_hour_rate_ratio", "terminal_day_rate_ratio"]
    out = np.zeros((len(f), len(names)), dtype=np.float32)
    order = np.lexsort((t, ids))
    cuts = np.r_[0, np.flatnonzero(np.diff(ids[order])) + 1, len(order)]
    for start, end in zip(cuts[:-1], cuts[1:]):
        idx = order[start:end]
        tt, aa = t[idx], a[idx]
        # left excludes every event at the current timestamp, including ties.
        right = np.searchsorted(tt, tt, side="left")
        left = [np.searchsorted(tt, tt-w, side="left") for w in windows]
        prefix = np.r_[0., np.cumsum(aa)]
        square = np.r_[0., np.cumsum(aa*aa)]
        mean = np.divide(prefix[right], right, out=np.zeros(len(idx)), where=right > 0)
        var = np.divide(square[right], right, out=np.zeros(len(idx)), where=right > 0)-mean**2
        day_count = right-left[3]
        day_mean = np.divide(prefix[right]-prefix[left[3]], day_count,
                             out=np.zeros(len(idx)), where=day_count > 0)
        gap = np.where(right > 0, tt-tt[np.maximum(0, right-1)], 0)
        hour_count = right-left[1]
        week_count = right-left[4]
        month_count = right-left[5]
        vals = [np.log1p(right-l) for l in left] + [
            np.log1p(right), np.log1p(gap), np.log1p(mean),
            np.log1p(np.sqrt(np.maximum(0., var))),
            np.log1p(aa / np.maximum(mean, 1.)),
            np.log1p(aa / np.maximum(day_mean, 1.)),
            np.log1p(hour_count / (1. + week_count / 168.)),
            np.log1p(day_count / (1. + month_count / 30.))]
        out[idx] = np.column_stack(vals)
    return pd.DataFrame(out, columns=names)
