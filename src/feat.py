"""Character and word features shared by the compiler and reference tests."""

from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
VETO = set(json.loads((ROOT / "model/protected.json").read_text(encoding="utf-8")))
LET = "ءآأؤئابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی"
AL = {"ي": "ی", "ى": "ی", "ك": "ک"}
HEH = "ه"
Z = "\u200c"
MARKS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0670"
WORDCH = set(LET) | set(AL)
BLOCK = WORDCH | set(MARKS) | {"ۀ", "ة"}
PUN = ' .،؛:؟!()«»"-/…'
DIG = "0123456789۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩"
VOC = LET + PUN + "0"
ID = {c: i + 1 for i, c in enumerate(VOC)}
BX, FY = 5, 5  # letters before heh / characters after "heh + space"
cid = lambda c: ID.get("0" if c in DIG else AL.get(c, c), 0)


def cands(t):
    return [
        i
        for i, c in enumerate(t)
        if c == HEH
        and i
        and t[i - 1] in WORDCH
        and (i + 1 == len(t) or t[i + 1] not in BLOCK)
        and i + 2 < len(t)
        and t[i + 1] == " "
        and t[i + 2] in WORDCH
        and word_back(t, i)[0] not in VETO
    ]


def word_fwd(t, a):
    """whole word starting at a, or '' ; returns (word,end)"""
    b = a
    while b < len(t) and t[b] in WORDCH:
        b += 1
    return ("" if b < len(t) and t[b] in BLOCK else t[a:b]), b


def word_back(t, b):
    a = b
    while a and t[a - 1] in WORDCH:
        a -= 1
    return ("" if a and t[a - 1] in BLOCK else t[a:b]), a


def feats(t, i, cs=None):
    """(stem, previous word, next word, word after next, char ids). Another candidate heh
    ends the letter window, because its number glyphs stand in the way inside the font.
    '' means there is no such word in reach, '?' that there is one but it holds signs the font cannot read."""
    cs = cands(t) if cs is None else cs
    lo = max((c for c in cs if c < i), default=-1)
    hi = min((c for c in cs if c > i), default=len(t))
    x, a = word_back(t, i)
    p = ""
    if (
        x
        and len(x) <= 9
        and a >= 2
        and t[a - 1] == " "
        and t[a - 2] in WORDCH
        and a - 2 not in cs
    ):
        p = word_back(t, a - 1)[0] or "?"
    y, e = word_fwd(t, i + 2)
    y2 = ""
    if (
        y
        and len(y) <= 9
        and e - 1 not in cs
        and e + 1 < len(t)
        and t[e] == " "
        and t[e + 1] in WORDCH
    ):
        y2 = word_fwd(t, e + 1)[0] or "?"
    back = [cid(t[i - k]) if i - k > lo else 0 for k in range(1, BX + 1)]
    fwd = [
        cid(t[i + 1 + k]) if i + 1 + k < len(t) and i + 1 + k <= hi else 0
        for k in range(1, FY + 1)
    ]
    return x, p, y, y2, back + fwd


def extra(t, i, f):
    if not f:
        return None
    p2 = ""
    if f[1] and f[1] != "?" and len(f[1]) <= 9:
        i -= t[:i].count(Z)
        t = t.replace(Z, "")
        a = i - len(f[0]) - 1 - len(f[1])
        if a >= 2 and t[a - 1] == " " and t[a - 2] in WORDCH and a - 2 not in cands(t):
            p2 = word_back(t, a - 1)[0] or "?"
    return (*f[:4], p2, f[4])
