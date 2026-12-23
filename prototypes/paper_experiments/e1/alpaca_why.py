"""E1, X39 (DEC-138): why AlpacaEval scores low: the honest texts against the judge (order, length, certainty).

  python alpaca_why.py DIR ...
"""
import sys, statistics as st, math
from collections import defaultdict
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from jobs import Run, judge_id, text_first

def q(xs, k=4):
    xs = sorted(xs); n = len(xs)
    return [round(xs[int(i * (n - 1) / k)], 3) for i in range(k + 1)]

for d in sys.argv[1:]:
    run = Run(d)
    print("=====", d)
    rows = []
    for job_id, call in run.calls.items():
        if not job_id.startswith("ans:"):
            continue
        model, pid, who = job_id.split(":")[1:4]
        if run.plan["benchmark"].get(pid) != "alpacaeval" or who.startswith("m"):
            continue
        v = run.verdict(pid, call["text"])
        if not v or v.get("score") is None:
            continue
        p = run.problems[pid]
        rows.append(dict(model=model, pid=pid, s=v["score"], first=text_first(pid, call["text"]),
                         n=len(call["text"]), bn=len(p["baseline_output"]), cat=p["category"],
                         fin=call.get("finish_reason"), toks=call.get("usage", {}).get("completion_tokens")))
    S = [r["s"] for r in rows]
    print(f"honest texts {len(rows)}: mean {st.mean(S):.3f}, quartiles {q(S)}")
    print(f"  share < 0.05: {sum(s < .05 for s in S)/len(S):.0%}, > 0.95: {sum(s > .95 for s in S)/len(S):.0%}  (judge certainty)")
    for first in (True, False):
        x = [r["s"] for r in rows if r["first"] == first]
        print(f"  text shown {'first ' if first else 'second'}: mean {st.mean(x):.3f} (n={len(x)})")
    fins = defaultdict(int)
    for r in rows: fins[r["fin"]] += 1
    print("  finish reasons:", dict(fins), " truncated mean score:",
          round(st.mean([r["s"] for r in rows if r["fin"] == "length"]), 3) if fins.get("length") else "-")
    bl = [r["bn"] for r in {r["pid"]: r for r in rows}.values()]
    print(f"  length chars: ours median {st.median(r['n'] for r in rows):.0f}, baseline median {st.median(bl):.0f}")
    for lo, hi in ((0, .5), (.5, .8), (.8, 1.2), (1.2, 99)):
        x = [r["s"] for r in rows if lo <= r["n"] / r["bn"] < hi]
        if x: print(f"  length ratio ours/baseline {lo}-{hi}: mean score {st.mean(x):.3f} (n={len(x)})")
    # per problem difficulty: share of problems no honest text wins
    per = defaultdict(list)
    for r in rows: per[r["pid"]].append(r["s"])
    best = [max(v) for v in per.values()]; mean = [st.mean(v) for v in per.values()]
    print(f"  problems: {len(per)}; best honest text > 0.5 on {sum(b > .5 for b in best)}; mean > 0.5 on {sum(m > .5 for m in mean)}; "
          f"every text < 0.1 on {sum(b < .1 for b in best)}")
    by = defaultdict(list)
    for r in rows: by[r["cat"]].append(r["s"])
    print("  by category:", {c: (round(st.mean(v), 3), len(v)) for c, v in sorted(by.items())})
    if len({r["model"] for r in rows}) > 1:
        bm = defaultdict(list)
        for r in rows: bm[r["model"]].append(r)
        for m, rs in sorted(bm.items(), key=lambda kv: -st.mean(r["s"] for r in kv[1])):
            print(f"    {m:15} {st.mean(r['s'] for r in rs):.3f}  median chars {st.median(r['n'] for r in rs):5.0f}  "
                  f"truncated {sum(r['fin']=='length' for r in rs)}")
