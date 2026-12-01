"""Train the commit-risk model (logistic regression, pure Python) and write gate_weights.json.

At every moment where the agent holds a safe candidate and could commit, we record the
features of that moment and whether the candidate is the true target. The model learns
P(wrong | features). At run time the agent commits only when that probability is below TAU.

    python tests/train_gate.py dev.jsonl tests/stress.jsonl
"""
import argparse
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
import evaluate  # noqa: E402


def load_agent():
    spec = importlib.util.spec_from_file_location("agent", KIT / "agent.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Agent


def collect(agent_cls, files):
    agent_cls.TRAIN = 1
    agent = agent_cls(evaluate.Tools())
    agent.weights = agent.weights or {"bias": 0.0}       # switch the model path on
    rows = []
    for f in files:
        for line in open(f, encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            agent.start(r["id"])
            for w in r["words"]:
                agent.observe(w)
            agent.finish()
            n = len(r["words"])
            for feats, pid, t in agent.events:
                rows.append((feats, int(pid != r["target"]), (n - t) / n, r["id"]))
    agent_cls.TRAIN = 0
    return rows


def train(rows, epochs=40, lr=0.1, l2=1e-3, pos_weight=3.0, seed=0):
    w = {}
    rng = random.Random(seed)
    data = list(rows)
    for ep in range(epochs):
        rng.shuffle(data)
        for feats, y, _, _ in data:
            z = sum(w.get(x, 0.0) for x in feats)
            p = 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))
            g = (p - y) * (pos_weight if y else 1.0)
            for x in feats:
                w[x] = w.get(x, 0.0) - lr * (g + l2 * w.get(x, 0.0))
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default=str(KIT / "gate_weights.json"))
    args = ap.parse_args()
    rows = collect(load_agent(), args.files)
    pos = sum(y for _, y, _, _ in rows)
    print(f"{len(rows)} commit opportunities, {pos} would be wrong ({pos / max(1, len(rows)):.1%})")
    w = train(rows)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"trained_on": [Path(f).name for f in args.files], "opportunities": len(rows),
                   "wrong": pos, "weights": {k: round(v, 4) for k, v in sorted(w.items())}}, fh, indent=1)
    top = sorted(w.items(), key=lambda kv: -kv[1])
    print("most risky:", ", ".join(f"{k} {v:+.2f}" for k, v in top[:8]))
    print("safest:   ", ", ".join(f"{k} {v:+.2f}" for k, v in top[-8:]))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
