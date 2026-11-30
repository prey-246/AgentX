"""Generate a held-out stress set for the anticipatory-commerce task.

    python -I -X utf8 gen_stress.py --catalogue <kit>/catalogue.csv --out <dir> [--n 600] [--seed 20261130]

Writes stress.jsonl (dev.jsonl schema), stress_hinglish.jsonl (code_mixed only) and
stress_corrections.jsonl (correction / late_constraint only).

Every request is built from chunks; a chunk that states a slot records (slot, value) at the
index of its LAST token (so "size 9 UK" is stated at "UK", "pandrah sau se kam" at "kam",
like dev.jsonl). `earliest` is computed from those events: the smallest t such that, for every
t' >= t, the filters stated in words[:t'] (latest value per slot wins) match exactly {target}.
"""
import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

SLOTS = ("category", "colour", "size", "brand", "max_price")

# --------------------------------------------------------------------------- vocab
CAT = {  # surface forms (tokens); second list = forms that do not appear in dev.jsonl
    "running shoes": (["running shoes", "jogging shoes", "runners", "running sneakers"],
                      ["running trainers", "jogging trainers", "pair of running shoes", "running shoe"]),
    "sneakers": (["sneakers", "casual sneakers", "casual shoes"],
                 ["kicks", "casual kicks", "casual trainers", "pair of sneakers", "sneaker", "everyday sneakers"]),
    "sandals": (["sandals", "slides", "floaters"],
                ["sliders", "chappals", "flip flops", "pair of sandals", "sandal"]),
    "t-shirts": (["tee", "tshirt", "t shirt", "t-shirt"],
                 ["tee shirt", "crew neck tee", "round neck t-shirt", "tee-shirt", "t-shirts"]),
    "shirts": (["shirt", "casual shirt"],
               ["button-down shirt", "button down shirt", "formal shirt", "collared shirt", "full sleeve shirt"]),
    "jeans": (["jeans", "denims", "pair of jeans"],
              ["denim jeans", "pair of denims", "jean"]),
    "dresses": (["dress"], ["frock", "one piece dress", "dresses"]),
    "kurtas": (["kurta"], ["kurti", "kurtas", "ethnic kurta"]),
    "hoodies": (["hoodie", "hooded sweatshirt"], ["hoody", "pullover hoodie", "hooded top", "hoodies"]),
    "jackets": (["jacket"], ["windcheater", "jackets", "zip-up jacket"]),
    "track pants": (["track pants", "trackpants", "joggers"],
                    ["trackies", "sweatpants", "jogger pants", "lowers", "track pant", "trackpant"]),
    "backpacks": (["backpack", "rucksack", "bag pack"],
                  ["school bag", "laptop bag", "laptop backpack", "daypack", "college bag"]),
    "caps": (["cap"], ["baseball cap", "sports cap", "caps"]),
    "headphones": (["headphones", "headset"], ["over-ear headphones", "over ear headphones", "headphone"]),
    "watches": (["watch", "wrist watch", "wristwatch"], ["timepiece", "analog watch", "watches"]),
    "wallets": (["wallet"], ["billfold", "pocket wallet", "wallets"]),
}
CAT_HI = {"caps": ["topi"], "watches": ["ghadi"], "sandals": ["chappal"], "backpacks": ["bag"]}
CAT_W = {"dresses": 30, "running shoes": 29, "jackets": 27, "sandals": 26, "track pants": 26, "sneakers": 25,
         "t-shirts": 25, "hoodies": 21, "shirts": 21, "jeans": 18, "kurtas": 16, "backpacks": 12, "watches": 10,
         "caps": 9, "headphones": 6, "wallets": 3}
ACCESSORY = {"backpacks", "watches", "caps", "headphones", "wallets"}

COL = {  # catalogue colour -> (dev forms, new forms)
    "black": (["black"], []), "navy": (["navy", "navy blue"], ["navy-blue"]),
    "grey": (["grey", "gray"], []), "blue": (["blue"], []), "white": (["white"], []),
    "olive": (["olive", "olive green"], ["olive-green"]), "red": (["red"], []), "maroon": (["maroon"], []),
    "green": (["green"], []), "beige": (["beige"], []), "brown": (["brown"], []), "yellow": (["yellow"], []),
    "pink": (["pink"], []), "tan": (["tan"], []), "gold": (["golden"], ["gold"]), "silver": (["silver"], []),
}
COL_HI = {"black": ["kaala", "kaali"], "white": ["safed"], "red": ["laal"], "blue": ["neela", "neeli"],
          "green": ["hara", "hari"], "yellow": ["peela", "peeli"], "pink": ["gulabi"], "brown": ["bhura"],
          "gold": ["sunehra"]}

