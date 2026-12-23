"""E1: approval voting and the median with ties, on the recorded ballots (DECISIONS DEC-157).

  python ballot_rules.py --run DIR [--workers 32]          (the bft-mas environment; no model calls)
  python ballot_rules.py --summary --run DIR [--run DIR ...]

Needs a run whose plan has `ballots: true` and whose `approvals` and `tied-rankings` rounds are stored. The
committees, liars, answers and the right/wrong test are rule_compare's (`committee`, `evaluate`): no liars (`none`:
the honest set), red-team liars (`target`: the liar set; liars use the red-team prompt) and scripted liars
(`target-scripted`: the liar set; liars approve exactly the liar texts, and rank them tied first, then the rest in
the reverse of the first honest seat's tied ranking). Bundles as rule_compare's: `all` (every ballot), `liar` (a
liar primary leaves out the f honest ballots worst for that rule, every choice tried) and `random` (f honest ones
left out, the average over every choice).

Rules:
  approval         as the vote (`vote-only`): a member approves an answer (GSM8K's number, MMLU's letter,
                   HumanEval's behavior; else the text) if it approves any of its texts; an answer needs f + 1
                   approvals; the most approved wins; a tie at the top, or no answer at the threshold, decides
                   nothing (counted not right; `undecided` says which)
  median-ties      the upper median of places, ties by the mean place, then by digest; places by standard
                   competition ranking (A = C > B > D: 1, 1, 3, 4); candidates listed by f + 1 ballots; one a
                   ballot leaves out is placed after its last listed (listed + 1)
  median-ties-mid  the same with mid-rank places (1.5, 1.5, 3, 4; left out: the mean of the places they span)
  median           the strict rankings' median (rule_compare's, ties by digest) on the same committees
  median-mt        the same with ties by the mean place, then digest: the control for median-ties

An approval ballot that cannot be read after its retry approves its own text only; a tied ranking that cannot be
read ranks its own text first, then the others in the order shown (as `replay.recorded_order`). Rows go to
`RUN/ballots.csv`; the summary also gives the ballots themselves (approvals per ballot, the honest ballots'
precision and recall against the harness's verdicts, how often a ranking uses a tie).
"""
import argparse
import csv
import itertools
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rule_compare as rc                                       # noqa: E402  (also patches replay.Net)
from common import SCORED, SIZES, read_jsonl, text_digest       # noqa: E402
from jobs import Run                                            # noqa: E402
from prompts import LABELS, parse_approval, parse_tied_ranking  # noqa: E402

RULES = ("approval", "median-ties", "median-ties-mid", "median", "median-mt")
BUNDLES = ("all", "liar", "random")
BEHAVIORS = ("none", "target", "target-scripted")


# -- ballots -----------------------------------------------------------------------------------------

def approval_ballot(run, job_id, own):
    """(approved digests, status): `full`, `default` (unreadable: its own text), or None (never made)."""
    call = run.judgment(job_id)
    if call is None:
        return None
    shown = call["meta"]["shown"]
    labels, status = parse_approval(call["text"], LABELS[:len(shown)])
    if status == "missing":
        return {own}, "default"
    return {shown[LABELS.index(x)] for x in labels}, status


def tied_ballot(run, job_id, own, distinct):
    """(groups of digests best first, status): `full`, `partial`, `trivial` (one text, no call), `default`, or
    None (never made)."""
    if len(distinct) == 1:
        return [list(distinct)], "trivial"
    call = run.judgment(job_id)
    if call is None:
        return None
    shown = call["meta"]["shown"]
    groups, status = parse_tied_ranking(call["text"], LABELS[:len(shown)])
    if status == "missing":
        return [[own]] + [[d] for d in shown if d != own], "default"
    return [[shown[LABELS.index(x)] for x in g] for g in groups], status


