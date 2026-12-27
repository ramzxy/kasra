"""Compile the network into Vazirmatn's OpenType rules."""

import json, argparse, time
from collections import defaultdict
from vector import vector_subtables

from feat import ROOT, VETO, LET, AL, HEH, Z, BLOCK, DIG, VOC, BX, FY, cid
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph
from fontTools.otlLib.builder import buildCoverage

ap = argparse.ArgumentParser()
ap.add_argument("--model", default=ROOT / "model/kasra.json")
ap.add_argument("--out", default=ROOT / "docs/fonts/Kasra.ttf")
ap.add_argument("--base", default=ROOT / "docs/fonts/Vazirmatn.ttf")
ap.add_argument("--name", default="Persian Kasra 9")
a = ap.parse_args()
with open(a.model, encoding="utf-8") as file:
    m = json.load(file)
members = m.get("members", [m])
assert 1 <= len(members) <= 3


def fields(q):
    return [q[k] for k in ("E", "W", "b", "V", "c", "step", "lv", "voc", "code")]


E, W, b, V, c, STEP, LV, voc, code = fields(members[0])
LO = members[0]["lo"]
assert all((q["step"], q["lo"], q["lv"]) == (STEP, LO, LV) for q in members)
assert all(len(q["E"]) == 5 and all(len(e) > 1 for e in q["E"]) for q in members)
# Reuse private alphabets across networks, sized for the widest layer.
Hmax = max(len(q["b"]) for q in members)
E = [max((q["E"][s] for q in members), key=len) for s in range(5)]
f = TTFont(a.base, recalcTimestamp=False)
[f[t] for t in f.keys() if t != "GlyphOrder"]
f["gvar"].ensureDecompiled() if "gvar" in f and hasattr(
    f["gvar"], "ensureDecompiled"
) else 0
cm = f.getBestCmap()
base = f.getGlyphOrder()[:]
G = lambda ch: cm[ord(ch)]
let = [ch for ch in LET + "".join(AL) if ord(ch) in cm]
plain = {G(ch) for ch in let}
heh = G(HEH)
sp = G(" ")
zw = G(Z)
kasra = G("\u0650")
fst, lst, onl = [
    {g: f"{g}.{s}" for g in sorted(plain)} for s in ("first", "last", "only")
]
var = lambda g: {g, fst[g], lst[g], onl[g]} if g in plain else {g}


# One private set of number glyphs per hidden unit, plus one for the output sum. Units can then share a lookup.
def bounds(q):
    e, w, b, v, c, *_ = fields(q)
    reach = [
        abs(b[j])
        + sum(max(abs(r[j]) for r in t) for t in e)
        + sum(max(abs(row[j]) for row in slot) for slot in w)
        for j in range(len(b))
    ]
    return (
        reach,
        c + sum(min(0, k * LO, k * LV) for k in v),
        c + sum(max(0, k * LO, k * LV) for k in v),
    )


