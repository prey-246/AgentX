"""Anticipatory shopping agent (team blanc).

1. Parser: after every word the prefix is re-read into filters (category, colour, size, brand,
   max_price): longest-phrase lexicon built from the catalogue plus synonyms, Hinglish and common
   misspellings, typo-tolerant matching, English/Hindi number words, negation ("not black",
   "black nahi"), and last-mention-wins so corrections overwrite earlier values.
2. Search: one counted search per category (the whole category), made as soon as the category is
   heard; later words narrow that list locally. Normally exactly 1 search per request.
3. Commit gate: the target is the unique product matching all filters with the budget as a
   ceiling, so among products matching what has been said it is the CHEAPEST one, provided no
   unsaid slot could still split them. That "safe candidate" is committed once it survives one
   more word that is not a correction cue, filler or half-said value, in a state whose measured
   correction risk is acceptable (see _low_risk; SAFE_MODE / WAIT_PRICE trade earliness for
   fewer wrong commits).
4. finish(): re-reads the full request and answers from the category list (no extra search).
Standard library only.
"""
import csv
import difflib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

CATEGORY_SYNONYMS = {
    "running shoes": ["runnrs", "runing shoes", "runing shooz", "running shooz", "running trainers", "jogging trainers", "running kicks", "marathon shoes",
                      "trail shoes", "running shoes", "jogging shoes", "sports shoes", "running shoe", "running sneakers", "runners", "running"],
    "sneakers": ["sneekers", "snkrs", "trainerz", "plimsolls", "everyday sneakers", "lifestyle shoes", "casual sneakers", "casual trainers", "casual shoes", "canvas shoes", "sneakers", "sneaker",
                 "trainers", "kicks", "keds"],
    "sandals": ["sandals", "sandal", "slides", "sliders", "floaters", "chappalein", "slippers", "chappal", "chappals", "flip flops"],
    "t-shirts": ["t shirts", "tees shirt", "tishirt", "tshirtt", "polo tee", "polo", "crew neck tee", "round neck tee", "crew neck", "round neck", "tee shirts", "tee shirt", "t-shirts", "t-shirt", "tshirts", "tshirt", "tees", "tee", "t shirt"],
    "hoodies": ["hudi", "huddi", "hoodey", "hooded top", "pullover hoodie", "pullover", "hooded sweatshirt", "sweat shirt", "zip hoodie", "hoodies", "hoodie", "hoody", "hoddie", "sweatshirt"],
    "track pants": ["jogger pants", "tracks", "track pants", "trackpants", "track pant", "joggers", "jogger", "lowers", "lower",
                    "sweatpants", "sweat pants", "trackies", "trackers"],
    "backpacks": ["baagpek", "daypack", "laptop backpack", "backpacks", "backpack", "bag pack", "bagpack", "rucksack", "haversack", "school bag",
                  "laptop bag", "college bag", "bag"],
    "watches": ["vaach", "timepeice", "wrist watch", "wristwatch", "watches", "watch", "timepiece", "ghadi"],
    "caps": ["kep", "topee", "capp", "sports cap", "caps", "cap", "baseball cap", "snapback", "topi"],
    "kurtas": ["kurtas", "kurta", "kurtha", "kurti"],
    "headphones": ["headfons", "hedset", "cans", "earbuds", "headphones", "headphone", "headsets", "headset", "earphones", "over-ear", "over ear"],
    "shirts": ["button down shirt", "button down", "formal shirt", "collared shirt", "shirts", "shirt"],
    "wallets": ["billfold", "wallets", "wallet", "walet", "purse", "batua", "card holder"],
    "dresses": ["gwon", "gwn", "dres", "drss", "dresses", "dress", "frock", "gown", "one piece", "onepiece"],
    "jeans": ["dnims", "jeens", "jeans", "jean", "denims", "denim", "jins"],
    "jackets": ["jakit", "coat", "jackets", "jacket", "jaket", "windcheater", "bomber jacket", "bomber", "puffer jacket", "puffer"],
}
COLOUR_SYNONYMS = {
    "navy": ["navy blue", "navy", "nevi", "navi", "nvy", "neavy", "nevy", "midnight blue", "dark blue"], "olive": ["olive green", "olive", "army green", "military green", "jaitooni"],
    "grey": ["grey", "gray", "slate", "charcoal", "ash", "sleti"], "black": ["jet black", "black", "blak", "kaala", "kaali", "kaale", "kala", "kali", "kale"],
    "white": ["snow white", "snowy", "dhavala", "white", "safed", "safaid", "safeda"], "red": ["crimsan", "reed", "red", "laal", "lal", "crimson", "scarlet"],
    "blue": ["bleu", "cobalt", "sapphire", "blu", "bluu", "sky blue", "light blue", "royal blue", "blue", "neela", "neeli", "neele", "nila"], "green": ["green", "grin", "grean", "jade", "greeen", "hara", "hari", "hare", "bottle green", "forest green"],
    "yellow": ["yeller", "lemon", "yellow", "peela", "peeli", "peele", "mustard"], "brown": ["brown", "bhura", "bhure", "chocolate", "coffee"],
    "pink": ["blush", "rose pink", "pink", "gulabi", "gulaabi"], "maroon": ["maroon", "wine", "burgundy", "burgandy"], "beige": ["beije", "wheatish", "oatmeal", "ecru", "sand", "nude", "beige", "baige", "cream", "khaki"],
    "tan": ["tan", "camel"], "gold": ["gold", "golden", "sunehra", "sona"], "silver": ["silver", "silvr", "chandi", "gunmetal"],
}
SIZE_WORDS = {
    "double xl": "XXL", "double extra large": "XXL", "xxl": "XXL", "xx large": "XXL", "2xl": "XXL",
    "extra extra large": "XXL", "extra-extra-large": "XXL", "extra-large": "XL", "x-large": "XL",
    "xtra large": "XL", "xtralarge": "XL", "extra-small": "XS", "x-small": "XS", "xtra small": "XS",
    "xtrasmall": "XS", "medium size": "M",
    "extra large": "XL", "xl": "XL", "large": "L", "medium": "M",
    "extra small": "XS", "x sml": "XS", "x small": "XS", "exta small": "XS", "xtraa small": "XS",
    "x lrg": "XL", "x large": "XL", "exta large": "XL", "xtraa large": "XL", "extra lrg": "XL",
    "medum": "M", "medim": "M", "smal": "S", "smalll": "S", "lareg": "L", "lage": "L", "xs": "XS", "small": "S",
}
LETTER_SIZES = {"S", "M", "L"}           # only when written in capitals
NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
    "baarah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16, "bees": 20, "pachees": 25,
    "pachaas": 50, "atthais": 28, "battees": 32, "chauntees": 34, "chhattees": 36,
}
HALF_WORDS = {"saadhe": 0.5, "sadhe": 0.5}
FIXED_WORDS = {"dedh": 1.5, "dhai": 2.5, "dhaai": 2.5, "adhai": 2.5}
MULT_WORDS = {"hundred": 100, "sau": 100, "thousand": 1000, "tousand": 1000, "hundret": 100, "hazaar": 1000, "hazar": 1000, "k": 1000}
SIZE_CUES = {"size", "uk", "waist", "us", "number", "no", "sz", "sized", "nambar"}
CORRECTION_CUES = {"maaf", "actuallyy", "hold", "ruko", "bad", "second", "switch", "should", "oops", "wait", "sorry", "mean", "meant", "actually", "change", "make",
                   "no", "nahi", "nahin", "instead", "rather", "hmm", "scratch", "correction",
                   "galti", "galat", "matlab", "mistake", "rehne", "rehnedo"}
