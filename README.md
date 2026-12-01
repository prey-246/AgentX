# AgentX · Anticipatory Commerce · Team blanc

**Techfest IIT Bombay 2026-27 · AgentX Challenge 1 · Team ID TM-BE94BE2B322**

This shopping agent reads a request one word at a time. It works out what the shopper wants,
then shows the right product **before they finish speaking**, and it almost never shows a wrong
one.

```
"I need size 7 Strydo slides in navy, within Rs. 1500 for the gym"
  word 4  size 7            → filters {size: 7}
  word 6  slides            → category heard → 1 search fetches every sandal
  word 8  navy,             → one safe candidate left (P0188)
  word 9  within            → still no correction → COMMIT P0188  (5 of 14 words still to come)
```

## Results

Every number below comes from the kit's own `evaluate.py`.

| Set | Score | Accuracy | Wrong commits | Searches per request | Earliness |
|---|---|---|---|---|---|
| `dev.jsonl` (300) · kit baseline | 20.0 | 0.527 | 0 | 1.00 | 0% |
| `dev.jsonl` (300) · **this agent** | **47.0** | **1.000** | 3 | **1.00** | 13.4% |
| `tests/stress.jsonl` (600, wording not in dev) | 43.3 | 0.998 | 19 | 1.04 | 11.1% |
| 17 public stress sets from other teams (4,964 requests) | 41.1 | 0.936 | – | 1.01 | – |

- Latency is **0.7 ms per word** on a laptop CPU.
- The agent uses only the Python standard library: no GPU and no LLM.
- The cost is effectively **₹0 per request**.

## Quick start

```bash
python evaluate.py --agent agent.py                       # score on dev.jsonl (prints baseline too)
python evaluate.py --agent agent.py --log dev_outputs.jsonl
python tests/bench.py dev.jsonl tests/stress.jsonl        # several sets at once
python tests/bench.py dev.jsonl --set SAFE_MODE=1         # the cautious setting
python tests/train_gate.py dev.jsonl tests/stress.jsonl   # retrain the commit-risk model
```

## How it works

### 1. Parser: words so far → filters

After every word the agent re-reads the request so far.

- **Lexicon:** catalogue values, plus synonyms ("slides", "floaters", "kicks", "joggers",
  "rucksack"), Hinglish ("kaala", "gulabi", "safed") and common misspellings, matched longest
  phrase first.
- **Numbers:** "forty five hundred", "1.1k", "₹7,500", "seven fifty", "saadhe teen hazaar",
  "do hazaar", "das number".
  - A number counts as a size when it sits next to a size cue and is a valid size.
  - Otherwise it counts as a budget, unless it is a year or a unit such as "40 minutes".
- **Negation:** "not the beige or white", "anything but red", "black nahi chahiye".
- **Typo-tolerant fallback:** a token can match a close spelling, but it must keep the same
  first letter, and stop-words are never matched.
- **Last mention wins:** "black, no wait, white" ends up as white. A late constraint simply
  adds a filter.

### 2. Search: one per request

As soon as the category is heard, the agent makes **one counted search** that returns that
whole category. Every later word narrows that list locally. This gives exactly one search and
no wasted searches, and the rule is the same for every request.

### 3. Commit gate: the cheapest safe candidate

- Each request describes exactly one product, and the budget is only a ceiling. Every other
  product matching the same slots therefore costs more than the budget. So among products
  matching what has been said, **the target is the cheapest**, provided no slot still unsaid
  could split them. We call this product the *safe candidate*.
- Once there is a safe candidate:
  - A **budget said later cannot change it**, because a budget only removes dearer products.
  - A **late constraint cannot change it**, because the remaining products already agree on
    every slot not yet said.
  - Only a **correction** can change it.
- To catch corrections:
  - the candidate must survive one more word;
  - nothing commits for 2 words after a correction cue ("no", "wait", "sorry", "I mean",
    "actually", "nahi", "matlab", …);
  - a learned **commit-risk model** (`gate_weights.json`) estimates P(wrong) at each moment,
    and the agent commits only when that is below `TAU`.
- The risk model is a pure-Python logistic regression. It was trained on 2,063 moments where
  the agent could have committed, from dev plus our own stress set
  (`tests/train_gate.py`). Its features are:
  - whether the budget has been said;
  - how many slots are still unsaid;
  - the type of the current word (closer, connector, budget cue, value);
  - punctuation, which marks pauses;
  - whether a correction has happened;
  - how long ago the last value was said;
  - whether the request is in Hinglish.

### 4. finish(): the check against the full request

`finish()` re-reads the whole request and answers with the cheapest exact match from the
category list. It relaxes a filter only if nothing matches. It never makes an extra search.

## Settings

| Setting | Default | What it does |
|---|---|---|
| `TAU` | 0.05 | Highest P(wrong) at which the agent will commit. Lower means safer and later. |
| `SAFE_MODE` | 0 | 1 = commit only after the budget is said. |
| `WAIT_PRICE` | 0 | 1 = hold while a budget phrase is still being said. |
| `MAX_SEARCHES` | 3 | Cap on searches per request (stretch goal: a tunable limit on wasted searches). |
| `HOLD`, `CUE_WINDOW` | 1, 2 | How many words to wait after a candidate appears and after a correction cue. |

## Repository

| Path | What it is |
|---|---|
| `agent.py` | The agent: parser, search, commit gate. |
| `gate_weights.json` | The trained commit-risk model. |
| `tests/stress.jsonl`, `tests/gen_stress.py` | Our 600-request stress set with wording not in dev, and its seeded generator. |
| `tests/bench.py` | Scores several request files at once. |
| `tests/train_gate.py` | Retrains the commit-risk model. |
| `dev_outputs.jsonl`, `dev_score.txt` | Outputs on the public dev set (`--log`). |
| `ABSTRACT.md`, `ARCHITECTURE.md` | The Round 1 abstract and the one-page architecture note. |
| `catalogue.csv`, `search.py`, `evaluate.py`, `dev.jsonl`, `KIT_README.md` | The organisers' starter kit, unchanged. |

## Stretch goals

- **Hindi–English code-mixed requests:** supported. All 25 code-mixed dev requests are answered
  correctly, and the Hinglish stress sets reach 89–99% accuracy.
- **Tunable limit on wasted searches:** `MAX_SEARCHES`. The agent already wastes none.
- **Voice demo:** planned for the finals. A streaming speech-to-text engine (Vosk or
  faster-whisper) would pass each confirmed word straight into `observe()`.
