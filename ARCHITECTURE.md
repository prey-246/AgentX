# Architecture note: Team blanc (TM-BE94BE2B322)

```
word ─► Tokeniser   ₹/Rs./1.1k/7,500/4500/-  ·  navy-blue → navy blue  ·  2XL → XXL  ·  W30 → waist 30
     ─► Parser      longest-phrase lexicon (catalogue values + synonyms + Hinglish + misspellings)
                    → typo-tolerant fallback (difflib, first letter must match, stop-words excluded)
                    → number parser: English + Hindi ("forty five hundred", "saadhe teen hazaar",
                      "seven fifty", "do hazaar"); size if next to a size cue and a valid size,
                      price if ≥ 100 (years and "40 minutes" ignored)
                    → negation ("not the beige or white", "anything but red", "black nahi")
                    → last mention wins  ⇒ corrections overwrite, late constraints add
     ─► filters {category, colour, size, brand, max_price}
     ─► Search      first time a category is heard: ONE counted search for the whole category
                    (k = all). Every later word narrows that list locally ⇒ 1.00 searches/request
     ─► Gate        safe candidate = cheapest product matching the said slots, if no unsaid slot
                    still splits the field  →  hold 1 word  →  commit unless a correction cue,
                    filler or half-said value appears, or the state is in a high-risk bucket
finish() ─► re-read the full request → cheapest match in the category list (relax only if empty)
```

## Why the cheapest-candidate rule is safe

- The target is the only product that matches every filter, and the budget is a ceiling.
  So every other product matching the non-budget filters must cost more than the budget,
  which makes the target the **cheapest** of them.
- So once each slot that could still split the remaining field has been said, the
  cheapest product is the target.
  - A budget said later cannot change that answer, because it only removes more
    expensive products.
  - A late constraint also cannot change it, because the remaining products already
    agree on every unsaid slot.
- That leaves corrections as the only risk. They are handled in three ways:
  - the one-word hold;
  - a 2-word block after any correction cue ("no", "wait", "sorry", "actually", "I mean",
    "hold on", "scratch that", "nahi", "matlab", "galti", …);
  - a learned commit-risk model (`gate_weights.json`, trained by `tests/train_gate.py`): a
    pure-Python logistic regression over features of the moment (budget said, slots unsaid,
    word type, punctuation, earlier corrections). The agent commits only if P(wrong) < `TAU` (0.05).
- This rule lets the agent commit before the price is said. On dev it often commits
  earlier than the "earliest" word the kit marks, because that mark waits for the budget.

## Knobs

| Setting | Effect |
|---|---|
| `SAFE_MODE=1` | Commit only after the budget is said. Dev score 42.3, 4 wrong commits. |
| `WAIT_PRICE=1` | Hold while a budget phrase is being said. Dev score 45.1, 2 wrong commits. |
| `MAX_SEARCHES` | Cap on searches per request (stretch goal). |
| `HOLD`, `CUE_WINDOW` | How long to wait after a candidate appears, and after a correction cue. |

## Results

| Set | Score | Accuracy | Wrong commits | Searches |
|---|---|---|---|---|
| dev.jsonl (300) | **47.0** (baseline 20.0) | 1.000 | 3 | 1.00 |
| tests/stress.jsonl (600, our generator, wording not in dev) | 43.3 | 0.998 | 19 | 1.04 |
| 17 public stress sets from other teams, 4,964 requests | 41.1 | 0.936 | 174 | 1.01 |

Latency is 0.7 ms per word on a laptop CPU, using only the Python standard library.

To run:
```
python evaluate.py --agent agent.py --log dev_outputs.jsonl
python tests/bench.py dev.jsonl tests/stress.jsonl
```