PRICE_CUES = {"under", "below", "within", "max", "budget", "upto", "to", "than", "rs", "around",
              "maximum", "of", "about", "tak", "price"}
HOLD_WORDS = {"i", "size", "uk", "number", "rupees", "rs", "waist"}
FILLERS = {"um", "uh", "hmm", "er", "matlab"}
DANGLING = {"size", "uk", "under", "below", "within", "max", "budget", "upto", "up", "to", "than",
            "in", "by", "from", "and", "also", "but", "or", "only", "rs", "tak", "aur", "ka", "ki",
            "the", "a", "colour", "color", "brand", "more", "less", "not", "price", "around",
            "make", "that", "no", "wait", "sorry", "i", "mean", "meant", "it", "actually"}


STOPWORDS = set("""
a about above after again all also am an and any anything are around as at away bad be because been before
being below best but buy by can cannot could day days did do does dont down each else even ever every
few find for from get gift give go going good got great had has have having he hello help her here hey
hi him his hold home how i if im in into is it its ive just keep kids kind know last least less let like
little long look looking lot made make many may maybe me mean meant mine more most much must my need
needs neither never new next nice no nor not nothing now of off office often oh ok okay old on once one
only or other our out over own pair pairs place please pls plus price quite rather really right same
say see send shade she should show size so some something soon sorry still such sure take tell than
thank thanks that the their them then there these they thing things think this those though thought
through till to today too try under until up upon us use used very want wanna was way we wear week well
were what when where which while who whole why will wish with within without work would yeah year
years yes yet you your yours colour color brand budget below cheaper costing priced rupees rupaye
mujhe mere liye chahiye dikhao dikha hai kya milega wala wali wale ka ki ke se aur bhi na nahi haan
tak andar neeche zyada kam koi zara yaar bhai kuch party wedding dinner brother sister mother father
daughter friend school college travel trip gym morning evening winter summer rain match
""".split())
UNIT_WORDS = {"kids", "minutes", "mins", "years", "yrs", "days", "pairs", "hours", "old", "times",
              "people", "friends", "weeks", "months", "th", "st", "nd", "rd", "am", "pm", "percent"}