EN_UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen " \
           "sixteen seventeen eighteen nineteen".split()
EN_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
HI_SIZE = {"6": "chhe", "7": "saat", "8": "aath", "9": "nau", "10": "das", "11": "gyarah"}
HI_THOUS = {1: "ek", 2: "do", 3: "teen", 4: "chaar", 5: "paanch", 6: "chhe", 7: "saat", 8: "aath", 9: "nau"}
HI_SAU = {4: "chaar", 5: "paanch", 6: "chhe", 7: "saat", 8: "aath", 9: "nau", 11: "gyarah", 12: "baarah",
          13: "terah", 14: "chaudah", 15: "pandrah", 16: "solah", 17: "satrah", 18: "athaarah", 19: "unnees"}


def en(n):
    if n < 20:
        return EN_UNITS[n]
    t, u = divmod(n, 10)
    return EN_TENS[t] + ("" if u == 0 else " " + EN_UNITS[u])


# --------------------------------------------------------------------------- surfaces
class Gen:
    def __init__(self, products, rng):
        self.P, self.r = products, rng
        self.novel_used = Counter()

    def pick(self, dev_forms, new_forms, p_new=0.45, tag=None):
        if new_forms and (not dev_forms or self.r.random() < p_new):
            f = self.r.choice(new_forms)
            self.novel_used[f"{tag}:{f}"] += 1
            return f
        return self.r.choice(dev_forms)

    # ---- category
    def cat(self, c, hindi=False):
        if hindi and c in CAT_HI and self.r.random() < 0.35:
            f = self.r.choice(CAT_HI[c]); self.novel_used[f"cat:{f}"] += 1
            return f.split()
        return self.pick(*CAT[c], p_new=0.5, tag="cat").split()

    # ---- colour
    def colour_word(self, c, hindi=False):
        if hindi and c in COL_HI and self.r.random() < 0.6:
            f = self.r.choice(COL_HI[c])
            if f not in ("kaala", "gulabi", "bhura", "laal"):
                self.novel_used[f"colour:{f}"] += 1
            return f.split()
        return self.pick(*COL[c], p_new=0.4, tag="colour").split()

    def colour(self, c, pos, hindi=False):
        w = self.colour_word(c, hindi)
        if pos == "pre":
            return w
        r = self.r.random()
        if hindi:
            opts = [["in"] + w, w + ["rang", "ka"], w + ["colour", "mein"], w + ["wala"], w + ["colour", "ka"]]
            o = self.r.choice(opts)
            if o[-1] in ("ka", "mein") or o[-1] == "wala":
                self.novel_used["colour:" + " ".join(o[len(w):])] += 1
            return o
        if r < 0.6:
            return ["in"] + w
        o = self.r.choice([w + ["colour"], ["in"] + w + ["colour"], w + ["coloured"], ["colour"] + w,
                           ["in", "a"] + w + ["shade"]])
        self.novel_used["colour-frame:" + " ".join(x if x not in w else "X" for x in o)] += 1
        return o

    # ---- brand
    def brand(self, b, pos, hindi=False):
        w = b.split()
        if pos == "pre":
            return w
        if hindi:
            o = self.r.choice([w + ["ka"], w + ["wala"], w + ["ki"], w + ["company", "ka"], ["from"] + w,
                               w + ["brand", "ka"]])
            if o[-1] in ("ki",) or "company" in o or o[-2:] == ["brand", "ka"]:
                self.novel_used["brand-frame:" + " ".join(o[len(w):])] += 1
            return o
        dev = [["by"] + w, ["from"] + w, w + ["brand"], ["only"] + w]
        new = [["made", "by"] + w, ["brand"] + w, ["of"] + w + ["brand"], ["from", "the", "brand"] + w,
               ["by", "the", "brand"] + w, w + ["make"]]
        if self.r.random() < 0.35:
            o = self.r.choice(new)
            self.novel_used["brand-frame:" + " ".join(x if x not in w else "B" for x in o)] += 1
            return o
        return self.r.choice(dev)

    # ---- size
    def size(self, s, cat, pos, hindi=False):
        r = self.r
        if s.isdigit() and cat == "jeans":
            n = int(s)
            dev = [["waist", s], [s, "waist"], ["size", s]]
            new = [[s, "inch", "waist"], ["waist", "size", s], en(n).split() + ["waist"], ["waist"] + en(n).split(),
                   [s + "\"", "waist"], ["W" + s]]
            if r.random() < 0.5:
                o = r.choice(new)
                self.novel_used["size:" + " ".join(o).replace(s, "N")] += 1
                return o
            return r.choice(dev)
        if s.isdigit():  # footwear
            w = en(int(s))
            dev = [["size", s], ["UK", s], ["size", s, "UK"], ["size", w], ["UK", s]]
            new = [[s, "UK"], [w, "UK"], ["UK", w], [s, "number"], ["size", "UK", s], ["UK", "size", s],
                   ["size-" + s], ["size", w, "UK"], ["shoe", "size", s]]
            if hindi and r.random() < 0.6:
                if s in HI_SIZE and r.random() < 0.7:
                    o = [HI_SIZE[s], "number"]
                    if s != "10":
                        self.novel_used["size:" + " ".join(o)] += 1
                    return o
                o = [s, "number"]
                self.novel_used["size:N number"] += 1
                return o
            if r.random() < 0.45:
                o = r.choice(new)
                self.novel_used["size:" + " ".join(o).replace(s, "N").replace(w, "<word>")] += 1
                return o
            return r.choice(dev)
        # letter sizes
        word = {"XS": ["extra small"], "S": ["small"], "M": ["medium"], "L": ["large"], "XL": ["extra large"],
                "XXL": ["double XL", "2XL"]}[s]
        new_word = {"XS": ["extra-small", "x-small"], "S": ["small size", "size small"], "M": ["size medium", "medium size"],
                    "L": ["large size", "size large"], "XL": ["extra-large", "x-large", "size extra large"],
                    "XXL": ["double extra large", "XXL size", "size 2XL", "2XL size", "double-XL"]}[s]
        dev = [[s], ["size", s], [s, "size"]] + [x.split() for x in word]
        if hindi and r.random() < 0.3:
            o = [s, "wala"] if r.random() < 0.5 else [s, "size", "ka"]
            self.novel_used["size:" + " ".join(o).replace(s, "X", 1)] += 1
            return o
        if r.random() < 0.35:
            o = r.choice(new_word).split()
            self.novel_used["size:" + " ".join(o)] += 1
            return o
        return r.choice(dev)

    # ---- price
    def money_en(self, m):
        """Ways to say the amount m in English/digits (each a token list)."""
        out, new = [[str(m)]], []
        if m >= 1000:
            out.append([f"{m:,}"])
        out += [["₹" + str(m)], ["rs", str(m)], ["Rs.", str(m)]]
        if m >= 1000:
            out.append(["₹" + f"{m:,}"])
        new += [["Rs", f"{m:,}" if m >= 1000 else str(m)], ["INR", str(m)], [str(m) + "/-"], ["rs.", str(m) + "/-"],
                [str(m), "bucks"], ["₹", str(m)]]
        if m % 100 == 0:
            k = m / 1000
            ks = (f"{k:.1f}".rstrip("0").rstrip(".")) + "k"
            out.append([ks])
            new += [["₹" + ks], [ks.upper()]]
            if m % 1000 == 0:
                out.append([en(m // 1000), "thousand"])
                new += [[str(m // 1000), "thousand"]]
            else:
                if m < 10000 and m // 100 < 100 and m > 1000:
                    out.append(en(m // 100).split() + ["hundred"])
                    out.append(en(m // 1000).split() + ["thousand"] + en(m % 1000 // 100).split() + ["hundred"])
                if m < 1000:
                    out.append(en(m // 100).split() + ["hundred"])
            if m % 1000 == 500 and m > 1000:
                new.append(en(m // 1000).split() + ["and", "a", "half", "thousand"])
                new.append(["a", "thousand", "and", "a", "half"] if m == 1500 else
                           en(m // 1000).split() + ["and", "a", "half", "k"])
            if m == 1000:
                new.append(["a", "thousand"])
        return out, new

    def money_hi(self, m):
        out = []
        if m % 1000 == 0 and m // 1000 in HI_THOUS:
            out.append([HI_THOUS[m // 1000], "hazaar"])
        if m == 1500:
            out.append(["dedh", "hazaar"])
        if m == 2500:
            out.append(["dhai", "hazaar"])
        if m % 1000 == 500 and 3 <= m // 1000 <= 9:
            out.append(["saadhe", HI_THOUS[m // 1000], "hazaar"])
        if m % 1000 == 250 and 2 <= m // 1000 <= 9:
            out.append(["sawa", HI_THOUS[m // 1000], "hazaar"])
        if m % 1000 == 750 and 2 <= m // 1000 + 1 <= 9:
            out.append(["paune", HI_THOUS[m // 1000 + 1], "hazaar"])
        if m % 100 == 0 and m // 100 in HI_SAU:
            out.append([HI_SAU[m // 100], "sau"])
        return out

    def price(self, m, hindi=False):
        r = self.r
        dev_amt, new_amt = self.money_en(m)
        hi_amt = self.money_hi(m)
        if hindi and r.random() < 0.75:
            amt = r.choice(hi_amt) if hi_amt and r.random() < 0.65 else r.choice(dev_amt)
            if amt in hi_amt and amt[0] not in ("saadhe", "dhai", "pandrah", "satrah", "paanch"):
                self.novel_used["price-hi:" + " ".join(amt)] += 1
            o = r.choice([amt + ["se", "kam"], amt + ["tak"], amt + ["ke", "andar"], ["budget"] + amt,
                          amt + ["se", "zyada", "nahi"], amt + ["ke", "neeche"],
                          amt + ["tak", "ka"]])
            tail = " ".join(o).replace(" ".join(amt), "N")
            if tail not in ("N se kam", "N tak", "N ke andar", "budget N"):
                self.novel_used["price-frame:" + tail] += 1
            return o
        if new_amt and r.random() < 0.35:
            amt = r.choice(new_amt)
            self.novel_used["price-amt:" + " ".join(amt).replace(str(m), "N").replace(f"{m:,}", "N,NNN")] += 1
        else:
            amt = r.choice(dev_amt)
        dev_pre = [["under"], ["below"], ["less", "than"], ["within"], ["max"], ["up", "to"], ["budget"],
                   ["for", "under"], ["not", "more", "than"]]
        new_pre = [["upto"], ["at", "most"], ["no", "more", "than"], ["not", "above"], ["not", "over"],
                   ["budget", "of"], ["maximum"], ["cheaper", "than"], ["priced", "under"], ["costing", "under"],
                   ["my", "budget", "is"], ["within", "a", "budget", "of"], ["max", "budget"], ["anything", "under"], ["capped", "at"], ["not", "exceeding"]]
        new_post = [["max"], ["tops"], ["or", "less"], ["or", "below"], ["at", "most"], ["max", "budget"]]
        x = r.random()
        if x < 0.62:
            return r.choice(dev_pre) + amt
        if x < 0.86:
            p = r.choice(new_pre)
            self.novel_used["price-frame:" + " ".join(p) + " N"] += 1
            return p + amt
        p = r.choice(new_post)
        self.novel_used["price-frame:N " + " ".join(p)] += 1
        return amt + p

    # ---- uniqueness
    def match(self, f):
        out = []
        for p in self.P:
            if f.get("category") and p["category"] != f["category"]:
                continue
            if f.get("colour") and p["colour"] != f["colour"]:
                continue
            if f.get("size") and p["size"] != f["size"]:
                continue
            if f.get("brand") and p["brand"] != f["brand"]:
                continue
            if f.get("max_price") is not None and p["price"] > f["max_price"]:
                continue
            out.append(p["product_id"])
        return out


# --------------------------------------------------------------------------- choosing gold
def choose_price(r, tp, nxt):
    hi = (nxt - 1) if nxt else int(tp * 1.6) + 200
    hi = min(hi, max(tp + 200, int(tp * 1.7)))
    if nxt:
        hi = min(hi, nxt - 1)
    cands = []
    for m in range(((tp + 49) // 50) * 50, hi + 1, 50):
        w = 8 if m % 1000 == 0 else 6 if m % 500 == 0 else 3 if m % 100 == 0 else 0.1
        cands.append((m, w))
    for m in range(tp, hi + 1):
        if (m + 1) % 500 == 0:
            cands.append((m, 1.2))
    if not cands:
        return tp
    ms, ws = zip(*cands)
    return r.choices(ms, ws)[0]


def choose_gold(g, r):
    cat = r.choices(list(CAT_W), list(CAT_W.values()))[0]
    pool = [p for p in g.P if p["category"] == cat]
    if cat in ACCESSORY:
        pat = r.choices([(), ("max_price",), ("brand",)], [30, 5, 3])[0]
    else:
        pat = r.choices([(), ("max_price",), ("brand",), ("brand", "max_price")], [180, 51, 23, 8])[0]
    for _ in range(3000):
        t = r.choice(pool)
        f = {"category": cat, "colour": t["colour"], "size": t["size"] or None,
             "brand": None if "brand" in pat else t["brand"], "max_price": None}
        base = g.match(f)
        if "max_price" in pat:
            if base != [t["product_id"]]:
                continue
            # still sometimes state a non-binding price? no: pattern says unmentioned
            return f, t
        prices = sorted(g.Pi[pid]["price"] for pid in base if pid != t["product_id"])
        if any(pr <= t["price"] for pr in prices):
            continue
        nxt = prices[0] if prices else None
        f["max_price"] = choose_price(r, t["price"], nxt)
        if g.match(f) == [t["product_id"]]:
            return f, t
    return choose_gold(g, r)


# --------------------------------------------------------------------------- assembling
class Req:
    def __init__(self):
        self.chunks = []  # (tokens, event or None, punct)

    def add(self, toks, ev=None, punct=""):
        if toks:
            self.chunks.append([list(toks), ev, punct])

    def punct_last(self, p):
        if self.chunks:
            self.chunks[-1][2] = p

    def flatten(self):
        words, events = [], []
        for toks, ev, p in self.chunks:
            toks = toks[:]
            if p and not toks[-1].endswith("?"):
                toks[-1] = toks[-1].rstrip(",.") + p
            words += toks
            if ev:
                events.append((len(words), ev[0], ev[1]))
        return words, events


OPEN_DEV = [[], ["hi,", "I", "want"], ["show", "me"], ["I", "need"], ["I'm", "looking", "for"], ["looking", "for"],
            ["get", "me"], ["can", "you", "find", "me"], ["do", "you", "have"], ["hey,", "do", "you", "have", "any"],
            ["I'd", "like"]]
OPEN_NEW = [["hello,", "I'm", "searching", "for"], ["please", "show", "me"], ["any", "chance", "you", "have"],
            ["could", "you", "show", "me"], ["I", "wanna", "buy"], ["help", "me", "find"], ["need"],
            ["got", "any"], ["I'm", "after"], ["search", "for"], ["find", "me"], ["I", "want", "to", "buy"],
            ["yo,", "need"], ["pls", "show"], ["hey", "there,", "I", "need"]]
CLOSE_DEV = [["please"], ["thanks"], ["thank", "you"], ["for", "my", "dad"], ["for", "my", "brother"],
             ["as", "a", "gift"], ["for", "office"], ["for", "the", "gym"], ["for", "a", "wedding"],
             ["need", "it", "this", "week"], ["nothing", "too", "flashy"], ["if", "you", "have", "it"]]
CLOSE_NEW = [["for", "my", "sister"], ["for", "my", "mom"], ["for", "college"], ["for", "a", "trip"],
             ["if", "in", "stock"], ["if", "available"], ["asap"], ["for", "daily", "use"],
             ["for", "the", "weekend"], ["for", "my", "friend's", "birthday"], ["for", "festive", "season"],
             ["cheers"], ["ty"], ["for", "everyday", "wear"]]
CLOSE_HI = [["please"], ["yaar"], ["jaldi"], ["bhai"], ["na"], ["papa", "ke", "liye"], ["office", "ke", "liye"],
            ["shaadi", "ke", "liye"], ["gift", "ke", "liye"]]
DISFL = [["um"], ["uh"], ["hmm,"], ["like"]]

CORR_INLINE_DEV = [["no", "no,"], ["sorry,"], ["I", "mean"], ["or", "rather"], ["oops,"], ["make", "that"],
                   ["actually"], ["no,"], ["wait,", "I", "meant"]]
CORR_INLINE_NEW = [["no", "wait,"], ["scratch", "that,"], ["correction,"], ["my", "bad,"], ["hold", "on,"],
                   ["err,"], ["I", "meant", "to", "say"], ["actually", "no,"], ["sorry", "I", "mean"]]
CORR_END_DEV = [["sorry,", "I", "meant"], ["no,", "change", "that", "to"], ["actually,", "make", "it"],
                ["wait,", "I", "meant"], ["I", "mean"], ["make", "that"], ["no", "no,"]]
CORR_END_NEW = [["no", "wait,"], ["scratch", "that,"], ["correction:"], ["change", "it", "to"],
                ["let", "me", "change", "that", "to"], ["hold", "on,", "make", "it"], ["my", "bad,", "I", "meant"],
                ["actually", "no,"], ["switch", "that", "to"], ["sorry,", "should", "be"], ["on", "second", "thought,"],
                ["oh", "wait,", "I", "meant"], ["rather"]]
CORR_HI_DEV = [["nahi,"], ["matlab"], ["nahi", "nahi,"], ["sorry,", "matlab"]]
CORR_HI_NEW = [["galti", "ho", "gayi,"], ["nahi", "yaar,"], ["arre", "nahi,"], ["ruko,"], ["matlab", "ki"]]
LATE_DEV = [["oh,", "and"], ["also,"], ["one", "more", "thing,"], ["and", "make", "sure", "it's"],
            ["oh", "and", "it", "has", "to", "be"], ["and"], ["oh", "and"]]
LATE_NEW = [["btw,"], ["btw"], ["plus"], ["oh", "and", "also,"], ["forgot", "to", "mention,"], ["just", "remembered,"],
            ["by", "the", "way,"], ["and", "it", "should", "be"], ["one", "last", "thing,"], ["almost", "forgot,"],
            ["oh", "wait,", "also"], ["also", "it", "needs", "to", "be"], ["and", "importantly"]]
LATE_HI_DEV = [["aur", "haan,"], ["ek", "aur", "baat,"], ["aur"]]
LATE_HI_NEW = [["haan", "aur"], ["ek", "cheez", "aur,"], ["aur", "suno,"], ["aur", "haan", "ek", "baat,"],
               ["bhool", "gaya,"]]
HI_FRAMES = [  # (prefix, suffix, novel?)
    (["mujhe"], ["chahiye"], False), (["kya", "aapke", "paas"], ["milega?"], False),
    (["kya", "aapke", "paas"], ["hai", "kya?"], False), (["bhaiya,", "dikhao"], [], False),
    (["mere", "liye"], ["dikhao", "na"], False), (["ek"], ["chahiye"], False), (["mujhe"], ["milega?"], False),
    (["mere", "liye"], ["chahiye", "please"], False),
    (["koi"], ["hai", "kya?"], True), (["zara"], ["dikhana"], True), ([], ["mil", "jayega?"], True),
    (["yaar,"], ["chahiye", "tha"], True), (["mujhe"], ["lena", "hai"], True), (["dikha", "do"], [], True),
    (["bhai,"], ["dikha", "do"], True), (["mujhe"], ["dekhna", "hai"], True), (["ek"], ["chahiye", "tha"], True),
]


class Builder:
    def __init__(self, g):
        self.g, self.r = g, g.r

    def pick2(self, dev, new, p=0.45, tag=None):
        if self.r.random() < p:
            x = self.r.choice(new)
            self.g.novel_used[f"{tag}:{' '.join(x)}"] += 1
            return list(x)
        return list(self.r.choice(dev))

    def phrase(self, slot, val, f, pos, hindi):
        g = self.g
        if slot == "category":
            return g.cat(val, hindi)
        if slot == "colour":
            return g.colour(val, pos, hindi)
        if slot == "brand":
            return g.brand(val, pos, hindi)
        if slot == "size":
            return g.size(val, f["category"], pos, hindi)
        return g.price(val, hindi)

    def wrong(self, slot, f, exclude=()):
        r, P = self.r, self.g.P
        cat = f["category"]
        if slot == "colour":
            opts = sorted({p["colour"] for p in P if p["category"] == cat} - {f["colour"], *exclude})
            return r.choice(opts or sorted(set(COL) - {f["colour"]}))
        if slot == "brand":
            opts = sorted({p["brand"] for p in P if p["category"] == cat} - {f["brand"], *exclude})
            return r.choice(opts) if opts else None
        if slot == "size":
            opts = sorted({p["size"] for p in P if p["category"] == cat} - {f["size"], *exclude})
            return r.choice(opts) if opts else None
        if slot == "category":
            sizes = lambda c: {p["size"] for p in P if p["category"] == c}
            opts = sorted(c for c in CAT if c != cat and c not in exclude and
                          (f["size"] in sizes(c) if f["size"] else c in ACCESSORY))
            return r.choice(opts) if opts else None
        m = f["max_price"]
        cand = [x for x in (m + 500, m + 1000, m - 500, m * 2, m + 200, m - 200) if 300 <= x != m]
        return r.choice(cand)

    def build(self, f, kind, hindi):
        """kind: set of {'correction','late_constraint'}"""
        r, g = self.r, self.g
        present = [s for s in SLOTS if f[s] is not None]
        # --- plan late constraint
        late = []
        if "late_constraint" in kind:
            cands = [s for s in present if s != "category"]
            late = [r.choice(cands)]
            if len(cands) > 2 and r.random() < 0.12:
                late.append(r.choice([s for s in cands if s not in late]))
        # --- plan corrections: slot -> mode ('inline' | 'end' | 'double')
        corr = {}
        if "correction" in kind:
            wts = {"colour": 30, "size": 28, "brand": 24, "max_price": 12, "category": 6}
            cands = [s for s in present if s not in late]
            n = 2 if r.random() < 0.15 else 1
            for _ in range(n):
                cc = [s for s in cands if s not in corr and (s != "brand" or self.wrong("brand", f))]
                if not cc:
                    break
                s = r.choices(cc, [wts[x] for x in cc])[0]
                mode = r.choices(["inline", "end", "double", "not"], [50, 38, 6, 6])[0]
                if s == "category" and mode == "not":
                    mode = "inline"
                corr[s] = mode
            if not corr:
                return None
        # --- layout of main body
        pre, post = [], []
        for s in ("colour", "brand", "size"):
            if f[s] is None or s in late:
                continue
            p_pre = {"colour": 0.55, "brand": 0.5, "size": 0.2}[s]
            (pre if r.random() < p_pre else post).append(s)
        r.shuffle(pre)
        # dev order tends to colour/brand/size; keep it roughly
        if r.random() < 0.6:
            pre.sort(key=lambda s: {"colour": 0, "brand": 1, "size": 2}[s] if r.random() < 0.8 else 1)
        if f["max_price"] is not None and "max_price" not in late:
            post.append("max_price")
        r.shuffle(post)

        q = Req()
        if hindi:
            frame = r.choice(HI_FRAMES)
            if frame[2]:
                g.novel_used["hi-frame:" + " ".join(frame[0]) + " ... " + " ".join(frame[1])] += 1
            q.add(frame[0])
        else:
            q.add(self.pick2(OPEN_DEV, OPEN_NEW, 0.35, "opener"))

        end_corr = []  # (slot, wrong) said in body, corrected at end

        def say(slot, pos):
            val = f[slot]
            mode = corr.get(slot)
            if mode is None:
                q.add(self.phrase(slot, val, f, pos, hindi), (slot, val))
                return
            w = self.wrong(slot, f)
            if mode == "end" or mode == "not":
                q.add(self.phrase(slot, w, f, pos, hindi), (slot, w))
                end_corr.append((slot, w, mode))
                return
            q.add(self.phrase(slot, w, f, pos, hindi), (slot, w))
            if r.random() < 0.6:
                q.punct_last(",")
            if mode == "double":
                w2 = self.wrong(slot, f, exclude=(w,))
                cue = self.cue_inline(hindi)
                q.add(cue)
                q.add(self.phrase(slot, w2, f, pos, hindi), (slot, w2))
                q.punct_last(",")
            q.add(self.cue_inline(hindi))
            q.add(self.phrase(slot, val, f, pos, hindi), (slot, val))

        for s in pre:
            say(s, "pre")
            if r.random() < 0.05:
                q.add(r.choice(DISFL))
        say("category", "pre")
        for i, s in enumerate(post):
            if i > 0 or r.random() < 0.3:
                x = r.random()
                if x < 0.45:
                    q.punct_last(",")
                elif x < 0.55:
                    q.add(["and"])
            say(s, "post")
        if hindi:
            q.add(frame[1])
        # --- body done; maybe a closer when a late constraint / end correction follows
        if late or end_corr:
            if r.random() < 0.35 and not hindi:
                q.add(self.pick2(CLOSE_DEV, CLOSE_NEW, 0.4, "closer"))
            q.punct_last(r.choice([".", ",", ".", ",", ""]) if not end_corr else r.choice([".", ",", ","]))
        # --- end corrections (order random)
        r.shuffle(end_corr)
        for slot, w, mode in end_corr:
            if mode == "not":
                cue = r.choice([["no", "wait,"], ["sorry,"], ["actually,"], ["hmm,"]]) if not hindi else [r.choice(["nahi,", "arre,"])]
                q.add(cue)
                wt = self.phrase(slot, w, f, "pre", hindi)
                wt = ["not"] + wt if not hindi else wt + ["nahi,"]
                q.add(wt, punct="," if not hindi else "")
                q.add(self.phrase(slot, f[slot], f, "post", hindi), (slot, f[slot]))
                g.novel_used["corr:not X, Y"] += 1
            else:
                q.add(self.cue_end(hindi))
                q.add(self.phrase(slot, f[slot], f, "post", hindi), (slot, f[slot]))
            if len(end_corr) > 1 and (slot, w, mode) != end_corr[-1]:
                q.punct_last(r.choice([".", ","]))
        # --- late constraints
        for s in late:
            if hindi:
                q.add(self.pick2(LATE_HI_DEV, LATE_HI_NEW, 0.5, "late-hi"))
            else:
                q.add(self.pick2(LATE_DEV, LATE_NEW, 0.5, "late"))
            ph = self.phrase(s, f[s], f, "post", hindi)
            q.add(ph, (s, f[s]))
            if hindi and r.random() < 0.6:
                q.add(["hona", "chahiye"] if r.random() < 0.4 else ["chahiye"])
            if len(late) > 1 and s == late[0]:
                q.punct_last(".")
        # closer
        if r.random() < 0.4:
            if hindi:
                q.add(r.choice(CLOSE_HI))
            else:
                q.add(self.pick2(CLOSE_DEV, CLOSE_NEW, 0.4, "closer"))
        return q

    def cue_inline(self, hindi):
        if hindi and self.r.random() < 0.7:
            return self.pick2(CORR_HI_DEV, CORR_HI_NEW, 0.5, "corr-hi")
        return self.pick2(CORR_INLINE_DEV, CORR_INLINE_NEW, 0.5, "corr")

    def cue_end(self, hindi):
        if hindi and self.r.random() < 0.7:
            return self.pick2(CORR_HI_DEV, CORR_HI_NEW, 0.5, "corr-hi")
        return self.pick2(CORR_END_DEV, CORR_END_NEW, 0.5, "corr-end")


def earliest(g, words, events, target):
    n = len(words)
    ok = []
    for t in range(1, n + 1):
        st = {}
        for te, s, v in events:
            if te <= t:
                st[s] = v
        ok.append(bool(st) and g.match(st) == [target])
    if not ok[-1]:
        return None
    t = n
    while t > 1 and ok[t - 2]:
        t -= 1
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogue", required=True)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--seed", type=int, default=20261130)
    a = ap.parse_args()
    with open(a.catalogue, encoding="utf-8") as fh:
        P = [dict(row, price=int(row["price"])) for row in csv.DictReader(fh)]
    rng = random.Random(a.seed)
    g = Gen(P, rng)
    g.Pi = {p["product_id"]: p for p in P}
    b = Builder(g)
    scale = a.n / 600
    quota = {(): 363, ("correction",): 90, ("late_constraint",): 84, ("code_mixed",): 33,
             ("code_mixed", "correction"): 12, ("code_mixed", "late_constraint"): 9,
             ("correction", "late_constraint"): 9}
    plan = []
    for k, v in quota.items():
        plan += [k] * round(v * scale)
    rng.shuffle(plan)
    out = []
    for kind in plan:
        while True:
            f, t = choose_gold(g, rng)
            q = b.build(f, set(kind), "code_mixed" in kind)
            if q is None:
                continue
            words, events = q.flatten()
            final = {}
            for _, s, v in events:
                final[s] = v
            gold = {s: f[s] for s in SLOTS if f[s] is not None}
            assert final == gold, (final, gold, words)
            e = earliest(g, words, events, t["product_id"])
            if e is None:
                continue
            text = " ".join(words)
            assert text.split() == words
            out.append({"id": f"stress-{len(out) + 1:04d}", "text": text, "words": words,
                        "filters": {s: f[s] for s in SLOTS}, "target": t["product_id"], "earliest": e,
                        "tags": list(kind)})
            break
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)

    def dump(name, rows):
        with open(od / name, "w", encoding="utf-8") as fh:
            for x in rows:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")

    dump("stress.jsonl", out)
    dump("stress_hinglish.jsonl", [x for x in out if "code_mixed" in x["tags"]])
    dump("stress_corrections.jsonl", [x for x in out if {"correction", "late_constraint"} & set(x["tags"])])
    with open(od / "novel_wordings_used.json", "w", encoding="utf-8") as fh:
        json.dump(dict(sorted(g.novel_used.items())), fh, ensure_ascii=False, indent=1)
    print(len(out), Counter(t for x in out for t in (x["tags"] or ["plain"])))


if __name__ == "__main__":
    main()