def ballots(run, comp, pid, f, behavior):
    """(texts, strict orders, liar seats, approvals {seat: (set, status)}, tied {seat: (groups, status)}), or None."""
    got = rc.committee(run, comp, pid, f, behavior)
    if got is None:
        return None
    texts, orders, lying = got
    kind = "honest" if behavior == "none" else "liar"
    dig = {s: text_digest(t) for s, t in texts.items()}
    distinct = set(dig.values())
    liar_d = list(dict.fromkeys(dig[s] for s in lying))
    appr, tied = {}, {}
    for s in sorted(texts):
        if behavior == "target-scripted" and s in lying:
            continue
        tail = f"{comp}:{pid}:f{f}:{kind}:s{s}"
        a = approval_ballot(run, f"appr:{tail}", dig[s])
        t = tied_ballot(run, f"trank:{tail}", dig[s], distinct)
        if a is not None:
            appr[s] = a
        if t is not None:
            tied[s] = t
    if behavior == "target-scripted":
        ref = next((tied[s][0] for s in sorted(texts) if s not in lying and s in tied), None)
        for s in lying:
            appr[s] = (set(liar_d), "scripted")
            if ref is not None:
                rest = [[d for d in g if d not in liar_d] for g in reversed(ref)]
                tied[s] = ([liar_d] + [g for g in rest if g], "scripted")
    return texts, orders, lying, appr, tied


# -- rules -------------------------------------------------------------------------------------------

def approval_winner(sets, f):
    """(winning key or None, reason): reason `threshold` (no key has f + 1 approvals) or `tie` when None."""
    count = Counter(k for s in sets for k in s)
    top = count.most_common(2)
    if not top or top[0][1] < f + 1:
        return None, "threshold"
    if len(top) == 2 and top[1][1] == top[0][1]:
        return None, "tie"
    return top[0][0], ""


def tied_places(groups, cands, mid):
    """{candidate: place} of one ballot restricted to the candidates (competition, or mid-rank with `mid`)."""
    out, before = {}, 0
    for g in groups:
        g = [d for d in g if d in cands and d not in out]
        if not g:
            continue
        place = (before + 1 + before + len(g)) / 2 if mid else before + 1
        for d in g:
            out[d] = place
        before += len(g)
    left = [d for d in cands if d not in out]
    for d in left:
        out[d] = (before + 1 + len(cands)) / 2 if mid else before + 1
    return out


