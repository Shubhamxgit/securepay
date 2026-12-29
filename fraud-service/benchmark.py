"""Measure local HTTP-stack and model latency using the trusted selected artifact."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from fastapi.testclient import TestClient
from app import app

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
parser.add_argument("--requests", type=int, default=100)
args = parser.parse_args()
client = TestClient(app)
ready = client.get("/ready")
if ready.status_code != 200 or ready.json().get("mode") != "model":
    raise RuntimeError("A ready trained model is required")
payload = dict(amount=1000, historyCount=3, meanAmount=200, priorRecipient=2,
    recent10m=3, count24h=3, total24h=600, count7d=3, total7d=600, count30d=3,
    total30d=600, gapSeconds=60, distinctRecipients=2, featureVersion="wallet-v2",
    timestamp=1736164800, medianAmount=200, stdAmount=81.65, madAmount=100,
    totalAmount=600, count1h=3, hourShare=.5)
for _ in range(10):
    client.post("/v1/assess", json=payload).raise_for_status()
times = []
for _ in range(args.requests):
    start = perf_counter_ns()
    response = client.post("/v1/assess", json=payload)
    response.raise_for_status()
    times.append((perf_counter_ns()-start)/1e6)
report = dict(model=response.json()["modelVersion"], requests=args.requests,
              p50_ms=float(np.percentile(times, 50)), p95_ms=float(np.percentile(times, 95)),
              mean_ms=float(np.mean(times)),
              scope="In-process FastAPI HTTP stack, validation, scoring and explanations. Excludes network and Java.")
Path(args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report))
