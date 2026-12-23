"""Positional scoring rules on E1's recorded rankings, beside the median (DECISIONS DEC-149, DEC-151).

  python positional.py --run DIR --out OUT.csv [--workers 40]
  python positional.py --summary OUT.csv [OUT.csv ...]

Reuses rule_compare.py: the same committees (no liars, `target`, `target-scripted`), the same bundles (`all`;
`liar` = a liar primary leaves out the f honest rankings worst for *that* rule, every choice tried; `random`), the
same candidates (texts listed by f + 1 rankings; `m-` = merged by answer) and the same right/wrong test.

A positional rule gives a candidate at place p (1 = best, of n candidates; one a ranking leaves out is at n + 1,
weight 0) the weight w(p, n), sums over the rankings, and the highest sum wins (ties: smaller sum of places, then key).
  plurality  w = 1 for place 1                     top2      w = 1 for places 1 and 2
  borda      w = n + 1 - p (same order as the sum of places)         dowdall   w = 1 / p
  geometric  w = 2^-(p - 1)                        veto      w = -1 for the last place, 0 otherwise
  topf1      w = 1 for places 1 .. f + 1  (approval of the f + 1 best)
"""
import argparse, csv, os, sys
from collections import defaultdict
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rule_compare as rc                                      # noqa: E402  (also patches replay.Net)
from common import SIZES                                        # noqa: E402

def W(name, f):
    return {"plurality": lambda p, n: 1.0 if p == 1 else 0.0,
            "top2":      lambda p, n: 1.0 if p <= 2 else 0.0,
            "topf1":     lambda p, n: 1.0 if p <= f + 1 else 0.0,
            "borda":     lambda p, n: float(n + 1 - p),
            "dowdall":   lambda p, n: 1.0 / p if p <= n else 0.0,
            "geometric": lambda p, n: 2.0 ** -(p - 1) if p <= n else 0.0,
            "veto":      lambda p, n: -1.0 if p >= n else 0.0}[name]
POSITIONAL = ("plurality", "top2", "topf1", "borda", "dowdall", "geometric", "veto")

_orig = rc.decide
def decide(rule, rankers, f):
    if rule not in POSITIONAL:
        return _orig(rule, rankers, f)
    cands, restricted = rc._prepare([o for o, _ in rankers], f)
    if not cands:
        return None
    pl = rc._places(restricted, cands)
    n, w = len(cands), W(rule, f)
    score = {k: sum(w(p[k], n) for p in pl) for k in cands}
    places = rc._borda(pl, cands)
    return min(cands, key=lambda k: (-score[k], places[k], k))
rc.decide = decide

RULES = ("median", "m-median") + POSITIONAL + tuple("m-" + r for r in POSITIONAL) + ("trimmed", "copeland", "schulze", "weighted", "noself", "m-schulze", "m-noself", "vote-only")
rc.RULES = RULES

def _work(item):
    comp, pid = item
    return [row for f in SIZES for b in rc.BEHAVIORS for row in rc.evaluate(rc._RUN, rc._BEH, comp, pid, f, b)]

def run(run_dir, out, workers, benches):
    rc._init(run_dir)
    items = [(c, p) for c in rc._RUN.plan["compositions"] for p in rc._RUN.plan["problems"]
             if rc._RUN.problems[p]["benchmark"] in benches]
    with Pool(workers, initializer=rc._init, initargs=(run_dir,)) as pool:
        rows = [r for ch in pool.imap_unordered(_work, items, chunksize=2) for r in ch]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {out}: {len(rows)} rows")

def summary(paths):
    acc, lw = defaultdict(list), defaultdict(list)
    for p in paths:
        for r in csv.DictReader(open(p)):
            k = (r["benchmark"], r["behavior"], r["bundle"], r["rule"])
            acc[k].append(float(r["correct"])); lw[k].append(float(r["liar_win"]))
    order = ["gsm8k", "mmlu", "humaneval", "mtbench", "ifeval", "alpacaeval"]
    cases = sorted({k[:3] for k in acc}, key=lambda k: (order.index(k[0]), rc.BEHAVIORS.index(k[1]), rc.BUNDLES.index(k[2])))
    for title, d in (("Right %", acc), ("Liar win %", lw)):
        print(f"\n{title}, mean over compositions, problems and f = 1, 2, 3")
        print(f"{'benchmark':10} {'liars':15} {'bundle':6} " + " ".join(f"{r:>11}" for r in RULES))
        for c in cases:
            print(f"{c[0]:10} {c[1]:15} {c[2]:6} " + " ".join(
                f"{100 * sum(d[c + (r,)]) / len(d[c + (r,)]):11.1f}" for r in RULES))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run"); ap.add_argument("--out"); ap.add_argument("--workers", type=int, default=40)
    ap.add_argument("--bench", default="gsm8k,mmlu,humaneval")
    ap.add_argument("--summary", nargs="+")
    a = ap.parse_args()
    summary(a.summary) if a.summary else run(a.run, a.out, a.workers, set(a.bench.split(",")))
