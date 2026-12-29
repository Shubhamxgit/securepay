"""Strictly prior, timestamp-batched customer history and shared model encoding."""
from bisect import bisect_left, insort
from collections import Counter
from dataclasses import dataclass, field
from math import cos, sin, pi, sqrt, log1p
from statistics import median

BASE = ["log_amount", "hour_sin", "hour_cos", "day_sin", "day_cos"]
BEHAVIOUR = ["log_history", "log_mean", "log_median", "log_std", "log_mad",
             "log_mean_ratio", "log_median_ratio", "log_gap", "count10m",
             "count1h", "count24h", "count7d", "count30d", "log_total",
             "log_total24h", "log_total7d", "log_total30d", "unusual_hour",
             "cold_start", "missing_history", "missing_intraday"]
CONTEXT = ["new_recipient", "log_prior_recipient", "log_distinct", "category_share"]
GROUPS = {"A": BASE, "B": BASE + BEHAVIOUR, "C": BASE + BEHAVIOUR + CONTEXT}


def encode(amount, timestamp, h, intraday=True):
    """timestamp is Unix seconds UTC; h is an aggregate of strictly earlier events."""
    n = int(h.get("historyCount", 0))
    mean, med = h.get("meanAmount"), h.get("medianAmount")
    hour = int(timestamp // 3600) % 24
    day = (int(timestamp // 86400) + 3) % 7
    l = lambda x: log1p(max(0.0, float(x or 0)))
    ratio = lambda x: l(amount / x) if x and x > 0 else 0.0
    d = dict(log_amount=l(amount), hour_sin=sin(2*pi*hour/24) if intraday else 0.,
             hour_cos=cos(2*pi*hour/24) if intraday else 0.,
             day_sin=sin(2*pi*day/7) if intraday else 0., day_cos=cos(2*pi*day/7) if intraday else 0.,
             log_history=l(n), log_mean=l(mean), log_median=l(med),
             log_std=l(h.get("stdAmount")), log_mad=l(h.get("madAmount")),
             log_mean_ratio=ratio(mean), log_median_ratio=ratio(med),
             log_gap=l(h.get("gapSeconds")), count10m=l(h.get("recent10m")) if intraday else 0.,
             count1h=l(h.get("count1h")) if intraday else 0.,
             count24h=l(h.get("count24h")), count7d=l(h.get("count7d")),
             count30d=l(h.get("count30d")), log_total=l(h.get("totalAmount")),
             log_total24h=l(h.get("total24h")), log_total7d=l(h.get("total7d")),
             log_total30d=l(h.get("total30d")),
             unusual_hour=1-float(h.get("hourShare") or 0) if n and intraday else 0.,
             cold_start=float(n < 10), missing_history=float(n == 0),
             missing_intraday=float(not intraday),
             new_recipient=float(h.get("priorRecipient", 0) == 0),
             log_prior_recipient=l(h.get("priorRecipient")),
             log_distinct=l(h.get("distinctRecipients")),
             category_share=float(h.get("categoryShare") or 0))
    return d


@dataclass
class History:
    amounts: list = field(default_factory=list)
    times: list = field(default_factory=list)
    prefix: list = field(default_factory=lambda: [0.])
    recipients: Counter = field(default_factory=Counter)
    categories: Counter = field(default_factory=Counter)
    hours: Counter = field(default_factory=Counter)
    total: float = 0.
    squares: float = 0.
    last: float | None = None

    def snapshot(self, t, recipient, category):
        n = len(self.amounts)
        mean = self.total / n if n else None
        med = median(self.amounts) if n else None
        std = sqrt(max(0., self.squares/n-mean*mean)) if n else None
        mad = median_distance(self.amounts, med) if n else None
        windows = {}
        for label, seconds in [("10m",600),("1h",3600),("24h",86400),("7d",604800),("30d",2592000)]:
            i = bisect_left(self.times, t-seconds)
            windows[label] = (n-i, self.total-self.prefix[i])
        return dict(historyCount=n, meanAmount=mean, medianAmount=med, stdAmount=std,
                    madAmount=mad, totalAmount=self.total, priorRecipient=self.recipients[recipient],
                    distinctRecipients=len(self.recipients), gapSeconds=None if self.last is None else t-self.last,
                    recent10m=windows["10m"][0], count1h=windows["1h"][0],
                    count24h=windows["24h"][0], total24h=windows["24h"][1],
                    count7d=windows["7d"][0], total7d=windows["7d"][1],
                    count30d=windows["30d"][0], total30d=windows["30d"][1],
                    hourShare=self.hours[int(t//3600)%24]/n if n else 0.,
                    categoryShare=self.categories[category]/n if n and category is not None else 0.)

    def update(self, t, amount, recipient, category):
        self.times.append(t)
        insort(self.amounts, amount)
        self.total += amount
        self.squares += amount*amount
        self.prefix.append(self.total)
        self.recipients[recipient] += 1
        if category is not None:
            self.categories[category] += 1
        self.hours[int(t//3600)%24] += 1
        self.last = t


def median_distance(sorted_amounts, center):
    # Select the middle values of the merged left/right distances in O(log n).
    a = sorted_amounts
    split = bisect_left(a, center)
    left = lambda i: center-a[split-1-i]
    right = lambda i: a[split+i]-center
    def kth(k):
        lo, hi = max(0, k-(len(a)-split)), min(k, split)
        while lo <= hi:
            i = (lo+hi)//2
            j = k-i
            l0 = left(i-1) if i else float("-inf")
            l1 = left(i) if i < split else float("inf")
            r0 = right(j-1) if j else float("-inf")
            r1 = right(j) if j < len(a)-split else float("inf")
            if l0 > r1:
                hi = i-1
            elif r0 > l1:
                lo = i+1
            else:
                return max(l0, r0)
        raise AssertionError("invalid distance rank")
    n = len(a)
    return (kth((n+1)//2) + kth(n//2+1))/2


def build_features(frame, intraday=True):
    """Input columns customer, recipient, time, amount, optional category.

    Return features in the input row order. Equal-time events share the old state.
    Labels and scenarios are never read.
    """
    import pandas as pd
    import numpy as np
    f = frame.reset_index(drop=True)
    customer = pd.factorize(f.customer)[0]
    times, amounts, recipients = f.time.to_numpy(), f.amount.to_numpy(), f.recipient.to_numpy()
    cats = f.category.to_numpy() if "category" in f else [None]*len(f)
    order = np.lexsort((np.arange(len(f)), times, customer))
    out = np.empty((len(f), len(GROUPS["C"])), dtype=np.float64)
    state, pos = History(), 0
    while pos < len(order):
        i = order[pos]
        c, t = customer[i], times[i]
        end = pos+1
        while end < len(order) and customer[order[end]] == c and times[order[end]] == t:
            end += 1
        for j in order[pos:end]:
            h = state.snapshot(t, recipients[j], cats[j])
            out[j] = list(encode(float(amounts[j]), float(t), h, intraday).values())
        for j in order[pos:end]:
            state.update(t, float(amounts[j]), recipients[j], cats[j])
        pos = end
        if pos < len(order) and customer[order[pos]] != c:
            state = History()
    return pd.DataFrame(out, columns=GROUPS["C"])