limits = [bounds(q) for q in members]
divisor0 = m.get("first_divisor", 1)
assert divisor0 in (1, 2)
bonuses = {k: n * divisor0 for k, n in m.get("pairs", {}).items()}
amounts = sorted({0, *bonuses.values()})
rr, ll, uu = limits[0]
limits[0] = rr, ll + min(amounts), uu + max(amounts)
reach = [max(x[j] for x, _, _ in limits if j < len(x)) for j in range(Hmax)]
# Include values reached while adding the signed high part and the remainder.
low = sum(min(0, l) for _, l, _ in limits) - 64
high = sum(max(0, h) for _, _, h in limits) + 64
num = [{n: f"u{j}.{n}" for n in range(-r, r + 1)} for j, r in enumerate(reach)]
num.append({n: f"score.{n}" for n in range(low, high + 1)})
NU = [set(q.values()) for q in num]
NUM = set().union(*NU)
OUT = Hmax
P2 = len(E) == 5
PV = len(E[1]) > 1
S3 = tuple(range(len(E))) if PV else (0, 2, 3)
used = [
    s for s in S3 if len(E[s]) > 1
]  # 0 word before heh, 1 the word before that, 2 next word, 3 the one after
s0 = {s: f"slot{s}" for s in S3}
bucket = {(s, g): f"slot{s}.{g}" for s in (0, 2) for g in sorted(plain)}
cls = {
    (s, k): f"class{s}.{k}" for s in used for k in range(s in (0, 2), len(E[s]))
}  # class 0 is an unknown word; for slots 1 and 3 the bare slot means there is no word
zero = {s: {s0[s]} | {v for (q, _), v in bucket.items() if q == s} for s in S3}
SL = {s: zero[s] | {v for (q, _), v in cls.items() if q == s} for s in S3}
FLAG = "nextword"
FB = {g: f"{FLAG}.{g}" for g in sorted(plain)}
FK = {k: f"{FLAG}{k}" for k in range(1, len(E[3]))}
PF = "prevword"
PB = {g: f"{PF}.{g}" for g in sorted(plain)}
PK = {k: f"{PF}{k}" for k in range(1, len(E[1]))}
NCH = len(VOC)
CB = [f"char{p}" for p in range(BX + FY)]
CS = [{CB[p]} | {f"char{p}.{k}" for k in range(1, NCH + 1)} for p in range(BX + FY)]
BS, FS = CS[:BX], CS[BX:]  # copies of the nearby letters, kept beside the numbers
BAD = "heh_wrong"
PRE = {g: "pre." + g for g in sorted(plain)}
OKL = {g: "ok." + g for g in sorted(plain)}
new = [
    *[
        x
        for p in range(BX + FY)
        for x in [CB[p], *[f"char{p}.{k}" for k in range(1, NCH + 1)]]
    ],
    *PRE.values(),
    *OKL.values(),
    *fst.values(),
    *lst.values(),
    *onl.values(),
    *[g for q in num for g in q.values()],
    *s0.values(),
    *bucket.values(),
    *cls.values(),
    BAD,
    FLAG,
    *FB.values(),
    *FK.values(),
    *([PF, *PB.values(), *PK.values()] if PV else []),
]
if P2:
    far = "farword"
    far_bucket = {g: f"farword.{g}" for g in sorted(plain)}
    far_classes = {k: f"farword{k}" for k in range(1, len(E[4]))}
    relay = {k: f"relay{k}" for k in range(len(E[4]))}
    new.extend([far, *far_bucket.values(), *far_classes.values(), *relay.values()])
seed = "network_seed"
new.append(seed)
known = lambda w: all(ord(x) in cm for x in w)
gid = {g: i for i, g in enumerate(base + new)}
gs = f["GSUB"].table
LK = gs.LookupList.Lookup


def lookup(kind, subs):
    l = ot.Lookup()
    l.LookupType, l.LookupFlag, l.SubTable, l.SubTableCount = kind, 0, subs, len(subs)
    LK.append(l)
    return len(LK) - 1


def single(mp):
    s = ot.SingleSubst()
    s.mapping = dict(mp)
    return lookup(1, [s])


# A contextual rule invokes one nested lookup at exactly one glyph. Merge
# substitutions on disjoint alphabets by index, keeping the lookup list small
# enough to address with 16-bit offsets. Never merge standalone passes.
nested_tables = {}


def nested(index, mapping):
    if index not in nested_tables:
        nested_tables[index] = single({})
    lookup_id = nested_tables[index]
    table = LK[lookup_id].SubTable[0].mapping
    assert all(src not in table or table[src] == dst for src, dst in mapping.items())
    table.update(mapping)
    return lookup_id


def multiple(mp):
    k = sorted(mp, key=gid.get)
    subs = []
    for i in range(0, len(k), 1150):
        s = ot.MultipleSubst()
        s.mapping = {g: mp[g] for g in k[i : i + 1150]}
        subs.append(s)
    return lookup(2, subs)


_c = {}


def cov(x):
    k = frozenset(x)
    if k not in _c:
        _c[k] = buildCoverage(k, gid)
    return _c[k]


def recs(act):
    o = []
    for i, l in act:
        r = ot.SubstLookupRecord()
        r.SequenceIndex, r.LookupListIndex = i, l
        o.append(r)
    return o


def rule(back, inp, ahead, act):
    s = ot.ChainContextSubst()
    s.Format = 3
    s.BacktrackCoverage, s.InputCoverage, s.LookAheadCoverage = (
        [cov(x) for x in back],
        [cov(inp)],
        [cov(x) for x in ahead],
    )
    s.BacktrackGlyphCount, s.InputGlyphCount, s.LookAheadGlyphCount = (
        len(back),
        1,
        len(ahead),
    )
    s.SubstLookupRecord = recs([(0, act)] if act is not None else [])
    s.SubstCount = len(s.SubstLookupRecord)
    return s


