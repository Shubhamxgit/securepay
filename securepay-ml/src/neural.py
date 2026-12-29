"""Optional PyTorch experiments with genuine per-customer past-event sequences.

Run after train.py has created the feature cache. Checkpoints are local trusted files.
"""
import argparse
import hashlib
from collections import defaultdict, deque
from pathlib import Path
import json
import numpy as np
import joblib
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from behaviour_features import BASE
from data_loader import splits
from calibrate import fit_calibrator, calibrated, adequate
from evaluate import metrics, budget_threshold


def sequence_indices(frame, length):
    """Right-aligned prior rows. Equal timestamps are added after all their queries."""
    indices = np.full((len(frame), length), -1, dtype=np.int32)
    customer = pd_factorize(frame.customer)
    times = frame.time.to_numpy()
    order = np.lexsort((np.arange(len(frame)), times, customer))
    past, pos = deque(maxlen=length), 0
    while pos < len(order):
        i = order[pos]; c, t = customer[i], times[i]
        end = pos+1
        while end < len(order) and customer[order[end]] == c and times[order[end]] == t:
            end += 1
        old = list(past)
        if old:
            indices[order[pos:end], -len(old):] = old
        past.extend(order[pos:end])
        pos = end
        if pos < len(order) and customer[order[pos]] != c:
            past.clear()
    return indices


def pd_factorize(values):
    import pandas as pd
    return pd.factorize(values)[0]


class Events(Dataset):
    def __init__(self, rows, current, past_features, times, labels, indices):
        self.rows, self.x, self.past, self.times, self.y, self.indices = rows, current, past_features, times, labels, indices
    def __len__(self):
        return len(self.rows)
    def __getitem__(self, i):
        row = self.rows[i]
        ix = self.indices[row]
        mask = ix >= 0
        seq = np.zeros((len(ix), self.past.shape[1]+1), dtype=np.float32)
        if mask.any():
            seq[mask, :-1] = self.past[ix[mask]]
            seq[mask, -1] = np.log1p(np.maximum(0, self.times[row]-self.times[ix[mask]]))
        return self.x[row], seq, mask, np.float32(self.y[row])


