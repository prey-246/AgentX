# Architecture note: Team blanc

```
word ─► Tokeniser (₹/1.1k/7,500 normalisation)
      ─► Slot tracker: phrase matcher (longest first; catalogue vocab + synonyms + Hinglish)
                      + number parser (English/Hindi number words, size vs price by cue/magnitude)
                      + last-mention-wins  ⇒ handles corrections and late constraints
      ─► filters {category, colour, size, brand, max_price}
      ─► Search gate: ≥4 slots, filters changed, not mid-number, cue-free, budget MAX_EARLY_SEARCHES
      ─► tools.search(filters) (cached per filter state)
      ─► 1 hit? → HOLD one word → still same state & no correction cue → COMMIT
finish() ─► re-parse full request → search (cached) → relax filters only if empty
```

Why it is safe:
- The target is the unique product matching the full filters. If the current filters
  (a subset of the final ones) already give exactly one product, a late constraint can only
  narrow the set further, so it cannot change the answer.
- The only remaining risk is a correction that replaces a value. The one-word hold and the
  correction-cue lexicon catch the common pattern of a cue arriving right after the value.

Run: `python evaluate.py --agent agent.py --log dev_outputs.jsonl`

Dev results are in `dev_score.txt` (score 42.8, accuracy 1.000, 2 wrong commits, 0.3 ms/word).