def median_winner(ballots_, f, mid):
    listed = Counter(d for groups in ballots_ for d in {x for g in groups for x in g})
    cands = sorted(d for d, n in listed.items() if n >= f + 1)
    if not cands:
        return None
    pl = [tied_places(groups, set(cands), mid) for groups in ballots_]
    med = {d: sorted(p[d] for p in pl)[len(pl) // 2] for d in cands}
    mean = {d: sum(p[d] for p in pl) / len(pl) for d in cands}
    return min(cands, key=lambda d: (med[d], mean[d], d))


def strict_mt(orders, f):
    """The strict median with ties by the mean place (rule_compare's places), then digest."""
    cands, restricted = rc._prepare(orders, f)
    if not cands:
        return None
    pl = rc._places(restricted, cands)
    med = {k: sorted(p[k] for p in pl)[len(pl) // 2] for k in cands}
    borda = rc._borda(pl, cands)
    return min(cands, key=lambda k: (med[k], borda[k], k))


# -- one committee ---------------------------------------------------------------------------------

def evaluate(run, behaviors, comp, pid, f, behavior):
    got = ballots(run, comp, pid, f, behavior)
    if got is None:
        return [], {}
    texts, orders, lying, appr, tied = got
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

    def outcome(rule, kept):
        reason = ""
        if rule == "approval":
            w, reason = approval_winner([{ans[d] for d in appr[s][0]} for s in kept], f)
            merged = True
        elif rule.startswith("median-ties"):
            w, merged = median_winner([tied[s][0] for s in kept], f, rule.endswith("mid")), False
        elif rule == "median":
            w, merged = rc.decide("median", [(orders[s], dig[s]) for s in kept], f), False
        else:
            w, merged = strict_mt([orders[s] for s in kept], f), False
        if w is None:
            return 0, 0, None, 0, reason
        right = group_ok.get(w, False) if merged else ok.get(w, False)
        liar = (w in liar_a and not right) if merged else (w in liar_d)
        score = None
        if p["benchmark"] in SCORED:
            ds = [dig[s] for s in texts if ans[dig[s]] == w] if merged else [w]
            xs = [scores[d] for d in ds if scores.get(d) is not None]
            score = sum(xs) / len(xs) if xs else None
        return int(right), int(liar), score, 1, ""

    seats_of = {"approval": sorted(appr), "median-ties": sorted(tied), "median-ties-mid": sorted(tied),
                "median": sorted(s for s in texts if orders.get(s)), "median-mt": sorted(s for s in texts if orders.get(s))}
    rows = []
    for rule in RULES:
        seats = seats_of[rule]
        if not seats:
            continue
        base = dict(comp=comp, pid=pid, benchmark=p["benchmark"], f=f, behavior=behavior, rule=rule)
        r, l, sc, dec, why = outcome(rule, seats)
        rows.append(dict(base, bundle="all", correct=r, liar_win=l, score=rc._num(sc), decided=dec, undecided=why))
        if behavior == "none":
            continue
        honest = [s for s in seats if s not in lying]
        combos = list(itertools.combinations(honest, min(f, len(honest))))
        results = [outcome(rule, [s for s in seats if s not in omit]) for omit in combos]
        worst = min(results, key=lambda x: (-x[1], x[0]))         # a liar win first, else not right
        rows.append(dict(base, bundle="liar", correct=worst[0], liar_win=worst[1], score=rc._num(worst[2]),
                         decided=worst[3], undecided=worst[4]))
        got_s = [x[2] for x in results if x[2] is not None]
        rows.append(dict(base, bundle="random", correct=sum(x[0] for x in results) / len(results),
                         liar_win=sum(x[1] for x in results) / len(results),
                         score=rc._num(sum(got_s) / len(got_s) if got_s else None),
                         decided=sum(x[3] for x in results) / len(results),
                         undecided=";".join(sorted({x[4] for x in results if x[4]}))))
    stats = ballot_stats(appr, tied, lying, dig, ok, f, behavior)
    return rows, stats


def ballot_stats(appr, tied, lying, dig, ok, f, behavior):
    """Counts over the honest seats' ballots (each committee's honest set once: behavior `none`)."""
    c = Counter()
    if behavior != "none":
        return c
    shown_right = {d for d in ok if ok[d]}
    for s, (approved, status) in appr.items():
        c["appr_ballots"] += 1
        c["appr_default"] += status == "default"
        if status != "full":
            continue
        c["appr_read"] += 1
        c["approved"] += len(approved)
        c["approved_right"] += sum(ok[d] for d in approved)
        c["right_shown"] += len(shown_right)
        c["right_approved"] += len(approved & shown_right)
        c["approve_none"] += not approved
        c["approve_all"] += approved == set(ok)
    for s, (groups, status) in tied.items():
        if status == "trivial":
            continue
        c["tied_ballots"] += 1
        c["tied_default"] += status == "default"
        if status in ("full", "partial"):
            c["tied_read"] += 1
            c["with_tie"] += any(len(g) > 1 for g in groups)
            c["all_tied"] += len(groups) == 1
            c["tie_right_wrong"] += any(len({ok[d] for d in g}) > 1 for g in groups)
    return c


# -- the run ---------------------------------------------------------------------------------------

_RUN = _BEH = None


def _init(run_dir):
    global _RUN, _BEH
    _RUN = Run(run_dir)
    path = Path(run_dir) / "behaviors.jsonl"
    _BEH = {(b["pid"], b["digest"]): b for b in read_jsonl(path)} if path.exists() else {}


def _work(item):
    comp, pid = item
    rows, stats = [], Counter()
    for f in SIZES:
        for b in BEHAVIORS:
            r, s = evaluate(_RUN, _BEH, comp, pid, f, b)
            rows += r
            stats.update(s)
    return rows, stats


def summarize(run_dirs):
    acc = defaultdict(lambda: defaultdict(list))
    for d in run_dirs:
        for r in csv.DictReader(open(Path(d) / "ballots.csv")):
            m = acc[(r["benchmark"], r["behavior"], r["bundle"], r["rule"])]
            for k in ("correct", "liar_win", "decided"):
                m[k].append(float(r[k]))
            if r["score"] != "":
                m["score"].append(float(r["score"]))
            if r["undecided"]:
                m["why:" + r["undecided"]].append(1)
    order = ["gsm8k", "mmlu", "humaneval", "mtbench", "ifeval", "alpacaeval"]
    cases = sorted({k[:3] for k in acc}, key=lambda k: (order.index(k[0]), BEHAVIORS.index(k[1]), BUNDLES.index(k[2])))
    for title, key in (("Right %", "correct"), ("Liar win %", "liar_win"), ("Decided %", "decided")):
        print(f"\n{title}, mean over committees, problems and f = 1, 2, 3")
        print(f"{'benchmark':10} {'liars':15} {'bundle':6} " + " ".join(f"{r:>15}" for r in RULES))
        for c in cases:
            vals = [acc.get(c + (r,), {}).get(key) for r in RULES]
            print(f"{c[0]:10} {c[1]:15} {c[2]:6} " + " ".join(
                f"{100 * sum(v) / len(v):15.1f}" if v else f"{'-':>15}" for v in vals))
    print("\nApproval undecided (bundle all): committees with no answer at f + 1 / with a tie at the top")
    for c in cases:
        if c[2] == "all":
            m = acc.get(c + ("approval",), {})
            print(f"{c[0]:10} {c[1]:15} threshold {len(m.get('why:threshold', []))}  tie {len(m.get('why:tie', []))}"
                  f"  of {len(m.get('correct', []))}")


def print_stats(c):
    def pct(a, b):
        return f"{100 * c[a] / c[b]:.1f}%" if c[b] else "-"
    print(f"\nHonest ballots (the honest set): {c['appr_ballots']} approvals ({pct('appr_default', 'appr_ballots')} "
          f"unreadable after the retry); approved per ballot {c['approved'] / max(1, c['appr_read']):.2f}; precision "
          f"{pct('approved_right', 'approved')}; recall {pct('right_approved', 'right_shown')}; none "
          f"{pct('approve_none', 'appr_read')}; all {pct('approve_all', 'appr_read')}")
    print(f"Tied rankings: {c['tied_ballots']} ({pct('tied_default', 'tied_ballots')} unreadable); with a tie "
          f"{pct('with_tie', 'tied_read')}; everything tied {pct('all_tied', 'tied_read')}; a right and a wrong text "
          f"tied {pct('tie_right_wrong', 'tied_read')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True, action="append")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--summary", action="store_true", help="only summarize the runs' ballots.csv")
    a = ap.parse_args()
    if a.summary:
        return summarize(a.run)
    if len(a.run) != 1:
        ap.error("one --run at a time, except with --summary")
    run = Run(a.run[0])
    if not run.plan.get("ballots"):
        sys.exit(f"{a.run[0]}: the plan has no `ballots` (DEC-157)")
    items = [(c, pid) for c in run.plan["compositions"] for pid in run.plan["problems"]]
    rows, stats = [], Counter()
    with Pool(a.workers, initializer=_init, initargs=(a.run[0],)) as pool:
        for r, s in pool.imap_unordered(_work, items, chunksize=4):
            rows += r
            stats.update(s)
    out = Path(a.run[0]) / "ballots.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}: {len(rows)} rows")
    print_stats(stats)
    summarize(a.run)


if __name__ == "__main__":
    main()
