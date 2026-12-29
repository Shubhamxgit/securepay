"""Optional separate labelled URL or QR-image experiments. Never fetch URLs.

URL CSV columns: url,label. Image mode expects class folders 0/ and 1/.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import precision_recall_curve
from evaluate import metrics


def url_features(text):
    try:
        p = urlsplit(text)
        host = p.hostname or ""
    except ValueError:
        host, p = "", urlsplit("")
    return [len(text), len(host), text.count("."), text.count("-"), text.count("@"),
            text.count("%"), text.count("/"), sum(c.isdigit() for c in text),
            int(p.scheme != "https"), int("xn--" in host), int(bool(p.username))]


def partition(groups):
    a, test = next(GroupShuffleSplit(n_splits=1, test_size=.2, random_state=42).split(groups, groups=groups))
    tr, val = next(GroupShuffleSplit(n_splits=1, test_size=.25, random_state=43).split(a, groups=np.asarray(groups)[a]))
    return a[tr], a[val], test


def validation_threshold(y, score):
    precision, recall, thresholds = precision_recall_curve(y, score)
    f1 = 2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1], 1e-15)
    return float(np.nextafter(thresholds[int(np.argmax(f1))], -np.inf))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["url","image"], required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--phiusiil", action="store_true", help="Read UCI archive with inverted source labels")
    args = p.parse_args()
    out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "url":
        if args.phiusiil:
            with ZipFile(args.data) as z:
                name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                with z.open(name) as stream:
                    f = pd.read_csv(stream, usecols=["URL", "label"])
            f = f.rename(columns={"URL":"url"})
            f["label"] = 1-f.label
        else:
            f = pd.read_csv(args.data)
        f = f.dropna(subset=["url","label"])
        # Group by exact hostname to limit domain overlap. No DNS or HTTP calls.
        def host(s):
            try:
                return urlsplit(s).hostname or s
            except ValueError:
                return s
        groups = [host(str(s)) for s in f.url]
        tr, va, te = partition(groups)
        x = np.array([url_features(str(s)) for s in f.url])
        y = f.label.to_numpy()
        model = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000))
        model.fit(x[tr], y[tr])
        val = model.predict_proba(x[va])[:,1]
        threshold = validation_threshold(y[va], val)
        score = model.predict_proba(x[te])[:,1]
        joblib.dump(dict(model=model, threshold=threshold), out.with_suffix(".joblib"))
    else:
        import torch
        from torch import nn
        from PIL import Image
        torch.manual_seed(42)
        files = sorted(p for p in Path(args.data).rglob("*") if p.suffix.lower() in (".png",".jpg",".jpeg"))
        y = np.array([int(p.parent.name) for p in files])
        groups = [hashlib.sha256(p.read_bytes()).hexdigest() for p in files]
        tr, va, te = partition(groups)
        def image(p):
            with Image.open(p) as im:
                return np.asarray(im.convert("L").resize((64,64)), dtype=np.float32)/255
        x = torch.tensor(np.stack([image(p) for p in files])).unsqueeze(1)
        target = torch.tensor(y, dtype=torch.float32)
        net = nn.Sequential(nn.Conv2d(1,16,3,padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(16,32,3,padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1),
            nn.Flatten(), nn.Linear(32,1))
        device = "cuda" if torch.cuda.is_available() else "cpu"
        net.to(device)
        opt = torch.optim.Adam(net.parameters(), lr=.001)
        best, state = float("inf"), None
        for _ in range(10):
            net.train()
            for ids in np.array_split(np.random.permutation(tr), max(1, (len(tr)+63)//64)):
                opt.zero_grad()
                loss = nn.functional.binary_cross_entropy_with_logits(net(x[ids].to(device)).flatten(), target[ids].to(device))
                loss.backward(); opt.step()
            net.eval()
            with torch.no_grad():
                loss = nn.functional.binary_cross_entropy_with_logits(net(x[va].to(device)).flatten(), target[va].to(device)).item()
            if loss < best:
                best = loss
                state = {k:v.detach().clone() for k,v in net.state_dict().items()}
        net.load_state_dict(state); net.eval()
        with torch.no_grad():
            val = torch.sigmoid(net(x[va].to(device)).flatten()).cpu().numpy()
            score = torch.sigmoid(net(x[te].to(device)).flatten()).cpu().numpy()
        threshold = validation_threshold(y[va], val)
        torch.save(state, out.with_suffix(".pt"))
    out.write_text(json.dumps(dict(mode=args.mode, test=metrics(y[te], score, threshold),
        note="Separate phishing assessment. No transaction score fusion."), indent=2))


if __name__ == "__main__":
    main()