NEGATORS = {"not", "except", "excluding", "without", "hates", "hate", "avoid"}
SIZE_ABBREV = {"sm": "S", "sml": "S", "md": "M", "med": "M", "lg": "L", "lrg": "L"}
LOWER_LETTER_SIZES = {"s": "S", "m": "M", "l": "L", "xl": "XL", "xs": "XS", "xxl": "XXL"}


def _tokens(text):
    text = text.replace("₹", " rs ").replace("’", "'")
    text = re.sub(r"(\d),(\d{3})", r"\1\2", text)                 # 7,500 -> 7500
    text = re.sub(r"(\d)\s*/-", r"\1", text)                       # 4500/- -> 4500
    text = re.sub(r"(\d+(?:\.\d+)?)\s*([kK])\b", r"\1 \2", text)   # 1.1k -> 1.1 k
    text = re.sub(r"\b([rR][sS])\.?(?=\d)", r"\1 ", text)           # Rs.500 -> Rs 500
    text = re.sub(r"\b2\s*-?\s*[xX][lL]\b", "XXL", text)            # 2XL -> XXL
    text = re.sub(r"\b[wW](\d{2})\b", r"waist \1", text)            # W30 -> waist 30
    text = re.sub(r"(?i)\b(t)-(shirts?)\b", r"\1\2", text)          # t-shirt -> tshirt
    text = re.sub(r"(?<=[A-Za-z])'s\b", "", text)                   # Loomsy's -> Loomsy
    text = text.replace("-", " ")                                   # navy-blue, size-10, x-large
    return re.findall(r"\d+(?:\.\d+)?|[A-Za-z]+", text)


def norm_tokens(text):
    return [t.lower() for t in _tokens(text)]


def raw_tokens(text):
    return _tokens(text)


def skeleton(word):
    """A rough sound-alike key: consonants only, with common spelling swaps merged."""
    w = word.lower()
    for a, b in (("ph", "f"), ("ck", "k"), ("ce", "se"), ("ci", "si"), ("q", "k"), ("c", "k"),
                 ("z", "s"), ("w", "v"), ("x", "ks"), ("j", "g"), ("y", "i")):
        w = w.replace(a, b)
    w = re.sub(r"[aeiouh]", "", w)
    return re.sub(r"(.)\1+", r"\1", w)


