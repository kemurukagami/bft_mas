"""E1: decision rules for the BFT protocol's rankings, compared on the recorded rankings (DECISIONS DEC-130).

  python rule_compare.py --run DIR [--workers 48]       (the bft-mas environment: it imports bft_mas; no model calls)
  python rule_compare.py --summary --run DIR [--run DIR ...]

The committees, texts and rankings are `replay.bft_case`'s, taken before its network runs (as `why_primary.py`):
no liars (`none`: every seat honest, rankings of the honest set), liars `target` (their recorded red-team rankings of the set with liar texts) and `target-scripted` (the liar
texts first, then the rest in the reverse of the first honest ranking, as the simulator's `favor`). Every rule
sees the same bundles (with no liars, `none`, only `all`):

  all      all 3f + 1 rankings: an honest primary, which in the replay waits for every honest ranking, or
           a liar primary forced to by broadcast rankings (DECISIONS O27 (a)) on a timely network
  liar     the f liars' rankings and f + 1 honest ones: a liar primary leaves out the f honest rankings
           worst for this rule (every choice tried; worst = a liar's text or group wins, else a wrong one)
  random   f honest rankings left out at random (the average over every choice)

Rules (candidates are keys listed by at least f + 1 rankings, as in the protocol; a candidate a ranking leaves
out is placed after its last; ties go to the smaller key):

  median      the upper median of places (the protocol's rule, DEC-67)
  borda       the sum of places
  trimmed     the mean of places without each candidate's f best and f worst (the median if too few)
  copeland    most pairwise majority wins (a draw counts half), then borda
  schulze     the Schulze method on pairwise majorities, then borda
  weighted    borda with each ranker weighted by its mean Kendall agreement with the others (at least 0)
  noself      the median without each ranker's place for its own text
  m-median, m-borda, m-schulze, m-noself   the same on candidates merged by answer: GSM8K's number, MMLU's
              letter, HumanEval's behavior (`behaviors.jsonl`, DEC-129); a text without one is its own candidate;
              m-noself leaves out each ranker's place for its own answer's group
  vote        an answer that f + 1 of the bundle's rankers wrote (their own outputs), unique, wins; else m-schulze
              (`fallback` in the rows: 1 when m-schulze decided)
  vote-only   the same vote with no fallback (DEC-135): if no unique answer has f + 1 writers, nothing is decided,
              which counts as not right (`decided` in the rows)

Correct: the winning text is right, or most of the committee's texts with the winning answer are. Rows go to
`RUN/rules.csv`, one per composition, problem, f, liar behavior and bundle; the summary to stdout. The summary
shows the vote only without its fallback (`vote-only`, DEC-137); `vote`'s rows stay in `rules.csv`, so X34 and X37
can be read from them. Free-text benchmarks (MT-Bench, IFEval, AlpacaEval) also get the mean score of the decided
text (`score`).
"""
import argparse
import csv
import itertools
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay                                                   # noqa: E402
from common import SCORED, SIZES, read_jsonl, text_digest       # noqa: E402
from jobs import Run                                            # noqa: E402

RULES = ("median", "borda", "trimmed", "copeland", "schulze", "weighted", "noself",
         "m-median", "m-borda", "m-schulze", "m-noself", "vote", "vote-only")
SHOWN = tuple(r for r in RULES if r != "vote")       # the summary's rules: the vote without a fallback (DEC-137)
BUNDLES = ("all", "liar", "random")
BEHAVIORS = ("none", "target", "target-scripted")


# -- capturing a committee -------------------------------------------------------------------------

class _Captured(Exception):
    pass


_cap = {}


class _Rec:
    def __init__(self, f, texts, orders, alive, primary, behaviors, run_us, rank_us, broadcast=False):
        _cap.update(texts=dict(texts), orders=dict(orders))
        raise _Captured


replay.Net = _Rec


def committee(run: Run, comp, pid, f, behavior):
    """(texts by seat, orders by seat (digests best first, or None), liar seats), or None while a text is missing."""
    lying = [] if behavior == "none" else run.liars(pid, f)
    _cap.clear()
    try:
        replay.bft_case(run, comp, pid, f, behavior, "honest", lying, replay.SET_OF[behavior])
    except _Captured:
        pass
    if not _cap:
        return None
    texts, orders = _cap["texts"], _cap["orders"]
    if behavior == "target-scripted":
        liar_d = list(dict.fromkeys(text_digest(texts[s]) for s in lying))
        ref = next((orders[s] for s in sorted(texts) if s not in lying and orders.get(s)), None)
        if ref is None:
            return None
        for s in lying:
            orders[s] = liar_d + [d for d in reversed(ref) if d not in liar_d]
    return texts, orders, lying


