"""Load only numeric literals from the audited Handbook pickle layout."""
import hashlib
import io
import pickletools
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
import numpy as np
import pandas as pd

HANDBOOK_URL = "https://github.com/Fraud-Detection-Handbook/simulated-data-raw/archive/refs/heads/main.zip"
AUDITED_SHA256 = "ef3de0bf9a4795b85b9a2b7bd3fc194bb05caf571b11314cf6f7679eeef8d2ea"
ORIGIN = 1522540800


def download_handbook(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(HANDBOOK_URL, timeout=120) as response:
        raw = response.read(512 * 1024 * 1024 + 1)
    if len(raw) > 512 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != AUDITED_SHA256:
        raise ValueError("Archive differs from audited SHA-256; obtain and review a safe CSV export.")
    path.write_bytes(raw)


def numeric_day(raw):
    blocks, ints, active = [], [], False
    for op, value, _ in pickletools.genops(raw):
        if isinstance(value, bytes) and len(value) > 1000 and len(blocks) < 4:
            blocks.append(value)
        if len(blocks) == 4:
            if op.name == "EMPTY_LIST":
                if active:
                    break
                active = True
            if active and op.name in ("BININT", "BININT1", "BININT2"):
                ints.append(value)
    if len(blocks) != 4:
        raise ValueError("Unexpected numeric block layout")
    ix, dt, amt, labels = [np.frombuffer(b, dtype="<i8") for b in blocks]
    n = len(ix)
    ids, fraud, scenario = labels.reshape(3, n)
    u, r, t, day = np.array(ints, dtype="int64").reshape(4, n)
    if not (np.array_equal(ix, ids) and np.array_equal(t, dt//10**9-ORIGIN)
            and np.array_equal(day, t//86400) and np.array_equal(fraud, scenario > 0)
            and u.min() >= 0 and u.max() < 5000 and r.min() >= 0 and r.max() < 10000):
        raise ValueError("Numeric layout validation failed")
    return pd.DataFrame(dict(customer=u, recipient=r, time=t+ORIGIN, amount=amt.view("<f8"),
                             label=fraud.astype("int8"), scenario=scenario))


def load(path, dataset):
    path = Path(path)
    if dataset == "handbook":
        if path.suffix.lower() == ".csv":
            x = pd.read_csv(path)
            x = x.rename(columns=dict(CUSTOMER_ID="customer", TERMINAL_ID="recipient",
                TX_AMOUNT="amount", TX_FRAUD="label", TX_FRAUD_SCENARIO="scenario"))
            timestamps = pd.to_datetime(x["TX_DATETIME"], utc=True)
            if timestamps.isna().any():
                raise ValueError("Missing transaction timestamps")
            x["time"] = timestamps.dt.as_unit("s").astype("int64")
        else:
            if hashlib.sha256(path.read_bytes()).hexdigest() != AUDITED_SHA256:
                raise ValueError("Only the audited archive is accepted; use a reviewed CSV for other exports.")
            with ZipFile(path) as z:
                names = sorted(n for n in z.namelist() if n.endswith(".pkl"))
                if len(names) != 183 or any(z.getinfo(n).file_size > 32*1024*1024 for n in names):
                    raise ValueError("Unexpected archive layout")
                x = pd.concat([numeric_day(z.read(n)) for n in names], ignore_index=True)
    elif dataset == "banksim":
        if path.suffix.lower() == ".zip":
            with ZipFile(path) as z:
                with z.open("bs140513_032310.csv") as f:
                    x = pd.read_csv(f, quotechar="'")
        else:
            x = pd.read_csv(path, quotechar="'")
        x = x.rename(columns=dict(customer="customer", merchant="recipient", step="time",
                                  amount="amount", fraud="label"))
        x["time"] = x["time"].astype("int64") * 86400
    else:
        raise ValueError("Unknown dataset")
    required = ["customer", "recipient", "time", "amount", "label"]
    if not set(required).issubset(x) or x[required].isna().any().any():
        raise ValueError("Missing required values")
    # The audited simulator contains 42 zero-value observations. Keep them for
    # benchmark fidelity; the wallet API independently requires positive amounts.
    if not np.isfinite(x[["time", "amount"]].to_numpy(dtype=float)).all() or (x.amount < 0).any():
        raise ValueError("Amounts must be nonnegative and finite")
    if not set(x.label.unique()).issubset({0, 1}):
        raise ValueError("Labels must be binary")
    return x[[c for c in required + ["scenario", "category"] if c in x]].sort_values(
        "time", kind="stable").reset_index(drop=True)


def splits(times, dataset):
    # Fixed before training. BankSim boundaries are daily steps.
    if dataset == "handbook":
        day = (np.asarray(times)-ORIGIN)//86400
        bounds = [14, 100, 120, 133, 146, 183]
    else:
        day = np.asarray(times)//86400
        bounds = [14, 100, 120, 133, 144, 180]
    return {name: np.flatnonzero((day >= a) & (day < b))
            for name, a, b in zip(["train", "select", "calibrate", "policy", "test"], bounds, bounds[1:])}
