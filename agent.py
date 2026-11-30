"""Anticipatory shopping agent (team blanc).

Per word: re-parse the prefix into filters (category, colour, size, brand, max_price) with a
last-mention-wins slot tracker that handles corrections, synonyms, number words and Hinglish.
Search only when the filter state changes. Commit only when the counted search returns exactly
one product AND the prefix is in a "safe" state (no number still being spoken, no correction cue
just heard, no dangling connector). finish() re-parses the full request and checks the answer.
Standard library only.
"""
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

CATEGORY_SYNONYMS = {
    "running shoes": ["running shoes", "jogging shoes", "sports shoes", "running shoe", "running sneakers", "runners", "running"],
    "sneakers": ["casual sneakers", "casual shoes", "sneakers", "sneaker", "trainers"],
    "sandals": ["sandals", "sandal", "slides", "floaters", "slippers", "chappal", "chappals", "flip flops"],
    "t-shirts": ["t-shirts", "t-shirt", "tshirts", "tshirt", "tees", "tee", "t shirt"],
    "hoodies": ["hooded sweatshirt", "hoodies", "hoodie", "sweatshirt"],
    "track pants": ["track pants", "trackpants", "track pant", "joggers", "jogger", "lowers"],
    "backpacks": ["backpacks", "backpack", "bag pack", "rucksack", "school bag", "bag"],
    "watches": ["wrist watch", "wristwatch", "watches", "watch", "ghadi"],
    "caps": ["caps", "cap", "baseball cap", "topi"],
    "kurtas": ["kurtas", "kurta", "kurti"],
    "headphones": ["headphones", "headphone", "headset", "earphones"],
    "shirts": ["shirts", "shirt"],
    "wallets": ["wallets", "wallet", "purse"],
    "dresses": ["dresses", "dress", "frock"],
    "jeans": ["jeans", "denims", "denim"],
    "jackets": ["jackets", "jacket"],
}
COLOUR_SYNONYMS = {
    "navy": ["navy blue", "navy"], "olive": ["olive green", "olive"],
    "grey": ["grey", "gray", "slate"], "black": ["black", "kaala", "kaali", "kala", "kali"],
    "white": ["white", "safed", "off white"], "red": ["red", "laal", "lal"],
    "blue": ["blue", "neela", "neeli", "nila"], "green": ["green", "hara", "hari"],
    "yellow": ["yellow", "peela", "peeli"], "brown": ["brown", "bhura"],
    "pink": ["pink", "gulabi"], "maroon": ["maroon"], "beige": ["beige", "cream"],
    "tan": ["tan"], "gold": ["gold", "golden", "sunehra"], "silver": ["silver", "chandi"],
}
SIZE_WORDS = {
    "double xl": "XXL", "xxl": "XXL", "2xl": "XXL", "extra extra large": "XXL",
    "extra large": "XL", "xl": "XL", "large": "L", "medium": "M",
    "extra small": "XS", "xs": "XS", "small": "S",
}
LETTER_SIZES = {"S", "M", "L"}           # only when written in capitals
NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
}
HALF_WORDS = {"saadhe": 0.5, "sadhe": 0.5}
FIXED_WORDS = {"dedh": 1.5, "dhai": 2.5, "dhaai": 2.5}
MULT_WORDS = {"hundred": 100, "sau": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000, "k": 1000}
SIZE_CUES = {"size", "uk", "waist", "us", "number", "no"}
CORRECTION_CUES = {"oops", "wait", "sorry", "mean", "meant", "actually", "change", "make",
                   "no", "nahi", "nahin", "instead", "rather", "hmm"}
HOLD_WORDS = {"size", "uk", "number", "rupees", "rs", "waist"}
FILLERS = {"um", "uh", "hmm", "er", "matlab"}
DANGLING = {"size", "uk", "under", "below", "within", "max", "budget", "upto", "up", "to", "than",
            "in", "by", "from", "and", "also", "but", "or", "only", "rs", "tak", "aur", "ka", "ki",
            "the", "a", "colour", "color", "brand", "more", "less", "not", "price", "around",
            "make", "that", "no", "wait", "sorry", "i", "mean", "meant", "it", "actually"}


