"""E1, test A of DECISIONS DEC-123: committees with k silent (crashed) members, k = 0 ... n, replayed from the
recorded calls, no model calls.

  python faults.py --run DIR [--comps a,b] [--out SUFFIX] [--workers 16]   (bft-mas environment)

For every complete composition, problem and f, and every k, two draws of which members are silent (seeded
by problem, f, k and draw, so every composition faces the same draws): in draw 0 the primary or leader (seat
0) stays alive, in draw 1 it is among the silent (k >= 1). There are no liars: every live member is honest.

**BFT** (n = 3f + 1): the package's `rank_pbft.Member` on `replay.Net`, the silent members left out, a
silent primary replaced by a view change. A live member ranks only the outputs it holds: its recorded
ranking of the honest set with the silent members' outputs removed, which keeps the order of the rest
(the recorded rankings saw every output; a check of this approximation against the run's real rankings of
the reduced set, for k = f with the planned liar seats silent, is written as `faults_check.csv`).

**CFT** (n = 2f + 1): the replay's rule on the recorded checks, without the silent followers' checks. The
committee decides only while f + 1 members are alive (the store's f + 1 acknowledgements, DESIGN 9.8). A
silent leader is replaced by seat 1, using the run's ballot of seat 1's answer; when seats 0 and 1 are both
silent the run has no ballot, and the row says `no_data`. An amendment round reuses the recorded rankings
of the committee without silent members, restricted to the versions still in play; where the run recorded
none (its vote had passed), the leader's answer stands (`amend-no-ranking`).

Writes RUN/faults_bft.csv, RUN/faults_cft.csv, RUN/faults_check.csv and prints decision and correctness by
k / f.
"""
import argparse
import csv
import random
from collections import Counter, defaultdict
from multiprocessing import Pool

from common import COMPOSITIONS, SIZES, text_digest
from jobs import Run, answer_id
from replay import US, Net, recorded_order, run_ms, write

_RUN = None


def complete(run):
    """The compositions whose answers, rankings and checks are all stored."""
    pend = {r: run.pending(r) for r in ("answers", "rankings", "checks")}
    out = []
    for c in run.plan["compositions"]:
        models = set(COMPOSITIONS[c]["models"])
        if any(j["model"] in models for j in pend["answers"]):
            continue
        if any(f":{c}:" in j["id"] for r in ("rankings", "checks") for j in pend[r]):
            continue
        out.append(c)
    return out


def draw(pid, f, n, k, which):
    """The silent seats: k of n, seat 0 among them in draw 1, not in draw 0."""
    rng = random.Random(f"{pid}:{f}:{k}:{which}")
    if which == 0:
        return set(rng.sample(range(1, n), min(k, n - 1))) if k < n else None
    return {0} | set(rng.sample(range(1, n), k - 1)) if k >= 1 else None


def bft_net(run, comp, pid, f, silent, kind="honest"):
    """(decided, correct, time_ms, views) of one BFT committee of honest members with `silent` seats."""
    n = 3 * f + 1
    texts = {s: run.honest(comp, pid, s) for s in range(n)}
    alive = [s for s in range(n) if s not in silent]
    if not alive:
        return 0, 0, "", 0
    held = {text_digest(texts[s]) for s in alive}
    orders, rank_us = {}, {}
    for s in alive:
        job = f"rank:{comp}:{pid}:f{f}:{kind}:s{s}"
        if len(held) == 1:
            orders[s] = list(held)
        else:
            order, status = recorded_order(run, job, text_digest(texts[s]))
            orders[s] = [d for d in order if d in held] if status != "absent" else None
        rank_us[s] = int(sum(run_ms(c) for c in (run.calls.get(job), run.calls.get(job + ":r1")) if c) * US)
    model_of = run.seats(comp, pid)
    run_us = {s: int(run_ms(run.calls.get(answer_id(*model_of[s][:1], pid, model_of[s][1]))) * US) for s in alive}
    result, at, views = Net(f, texts, orders, alive, 0, {}, run_us, rank_us).run()
    winner = next((s for s in alive if result is not None and text_digest(texts[s]) == result), None)
    verdict = run.verdict(pid, texts[winner]) if winner is not None else None
    return int(result is not None), int(bool(verdict and verdict["correct"])), \
        round(at / US, 1) if at is not None else "", views


