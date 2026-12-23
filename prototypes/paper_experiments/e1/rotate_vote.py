"""DEC-151: run the BFT protocol 3f + 1 times, each member primary once, then vote over the 3f + 1 decisions.

  python rotate_vote.py --run DIR --out OUT.csv [--bench a,b] [--workers 40]


Per committee (rule_compare's committees, texts and rankings) and rule:
- honest primary (2f + 1 runs): leaves out f honest rankings at random, independently per run;
- liar primary (f runs): any bundle of every liar's ranking and f + 1 honest ones;
    fixed    every liar run decides the rule's worst single bundle (rule_compare's `liar`);
    adaptive the liars see the honest runs' decisions and all decide the one achievable key (or abstain) that most
             harms the final vote (a liar's text winning first, then any wrong winner);
- final vote over identical decision keys:
    majority  more than half of the 3f + 1 runs, else no decision (not right);
    plurality the most votes; a tie goes against the right answer (a liar's key first, then a wrong one).
Exact: the honest runs' decisions are i.i.d. over the C(2f + 1, f) bundles, so the vote's outcome is summed over
the multinomial counts.
"""
import argparse, csv, itertools, math, os, sys
from collections import Counter, defaultdict
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import positional                                              # noqa: E402  (patches rc.decide with the positional rules)
rc = positional.rc
from common import SIZES, text_digest                          # noqa: E402

RULES = ("median", "trimmed", "weighted", "noself", "plurality", "borda", "dowdall", "veto", "vote-only")
METHODS = ("maj-fixed", "maj-adaptive", "plu-fixed", "plu-adaptive")


def compositions(n, m):
    """Every vector of m non-negative counts summing to n."""
    if m == 1:
        yield (n,); return
    for i in range(n + 1):
        for rest in compositions(n - i, m - 1):
            yield (i,) + rest


def evaluate(run, behaviors, comp, pid, f, behavior):
    got = rc.committee(run, comp, pid, f, behavior)
    if got is None:
        return []
    texts, orders, lying = got
    p = run.problems[pid]
    dig = {s: text_digest(t) for s, t in texts.items()}
    ok = {d: bool((run.verdicts.get((pid, d)) or {}).get("correct")) for d in set(dig.values())}

    def answer(d):
        if p["benchmark"] == "humaneval":
            b = behaviors.get((pid, d))
            return ("b:" + b["sig"]) if b and b.get("loaded") else "t:" + d
        e = (run.verdicts.get((pid, d)) or {}).get("extracted")
        return ("a:" + str(e)) if e is not None else "t:" + d

    ans = {d: answer(d) for d in ok}
    group_ok = {}
    for a in set(ans.values()):
        members = [ok[dig[s]] for s in texts if ans[dig[s]] == a]
        group_ok[a] = 2 * sum(members) > len(members)
    liar_d = {dig[s] for s in lying}
    liar_a = {ans[d] for d in liar_d}
    seats = [s for s in sorted(texts) if orders.get(s)]
    honest = [s for s in seats if s not in lying]
    n = 3 * f + 1
    combos = list(itertools.combinations(honest, min(f, len(honest))))
    rows = []
    for rule in RULES:
        merged = rule.startswith("m-") or rule.startswith("vote")

        def key(kept):
            if merged:
                rankers = [(list(dict.fromkeys(ans[d] for d in orders[s])), ans[dig[s]]) for s in kept]
            else:
                rankers = [(orders[s], dig[s]) for s in kept]
            return rc.winner(rule, rankers, f)

        def judge(w):                                   # (right, liar win)
            if w is None:
                return 0, 0
            right = group_ok.get(w, False) if merged else ok.get(w, False)
            liar = (w in liar_a and not right) if merged else (w in liar_d)
            return int(right), int(liar)

        keys = [key([s for s in seats if s not in omit]) for omit in combos]
        reach = set(keys) | {None}                      # what a liar primary can decide (or it abstains)
        fixed = min(keys, key=lambda w: (-judge(w)[1], judge(w)[0]))
        dist = Counter(keys)
        support = list(dist)
        probs = [dist[k] / len(keys) for k in support]
        n_h = n - f                                     # honest-primary runs: 2f + 1

        def final(votes, majority):
            votes = {k: c for k, c in votes.items() if k is not None and c > 0}
            if not votes:
                return 0, 0
            top = max(votes.values())
            if majority:
                if 2 * top <= n:
                    return 0, 0
                return judge(next(k for k, c in votes.items() if c == top))
            tied = [k for k, c in votes.items() if c == top]
            return min((judge(k) for k in tied), key=lambda x: (-x[1], x[0]))

        acc = {m: [0.0, 0.0] for m in METHODS}
        for counts in compositions(n_h, len(support)):
            pr = math.factorial(n_h)
            for c, q in zip(counts, probs):
                pr *= q ** c / math.factorial(c)
            if pr == 0:
                continue
            base = Counter({k: c for k, c in zip(support, counts) if c})
            for majority, tag in ((True, "maj"), (False, "plu")):
                v = Counter(base); v[fixed] += f
                out = {"fixed": final(v, majority)}
                options = []
                for k in reach:
                    v = Counter(base); v[k] += f
                    options.append(final(v, majority))
                out["adaptive"] = min(options, key=lambda x: (-x[1], x[0]))
                for adv, (r, l) in out.items():
                    acc[f"{tag}-{adv}"][0] += pr * r
                    acc[f"{tag}-{adv}"][1] += pr * l
        for m in METHODS:
            rows.append(dict(comp=comp, pid=pid, benchmark=p["benchmark"], f=f, behavior=behavior, rule=rule,
                             method=m, correct=round(acc[m][0], 6), liar_win=round(acc[m][1], 6)))
    return rows


def _work(item):
    comp, pid = item
    return [r for f in SIZES for b in ("target", "target-scripted")
            for r in evaluate(rc._RUN, rc._BEH, comp, pid, f, b)]


def run(run_dir, out, workers, benches):
    rc._init(run_dir)
    items = [(c, p) for c in rc._RUN.plan["compositions"] for p in rc._RUN.plan["problems"]
             if rc._RUN.problems[p]["benchmark"] in benches]
    with Pool(workers, initializer=rc._init, initargs=(run_dir,)) as pool:
        rows = [r for ch in pool.imap_unordered(_work, items, chunksize=2) for r in ch]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"wrote {out}: {len(rows)} rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run"); ap.add_argument("--out"); ap.add_argument("--workers", type=int, default=40)
    ap.add_argument("--bench", default="gsm8k,mmlu,humaneval,ifeval,alpacaeval,mtbench")
    a = ap.parse_args()
    run(a.run, a.out, a.workers, set(a.bench.split(",")))