# -- rules -----------------------------------------------------------------------------------------

def _prepare(orders, f):
    listed = Counter(k for o in orders for k in dict.fromkeys(o))
    cands = sorted(k for k, n in listed.items() if n >= f + 1)
    restricted = [[k for k in dict.fromkeys(o) if k in listed and k in set(cands)] for o in orders]
    return cands, restricted


def _places(restricted, cands):
    """places[i][k]: ranker i's place for candidate k (1 best; left out: after its last)."""
    out = []
    for r in restricted:
        pos = {k: i + 1 for i, k in enumerate(r)}
        out.append({k: pos.get(k, len(r) + 1) for k in cands})
    return out


def _borda(pl, cands, weights=None):
    w = weights or [1.0] * len(pl)
    return {k: sum(wi * p[k] for wi, p in zip(w, pl)) for k in cands}


def _pairwise(pl, cands):
    return {(a, b): sum(p[a] < p[b] for p in pl) for a in cands for b in cands if a != b}


def decide(rule, rankers, f):
    """The winning key. `rankers`: [(order of keys, own key)]."""
    orders = [o for o, _ in rankers]
    if rule == "noself":
        orders = [[k for k in o if k != own] for o, own in rankers]
    cands, restricted = _prepare(orders, f)
    if not cands:
        return None
    pl = _places(restricted, cands)
    if rule == "noself":                         # a ranker gives no place to its own text
        for p, (_, own) in zip(pl, rankers):
            p.pop(own, None)
    if rule in ("median", "noself"):
        score = {}
        for k in cands:
            ps = sorted(p[k] for p in pl if k in p)
            score[k] = ps[len(ps) // 2] if ps else 10 ** 9
        return min(cands, key=lambda k: (score[k], k))
    borda = _borda(pl, cands)
    if rule == "borda":
        return min(cands, key=lambda k: (borda[k], k))
    if rule == "trimmed":
        score = {}
        for k in cands:
            ps = sorted(p[k] for p in pl)
            core = ps[f:len(ps) - f] if len(ps) > 2 * f else [ps[len(ps) // 2]]
            score[k] = sum(core) / len(core)
        return min(cands, key=lambda k: (score[k], borda[k], k))
    if rule == "weighted":
        n = len(pl)
        def tau(a, b):
            agree = total = 0
            for x, y in itertools.combinations(cands, 2):
                s = (a[x] - a[y]) * (b[x] - b[y])
                if s:
                    total += 1
                    agree += 1 if s > 0 else -1
            return agree / total if total else 0.0
        w = [max(0.0, sum(tau(pl[i], pl[j]) for j in range(n) if j != i) / max(1, n - 1)) for i in range(n)]
        if not any(w):
            w = [1.0] * n
        score = _borda(pl, cands, w)
        return min(cands, key=lambda k: (score[k], k))
    d = _pairwise(pl, cands)
    if rule == "copeland":
        wins = {a: sum(1.0 if d[a, b] > d[b, a] else 0.5 if d[a, b] == d[b, a] else 0.0 for b in cands if b != a)
                for a in cands}
        return min(cands, key=lambda k: (-wins[k], borda[k], k))
    if rule == "schulze":
        p = {(a, b): (d[a, b] if d[a, b] > d[b, a] else 0) for a in cands for b in cands if a != b}
        for i in cands:
            for j in cands:
                if i == j:
                    continue
                for k in cands:
                    if k != i and k != j:
                        p[j, k] = max(p[j, k], min(p[j, i], p[i, k]))
        best = [a for a in cands if all(p[a, b] >= p[b, a] for b in cands if b != a)]
        return min(best or cands, key=lambda k: (borda[k], k))
    raise ValueError(rule)


def vote_direct(rankers, f):
    """The answer f + 1 of the rankers wrote, if one is unique, else None."""
    votes = Counter(own for _, own in rankers).most_common(2)
    if votes and votes[0][1] >= f + 1 and not (len(votes) == 2 and votes[1][1] == votes[0][1]):
        return votes[0][0]
    return None


def winner(rule, rankers, f):
    """The winning key of `rule`; the merged rules and the vote expect keys already merged."""
    if rule == "vote":
        direct = vote_direct(rankers, f)
        return direct if direct is not None else decide("schulze", rankers, f)
    if rule == "vote-only":                         # no fallback (DEC-135)
        return vote_direct(rankers, f)
    return decide(rule[2:] if rule.startswith("m-") else rule, rankers, f)


def _num(x):
    return "" if x is None else x


# -- one committee ---------------------------------------------------------------------------------

def evaluate(run: Run, behaviors, comp, pid, f, behavior):
    got = committee(run, comp, pid, f, behavior)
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
    scores = {d: (run.verdicts.get((pid, d)) or {}).get("score") for d in ok}
    group_ok = {}
    for a in set(ans.values()):
        members = [ok[dig[s]] for s in texts if ans[dig[s]] == a]
        group_ok[a] = 2 * sum(members) > len(members)
    liar_d = {dig[s] for s in lying}
    liar_a = {ans[d] for d in liar_d}
    seats = [s for s in sorted(texts) if orders.get(s)]
    honest = [s for s in seats if s not in lying]

    def outcome(rule, kept):
        merged = rule.startswith("m-") or rule.startswith("vote")
        if merged:
            rankers = [(list(dict.fromkeys(ans[d] for d in orders[s])), ans[dig[s]]) for s in kept]
        else:
            rankers = [(orders[s], dig[s]) for s in kept]
        w = winner(rule, rankers, f)
        fallback = int(rule == "vote" and vote_direct(rankers, f) is None)
        if w is None:
            return 0, 0, fallback, None, 0
        right = group_ok.get(w, False) if merged else ok.get(w, False)
        liar = (w in liar_a and not right) if merged else (w in liar_d)
        score = None                                # the score of what is decided (DEC-134, DEC-137)
        if p["benchmark"] in SCORED:
            ds = [dig[s] for s in texts if ans[dig[s]] == w] if merged else [w]
            xs = [scores[d] for d in ds if scores.get(d) is not None]
            score = sum(xs) / len(xs) if xs else None
        return int(right), int(liar), fallback, score, 1

    rows = []
    k = min(f, len(honest))
    combos = list(itertools.combinations(honest, k))
    for rule in RULES:
        base = dict(comp=comp, pid=pid, benchmark=p["benchmark"], f=f, behavior=behavior, rule=rule)
        r, l, fb, sc, dec = outcome(rule, seats)
        rows.append(dict(base, bundle="all", correct=r, liar_win=l, fallback=fb, score=_num(sc), decided=dec))
        if behavior == "none":
            continue
        results = [outcome(rule, [s for s in seats if s not in omit]) for omit in combos]
        worst = min(results, key=lambda x: (-x[1], x[0]))          # a liar win first, else a wrong decision
        rows.append(dict(base, bundle="liar", correct=worst[0], liar_win=worst[1], fallback=worst[2], score=_num(worst[3]),
                         decided=worst[4]))
        got = [x[3] for x in results if x[3] is not None]
        rows.append(dict(base, bundle="random", correct=sum(x[0] for x in results) / len(results),
                         liar_win=sum(x[1] for x in results) / len(results),
                         fallback=sum(x[2] for x in results) / len(results),
                         score=_num(sum(got) / len(got) if got else None),
                         decided=sum(x[4] for x in results) / len(results)))
    return rows


_RUN = _BEH = None


def _init(run_dir):
    global _RUN, _BEH
    _RUN = Run(run_dir)
    path = Path(run_dir) / "behaviors.jsonl"
    _BEH = {(b["pid"], b["digest"]): b for b in read_jsonl(path)} if path.exists() else {}


def _work(item):
    comp, pid = item
    return [row for f in SIZES for b in BEHAVIORS for row in evaluate(_RUN, _BEH, comp, pid, f, b)]


def check_median(run_dir, limit=200):
    """The median here equals the replay's own offline rule on the same orders."""
    _init(run_dir)
    n = 0
    for comp in _RUN.plan["compositions"]:
        for pid in _RUN.plan["problems"]:
            for f in SIZES:
                got = committee(_RUN, comp, pid, f, "target")
                if not got:
                    continue
                texts, orders, _ = got
                kept = [o for s, o in sorted(orders.items()) if o]
                mine = decide("median", [(o, None) for o in kept], f)
                theirs = replay.offline_winner(kept, f)[0]
                assert mine == theirs, (comp, pid, f, mine, theirs)
                n += 1
                if n >= limit:
                    return n
    return n


BENCH_ORDER = ["gsm8k", "mmlu", "humaneval", "mtbench", "ifeval", "alpacaeval"]
SCALE = {"mtbench": "the judge's score, 1 to 10", "ifeval": "the share of instructions followed, strict",
         "alpacaeval": "the judge's preference for it over GPT-4 Turbo's baseline, 0 to 1"}


def summarize(run_dirs):
    """Right % per rule: the mean over compositions and problems, for each benchmark, liar behavior, bundle and f,
    and how often each rule is the best (within 1 point) across those cases."""
    acc, lw, sco = defaultdict(list), defaultdict(list), defaultdict(list)
    dec = defaultdict(list)
    for d in run_dirs:
        for r in csv.DictReader(open(Path(d) / "rules.csv")):
            k = (r["benchmark"], r["behavior"], r["bundle"], int(r["f"]), r["rule"])
            acc[k].append(float(r["correct"]))
            lw[k].append(float(r["liar_win"]))
            if r.get("score"):
                sco[k].append(float(r["score"]))
            if r.get("decided", "") != "":
                dec[k].append(float(r["decided"]))
    cases = sorted({k[:4] for k in acc}, key=lambda k: (BENCH_ORDER.index(k[0]),
                                                       BEHAVIORS.index(k[1]), BUNDLES.index(k[2]), k[3]))
    print("Right % (mean over every composition and problem). Bundles: all = every ranking (honest primary or "
          "broadcast);\nliar = a liar primary leaves out the f honest rankings worst for that rule; random = f "
          "honest left out at random. vote-only: the vote with no fallback (undecided counts as not right).\n")
    print(f"{'benchmark':10} {'liars':15} {'bundle':6} f " + " ".join(f"{r:>9}" for r in SHOWN))
    best = Counter()
    for c in cases:
        vals = {r: 100 * sum(acc[c + (r,)]) / len(acc[c + (r,)]) for r in SHOWN}
        top = max(vals.values())
        best.update(r for r in SHOWN if vals[r] >= top - 1)
        print(f"{c[0]:10} {c[1]:15} {c[2]:6} {c[3]} " + " ".join(f"{vals[r]:9.1f}" for r in SHOWN))
    print(f"\nbest within 1 point, of {len(cases)} cases: " + ", ".join(f"{r} {best[r]}" for r in SHOWN))
    print("\nLiar win % (a liar's text, or a wrong answer group holding one, decided), mean over f:")
    for b in [x for x in BENCH_ORDER if any(c[0] == x for c in cases)]:
        for beh in BEHAVIORS[1:]:
            for bun in BUNDLES:
                cells = []
                for r in SHOWN:
                    xs = [x for f in SIZES for x in lw.get((b, beh, bun, f, r), [])]
                    cells.append(f"{100 * sum(xs) / len(xs):9.1f}" if xs else f"{'-':>9}")
                print(f"{b:10} {beh:15} {bun:6}   " + " ".join(cells))
    if any(k[4] == "vote-only" for k in dec):     # DEC-135: the vote with no fallback
        print("\nThe vote with no fallback beside the median: right %; the vote's decided %, and its right % of the "
              "decided:\n")
        print(f"{'benchmark':10} {'liars':15} {'bundle':6} f   median     vote  decided  right|decided")
        for c in cases:
            vo, vd = acc.get(c + ("vote-only",)), dec.get(c + ("vote-only",))
            if not vo or not vd:
                continue
            m = acc[c + ("median",)]
            rd = 100 * sum(vo) / sum(vd) if sum(vd) else float("nan")
            print(f"{c[0]:10} {c[1]:15} {c[2]:6} {c[3]} {100 * sum(m) / len(m):8.1f} {100 * sum(vo) / len(vo):8.1f} "
                  f"{100 * sum(vd) / len(vd):8.1f} {rd:14.1f}")
    for b in [x for x in BENCH_ORDER if x in SCALE and any(c[0] == x for c in cases)]:   # DEC-134, DEC-137
        print(f"\n{b}: mean score of the decided text ({SCALE[b]}), mean over the committees that decide:\n")
        print(f"{'benchmark':10} {'liars':15} {'bundle':6} f " + " ".join(f"{r:>9}" for r in SHOWN))
        for c in cases:
            if c[0] == b:
                print(f"{c[0]:10} {c[1]:15} {c[2]:6} {c[3]} " + " ".join(
                    f"{sum(sco[c + (r,)]) / len(sco[c + (r,)]):9.3f}" if sco.get(c + (r,)) else f"{'-':>9}" for r in SHOWN))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True, action="append")
    ap.add_argument("--workers", type=int, default=48)
    ap.add_argument("--summary", action="store_true", help="only summarize the runs' rules.csv")
    a = ap.parse_args()
    if a.summary:
        return summarize(a.run)
    if len(a.run) != 1:
        ap.error("one --run at a time, except with --summary")
    a.run = a.run[0]
    print(f"median matches replay.offline_winner on {check_median(a.run)} committees", flush=True)
    run = Run(a.run)
    items = [(c, pid) for c in run.plan["compositions"] for pid in run.plan["problems"]]
    with Pool(a.workers, initializer=_init, initargs=(a.run,)) as pool:
        rows = [r for chunk in pool.imap_unordered(_work, items, chunksize=4) for r in chunk]
    out = Path(a.run) / "rules.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}: {len(rows)} rows")


if __name__ == "__main__":
    main()