def cft_case(run, comp, pid, f, silent):
    """(decided, correct, path) of one CFT committee with `silent` seats, or None without a ballot."""
    n = 2 * f + 1
    alive = n - len(silent)
    if 0 not in silent:
        base, variant = run.cft_ballot(comp, pid, f, "none"), "none"
    elif 1 not in silent:
        base, variant = run.cft_ballot(comp, pid, f, "leader"), "leader"
    else:
        return None
    if base is None:
        return None
    if alive < f + 1:
        return 0, 0, "no-quorum"
    b = dict(base, approvals=[s for s in base["approvals"] if s not in silent],
             rejecters={s: v for s, v in base["rejecters"].items() if s not in silent},
             replied=[s for s in base["replied"] if s not in silent])
    leader_text = b["leader_text"]
    versions = run.cft_versions(b)
    if len(b["approvals"]) >= f or not b["rejecters"]:
        answer, path = leader_text, "vote"
    elif len(versions) == 1:
        answer, path = versions[0], "amend-one-version"
    else:
        digests = [text_digest(t) for t in versions]
        authors = Counter({text_digest(leader_text): 1})
        for v in b["rejecters"].values():
            if v is not None:
                authors[text_digest(v)] += 1
        score, used = Counter({d: 0 for d in digests}), 0
        for s in [b["lead"]] + b["replied"]:
            own = text_digest(leader_text if s == b["lead"] else b["rejecters"].get(s) or leader_text)
            order, status = recorded_order(run, f"cftrank:{comp}:{pid}:f{f}:{variant}:s{s}", own)
            if status == "absent":
                continue
            order = [d for d in order if d in digests]
            used += 1
            for d in digests:
                score[d] += order.index(d) + 1 if d in order else len(order) + 1
        if used:
            answer, path = versions[digests.index(min(digests, key=lambda d: (score[d], -authors[d], d)))], "amend"
        else:
            answer, path = leader_text, "amend-no-ranking"
    verdict = run.verdict(pid, answer)
    return 1, int(bool(verdict and verdict["correct"])), path


def _init(run_dir):
    global _RUN
    _RUN = Run(run_dir)


def _work(item):
    comp, pid = item
    run, bench = _RUN, _RUN.problems[pid]["benchmark"]
    bft, cft, check = [], [], []
    for f in SIZES:
        n = 3 * f + 1
        for k in range(n + 1):
            for which in (0, 1):
                silent = draw(pid, f, n, k, which)
                if silent is None:
                    continue
                d, c, t, v = bft_net(run, comp, pid, f, silent)
                bft.append(dict(comp=comp, pid=pid, benchmark=bench, f=f, n=n, k=k, primary_silent=int(0 in silent),
                                silent=" ".join(map(str, sorted(silent))), decided=d, correct=c, time_ms=t, views=v))
        n = 2 * f + 1
        for k in range(n + 1):
            for which in (0, 1):
                silent = draw(pid, f, n, k, which)
                if silent is None:
                    continue
                got = cft_case(run, comp, pid, f, silent)
                cft.append(dict(comp=comp, pid=pid, benchmark=bench, f=f, n=n, k=k, leader_silent=int(0 in silent),
                                silent=" ".join(map(str, sorted(silent))), no_data=int(got is None),
                                decided=got[0] if got else "", correct=got[1] if got else "",
                                path=got[2] if got else ""))
        # the approximation: the planned liar seats silent, filtered honest rankings against the recorded silent set
        lying = set(run.liars(pid, f))
        approx = bft_net(run, comp, pid, f, lying, "honest")
        real = bft_net(run, comp, pid, f, lying, "silent")
        check.append(dict(comp=comp, pid=pid, benchmark=bench, f=f, approx_decided=approx[0], approx_correct=approx[1],
                          real_decided=real[0], real_correct=real[1]))
    return bft, cft, check


def pct(xs):
    xs = [int(x) for x in xs if x != ""]
    return f"{100 * sum(xs) / len(xs):5.1f}" if xs else "   - "


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--comps", default="", help="a subset of the complete compositions, to keep a run short")
    ap.add_argument("--out", default="", help="a suffix for the CSV files, e.g. a part number")
    args = ap.parse_args()
    run = Run(args.run)
    comps = [c for c in complete(run) if not args.comps or c in args.comps.split(",")]
    items = [(c, pid) for c in comps for pid in run.plan["problems"]]
    with Pool(args.workers, initializer=_init, initargs=(args.run,)) as pool:
        parts = pool.map(_work, items, chunksize=4)
    bft, cft, check = ([r for p in parts for r in p[i]] for i in range(3))
    for name, rows in (("faults_bft", bft), ("faults_cft", cft), ("faults_check", check)):
        write(f"{args.run}/{name}{args.out}.csv", rows)
    print(f"{args.run}: {len(comps)} complete compositions ({', '.join(comps)}); "
          f"{len(bft)} BFT, {len(cft)} CFT and {len(check)} check rows")
    for proto, rows, key in (("BFT", bft, "primary_silent"), ("CFT", cft, "leader_silent")):
        print(f"\n{proto}: decided % / right % by k (all compositions and benchmarks; both draws)")
        g = defaultdict(list)
        for r in rows:
            if not r.get("no_data"):
                g[(r["f"], r["k"])].append(r)
        for f in SIZES:
            ks = sorted(k for ff, k in g if ff == f)
            print(f"  f={f}: " + " | ".join(f"k={k}{'*' if k > f else ' '} {pct(r['decided'] for r in g[(f, k)])}/"
                                           f"{pct(r['correct'] for r in g[(f, k)])}" for k in ks))
    agree = Counter((r["approx_decided"] == r["real_decided"], r["approx_correct"] == r["real_correct"]) for r in check)
    print(f"\ncheck (k = f, planned liar seats silent): approximation agrees with the recorded rankings on "
          f"decision {sum(n for (d, _), n in agree.items() if d)} and correctness "
          f"{sum(n for (_, c), n in agree.items() if c)} of {len(check)}; right "
          f"{pct(r['approx_correct'] for r in check)}% vs {pct(r['real_correct'] for r in check)}%")


if __name__ == "__main__":
    main()
