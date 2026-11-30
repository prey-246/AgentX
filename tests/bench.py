"""Score agent.py on several request files in one go (dev.jsonl schema).

    python tests/bench.py dev.jsonl tests/stress.jsonl
    python tests/bench.py tests/stress.jsonl --set SAFE_MODE=1
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
import evaluate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--set", action="append", default=[], help="Agent attribute, e.g. SAFE_MODE=1")
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location("agent", KIT / "agent.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for kv in args.set:
        k, v = kv.split("=")
        setattr(mod.Agent, k, float(v) if "." in v else int(v))
    for f in args.files:
        reqs = [json.loads(line) for line in open(f, encoding="utf-8") if line.strip()]
        res, _ = evaluate.run(mod.Agent, reqs)
        s = evaluate.summarise(res)
        print(f"{Path(f).name:28} n={s['requests']:4}  score {s['score']:5.1f}  accuracy {s['accuracy']:.3f}  "
              f"wrong {s['wrong_commits']:3}  earliness {s['early_share']:.3f}  searches {s['searches']:.2f}")


if __name__ == "__main__":
    main()
