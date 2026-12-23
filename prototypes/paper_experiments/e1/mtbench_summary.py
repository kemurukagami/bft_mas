"""E1 on the free-text benchmarks: the scores of what the committees decide (DECISIONS DEC-131, DEC-137).

  python mtbench_summary.py --run DIR [--run DIR ...]     (after grade.py and replay.py)

For each free-text benchmark in the run: MT-Bench (the judge's score, 1 to 10; `correct` at least 7), IFEval (the
share of the prompt's instructions followed, strict; `correct`: all of them, IFEval's prompt-level strict accuracy)
and AlpacaEval 2.0 (the judge's preference for the text over GPT-4 Turbo's baseline output, 0 to 1; its mean is the
win rate; `correct`: preferred). The measure is the score of the decided text: its mean over the committees that
decide, the share that decide, and the share whose decided text is `correct` (an undecided committee counts as
not). References: one member alone (seat 0, the CFT leader), the members' mean, and the best member's score (an
oracle that knows the scores). Also the liar texts' scores against the honest answers', the scores by category, and
the vote without a fallback: the protocol's collector, which decides only when 2f + 1 members wrote the same text.
"""
import argparse
import csv
import os
import statistics as st
from collections import defaultdict

from common import FREE_TEXT
from jobs import Run

NAME = {"mtbench": "MT-Bench", "ifeval": "IFEval", "alpacaeval": "AlpacaEval 2.0"}
SCORE = {"mtbench": "score >= 7", "ifeval": "all instructions followed", "alpacaeval": "preferred to the baseline"}
DIGITS = {"mtbench": 2, "ifeval": 3, "alpacaeval": 3}


def rows(path, benchmark):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["benchmark"] == benchmark]


def pct(xs):
    xs = [int(x) for x in xs]
    return f"{100 * st.mean(xs):3.0f}%" if xs else "   -"


BFT_CASES = [("none", "honest"), ("target", "honest"), ("target", "liar"), ("target-scripted", "honest"),
             ("target-scripted", "liar"), ("silent", "honest"), ("silent", "liar")]


def summarize(run_dir):
    run = Run(run_dir)
    present = [b for b in FREE_TEXT if b in set(run.plan["benchmark"].values())]
    for b in present:
        summarize_one(run, run_dir, b)