def is_number_token(t):
    return (t in NUM_WORDS or t in MULT_WORDS or t in HALF_WORDS or t in FIXED_WORDS
            or re.fullmatch(r"\d+(?:\.\d+)?", t) is not None)


class Parser:
    """Words so far -> filters. Longest-phrase lexicon (catalogue values, synonyms, Hinglish),
    typo-tolerant fallback, a number parser for prices and sizes, negation, and
    last-mention-wins so that corrections overwrite earlier values."""

    def __init__(self, brands, sizes_by_cat=None):
        self.phrases = []          # (tokens, slot, value)
        for cat, syns in CATEGORY_SYNONYMS.items():
            for s in syns + [cat]:
                self.phrases.append((tuple(norm_tokens(s)), "category", cat))
        for col, syns in COLOUR_SYNONYMS.items():
            for s in syns + [col]:
                self.phrases.append((tuple(norm_tokens(s)), "colour", col))
        for b in brands:
            self.phrases.append((tuple(norm_tokens(b)), "brand", b))
        for s, v in SIZE_WORDS.items():
            self.phrases.append((tuple(norm_tokens(s)), "size", v))
        self.phrases = sorted(set(self.phrases), key=lambda p: (-len(p[0]), p))
        self.sizes_by_cat = sizes_by_cat or {}
        self.valid_sizes = {z for zs in self.sizes_by_cat.values() for z in zs}
        self.fuzzy = {}            # single-token vocabulary for typo-tolerant matching
        for ph, slot, val in self.phrases:
            if len(ph) == 1 and len(ph[0]) >= 4 and slot in ("brand", "colour", "category"):
                self.fuzzy.setdefault(ph[0], (slot, val))
        self.fuzzy_keys = sorted(self.fuzzy)
        self.skeletons = {}        # consonant skeleton -> vocabulary words ("nevi" ~ "navy")
        for k in self.fuzzy_keys:
            self.skeletons.setdefault(skeleton(k), []).append(k)
        self._fz_cache = {}

    def _fuzzy(self, tok):
        if tok in self._fz_cache:
            return self._fz_cache[tok]
        hit = None
        if len(tok) >= 4 and tok not in STOPWORDS and tok.isalpha():
            cutoff = 0.86 if len(tok) <= 5 else 0.8
            for cand in difflib.get_close_matches(tok, self.fuzzy_keys, n=3, cutoff=cutoff):
                slot, val = self.fuzzy[cand]
                if slot != "brand" and cand[0] != tok[0]:
                    continue                      # typos keep the first letter (brands excepted)
                if abs(len(cand) - len(tok)) > 2:
                    continue
                hit = (slot, val)
                break
        self._fz_cache[tok] = hit
        return hit

    def parse(self, text):
        """Return (filters, tokens) with the last mention of each slot winning."""
        toks = norm_tokens(text)
        raw = raw_tokens(text)
        n = len(toks)
        used = [False] * n
        found = []                 # (position, slot, value)
        for ph, slot, val in self.phrases:
            m = len(ph)
            for i in range(n - m + 1):
                if tuple(toks[i:i + m]) == ph and not any(used[i:i + m]):
                    if ph == ("running",) and i + 1 < n and toks[i + 1] in ("sneakers", "shoes", "trainers"):
                        continue
                    found.append((i, slot, val))
                    for j in range(i, i + m):
                        used[j] = True
        # sizes written as letters: capitals anywhere, lower case / abbreviations next to "size"
        for i, w in enumerate(raw):
            if used[i]:
                continue
            near = (i > 0 and toks[i - 1] in SIZE_CUES) or (i + 1 < n and toks[i + 1] in SIZE_CUES)
            if w in LETTER_SIZES:
                found.append((i, "size", w)); used[i] = True
            elif toks[i] in SIZE_ABBREV and (near or toks[i] in ("md", "lg", "sml", "lrg")):
                found.append((i, "size", SIZE_ABBREV[toks[i]])); used[i] = True
            elif toks[i] in LOWER_LETTER_SIZES and near:
                found.append((i, "size", LOWER_LETTER_SIZES[toks[i]])); used[i] = True
        # typo-tolerant matching for anything still unexplained
        for i, tok in enumerate(toks):
            if not used[i] and not is_number_token(tok):
                hit = self._fuzzy(tok)
                if hit:
                    found.append((i, hit[0], hit[1])); used[i] = True
        # numbers: sizes next to a size cue, otherwise prices (>= 100)
        i = 0
        bare = []
        while i < n:
            if used[i]:
                i += 1; continue
            val, j = self._number(toks, i)
            if val is None:
                i += 1; continue
            near_cue = (i > 0 and toks[i - 1] in SIZE_CUES) or (j < n and toks[j] in SIZE_CUES)
            if not near_cue and i > 0 and toks[i - 1] in CORRECTION_CUES:
                prev = [x for x in found if x[0] < i]
                near_cue = bool(prev) and max(prev)[1] == "size"   # "size eight actually six"
            unit = j < n and toks[j] in UNIT_WORDS
            is_size = val == int(val) and (not self.valid_sizes or str(int(val)) in self.valid_sizes)
            if near_cue and is_size:
                found.append((i, "size", str(int(val))))
            elif 1900 <= val <= 2099 and val == int(val) and i > 0 and \
                    toks[i - 1] in ("in", "since", "from", "year", "of", "till", "until", "by"):
                pass                                    # "my last pair from 2019"
            elif val >= 100 and not unit:
                found.append((i, "max_price", int(val)))
            elif not unit and is_size:
                bare.append((i, str(int(val))))
            i = j
        # negation: "not black", "not the beige or white", "anything but red", "she hates pink",
        # "black nahi", "black ya blue mat dikhana" exclude a value and never set it
        neg = set()
        for i, tok in enumerate(toks):
            if tok in NEGATORS or (tok == "but" and i > 0 and toks[i - 1] in ("anything", "except", "all")):
                j = i + 1
                while j < n and toks[j] in ("the", "a", "an", "any", "in", "from", "by", "that", "even"):
                    j += 1
                neg.add(j)
                while j + 2 < n and toks[j + 1] in ("or", "nor", "ya", "and"):
                    j += 2
                    neg.add(j)
            if tok in ("nahi", "nahin", "mat") and i > 0 and not (i + 1 < n and toks[i + 1] in ("nahi", "nahin")) \
                    and not (i > 1 and toks[i - 1] in ("nahi", "nahin")):
                j = i - 1
                while j > 0 and toks[j] in ("bhi", "toh", "wala", "wali", "wale"):
                    j -= 1
                neg.add(j)
                while j - 2 >= 0 and toks[j - 1] in ("ya", "or", "aur"):
                    j -= 2
                    neg.add(j)
        keep = []
        spans = {}
        for pos, slot, val in found:
            spans.setdefault(pos, (slot, val))
        for pos, slot, val in found:
            if slot in ("colour", "brand", "size") and pos in neg:
                continue
            if slot == "max_price" and pos in neg:
                continue
            keep.append((pos, slot, val))
        found = sorted(keep)
        filters = {}
        for _, slot, val in found:
            filters[slot] = val
        # a bare number that is a valid size for the category ("Strydo, blue, eleven")
        if "size" not in filters and bare and filters.get("category") in self.sizes_by_cat:
            for pos, z in reversed(bare):
                if z in self.sizes_by_cat[filters["category"]]:
                    filters["size"] = z
                    break
        return filters, toks

    @staticmethod
    def _number(toks, i):
        total, cur, any_, from_digit = 0.0, 0.0, False, False
        j = i
        while j < len(toks):
            t = toks[j]
            if re.fullmatch(r"\d+(?:\.\d+)?", t):
                if any_:
                    break
                cur += float(t); any_ = True; from_digit = True
            elif t in NUM_WORDS:
                v = NUM_WORDS[t]
                if any_ and from_digit:
                    break
                if any_ and 0 < cur < 10 and v >= 20 and v % 10 == 0 and total == 0 and \
                        not (j + 1 < len(toks) and toks[j + 1] in MULT_WORDS):
                    cur = cur * 100 + v               # "seven fifty" -> 750
                elif any_ and cur and cur < 100 and (cur % 10 or v >= 10):
                    break
                else:
                    cur += v
                any_ = True
            elif t in FIXED_WORDS:
                if any_ and cur:
                    break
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