def _tokens(text):
    text = text.replace("₹", " rs ")
    text = re.sub(r"(\d),(\d{3})", r"\1\2", text)            # 7,500 -> 7500
    text = re.sub(r"(\d+(?:\.\d+)?)\s*([kK])\b", r"\1 \2", text)  # 1.1k -> 1.1 k
    text = re.sub(r"\b([rR][sS])\.?(?=\d)", r"\1 ", text)
    return re.findall(r"\d+(?:\.\d+)?|[A-Za-z]+(?:-[A-Za-z]+)?", text)


def norm_tokens(text):
    return [t.lower() for t in _tokens(text)]


def raw_tokens(text):
    return _tokens(text)


class Parser:
    def __init__(self, brands):
        self.phrases = []          # (tokens, slot, value)
        for cat, syns in CATEGORY_SYNONYMS.items():
            for s in syns:
                self.phrases.append((tuple(norm_tokens(s)), "category", cat))
        for col, syns in COLOUR_SYNONYMS.items():
            for s in syns:
                self.phrases.append((tuple(norm_tokens(s)), "colour", col))
        for b in brands:
            self.phrases.append((tuple(norm_tokens(b)), "brand", b))
        for s, v in SIZE_WORDS.items():
            self.phrases.append((tuple(norm_tokens(s)), "size", v))
        self.phrases.sort(key=lambda p: -len(p[0]))

    def parse(self, text):
        """Return (filters, positions) with the last mention of each slot winning."""
        toks = norm_tokens(text)
        raw = raw_tokens(text)
        used = [False] * len(toks)
        found = []                 # (position, slot, value)
        for ph, slot, val in self.phrases:
            n = len(ph)
            for i in range(len(toks) - n + 1):
                if tuple(toks[i:i + n]) == ph and not any(used[i:i + n]):
                    if ph == ("running",) and i + 1 < len(toks) and toks[i + 1] in ("sneakers", "shoes"):
                        continue
                    found.append((i, slot, val))
                    for j in range(i, i + n):
                        used[j] = True
        # capital single-letter sizes (S, M, L) from the original casing
        if len(raw) == len(toks):
            for i, w in enumerate(raw):
                if w in LETTER_SIZES and not used[i]:
                    found.append((i, "size", w)); used[i] = True
        # numbers: sizes next to a size cue, otherwise prices (>= 100)
        i = 0
        while i < len(toks):
            if used[i]:
                i += 1; continue
            val, j = self._number(toks, i)
            if val is None:
                i += 1; continue
            near_cue = (i > 0 and toks[i - 1] in SIZE_CUES) or (j < len(toks) and toks[j] in SIZE_CUES)
            # "size eight actually six": a bare number right after a correction of a size
            if not near_cue and i > 0 and toks[i - 1] in CORRECTION_CUES and found:
                prev = [x for x in found if x[0] < i]
                near_cue = bool(prev) and max(prev)[1] == "size"
            if near_cue and val < 50 and val == int(val):
                found.append((i, "size", str(int(val))))
            elif val >= 100:
                found.append((i, "max_price", int(val)))
            i = j
        found.sort()
        filters = {}
        for _, slot, val in found:
            filters[slot] = val
        return filters, toks

    @staticmethod
    def _number(toks, i):
        total, cur, any_, from_digit = 0.0, 0.0, False, False
        j = i
        while j < len(toks):
            t = toks[j]
            if re.fullmatch(r"\d+(?:\.\d+)?", t):
                if any_ and cur:
                    break
                cur += float(t); any_ = True; from_digit = True
            elif t in NUM_WORDS:
                v = NUM_WORDS[t]
                if any_ and from_digit:
                    break
                if any_ and cur and (cur % 10 or v >= 10) and cur < 100:
                    if v >= 10 or cur % 10:
                        break
                cur += v; any_ = True
            elif t in FIXED_WORDS:
                cur += FIXED_WORDS[t]; any_ = True
            elif t in HALF_WORDS:
                j += 1
                if j < len(toks) and toks[j] in NUM_WORDS:
                    cur += NUM_WORDS[toks[j]] + HALF_WORDS[t]; any_ = True
                else:
                    break
            elif t in MULT_WORDS and any_:
                m = MULT_WORDS[t]
                if m == 100:
                    cur = (cur or 1) * 100
                else:
                    total += (cur or 1) * m; cur = 0
            elif t == "and" and any_ and j + 1 < len(toks) and toks[j + 1] in NUM_WORDS:
                pass
            else:
                break
            j += 1
        if not any_:
            return None, i + 1
        return total + cur, j