class Network(nn.Module):
    def __init__(self, kind, dim, seq_dim):
        super().__init__()
        self.kind = kind
        self.dense = nn.Sequential(nn.Linear(dim, 64), nn.ReLU(), nn.Dropout(.1), nn.Linear(64, 32), nn.ReLU())
        if kind == "autoencoder":
            self.head = nn.Sequential(nn.Linear(32, 64), nn.ReLU(), nn.Linear(64, dim))
        elif kind == "dense":
            self.head = nn.Linear(32, 1)
        else:
            if kind in ("cnn", "cnn_lstm"):
                self.conv = nn.Conv1d(seq_dim, 32, 3, padding=1)
            if kind in ("lstm", "gru", "cnn_lstm"):
                cls = nn.GRU if kind == "gru" else nn.LSTM
                self.rnn = cls(32 if kind == "cnn_lstm" else seq_dim, 32, batch_first=True)
            self.head = nn.Linear(64, 1)
    def forward(self, x, seq, mask):
        cur = self.dense(x)
        if self.kind == "autoencoder":
            return ((self.head(cur)-x)**2).mean(dim=1)
        if self.kind == "dense":
            return self.head(cur).squeeze(-1)
        if self.kind in ("cnn", "cnn_lstm"):
            seq = torch.relu(self.conv(seq.transpose(1, 2))).transpose(1, 2)
        if self.kind == "cnn":
            h = seq.masked_fill(~mask.unsqueeze(-1), -1e6).amax(dim=1)
            h = torch.where(mask.any(dim=1, keepdim=True), h, torch.zeros_like(h))
        else:
            # Compact right-aligned history into chronological left-aligned sequences.
            lengths = mask.sum(dim=1)
            compact = torch.zeros_like(seq)
            for j in range(seq.shape[1]):
                valid = lengths > j
                compact[valid, j] = seq[valid, seq.shape[1]-lengths[valid]+j]
            packed = nn.utils.rnn.pack_padded_sequence(compact, lengths.clamp(min=1).cpu(),
                                                        batch_first=True, enforce_sorted=False)
            _, hidden = self.rnn(packed)
            h = hidden[0][-1] if isinstance(hidden, tuple) else hidden[-1]
            h = h * (lengths > 0).unsqueeze(-1)
        return self.head(torch.cat([cur, h], dim=1)).squeeze(-1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", required=True)
    p.add_argument("--dataset", choices=["handbook","banksim"], required=True)
    p.add_argument("--kind", choices=["dense","autoencoder","lstm","gru","cnn","cnn_lstm"], required=True)
    p.add_argument("--length", type=int, choices=[10,30], default=10)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--train-limit", type=int, default=None, help="Optional reproducible pilot subset")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    torch.manual_seed(42); np.random.seed(42)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    key, frame, features = joblib.load(args.cache)
    ix = splits(frame.time, args.dataset)
    scaler = StandardScaler().fit(features.iloc[ix["train"]])
    x = scaler.transform(features).astype("float32")
    past = features[BASE].to_numpy(dtype="float32")
    past_scaler = StandardScaler().fit(past[ix["train"]])
    past = past_scaler.transform(past).astype("float32")
    inds = sequence_indices(frame, args.length)
    y = frame.label.to_numpy()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    def loader(rows, shuffle=False):
        return DataLoader(Events(rows, x, past, frame.time.to_numpy(), y, inds),
                          batch_size=512, shuffle=shuffle, num_workers=0)
    net = Network(args.kind, x.shape[1], past.shape[1]+1).to(device)
    opt = torch.optim.Adam(net.parameters(), lr=.001)
    out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = out.with_suffix(".pt")
    signature = (key, args.kind, args.length, args.epochs, args.train_limit)
    start, best, best_state = 0, -1., None
    if checkpoint.exists():
        saved = torch.load(checkpoint, map_location=device, weights_only=False)
        if saved["signature"] != signature:
            raise ValueError("Checkpoint configuration differs")
        net.load_state_dict(saved["net"]); opt.load_state_dict(saved["optimizer"])
        start, best, best_state = saved["epoch"], saved["best"], saved["best_state"]
    def scores(rows):
        net.eval(); values = []
        with torch.no_grad():
            for a,b,m,_ in loader(rows):
                z = net(a.to(device), b.to(device), m.to(device))
                z = z/(1+z) if args.kind == "autoencoder" else torch.sigmoid(z)
                values.extend(z.cpu().numpy())
        return np.asarray(values)
    train_rows = ix["train"]
    if args.train_limit and len(train_rows) > args.train_limit:
        train_rows = np.random.default_rng(42).choice(train_rows, args.train_limit, replace=False)
    if args.kind == "autoencoder":
        train_rows = train_rows[y[train_rows] == 0]
    for epoch in range(start, args.epochs):
        net.train()
        for a,b,m,target in loader(train_rows, True):
            a,b,m,target = a.to(device),b.to(device),m.to(device),target.to(device)
            opt.zero_grad()
            z = net(a,b,m)
            loss = z.mean() if args.kind == "autoencoder" else nn.functional.binary_cross_entropy_with_logits(z,target)
            loss.backward(); opt.step()
        ap = average_precision_score(y[ix["select"]], scores(ix["select"]))
        if ap > best:
            best = float(ap)
            best_state = {k:v.detach().cpu().clone() for k,v in net.state_dict().items()}
        torch.save(dict(signature=signature, net=net.state_dict(), optimizer=opt.state_dict(),
                        epoch=epoch+1, best=best, best_state=best_state), checkpoint)
        print(epoch+1, "selection AP", ap, flush=True)
    net.load_state_dict(best_state)
    raw = scores(ix["calibrate"])
    cal = fit_calibrator(raw, y[ix["calibrate"]]) if args.kind != "autoencoder" else None
    policy = scores(ix["policy"])
    cp = calibrated(cal, policy) if cal is not None else policy
    ok = cal is not None and adequate(y[ix["policy"]], policy, cp)
    threshold = budget_threshold(cp if ok else policy)
    raw = scores(ix["test"]); pred = calibrated(cal, raw) if ok else raw
    report = dict(kind=args.kind, length=args.length, training_rows=len(train_rows),
                  train_limit=args.train_limit, epochs=args.epochs, selection_ap=best, probability_ok=bool(ok),
                  test=metrics(y[ix["test"]], pred, threshold, frame.amount.iloc[ix["test"]],
                               probability=args.kind != "autoencoder"))
    out.write_text(json.dumps(report, indent=2))
    joblib.dump(dict(calibrator=cal, scaler=scaler, past_scaler=past_scaler, threshold=threshold,
                     probability_ok=ok, columns=list(features.columns)), out.with_suffix(".joblib"))


if __name__ == "__main__":
    main()