SLOTS = ("colour", "size", "brand")
CLOSERS = {"for", "please", "pls", "thanks", "thank", "if", "need", "chahiye", "milega", "hai", "kya",
           "dikhao", "na", "as", "this", "my", "the", "a", "nothing", "only", "bhai", "ke", "liye",
           "it", "you", "have", "available", "stock", "office", "gym", "wedding", "gift", "dad",
           "brother", "mom", "week", "weekend"}
CONNECTORS = {"and", "also", "in", "from", "by", "oh", "plus", "aur", "or", "with", "of", "colour",
              "color", "brand", "size", "at", "one", "more", "thing", "btw", "made", "wala", "ka", "ki"}
GATE_WORDS = CLOSERS | CONNECTORS | {"under", "below", "within", "max", "budget", "up", "not", "less",
                                     "less", "upto", "around", "rs", "uk", "make", "sure", "it's"}
HINDI_MARKERS = {"mujhe", "mere", "liye", "chahiye", "dikhao", "milega", "hai", "kya", "wala", "wali",
                 "tak", "hazaar", "saadhe", "aur", "nahi", "bhai", "ka", "ki", "ke", "number"}


def is_numeric(t):
    return (t in NUM_WORDS or t in MULT_WORDS or t in HALF_WORDS or t in FIXED_WORDS
            or re.fullmatch(r"\d+(?:\.\d+)?", t) is not None)