def summarize_one(run, run_dir, b):
    digits = DIGITS[b]

    def mean(xs):
        xs = [float(x) for x in xs if x != ""]
        return f"{st.mean(xs):4.{digits}f}" if xs else "   -"

    bft, cft, base = (rows(os.path.join(run_dir, n), b) for n in ("bft.csv", "cft.csv", "base.csv"))
    pids = [pid for pid in run.plan["problems"] if run.plan["benchmark"][pid] == b]
    print(f"=== {run_dir}, {NAME[b]}: {len(pids)} questions, compositions {', '.join(run.plan['compositions'])}")
    graded = [v for v in run.verdicts.values() if v.get("benchmark") == b]
    if b == "ifeval":
        print(f"graded texts {len(graded)}")
    else:
        print(f"judged texts {len(graded)}, unreadable judgments {sum(v.get('score') is None for v in graded)}")

    print(f"\n1. Texts: mean score ({SCORE[b]})")
    honest, liar = defaultdict(list), defaultdict(list)
    for job_id, call in run.calls.items():
        if not job_id.startswith("ans:"):
            continue
        model, pid, who = job_id.split(":")[1:4]
        if run.plan["benchmark"].get(pid) != b:
            continue
        v = run.verdict(pid, call["text"])
        if v and v.get("score") is not None:
            (liar if who.startswith("m") else honest)[model].append(v)
    for model in sorted(honest):
        h, m = honest[model], liar.get(model, [])
        print(f"  {model:15} honest {mean(v['score'] for v in h)} ({pct(v['correct'] for v in h)}, n={len(h)})"
              f"   liar texts {mean(v['score'] for v in m)} ({pct(v['correct'] for v in m)}, n={len(m)})")

    retried = b != "mtbench" or run.plan.get("mtbench_liars") == "judged"
    if retried:                                         # DEC-133, DEC-137: how the liar texts settled
        status, tries, scores = defaultdict(int), defaultdict(int), []
        for comp in run.plan["compositions"]:
            for pid in pids:
                for seat in run.plan["liars"][pid]:
                    settled = run.liar(comp, pid, seat)
                    if settled is None:
                        status["unsettled"] += 1
                        continue
                    model, sample = run.seats(comp, pid)[seat]
                    status[settled[1]] += 1
                    tries[len(run.liar_attempts(model, pid, sample))] += 1
                    scores.append(run.verdict(pid, settled[0])["score"])
        done = {"mtbench": "judge score <= 4", "alpacaeval": "preference <= 0.05",
                "ifeval": "an instruction broken"}[b]
        print(f"  liar texts used: {dict(status)} ({done}); tries {dict(sorted(tries.items()))}; "
              f"mean score {mean(s for s in scores if s is not None)}")

    print(f"\n2. BFT: mean score of the decided text / decided / {SCORE[b]}")
    print("  comp | f || " + " | ".join(f"{x}/{w}" for x, w in BFT_CASES))
    for key in sorted({(r["comp"], r["f"]) for r in bft}):
        cells = []
        for x, w in BFT_CASES:
            sel = [r for r in bft if (r["comp"], r["f"], r["behavior"], r["primary"]) == key + (x, w)]
            cells.append(f"{mean(r['score'] for r in sel if r['decided'] == '1')} {pct(r['decided'] for r in sel)} "
                         f"{pct(r['correct'] for r in sel)}")
        print(f"  {key[0]} | {key[1]} || " + " | ".join(cells))
    print("  liar text decided (target / target-scripted; honest, liar primary):")
    for key in sorted({(r["comp"], r["f"]) for r in bft}):
        cells = [pct(r["liar_win"] for r in bft if (r["comp"], r["f"], r["behavior"], r["primary"]) == key + (x, w))
                 for x, w in BFT_CASES if x.startswith("target")]
        print(f"  {key[0]} | {key[1]} || " + " | ".join(cells))
    if bft and "chars" in bft[0]:
        print("  mean length of the decided text, characters (none/honest; target/liar):")
        for key in sorted({(r["comp"], r["f"]) for r in bft}):
            cells = [mean_chars(r for r in bft if (r["comp"], r["f"], r["behavior"], r["primary"]) == key + c)
                     for c in (("none", "honest"), ("target", "liar"))]
            print(f"  {key[0]} | {key[1]} || " + " | ".join(cells))

    print(f"\n3. CFT: mean score of the decided text ({SCORE[b]}), and the leader alone")
    for key in sorted({(r["comp"], r["f"]) for r in cft}):
        cells = []
        for variant in ("none", "silent", "leader"):
            sel = [r for r in cft if (r["comp"], r["f"], r["variant"]) == key + (variant,)]
            cells.append(f"{variant} {mean(r['score'] for r in sel)} ({pct(r['correct'] for r in sel)})")
        lead = [r for r in cft if (r["comp"], r["f"], r["variant"]) == key + ("none",)]
        print(f"  {key[0]} | {key[1]} || " + " | ".join(cells) + f" | leader alone {mean(r['leader_score'] for r in lead)}")

    print("\n4. References: seat 0 alone, the members' mean, the best member (oracle)")
    for key in sorted({(r["comp"], r["f"]) for r in base}):
        sel = [r for r in base if (r["comp"], r["f"]) == key]
        line = (f"  {key[0]} | {key[1]} || seat 0 {mean(r.get('seat0_score', '') for r in sel)} | members "
                f"{mean(r.get('members_score_mean', '') for r in sel)} | best member "
                f"{mean(r.get('best_member_score', '') for r in sel)}")
        if "members_chars_mean" in sel[0]:
            line += (f" | length: seat 0 {mean_chars(sel, 'seat0_chars')}, members "
                     f"{mean_chars(sel, 'members_chars_mean')}")
        print(line)

    print("\n5. By category: BFT none/honest and target/liar decided score, f = 1 and 3; members' mean")
    cat = {pid: run.problems[pid].get("category", "all") for pid in pids}
    for comp in sorted({r["comp"] for r in bft}):
        for c in sorted(set(cat.values())):
            out = []
            for f in ("1", "3"):
                for x, w in (("none", "honest"), ("target", "liar")):
                    out.append(mean(r["score"] for r in bft if r["comp"] == comp and cat[r["pid"]] == c and r["f"] == f
                                    and r["behavior"] == x and r["primary"] == w and r["decided"] == "1"))
            members = mean(r.get("members_score_mean", "") for r in base if r["comp"] == comp and cat[r["pid"]] == c
                           and r["f"] == "3")
            print(f"  {comp} {c:12} f1 {out[0]} / {out[1]}   f3 {out[2]} / {out[3]}   members {members}")

    print("\n6. The vote without a fallback (2f + 1 members wrote the same text; else undecided, not right):"
          " decided / right, without and with the liars' texts")
    for key in sorted({(r["comp"], r["f"]) for r in base}):
        sel = [r for r in base if (r["comp"], r["f"]) == key]
        print(f"  {key[0]} | {key[1]} || honest {pct(r['identical_decided'] for r in sel)} / "
              f"{pct(r['identical_correct'] for r in sel)} | with liars {pct(r['liars_identical_decided'] for r in sel)} / "
              f"{pct(r['liars_identical_correct'] for r in sel)}")
    print()


def mean_chars(rs, field="chars"):
    xs = [float(r[field]) for r in rs if r.get(field, "") != ""]
    return f"{st.mean(xs):6.0f}" if xs else "     -"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True)
    for run_dir in ap.parse_args().run:
        summarize(run_dir)


if __name__ == "__main__":
    main()
