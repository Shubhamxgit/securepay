"""Past-only customer amount extremes for offline experiments."""
from collections import deque

import numpy as np
import pandas as pd


def customer_extremes(frame):
    f = frame.reset_index(drop=True)
    t = f.time.to_numpy(dtype=np.int64)
    a = f.amount.to_numpy(dtype=np.float64)
    ids = pd.factorize(f.customer)[0]
    if (ids < 0).any() or not np.isfinite(a).all() or (a < 0).any():
        raise ValueError("Customer IDs and nonnegative finite amounts are required")
    windows = [86400, 604800, 2592000]
    names = [f"customer_{kind}_{w}" for w in windows for kind in ("max_ratio", "min", "max")]
    names += ["customer_all_max_ratio", "customer_last_amount", "customer_last_ratio"]
    out = np.zeros((len(f), len(names)), dtype=np.float32)
    order = np.lexsort((t, ids))
    cuts = np.r_[0, np.flatnonzero(np.diff(ids[order])) + 1, len(order)]
    for start, end in zip(cuts[:-1], cuts[1:]):
        idx = order[start:end]
        tt, aa = t[idx], a[idx]
        maxima = [deque() for _ in windows]
        minima = [deque() for _ in windows]
        all_max, last = 0., 0.
        i = 0
        while i < len(idx):
            j = i+1
            while j < len(idx) and tt[j] == tt[i]:
                j += 1
            for k, window in enumerate(windows):
                hi, lo = maxima[k], minima[k]
                while hi and tt[hi[0]] < tt[i]-window:
                    hi.popleft()
                while lo and tt[lo[0]] < tt[i]-window:
                    lo.popleft()
                high = aa[hi[0]] if hi else 0.
                low = aa[lo[0]] if lo else 0.
                out[idx[i:j], 3*k] = np.log1p(aa[i:j]/max(high, 1.))
                out[idx[i:j], 3*k+1] = np.log1p(low)
                out[idx[i:j], 3*k+2] = np.log1p(high)
            out[idx[i:j], -3] = np.log1p(aa[i:j]/max(all_max, 1.))
            out[idx[i:j], -2] = np.log1p(last)
            out[idx[i:j], -1] = np.log1p(aa[i:j]/max(last, 1.))
            for p in range(i, j):
                for k in range(len(windows)):
                    hi, lo = maxima[k], minima[k]
                    while hi and aa[hi[-1]] <= aa[p]:
                        hi.pop()
                    while lo and aa[lo[-1]] >= aa[p]:
                        lo.pop()
                    hi.append(p)
                    lo.append(p)
                all_max = max(all_max, aa[p])
            # Equal-time events have no defined order. Use their mean as the
            # last observed amount for subsequent timestamps.
            last = float(aa[i:j].mean())
            i = j
    return pd.DataFrame(out, columns=names)
