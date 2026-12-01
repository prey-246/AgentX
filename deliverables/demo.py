"""Live, word-by-word demo for the video (and the finals).

    python deliverables/demo.py                         # three built-in examples
    python deliverables/demo.py "black Pacevo running shoes size nine under four thousand"

Shows, after every word: the filters understood so far, whether a safe candidate exists,
and the moment the agent commits. Uses the same Agent and the same counted search as evaluate.py.
"""
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
import evaluate  # noqa: E402
from agent import Agent  # noqa: E402

EXAMPLES = [
    "I need size 7 Strydo slides in navy, within Rs. 1500 for the gym",
    "show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding",
    "mujhe gulabi Mehrin dress XS saadhe teen hazaar tak chahiye",
]


def run(text, delay):
    tools = evaluate.Tools()
    agent = Agent(tools)
    agent.start("demo")
    words = text.split()
    print("\n" + "=" * 78)
    print("REQUEST:", text)
    print("=" * 78)
    committed = None
    for t, w in enumerate(words, 1):
        out = agent.observe(w) or {}
        f = out.get("filters", {})
        shown = ", ".join(f"{k}={v}" for k, v in f.items()) or "-"
        mark = ""
        if out.get("commit"):
            committed = out["commit"]
            p = next(x for x in agent.pool if x["product_id"] == committed)
            mark = f"  >>> COMMIT {committed}: {p['title']}, size {p['size'] or '-'}, Rs {p['price']}" \
                   f"  ({len(words) - t} words early)"
        elif agent.cand and not committed:
            mark = f"  ... safe candidate {agent.cand[0]}, holding one word"
        print(f"{t:2} {w:14} | {shown}{mark}")
        time.sleep(delay)
    final = agent.finish()
    p = next((x for x in agent.pool if x["product_id"] == final), None)
    verdict = "same as early commit" if final == committed else ("no early commit" if not committed else "CHANGED")
    print("-" * 78)
    print(f"FINAL  {final}: {p['title'] if p else '?'}  ({verdict})   searches used: {tools.searches}")


def main():
    texts = sys.argv[1:] or EXAMPLES
    for text in texts:
        run(text, delay=0.35 if sys.stdout.isatty() else 0)


if __name__ == "__main__":
    main()
