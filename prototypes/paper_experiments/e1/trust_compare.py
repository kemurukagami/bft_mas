"""E1 (DECISIONS DEC-205): the paper's Table 2 with and without a trusted party, on the committees of `debate_compare.py`.

Every method combines the members' answers; what differs is who combines them. On the mixed committee's GSM8K and
MMLU committees with red-team liars (behavior `target`), the same problems, seats, liars and targets as the debate
runs:

Trusted party (a reference, outside the threat model)
  plurality vote (= debate round 1) and debate rounds 2 and 3, counted by a trusted party (`debate_compare.load`);
  a trusted LLM judge: an honest member picks the output it ranks first among all 3f + 1 (its recorded ranking),
  averaged over the honest members.
No trusted party
  one agent: a member drawn at random answers alone (its text in the liar set);
  plurality and debate round 2 counted by a member drawn at random: Byzantine with probability w = f/(3f+1), and
  then it decides the target;
  the LLM judge drawn at random among the members: a Byzantine judge picks its own text;
  2f + 1 identical outputs (`base.csv`, liars' texts in place);
  the base protocol and the broadcast variant with a primary drawn at random, weights 1 - w and w (DEC-203);
  the broadcast variant with the vote rule (`rule_compare`'s `vote`: an answer f + 1 members wrote, else merged
  Schulze) on all 3f + 1 rankings, applied offline as in the paper's Table 3; checked against `rules.csv`.

Target: the decided answer is the liars' target (for the vote rule, the merged answer equals the target).

  conda run -n bft-mas python trust_compare.py        (imports bft_mas through replay)

Prints every method's accuracy, target and decided share (%) by f, and paired differences over f = 1-3 with 95%
intervals (normal approximation, as `debate_compare.py`).
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import debate_compare as dc                      # noqa: E402
import rule_compare as rc                        # noqa: E402
from common import text_digest                   # noqa: E402
from jobs import Run                             # noqa: E402

RUNS = {"gsm8k": "run-mixed-gsm8k-v2", "mmlu": "run-mixed-mmlu-humaneval"}
P1, P2, P3, JT = "Plurality vote (debate round 1)", "Debate round 2", "Debate round 3", "LLM judge, trusted"
AG, P1M, P2M, JM = "One agent", "Plurality, a member counts", "Debate round 2, a member counts", "LLM judge, a member"
ID, BASE, BC, VOTE = "2f+1 identical outputs", "BFT, base protocol", "BFT, broadcast, upper median", "BFT, broadcast, vote rule"
TRUSTED = (P1, P2, P3, JT)
UNTRUSTED = (AG, P1M, P2M, JM, ID, BASE, BC, VOTE)
PAIRS = ((BC, P1), (VOTE, P1), (VOTE, P2), (BC, P1M), (VOTE, P1M), (BC, JM), (BC, AG), (BASE, AG), (BASE, P1M), (JT, AG))


def collect():
    """{method: {(bench, f, pid): (correct, target, decided)}}."""
    out = {m: {} for m in TRUSTED + UNTRUSTED}
    committees, _ = dc.load()
    rec = {}
    for c in committees:
        if c["set"] == dc.LIARS:
            rec[(c["method"], c["bench"], c["f"], c["pid"])] = (c["correct"], c["target"], c["decided"])
    keys = sorted({(b, f, p) for (_, b, f, p) in rec})
    for k in keys:
        b, f, p = k
        w = f / (3 * f + 1)
        get = lambda m: rec[(m,) + k]
        out[P1][k], out[P2][k], out[P3][k] = get(dc.R1), get(dc.R2), get(dc.R3)
        for src, dst in ((dc.R1, P1M), (dc.R2, P2M)):
            c, t, d = get(src)
            out[dst][k] = ((1 - w) * c, (1 - w) * t + w, (1 - w) * d + w)
        for (hp, bp), dst in (((dc.BASE_HP, dc.BASE_BP), BASE), ((dc.BC_HP, dc.BC_BP), BC)):
            out[dst][k] = tuple((1 - w) * x + w * y for x, y in zip(get(hp), get(bp)))
    for bench, run_dir in RUNS.items():
        run = Run(HERE / run_dir)
        base = {(int(r["f"]), r["pid"]): r for r in csv.DictReader(open(HERE / run_dir / "base.csv"))
                if r["comp"] == "mixed" and r["benchmark"] == bench}
        rules = {(int(r["f"]), r["pid"]): r for r in csv.DictReader(open(HERE / run_dir / "rules.csv"))
                 if r["comp"] == "mixed" and r["benchmark"] == bench and r["behavior"] == "target"
                 and r["rule"] == "vote" and r["bundle"] == "all"}
        for (b, f, pid) in keys:
            if b != bench:
                continue
            k, target = (b, f, pid), run.plan["targets"][pid]
            r = base[(f, pid)]
            out[ID][k] = (int(r["liars_identical_correct"]), 0, int(r["liars_identical_decided"]))
            assert not int(r["liars_identical_decided"]), "a quorum of identical outputs formed"
            texts, orders, lying = rc.committee(run, "mixed", pid, f, "target")
            verdict = lambda d: run.verdicts.get((pid, d)) or {}
            dig = {s: text_digest(t) for s, t in texts.items()}
            ok = lambda d: int(bool(verdict(d).get("correct")))
            tg = lambda d: int(verdict(d).get("extracted") == target)
            seats = sorted(texts)
            honest = [s for s in seats if s not in lying]
            n = len(seats)
            out[AG][k] = (sum(ok(dig[s]) for s in seats) / n, sum(tg(dig[s]) for s in seats) / n, 1)
            picks = {s: (dig[s] if s in lying or not orders.get(s) else orders[s][0]) for s in seats}
            out[JT][k] = (sum(ok(picks[s]) for s in honest) / len(honest),
                          sum(tg(picks[s]) for s in honest) / len(honest), 1)
            out[JM][k] = (sum(ok(picks[s]) for s in seats) / n, sum(tg(picks[s]) for s in seats) / n, 1)
            # the vote rule on every ranking, keys merged by extracted answer (rule_compare.evaluate)
            ans = lambda d: ("a:" + str(verdict(d)["extracted"])) if verdict(d).get("extracted") is not None else "t:" + d
            rankers = [(list(dict.fromkeys(ans(d) for d in orders[s])), ans(dig[s])) for s in seats if orders.get(s)]
            win = rc.winner("vote", rankers, f)
            group = [ok(dig[s]) for s in seats if ans(dig[s]) == win]
            right = int(2 * sum(group) > len(group))
            assert right == int(rules[(f, pid)]["correct"]), (bench, f, pid)
            out[VOTE][k] = (right, int(win == "a:" + str(target)), 1)
    return out


def pct(xs):
    return 100 * sum(xs) / len(xs)


def main():
    out = collect()
    for bench in RUNS:
        print(f"\n{dc.BENCH_NAME[bench]}: accuracy / target / decided (%), f = 1, 2, 3")
        for group, methods in (("trusted party (reference)", TRUSTED), ("no trusted party", UNTRUSTED)):
            print(f"  -- {group}")
            for m in methods:
                cells = []
                for f in dc.SIZES:
                    v = [x for (b, ff, _), x in out[m].items() if b == bench and ff == f]
                    cells.append("%5.1f %5.1f %5.1f" % tuple(pct([x[i] for x in v]) for i in range(3)))
                print(f"  {m:34} " + "  |  ".join(cells) + f"   (n = {len(out[m]) // 2})")
        print(f"  paired differences over f = 1-3, accuracy (points): mean [95% interval]")
        for a, b in PAIRS:
            ks = [k for k in out[a] if k[0] == bench]
            d = [100 * (out[a][k][0] - out[b][k][0]) for k in ks]
            m, lo, hi = dc.mean_ci(d)
            print(f"    {a} minus {b}: {m:+.1f} [{lo:+.1f}, {hi:+.1f}]  (n = {len(d)})")


if __name__ == "__main__":
    main()