def exact(rules, chunk=1500):
    """rules: (backtrack nearest first, input glyphs, lookahead, [(index,lookup)]), grouped by first input glyph"""
    by = defaultdict(list)
    for r in rules:
        by[r[1][0]].append(r)
    keys = sorted(by, key=gid.get)
    subs = []
    cur = []
    n = 0

    def flush():
        nonlocal cur, n
        if not cur:
            return
        s = ot.ChainContextSubst()
        s.Format = 1
        s.Coverage = cov([k for k, _ in cur])
        s.ChainSubRuleSet = []
        for k, rs in cur:
            q = ot.ChainSubRuleSet()
            q.ChainSubRule = []
            for B, I, A, act in rs:
                x = ot.ChainSubRule()
                x.Backtrack, x.Input, x.LookAhead = list(B), list(I[1:]), list(A)
                x.BacktrackGlyphCount, x.InputGlyphCount, x.LookAheadGlyphCount = (
                    len(B),
                    len(I),
                    len(A),
                )
                x.SubstLookupRecord = recs(act)
                x.SubstCount = len(act)
                q.ChainSubRule.append(x)
            q.ChainSubRuleCount = len(q.ChainSubRule)
            s.ChainSubRuleSet.append(q)
        s.ChainSubRuleSetCount = len(s.ChainSubRuleSet)
        subs.append(s)
        cur = []
        n = 0

    for k in keys:
        rs = by[k]
        for i in range(0, len(rs), chunk):
            p = rs[i : i + chunk]
            if n + len(p) > chunk or (cur and cur[-1][0] == k):
                flush()
            cur.append((k, p))
            n += len(p)
    flush()
    return lookup(6, subs)


def classes(inp, back, ahead, rules):
    """one class-based table. inp/back/ahead: lists of glyph sets (class 1, 2, ...); rules: (input class, backtrack classes nearest first, lookahead classes, lookup)"""
    s = ot.ChainContextSubst()
    s.Format = 2
    s.Coverage = cov(set().union(*inp))
    for nm, sets in (
        ("BacktrackClassDef", back),
        ("InputClassDef", inp),
        ("LookAheadClassDef", ahead),
    ):
        d = {}
        for i, q in enumerate(sets):
            for g in q:
                assert g not in d, (nm, g)
                d[g] = i + 1
        c = getattr(ot, nm)()
        c.classDefs = d
        setattr(s, nm, c)
    by = defaultdict(list)
    for r in rules:
        by[r[0]].append(r)
    s.ChainSubClassSet = []
    for k in range(len(inp) + 1):
        if k not in by:
            s.ChainSubClassSet.append(None)
            continue
        q = ot.ChainSubClassSet()
        q.ChainSubClassRule = []
        for _, B, A, act in by[k]:
            x = ot.ChainSubClassRule()
            x.Backtrack, x.Input, x.LookAhead = list(B), [], list(A)
            x.BacktrackGlyphCount, x.InputGlyphCount, x.LookAheadGlyphCount = (
                len(B),
                1,
                len(A),
            )
            x.SubstLookupRecord = recs([(0, act)])
            x.SubstCount = 1
            q.ChainSubClassRule.append(x)
        q.ChainSubClassRuleCount = len(q.ChainSubClassRule)
        s.ChainSubClassSet.append(q)
    s.ChainSubClassSetCount = len(s.ChainSubClassSet)
    return s


stage_index = -1


def temporary(name):
    name = f"{stage_index}.{name}"
    assert name not in gid
    gid[name] = len(gid)
    new.append(name)
    return name


def transfer(src, dst, groups, paths, sets, forward=False):
    """First find the distance and group block, then resolve only that block.
    Keep the real text in backtrack/lookahead so ZWNJ stays transparent."""

    def stage(inputs, sets, rules):
        if forward:
            sub = classes(
                inputs, [], sets, [(i, [], path, action) for i, path, action in rules]
            )
        else:
            sub = classes(
                inputs, sets, [], [(i, path, [], action) for i, path, action in rules]
            )
        net.append(lookup(6, [sub]))

    keys = list(groups)
    chunks = [keys[i : i + 48] for i in range(0, len(keys), 48)]
    coarse = [set().union(*(groups[k] for k in part)) for part in chunks]
    tags = []
    first = []
    second = []
    ids = {k: len(sets) + 1 + i for i, k in enumerate(keys)}
    moves = defaultdict(dict)
    for path in paths:
        for i, part in enumerate(chunks):
            tag = temporary(f"{src}.route{len(tags)}")
            tags.append({tag})
            first.append(
                (
                    1,
                    path + [len(sets) + 1 + i],
                    nested(("route", stage_index, len(tags)), {src: tag}),
                )
            )
            for k in part:
                moves[k][tag] = dst[k]
                second.append((len(tags), path + [ids[k]], k))
    stage([{src}], sets + coarse, first)
    actions = {k: nested(k, mp) for k, mp in moves.items()}
    # A class set contains at most one block. Split to fit GSUB's 16-bit offsets.
    for begin_at in range(0, len(tags), 32):
        part = tags[begin_at : begin_at + 32]
        stage(
            part,
            sets + [groups[k] for k in keys],
            [
                (i - begin_at, path, actions[k])
                for i, path, k in second
                if begin_at < i <= begin_at + len(part)
            ],
        )


