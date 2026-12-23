"""Checks behind the proof slides of Multi_Agent_Framework/slides/overview.tex (X58, DECISIONS DEC-190).

Theorem 2 of the PVLDB draft by enumeration, the bound over non-author places, and the Borda examples run
through the protocol code's own rule. Run from the repository root:
    timeout 300 conda run -n bft-mas python prototypes/agreement/proof_checks.py
"""
from itertools import combinations_with_replacement as cwr
from types import SimpleNamespace
from bft_mas.protocols.bft import rule

def upper(p): return sorted(p)[len(p) // 2]
def lower(p): return sorted(p)[(len(p) - 1) // 2]

P = 5  # places 1..P
print("Theorem 2 (score within correct places; unanimity -> 1), every k in [2f+1, 3f+1]:")
for f in (1, 2, 3):
    ok = True
    for k in range(2 * f + 1, 3 * f + 2):
        for j in range(0, f + 1):                      # j faulty rankings
            for corr in cwr(range(1, P + 1), k - j):
                for bad in cwr(range(1, P + 1), j):
                    s = upper(corr + bad)
                    if not (min(corr) <= s <= max(corr)): ok = False
                    if max(corr) == 1 and s != 1: ok = False
    print(f"  f={f}: {'holds' if ok else 'FAILS'}")
print("  and below the quorum (k = 2f): ", end="")
f = 2; k = 4; bad_found = any(not (min(c) <= upper(c + b) <= max(c)) for c in cwr(range(1, P + 1), k - f) for b in cwr(range(1, P + 1), f))
print("fails" if bad_found else "holds")

print("Author-free bound (one correct author, own place 1; score within non-author correct places):")
for f in (1, 2, 3):
    row = []
    for k in (2 * f + 1, 2 * f + 2, 2 * f + 3):
        res = {}
        for name, med in (("lower", lower), ("upper", upper)):
            ok = True
            for j in range(0, f + 1):
                for nonauth in cwr(range(1, P + 1), k - j - 1):
                    for bad in cwr(range(1, P + 1), j):
                        s = med(list(nonauth) + [1] + list(bad))
                        if not (min(nonauth) <= s <= max(nonauth)): ok = False
            res[name] = ok
        row.append(f"k={k}: lower {'yes' if res['lower'] else 'no'}, upper {'yes' if res['upper'] else 'no'}")
    print(f"  f={f}: " + "; ".join(row))

def bundle(orders, authors):
    """orders: rankings as lists of output names, best first; authors: output -> its authors."""
    return [{"order": [{"digest": d, "signed_by": [[a, "s"] for a in authors[d]]} for d in o]} for o in orders]

def borda(orders, cands):
    return {c: sum(o.index(c) + 1 if c in o else len(o) + 1 for o in orders) for c in cands}

def show(title, orders, authors, f):
    r = rule(SimpleNamespace(f=f), bundle(orders, authors))
    cands = sorted(r["candidates"])
    b = borda(orders, cands)
    med = {c: r["candidates"][c]["score"] for c in cands}
    print(f"{title}\n  contenders {cands}; upper median {med} -> {r['result']}; Borda {b} -> {min(b, key=b.get)}")

# The paper's n = 7 example, with own-first and one signed output per member: five correct members ranking X
# first must all have written X, so the two faulty members' Y and Z are the only other contenders.
c = [f"c{i}" for i in range(5)]
show("Paper's example, consistent with own-first (n=7, f=2):",
     [["X", "Y", "Z"]] * 5 + [["Y", "Z", "X"]] * 2, {"X": c, "Y": ["b1"], "Z": ["b2"]}, 2)
# What the stated sums (19 and 12) need: seven contenders, so five distinct correct texts, whose authors would
# rank their own first.
show("Paper's sums need seven contenders (ignores own-first):",
     [["X", "Y", "A", "B", "C", "D", "Z"]] * 5 + [["Y", "Z", "A", "B", "C", "D", "X"]] * 2,
     {"X": ["c0"], "Y": ["b1"], "Z": ["b2"], "A": ["c1"], "B": ["c2"], "C": ["c3"], "D": ["c4"]}, 2)
# A consistent n = 7 example: four correct members wrote X, the fifth wrote W; every correct ranking puts X above Y.
show("Consistent n=7 example:",
     [["X", "Y", "W", "Z"]] * 4 + [["W", "X", "Y", "Z"]] + [["Y", "Z", "W", "X"]] * 2,
     {"X": c[:4], "W": [c[4]], "Y": ["b1"], "Z": ["b2"]}, 2)
# The paper's wording holds at n = 10: seven correct members wrote X; three faulty ones wrote Y, Z, V.
c7 = [f"c{i}" for i in range(7)]
show("Paper's wording at n=10 (f=3):",
     [["X", "Y", "Z", "V"]] * 7 + [["Y", "Z", "V", "X"]] * 3, {"X": c7, "Y": ["b1"], "Z": ["b2"], "V": ["b3"]}, 3)
# Under own-first, can Borda beat an X that every correct ranking puts first, for f <= 2? All correct wrote X, so
# at most 1 + f contenders: X's sum <= (2f+1) + f(f+1), any other's >= 2(2f+1) + f.
for f in (1, 2, 3):
    print(f"  f={f}: X's Borda at most {(2*f+1) + f*(f+1)}, a rival's at least {2*(2*f+1) + f}")
# n = 7, a bundle of 2f+1 = 5 that a Byzantine primary chose: three correct members wrote X; the two left out wrote
# A and B, which the three hold and list; the faulty members wrote Y and Z.
show("n=7, bundle of five chosen by a Byzantine primary:",
     [["X", "Y", "A", "B", "Z"]] * 3 + [["Y", "Z", "A", "B", "X"]] * 2,
     {"X": c[:3], "A": [c[3]], "B": [c[4]], "Y": ["b1"], "Z": ["b2"]}, 2)
