"""Evaluate the frozen integer network without a shaping engine."""

import json
from feat import ROOT, Z, extra, cands, feats

m = json.loads((ROOT / "model/kasra.json").read_text(encoding="utf-8"))
members = m.get("members", [m])
H = sum(len(q["b"]) for q in members)
indices = [
    [dict(zip(v, co[1:])) for v, co in zip(q["voc"], q["code"])] for q in members
]


def values(f):
    hidden = []
    total = m.get("pairs", {}).get(f[0] + " " + f[2], 0)
    for q, ix in zip(members, indices):
        h = q["b"][:]
        for s, vm in enumerate(ix):
            k = vm.get(f[s] or ("∅" if s in (1, 3, 4) else ""), 0)
            h = [v + w for v, w in zip(h, q["E"][s][k])]
        for p, k in enumerate(f[-1]):
            if k:
                h = [v + w for v, w in zip(h, q["W"][p][k])]
        step = q["step"]
        part = q["c"] + sum(
            v * max(q["lo"], min(q["lv"], (2 * x + step) // (2 * step)))
            for v, x in zip(q["V"], h)
        )
        total += part // (m.get("first_divisor", 1) if not hidden else 1)
        hidden.extend(h)
    return hidden + [total]


def score(f):
    return values(f)[-1]


def kasra(t):
    """positions (in t) of heh that the network turns into a kasra"""
    keep = [i for i, c in enumerate(t) if c != Z]
    s = t.replace(Z, "")
    cs = cands(s)
    return [keep[i] for i in cs if score(extra(s, i, feats(s, i, cs))) > 0]


def fix(t):
    bad = set(kasra(t))
    return "".join("\u0650" if i in bad else c for i, c in enumerate(t))


if __name__ == "__main__":
    import sys

    for line in sys.argv[1:]:
        print(fix(line))