ch = defaultdict(set)
MIRROR = dict(
    zip("()«»", ")(»«")
)  # right-to-left shaping swaps these before the font sees them
for x in list(VOC) + list(AL) + list(DIG):
    if ord(x) in cm:
        ch[cid(x)] |= var(G(MIRROR.get(x, x)))
ALLV = {v for g in plain for v in var(g)}
ANY = (set(base) - {zw}) | ALLV
block = {v for x in BLOCK if ord(x) in cm for v in var(G(x))}


def marked(w, g=None):
    g = [G(x) for x in w]
    return [onl[g[0]]] if len(g) == 1 else [fst[g[0]]] + g[1:-1] + [lst[g[-1]]]


net = []
# ---------- the network ----------
net.append(
    lookup(6, [rule([block], plain, [], None), rule([], plain, [], single(fst))])
)
tolast = single({**lst, **{fst[g]: onl[g] for g in plain}})
net.append(
    lookup(
        6,
        [
            rule([], plain | set(fst.values()), [block], None),
            rule([], plain | set(fst.values()), [], tolast),
        ],
    )
)
start = multiple(
    {
        lst[heh]: [lst[heh]]
        + ([s0[1]] if PV else [])
        + ([s0[4]] if P2 else [])
        + [s0[0]]
        + CB
        + [s0[3], s0[2], seed]
    }
)
inner = {v for g in plain for v in (g, fst[g])}
begin = {v for g in plain for v in (fst[g], onl[g])}
# Known real words skip the network. Mark the letter before heh, look back over the word from there
# (looking back also passes over half-spaces, matching inside a sequence does not).
net.append(lookup(6, [rule([], plain, [{lst[heh]}, {sp}, begin], single(PRE))]))


def pairs(markers, words, prefix=(), forward=False):
    """Refine the one-letter index with the adjacent letter, then verify
    the complete word. Unmatched pairs fall back to their original marker."""
    index = {}
    reverse = {}
    by_letter = defaultdict(dict)
    for w in words:
        if len(w) < 2:
            continue
        edge, second = map(G, w[:2] if forward else w[-1:-3:-1])
        if (edge, second) in index:
            continue
        tag = temporary(f"{markers[edge]}.pair.{second}")
        index[edge, second] = tag
        by_letter[second][markers[edge]] = tag
        reverse[tag] = markers[edge]
    subs = []
    for g, mp in by_letter.items():
        path = [*prefix, {g, lst[g] if forward else fst[g]}]
        subs.append(
            rule([] if forward else path, set(mp), path if forward else [], single(mp))
        )
    net.append(lookup(6, subs))
    return index, reverse