class Agent:
    MAX_EARLY_SEARCHES = 4       # tunable limit on searches before finish()

    def __init__(self, tools):
        self.tools = tools
        with open(HERE / "catalogue.csv", newline="", encoding="utf-8") as fh:
            brands = sorted({r["brand"] for r in csv.DictReader(fh)})
        self.parser = Parser(brands)

    def start(self, request_id):
        self.words = []
        self.cache = {}            # filter-state -> hits
        self.early_searches = 0
        self.committed = None
        self.last_cue = -10
        self.pending, self.pending_key = None, None

    def _key(self, f):
        return tuple(sorted((k, str(v)) for k, v in f.items()))

    def _search(self, f, k=2):
        key = self._key(f)
        if key not in self.cache:
            self.cache[key] = self.tools.search("", f, k=k)
        return self.cache[key]

    @staticmethod
    def _numeric(t):
        return t in NUM_WORDS or t in MULT_WORDS or t in HALF_WORDS or t in FIXED_WORDS             or re.fullmatch(r"\d+(?:\.\d+)?", t) is not None

    def _safe_now(self, toks):
        if not toks:
            return False
        last = toks[-1]
        if last in DANGLING or last in NUM_WORDS or last in MULT_WORDS or last in HALF_WORDS \
                or last in FIXED_WORDS or re.fullmatch(r"\d+(?:\.\d+)?", last):
            return False
        if len(self.words) - self.last_cue <= 2:
            return False
        return True

    def observe(self, word):
        self.words.append(word)
        w = word.lower().strip(",.!?")
        if w in CORRECTION_CUES:
            self.last_cue = len(self.words)
        f, toks = self.parser.parse(" ".join(self.words))
        out = {"filters": f}
        if self.committed is not None:
            return out
        key = self._key(f)
        # Confirmation step: the unique candidate found on the previous word survives one more
        # word with no correction cue and no change of filters -> commit.
        if self.pending_key is not None:
            if key == self.pending_key and (w in HOLD_WORDS or w in FILLERS or self._numeric(toks[-1]))                     and w not in CORRECTION_CUES:
                return out                      # still ambiguous what comes next: keep holding
            if key == self.pending_key and w not in CORRECTION_CUES:
                self.committed = self.pending
                out["commit"] = self.committed
                out["confidence"] = 1.0
                return out
            self.pending, self.pending_key = None, None
        if "category" not in f or len(f) < 4 or not self._safe_now(toks):
            return out
        if key not in self.cache:
            if self.early_searches >= self.MAX_EARLY_SEARCHES:
                return out
            self.early_searches += 1
        hits = self._search(f)
        if len(hits) == 1:                      # candidate set collapsed: hold for one word
            self.pending, self.pending_key = hits[0]["product_id"], key
            out["confidence"] = 0.9
        return out

    def finish(self):
        f, _ = self.parser.parse(" ".join(self.words))
        hits = self._search(f)
        if hits:
            return hits[0]["product_id"]
        for drop in ("max_price", "size", "brand", "colour"):
            if drop in f:
                g = dict(f); g.pop(drop)
                hits = self._search(g)
                if hits:
                    return hits[0]["product_id"]
        return self.committed
