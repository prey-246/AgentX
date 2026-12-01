# AgentX Challenge 1: Anticipatory Commerce, Team blanc (TM-BE94BE2B322)

## Abstract

A good salesperson starts walking to the shelf halfway through "black running shoes, size
nine…". They only hand the shopper a box once they are sure it is the right one. Our agent does
the same with requests that arrive one word at a time.

**Key insight.** Each request names exactly one product, and its budget is only a ceiling. So
among the products that match what the shopper has said so far, the target is always the
**cheapest**, once no slot still unsaid could split them. A budget said later can never change
that answer, and neither can a late constraint. Only a correction can. The agent therefore often
commits before the shopper mentions a price at all.

**Build.**
1. **Parser.** Re-reads the request so far after every word, using vocabularies built from the
   catalogue plus synonyms ("slides", "kicks", "joggers"), Hinglish ("kaala", "saadhe teen
   hazaar", "das number"), misspellings, and typo-tolerant matching. It reads English and Hindi
   number words and handles negation ("not the beige or white", "black nahi"). The last mention
   of a value wins, so corrections overwrite earlier values.
2. **Search.** One counted search per category, made as soon as the category is heard. Every
   later word narrows that list locally, so a request costs **exactly 1 search** and wastes none.
3. **Commit gate.** A candidate must survive one more word with no correction cue, filler or
   half-said number. A small learned risk model (pure-Python logistic regression on 2,063
   commit opportunities) commits only when P(wrong) < 5%.
4. **Final check.** `finish()` re-reads the full request and re-checks the answer.

**Results.**
- **dev.jsonl:** score **47.0** against 20.0 for the baseline. Accuracy **100%**, 1.00 searches
  per request, **0.7 ms per word**, and 3 wrong commits in 300 requests.
- **Unseen wording:** we wrote a 600-request stress set (included in the repo) and also replayed
  17 public stress sets from other teams: 5,864 requests in total. Accuracy is 99.4–99.8% on realistic sets and
  94.6% overall, including deliberately misspelled ones.
- **Safety switch:** `SAFE_MODE=1` cuts wrong commits by about 70%, trading away some earliness.

**Innovation.**
- Committing on the cheapest safe candidate, which provably cannot be overturned by later
  budgets or constraints.
- One search per request.
- An expected-value commit policy, learned from measured correction risk rather than
  hand-tuned.

**Cost and scale.**
- Pure Python standard library: no GPU, no LLM, no network apart from the one counted search.
- Effectively ₹0 per request, and a single CPU core handles more than 1,000 requests a second.
  It can run on every keystroke or speech-to-text partial result in a live storefront.
- An optional LLM fallback for unparsed words would cost under ₹0.01 per request.

**Impact.** Voice and chat shoppers see the right product while they are still speaking, and
the agent almost never shows a wrong one. It already handles India's code-mixed shoppers.

**Next steps.** A streaming voice demo (Vosk or faster-whisper feeding `observe()`), a small
multilingual tagger for unseen wording, and risk thresholds with a statistical guarantee
(Learn-Then-Test).
