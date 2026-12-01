# 3-minute demo video: script (Team blanc, TM-BE94BE2B322)

**Setup:** record the screen with OBS, or with the Windows Snipping Tool's record mode, with a
microphone on. Open VS Code with the repo, and a terminal at the repo root using a large font
(about 18 pt). Total length is about 2:55. Each section lists what to show and what to say.

---

### 0:00 – 0:20 · Hook

**Show:** the title slide (`deliverables/title_slide.html` opened in a browser), or the
README at the top of the GitHub page.

**Say:**
> "A good salesperson is already walking to the shelf halfway through 'black running shoes,
> size nine…'. Shopping assistants wait for you to finish. We're team blanc, and this is our
> agent for AgentX Challenge 1. It finds the right product before you finish speaking, and
> it almost never shows a wrong one."

---

### 0:20 – 1:10 · Live demo

**Show:** run this in the terminal and let it scroll one word at a time:
```
python deliverables/demo.py
```

**Say, during example 1** ("I need size 7 Strydo slides in navy, within Rs. 1500 for the gym"):
> "Words arrive one at a time. After 'size 7' it knows the size. At 'slides' it knows the
> category and makes its one and only search, which fetches every sandal. At 'navy', only
> one product can be the answer, so it holds for one word to make sure no correction is
> coming, and commits at 'within', five words before the end. The budget comes later and
> doesn't change anything."

**Say, during example 2** ("maroon size M, oops, XS…"):
> "Here the shopper corrects themselves. 'Oops' is a correction cue, the size is
> overwritten to XS, and it commits only after that."

**Say, during example 3** (the Hinglish request):
> "And code-mixed Hindi–English: 'gulabi' is pink, and 'saadhe teen hazaar tak' is a
> budget of 3,500."

---

### 1:10 – 1:55 · How it works

**Show:** the diagram at the top of `ARCHITECTURE.md`, or the README's "How it works"
section. Scroll slowly.

**Say:**
> "Three ideas.
> One: a parser that re-reads the request after every word. It knows synonyms like slides,
> kicks and joggers, English and Hindi number words, negation like 'not black', and the
> rule that the last mention wins, so corrections overwrite.
> Two: one search per request. As soon as the category is heard, we fetch it once and
> narrow it locally. That means zero wasted searches.
> Three, the key insight: the budget is only a ceiling, so among everything that matches
> what's been said, the target is always the cheapest. A budget said later can never
> change that answer, and neither can a late constraint. Only a correction can. So we
> commit when exactly one cheapest candidate is safe, it survives one more word, and a
> small learned risk model says the chance of a correction is low."

---

### 1:55 – 2:35 · Results

**Show:** run this command. It takes about 10 seconds and prints two blocks.
```
python evaluate.py --agent agent.py
```
1. **The top block**, the eight lines from `agent` down to `SCORE`. Point at these lines in
   order as you say them:
   - `SCORE  47.0  (baseline 20.0)`
   - `accuracy  1.000  (baseline 0.527)`
   - `searches/request  1.00  (wasted 0.00)`
   - `latency  0.71 ms/word`
   - `wrong commits  3 in 3 requests`
2. **The "by tag" table** underneath. Point down the `accuracy` column: it reads 1.000 for
   `code_mixed`, `correction`, `late_constraint` and `plain`.

Then run this:
```
python tests/bench.py dev.jsonl tests/stress.jsonl
```
Point at the second row, `stress.jsonl … accuracy 0.998`.

**Say:**
> "On the public dev set we score 47 against the baseline's 20. Accuracy is 100
> percent, against 53 for the baseline. Exactly one search per request, under a
> millisecond per word, and 3 wrong commits in 300 requests. *(move to the by-tag table)*
> Corrections, late constraints and Hinglish are all at 100 percent accuracy.
> We didn't want to overfit dev, so we wrote a 600-request stress set with wording dev
> doesn't use, and also replayed about 5,000 requests from public stress sets: 94
> percent accuracy across them."

---

### 2:35 – 2:55 · Cost, impact, close

**Show:** the README's Settings table, then the GitHub URL.

**Say:**
> "It's pure Python standard library: no GPU, no LLM, effectively zero rupees per request.
> It's fast enough to run on every keystroke or speech-to-text word, and a safe mode trades
> a little speed for even fewer wrong commits. For the finals we'll add a live voice demo.
> Code, outputs and our stress set are at github.com/prey-246/AgentX. Thank you."

---

## Recording tips
- Do one dry run first, and keep the terminal font large.
- If `demo.py` scrolls too fast, open the terminal yourself so the delay between words applies
  (it only pauses in an interactive terminal).
- Keep it under 3:00. If it runs long, cut the bench command and just say the stress-set number.
- Export as MP4 (1080p) and name it `blanc_AgentX_C1_demo.mp4`.