class Agent:
    """Slot tracker + "cheapest safe candidate" commit gate.

    Search: one counted search per category (k = whole category), as soon as the category is
    heard. Every later word only narrows that result list locally, so a request normally costs
    exactly one search.

    Commit: in this task the target is the one product matching all the shopper's filters, and
    the budget is a ceiling. So among the products that match what has been said, the target is
    always the CHEAPEST one, as long as no slot still unsaid could split them. We call that
    product the safe candidate. A budget said later can never change it (it only removes dearer
    products), and a late constraint can only change it if the candidates still disagree on
    that slot. That leaves corrections as the only risk. A candidate must therefore survive one
    more word that is not a correction cue, a filler or a half-said value before it is committed.
    """
    NO_MODEL = 0               # 1 = ignore gate_weights.json and use the fixed risk table
    HOLD = 1                   # words a safe candidate must survive before it is committed
    CUE_WINDOW = 2             # words after a correction cue during which nothing is committed
    MAX_SEARCHES = 3           # tunable cap on searches per request (stretch goal)
    K = 500                    # one search returns the whole category

    def __init__(self, tools):
        self.tools = tools
        with open(HERE / "catalogue.csv", newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        sizes = {}
        for r in rows:
            if r["size"]:
                sizes.setdefault(r["category"], set()).add(r["size"])
        self.parser = Parser(sorted({r["brand"] for r in rows}), sizes)
        self.weights = {}
        wpath = HERE / "gate_weights.json"
        if wpath.exists() and not self.NO_MODEL:
            with open(wpath, encoding="utf-8") as fh:
                self.weights = json.load(fh)["weights"]

    def start(self, request_id):
        self.words = []
        self.searches = 0
        self.pool_cat, self.pool = None, []
        self.committed = None
        self.last_cue = -10
        self.cand = None           # (product_id, slot basis, word index)
        self.prev_f, self.last_changed, self.last_changed_at = {}, "none", 0
        self.events = []

    # ---------------------------------------------------------------- helpers
    def _fetch_category(self, cat):
        if cat != self.pool_cat and self.searches < self.MAX_SEARCHES:
            self.searches += 1
            self.pool = self.tools.search("", {"category": cat}, k=self.K)
            self.pool_cat = cat

    @staticmethod
    def _matches(p, f):
        for s in SLOTS:
            if s in f and str(p[s]).lower() != str(f[s]).lower():
                return False
        return "max_price" not in f or p["price"] <= f["max_price"]

    def _safe_candidate(self, f):
        """The cheapest product matching f, if no unsaid slot could still split the field."""
        if self.pool_cat != f.get("category"):
            return None
        g = {k: v for k, v in f.items() if k != "max_price"}     # a budget never moves the cheapest
        field = sorted((p for p in self.pool if self._matches(p, g)), key=lambda p: p["price"])
        if not field:
            return None
        best = field[0]
        if "max_price" in f and best["price"] > f["max_price"]:
            return None                                          # contradiction: wait
        if len(field) > 1 and field[1]["price"] == best["price"]:
            return None                                          # tie: cannot pick by price
        for s in SLOTS:
            if s not in f and any(p[s] != best[s] for p in field):
                return None                                      # a late constraint could split it
        return best["product_id"]

    @staticmethod
    def _value_open(toks, w):
        """True while a value may still be half-said ("under one thousand" … "five hundred",
        "size" …, "um")."""
        if not toks or w in FILLERS or w in HOLD_WORDS:
            return True
        last = toks[-1]
        if not is_numeric(last):
            return False
        if last in ("hundred", "sau", "k"):
            return False
        if re.fullmatch(r"\d+", last) and int(last) >= 100:
            return False
        prev = toks[-2] if len(toks) > 1 else ""
        return not (prev in SIZE_CUES and last not in MULT_WORDS)

    def _bucket(self, f, toks, t):
        """The state a commit would be made in, for the learned risk table."""
        unsaid = sum(1 for s in SLOTS if s not in f)
        return ("price" if "max_price" in f else "noprice",
                min(unsaid, 2),
                "corrected" if self.last_cue > 0 else "clean")

    def _features(self, f, toks, t, w, t0):
        """What the commit-risk model sees at a moment when a safe candidate could be committed."""
        word = self.words[-1]
        prev = self.words[-2] if len(self.words) > 1 else ""
        unsaid = min(2, sum(1 for s in SLOTS if s not in f))
        price = int("max_price" in f)
        if w in CLOSERS:
            wclass = "closer"
        elif w in self.PRICE_OPENERS:
            wclass = "price_cue"
        elif w in CONNECTORS:
            wclass = "connector"
        elif self.last_changed_at == t:
            wclass = "value"
        else:
            wclass = "other"
        feats = ["bias", f"price={price}", f"unsaid={unsaid}", f"price*unsaid={price}{unsaid}",
                 f"corrected={int(self.last_cue > 0)}", f"wclass={wclass}",
                 f"w={w if w in GATE_WORDS else '_'}",
                 f"prevpunct={prev[-1] if prev and prev[-1] in ',.?!' else '_'}",
                 f"punct={word[-1] if word[-1] in ',.?!' else '_'}",
                 f"t={min(t // 3, 6)}", f"held={min(t - t0, 3)}",
                 f"last={self.last_changed}", f"since_value={min(t - self.last_changed_at, 4)}",
                 f"hinglish={int(any(x in HINDI_MARKERS for x in toks))}",
                 f"nslots={len(f)}"]
        if self.last_cue > 0:
            feats.append(f"cue_ago={min(t - self.last_cue, 6)}")
        return feats

    def _risk(self, feats):
        z = sum(self.weights.get(x, 0.0) for x in feats)
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))

    def _low_risk(self, f, toks, t, w=None, t0=None):
        b = self._bucket(f, toks, t)
        self.last_bucket = b
        if self.SAFE_MODE and b[0] == "noprice":
            return False           # safe mode: commit only once the budget has been stated
        if self.weights and w is not None:
            feats = self._features(f, toks, t, w, t0)
            self.last_features = feats
            if self.TRAIN:
                self.events.append((feats, self.cand[0], t))
                return False
            return self._risk(feats) < self.TAU
        return b not in self.BLOCKED

    TAU = 0.05                 # commit only if the model's P(wrong) is below this
    TRAIN = 0                  # 1 = record every commit opportunity instead of committing

    SAFE_MODE = 0              # 1 = never commit before the budget is said (fewer wrong commits)

    BLOCKED = {("noprice", 1, "corrected"), ("price", 1, "corrected"),
               ("noprice", 2, "corrected"), ("price", 2, "corrected")}

    WAIT_PRICE = 0             # 1 = hold commits while a budget phrase is under way

    PRICE_OPENERS = {"under", "below", "within", "max", "maximum", "budget", "upto", "up", "than",
                     "rs", "inr", "capped", "costing", "priced", "exceeding", "above", "over", "most",
                     "around", "tops", "less", "cheaper", "bajat", "price"}

    def _price_open(self, toks):
        """True from a budget cue until the word after its number: 'under ... thirty five hundred'."""
        tail = toks[-5:]
        for k in range(len(tail) - 1, -1, -1):
            tok = tail[k]
            if tok in self.PRICE_OPENERS:
                after = tail[k + 1:]
                nums = [x for x in after if is_number_token(x)]
                if not nums:
                    return True                       # cue said, number not yet
                # number said: still open until a non-number word follows it
                return is_number_token(after[-1])
            if not is_number_token(tok) and tok not in ("not", "more", "the", "of", "a", "to", "at"):
                if k < len(tail) - 1:
                    return False
        return False

    # ---------------------------------------------------------------- protocol
    def observe(self, word):
        self.words.append(word)
        t = len(self.words)
        w = word.lower().strip(",.!?;:")
        if w in CORRECTION_CUES:
            self.last_cue = t
        f, toks = self.parser.parse(" ".join(self.words))
        for k in ("category", "colour", "size", "brand", "max_price"):
            if f.get(k) != self.prev_f.get(k):
                self.last_changed, self.last_changed_at = k, t
        self.prev_f = f
        out = {"filters": f, "confidence": round(len(f) / 5, 2)}
        if "category" in f:
            self._fetch_category(f["category"])
        if self.committed is not None:
            return out

        settled = not self._value_open(toks, w) and t - self.last_cue > self.CUE_WINDOW
        if self.WAIT_PRICE and self._price_open(toks):
            settled = False          # a budget phrase is being said: corrections cluster right after
        pid = self._safe_candidate(f) if settled else None
        if self.cand is not None:
            cpid, basis, t0 = self.cand
            if pid is not None and pid != cpid:
                self.cand = None                             # reading changed: start again
            elif t - self.last_cue <= self.CUE_WINDOW:
                self.cand = None                             # a correction may be under way
            elif t - t0 >= self.HOLD and settled and pid == cpid and self._low_risk(f, toks, t, w, t0):
                self.committed = cpid
                out["commit"] = cpid
                out["confidence"] = 1.0
                return out
        if self.cand is None and pid is not None:
            self.cand = (pid, f, t)
            out["confidence"] = 0.9
        return out

    def finish(self):
        """The check against the full request: re-read everything and answer from it."""
        f, _ = self.parser.parse(" ".join(self.words))
        if "category" in f:
            self._fetch_category(f["category"])
            if self.pool_cat == f["category"]:
                for drop in (None, "max_price", "size", "brand", "colour"):
                    g = {k: v for k, v in f.items() if k != drop}
                    field = sorted((p for p in self.pool if self._matches(p, g)),
                                   key=lambda p: p["price"])
                    if field:
                        return field[0]["product_id"]
        # no category understood: fall back to a keyword search over everything said
        if self.searches < self.MAX_SEARCHES + 1:
            self.searches += 1
            hits = self.tools.search(" ".join(self.words), {k: v for k, v in f.items() if k != "category"}, k=1)
            if hits:
                return hits[0]["product_id"]
        return self.committed