protected = [w for w in sorted(VETO) if len(w) > 1 and known(w)]
pre_index, restore = pairs(PRE, protected)
okl = single({tag: OKL[g] for (g, _), tag in pre_index.items()})
net.append(
    exact(
        [
            (
                [G(x) for x in w[-2:0:-1]] + [fst[G(w[0])]],
                [pre_index[G(w[-1]), G(w[-2])]],
                [],
                [(0, okl)],
            )
            for w in protected
        ]
    )
)
net.append(single(restore))
net.append(lookup(6, [rule([set(PRE.values())], {lst[heh]}, [{sp}, begin], start)]))
net.append(single({**{v: k for k, v in PRE.items()}, **{v: k for k, v in OKL.items()}}))
NB = [{lst[heh]}]
S1 = ([SL[4]] if P2 else []) + (
    [SL[1]] if PV else []
)  # what stands between the first slot and heh
adders = {}
carry_slots = []
carry = {}
for stage_index, member in enumerate(members):
    E, W, b, V, c, STEP, LV, voc, code = fields(member)
    H = len(b)
    none = {s: code[s][1 + voc[s].index("∅")] for s in (1, 3, 4)}
    # Share class actions across independent stages. Every reused mapping is identical.
    phrases = bonuses if stage_index == 0 else {}
    bonus_slots = []
    net.append(
        lookup(
            6,
            [
                rule(
                    S1 + [NB[0], {g, fst[g]}],
                    {s0[0]},
                    [],
                    single({s0[0]: bucket[0, g]}),
                )
                for g in sorted(plain)
            ],
        )
    )
    net.append(
        lookup(
            6,
            [
                rule(
                    [],
                    {s0[2]},
                    [{seed}, {sp}, {fst[g], onl[g]}],
                    single({s0[2]: bucket[2, g]}),
                )
                for g in sorted(plain)
            ],
        )
    )
    for s in used:
        if s == 4:
            continue  # populated along with slot 1
        if s in (0, 2):
            words = [(w, k) for w, k in zip(voc[s], code[s][1:]) if k and known(w)]
            prefix = S1 + NB + [plain] if s == 0 else [{seed}, {sp}, set(fst.values())]
            markers = {g: bucket[s, g] for g in plain}
            extra = [phrase.split()[0] for phrase in phrases] if s == 0 else []
            index, restore = pairs(
                markers, [w for w, k in words] + extra, prefix, s == 2
            )
            if s == 0 and phrases:
                # The slot in the middle of the private character buffer is free
                # until character copying starts. Tag it with an exact pair match.
                middle = CB[BX - 1]
                tags = {n: temporary(f"pair_tag{n}") for n in amounts if n}
                acts = {n: single({middle: tag}) for n, tag in tags.items()}
                rules = []
                for phrase, n in phrases.items():
                    x, y = phrase.split()
                    assert len(x) >= 2 and known(x + y) and n
                    g = list(map(G, x))
                    back = [s0[4], s0[1], lst[heh]] + g[:0:-1] + [fst[g[0]]]
                    tag = index[g[-1], g[-2]]
                    ahead = [s0[3], bucket[2, G(y[0])], seed, sp] + marked(y)
                    rules.append((back, [tag, *CB], ahead, [(BX, acts[n])]))
                net.append(exact(rules, chunk=550))
            matches = []
            actions = defaultdict(dict)
            for w, k in words:
                g = [G(x) for x in w]
                if s == 0:
                    back = (
                        ([s0[4]] if P2 else [])
                        + ([s0[1]] if PV else [])
                        + [lst[heh]]
                        + g[:0:-1]
                        + [fst[g[0]]]
                    )
                    ahead = []
                    g.reverse()
                else:
                    back = []
                    ahead = [seed, sp] + marked(w)
                tag = index[g[0], g[1]] if len(g) > 1 else markers[g[0]]
                matches.append((back, tag, ahead, k))
                actions[k][tag] = cls[s, k]
            put = {k: nested(k, mp) for k, mp in actions.items()}
            net.append(
                exact(
                    [
                        (back, [tag], ahead, [(0, put[k])])
                        for back, tag, ahead, k in matches
                    ]
                )
            )
            net.append(single(restore))
            continue
        if s == 1:
            # The word before X is a variable distance back: mark the space after it, classify, copy to the slot.
            MX = 9
            fst_a, end_a = set(fst.values()), set(lst.values()) | set(onl.values())
            net.append(
                lookup(
                    6,
                    [
                        rule(
                            [end_a],
                            {sp},
                            [fst_a] + [plain] * (n - 1) + [NB[0], SL[1]],
                            multiple({sp: [PF, sp]}),
                        )
                        for n in range(1, MX + 1)
                    ],
                )
            )
            if P2:
                # Transfer the second previous word in two hops. PF is immediately
                # after the previous word. Temporarily reuse it as the relay.
                def word_run(n):
                    if n == 1:
                        return [set(onl.values())]
                    return [fst_a] + [plain] * (n - 2) + [set(lst.values())]

                net.append(
                    lookup(
                        6,
                        [
                            rule(
                                [end_a],
                                {sp},
                                word_run(n) + [{PF}],
                                multiple({sp: [far, sp]}),
                            )
                            for n in range(1, MX + 1)
                        ],
                    )
                )
                net.append(
                    lookup(
                        6,
                        [
                            rule(
                                [{lst[g], onl[g]}],
                                {far},
                                [],
                                single({far: far_bucket[g]}),
                            )
                            for g in sorted(plain)
                        ],
                    )
                )
                put_far = {
                    k: nested(k, {far_bucket[g]: v for g in plain})
                    for k, v in far_classes.items()
                }
                net.append(
                    exact(
                        [
                            (
                                marked(w)[::-1],
                                [far_bucket[G(w[-1])]],
                                [],
                                [(0, put_far[k])],
                            )
                            for w, k in zip(voc[4], code[4][1:])
                            if k and w != "∅" and known(w)
                        ]
                    )
                )
                groups = {
                    0: set(far_bucket.values()),
                    **{k: {v} for k, v in far_classes.items()},
                }
                transfer(
                    PF,
                    relay,
                    groups,
                    [[1, 5]] + [[2] + [3] * (n - 2) + [4, 5] for n in range(2, MX + 1)],
                    [set(onl.values()), set(lst.values()), plain, fst_a, {sp}],
                )
                net.append(
                    multiple(
                        {
                            g: []
                            for g in [far, *far_bucket.values(), *far_classes.values()]
                        }
                    )
                )
                transfer(
                    s0[4],
                    {k: cls[4, k] for k in relay},
                    {k: {v} for k, v in relay.items()},
                    [[1, 2] + [3] * (n - 1) + [4, 5] for n in range(1, MX + 1)],
                    [SL[1], NB[0], plain, fst_a, {sp}],
                )
                net.append(single({v: PF for v in relay.values()}))
            net.append(
                lookup(
                    6,
                    [
                        rule([{lst[g], onl[g]}], {PF}, [], single({PF: PB[g]}))
                        for g in sorted(plain)
                    ],
                )
            )
            pp = {k: nested(k, {PB[g]: PK[k] for g in plain}) for k in PK}
            net.append(
                exact(
                    [
                        (marked(w)[::-1], [PB[G(w[-1])]], [], [(0, pp[k])])
                        for w, k in zip(voc[1], code[1][1:])
                        if k and w != "∅" and known(w)
                    ]
                )
            )
            pm = {0: set(PB.values()), **{k: {g} for k, g in PK.items()}}
            transfer(
                s0[1],
                {k: cls[1, k] for k in pm},
                pm,
                [[1] + [2] * (n - 1) + [3, 4] for n in range(1, MX + 1)],
                [NB[0], plain, fst_a, {sp}],
            )
            net.append(multiple({g: [] for g in [PF, *PB.values(), *PK.values()]}))
            continue
        assert s == 3
        # The word after next is a variable distance away. Put a temporary marker in front of it,
        # classify the word there, then copy the class back to the slot beside the numbers.
        MAXY = 9
        mid = plain
        run_ = lambda n: (
            [onl_all] if n == 1 else [fst_all] + [mid] * (n - 2) + [lst_all]
        )
        fst_all, lst_all, onl_all = (
            set(fst.values()),
            set(lst.values()),
            set(onl.values()),
        )
        net.append(
            lookup(
                6,
                [
                    rule(
                        run_(n)[::-1] + [{sp}, {seed}, SL[2]],
                        {sp},
                        [begin],
                        multiple({sp: [sp, FLAG]}),
                    )
                    for n in range(1, MAXY + 1)
                ],
            )
        )
        net.append(
            lookup(
                6,
                [
                    rule([], {FLAG}, [{fst[g], onl[g]}], single({FLAG: FB[g]}))
                    for g in sorted(plain)
                ],
            )
        )
        pk = {k: nested(k, {FB[g]: FK[k] for g in plain}) for k in FK}
        net.append(
            exact(
                [
                    ([], [FB[G(w[0])]], marked(w), [(0, pk[k])])
                    for w, k in zip(voc[3], code[3][1:])
                    if k and w != "∅" and known(w)
                ]
            )
        )
        fm = {0: set(FB.values()), **{k: {g} for k, g in FK.items()}}
        transfer(
            s0[3],
            {k: cls[3, k] for k in fm},
            fm,
            [
                [1, 7, 2] + ([3] if n == 1 else [4] + [5] * (n - 2) + [6]) + [2]
                for n in range(1, MAXY + 1)
            ],
            [SL[2], {sp}, onl_all, fst_all, mid, lst_all, {seed}],
            forward=True,
        )
        net.append(multiple({g: [] for g in [FLAG, *FB.values(), *FK.values()]}))

    def add(j, w):
        if (j, w) not in adders:
            q = num[j]
            adders[j, w] = single({q[n]: q[n + w] for n in q if n + w in q})
        return adders[j, w]

    if phrases:
        bonus = {n: temporary(f"phrase{n}") for n in amounts}
        bonus_slots = [set(bonus.values())]
        net.append(
            multiple(
                {tags.get(n, middle): [middle, token] for n, token in bonus.items()}
            )
        )

    for p in range(BX + FY):  # copy the letters around heh into their slots
        subs = []
        for k, g in ch.items():
            if k and any(W[p][k]):
                y = nested(("char", k), {CB[p]: f"char{p}.{k}"})
                subs.append(
                    rule(
                        BS[:p][::-1] + [SL[0]] + S1 + [NB[0]] + [ANY] * p + [g],
                        {CB[p]},
                        [],
                        y,
                    )
                    if p < BX
                    else rule(
                        [],
                        {CB[p]},
                        FS[p - BX + 1 :]
                        + [SL[3], SL[2], {seed}, {sp}]
                        + [ANY] * (p - BX)
                        + [g],
                        y,
                    )
                )
        if subs:
            net.append(lookup(6, subs))
    # Keep a running output sum while streaming the hidden units in banks.
    # The shared 15 feature slots stay in place, followed by the current bank,
    # its optional successor seed, then the output. Only private glyphs move.
    layout = S1[::-1] + [SL[0], *BS, *bonus_slots, *carry_slots, *FS, SL[3], SL[2]]
    bank_width = H if H <= 48 else 32
    assert len(layout) + bank_width <= 64
    current = seed
    for begin_at in range(0, H, bank_width):
        end_at = min(begin_at + bank_width, H)
        size = end_at - begin_at
        biases = [num[j][b[j]] for j in range(begin_at, end_at)]
        if end_at < H:
            successor = temporary(f"bank{end_at}")
            biases.append(successor)
        if not begin_at:
            biases.append(num[OUT][c])
        net.append(multiple({current: biases}))
        if end_at < H:
            current = successor

        def vector(slot, groups, rows):
            gap = len(layout) - 1 - layout.index(slot)
            sliced = {k: row[begin_at:end_at] for k, row in rows.items()}
            tabs = vector_subtables(
                groups, sliced, gap, size, lambda j, w: add(begin_at + j, w), cov, recs
            )
            if tabs:
                net.append(lookup(5, tabs))

        for s in used:
            groups = {
                k: (zero[s] if s in (0, 2) else {cls[s, 0]})
                if k == 0
                else {cls[s, k]} | ({s0[s]} if none.get(s) == k else set())
                for k in range(len(E[s]))
            }
            vector(SL[s], groups, dict(enumerate(E[s])))
        for p in range(BX + FY):
            vector(
                CS[p],
                {k: {f"char{p}.{k}"} for k in range(1, NCH + 1)},
                {k: W[p][k] for k in range(1, NCH + 1)},
            )
        for j in range(begin_at, end_at):
            level = defaultdict(set)
            for n, g in num[j].items():
                level[max(LO, min(LV, (2 * n + STEP) // (2 * STEP)))].add(g)
            rows = {k: [V[j] * k] for k in level}
            gap = end_at - 1 - j + int(end_at < H)
            tabs = vector_subtables(
                level, rows, gap, 1, lambda _, w: add(OUT, w), cov, recs
            )
            if tabs:
                net.append(lookup(5, tabs))
        # Drop only the finished bank. The next expansion reuses its space.
        net.append(multiple({g: [] for glyphs in NU[begin_at:end_at] for g in glyphs}))

    if phrases:
        groups = {n: {g} for n, g in bonus.items()}
        gap = len(layout) - 1 - layout.index(bonus_slots[0])
        tabs = vector_subtables(
            groups,
            {k: [k] for k in groups},
            gap,
            1,
            lambda _, w: add(OUT, w),
            cov,
            recs,
        )
        net.append(lookup(5, tabs))
    if stage_index:
        # Split the first margin into signed quotient and nonnegative remainder.
        # Apply both to the new output before deciding. Private digits have
        # their own alphabet and sit between the two independent letter windows.
        for divisor in (64, 1):
            groups = defaultdict(set)
            for n, g in carry.items():
                groups[n // 64 * 64 if divisor == 64 else n % 64].add(g)
            gap = len(layout) - 1 - layout.index(carry_slots[0])
            tabs = vector_subtables(
                groups,
                {k: [k] for k in groups},
                gap,
                1,
                lambda _, w: add(OUT, w),
                cov,
                recs,
            )
            net.append(lookup(5, tabs))
    if stage_index + 1 < len(members):
        # Reset feature slots while retaining each candidate's own signed sum.
        net.append(multiple({g: [] for slot in layout for g in slot}))
        first_low = sum(l for _, l, u in limits[: stage_index + 1])
        first_high = sum(u for _, l, u in limits[: stage_index + 1])
        # The first expert may have half weight. Assign both adjacent
        # input scores the same carry glyph instead of rounding its weights.
        den = divisor0 if stage_index == 0 else 1
        carry = {
            n: temporary(f"carry.{n}")
            for n in range(first_low // den, first_high // den + 1)
        }
        carry_slots = [set(carry.values())]
        net.append(
            multiple(
                {
                    num[OUT][n]: [
                        s0[1],
                        s0[4],
                        s0[0],
                        *CB[:BX],
                        carry[n // den],
                        *CB[BX:],
                        s0[3],
                        s0[2],
                        seed,
                    ]
                    for n in range(first_low, first_high + 1)
                }
            )
        )
net.append(
    lookup(
        6,
        [
            rule(
                [],
                {lst[heh]},
                layout + [{g for n, g in num[OUT].items() if n > 0}],
                single({lst[heh]: BAD}),
            )
        ],
    )
)
net.append(multiple({g: [] for g in NU[OUT] | set().union(*layout)}))
unmark = {
    **{v: k for k, v in fst.items()},
    **{v: k for k, v in lst.items()},
    **{v: k for k, v in onl.items()},
}
net.append(single(unmark))
n_net = len(net)
# ---------- after letters are joined: the letter before a dropped heh takes its end shape ----------
feat = {
    r.FeatureTag: r.Feature.LookupListIndex
    for r in gs.FeatureList.FeatureRecord
    if r.FeatureTag in ("init", "medi", "fina")
}
form = {
    t: {
        k: v
        for i in ix
        for s in LK[i].SubTable
        for k, v in getattr(s, "ExtSubTable", s).mapping.items()
    }
    for t, ix in feat.items()
}
FO = {
    t: sorted(q.items(), key=lambda x: x[0] in plain) for t, q in form.items()
}  # letters can share a joined shape: Persian ones win
free = {v: k for k, v in FO["init"]}
free.update({v: form["fina"][k] for k, v in FO["medi"] if k in form["fina"]})
after = [lookup(6, [rule([], set(free), [{BAD}], single(free))]), single({BAD: kasra})]
assert net == sorted(net)
for g in new:
    f["glyf"].glyphs[g] = Glyph()
    f["hmtx"].metrics[g] = (0, 0)
f["glyf"].glyphOrder = base + new
f.setGlyphOrder(base + new)
if "gvar" in f:
    for g in new:
        f["gvar"].variations[g] = []
    if "HVAR" in f:
        # Preserve the source font's advance deltas, including fractional widths.
        metrics = f["HVAR"].table.AdvWidthMap.mapping
        metrics.update(dict.fromkeys(new, metrics[".notdef"]))
arab = next(r.Script for r in gs.ScriptList.ScriptRecord if r.ScriptTag == "arab")
done = set()
for ls in [arab.DefaultLangSys] + [x.LangSys for x in arab.LangSysRecord]:
    for i in ls.FeatureIndex:
        r = gs.FeatureList.FeatureRecord[i]
        q = {"ccmp": net, "rlig": after}.get(r.FeatureTag)
        if q and i not in done:
            done.add(i)
            r.Feature.LookupListIndex += q
            r.Feature.LookupCount = len(r.Feature.LookupListIndex)
assert len(done) == 2
gs.LookupList.LookupCount = len(LK)
for n in f["name"].names:
    if n.nameID in (1, 3, 4, 6, 16):
        n.string = (
            a.name.replace(" ", "") + "-Regular" if n.nameID in (3, 6) else a.name
        )
f["OS/2"].usMaxContext = 64
f["post"].formatType = 3.0  # glyph names are only useful while building
print("packing", len(LK), "lookups", flush=True)
t0 = time.time()
f.save(a.out)
print(
    "saved",
    round(time.time() - t0),
    "s",
    "lookups",
    len(LK),
    "network",
    n_net,
    "number glyphs",
    len(NUM),
    "new glyphs",
    len(new),
    flush=True,
)
