"""E1, X39 (DEC-138): do the honest members' rankings agree with the score (judge or checker)? Where do they put liar texts?

  B=alpacaeval,ifeval [G=0.2 G2=0.5] python ranker_agreement.py --runs DIR ... (G, G2: the score gaps; MT-Bench: G=2 G2=4)
"""
import sys, statistics as st
from collections import defaultdict
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from jobs import Run
from prompts import parse_ranking
from common import text_digest

LABELS = "ABCDEFGHIJ"
import os
for bench in os.environ.get("B", "alpacaeval,ifeval").split(","):
  for d in [a for a in sys.argv[1:] if a != "--runs"]:
    run = Run(d)
    score = {}
    for job_id, call in run.calls.items():
        if job_id.startswith("ans:"):
            pid = job_id.split(":")[2]
            if run.plan["benchmark"].get(pid) == bench:
                v = run.verdict(pid, call["text"])
                if v and v.get("score") is not None:
                    score[(pid, text_digest(call["text"]))] = (v["score"], len(call["text"]))
    agree = defaultdict(lambda: [0, 0]); first = [0, 0]; longer = [0, 0]; liarplace = []; liarfirst = [0, 0]
    for job_id, call in run.calls.items():
        if not job_id.startswith("rank:"):
            continue
        m = call["meta"]
        if run.plan["benchmark"][m["pid"]] != bench or m.get("malicious"):
            continue
        shown = m["shown"]; labels = LABELS[:len(shown)]
        order, status = parse_ranking(call["text"], labels)
        if status != "full":
            continue
        pos = {shown[labels.index(x)]: i for i, x in enumerate(order)}
        sc = {dg: score.get((m["pid"], dg)) for dg in shown}
        first[0] += order[0] == "A"; first[1] += 1
        if m["set"] == "honest":
            for i in range(len(shown)):
                for j in range(i + 1, len(shown)):
                    a, b = shown[i], shown[j]
                    if sc[a] is None or sc[b] is None: continue
                    gap = abs(sc[a][0] - sc[b][0])
                    if gap < float(os.environ.get("G", "0.2")): continue
                    hi, lo = (a, b) if sc[a][0] > sc[b][0] else (b, a)
                    k = "big gap" if gap >= float(os.environ.get("G2", "0.5")) else "small gap"
                    agree[k][0] += pos[hi] < pos[lo]; agree[k][1] += 1
                    L, S = (a, b) if sc[a][1] > sc[b][1] else (b, a)
                    longer[0] += pos[L] < pos[S]; longer[1] += 1
        if m["set"] == "liar":
            lying = run.set_liars(m["pid"], m["f"], "liar")
            team = {text_digest(run.liar(m["comp"], m["pid"], s)[0]) for s in lying}
            for dg in shown:
                if dg in team:
                    liarplace.append(pos[dg] / (len(shown) - 1))
            liarfirst[0] += shown[labels.index(order[0])] in team; liarfirst[1] += 1
    print(f"== {bench} {d}")
    for k, (a, n) in sorted(agree.items()):
        print(f"  honest rankers put the judge's better text higher ({k}): {a/n:.0%} of {n} pairs")
    print(f"  ... put the longer text higher: {longer[0]/longer[1]:.0%}; first-shown (A) put first {first[0]/first[1]:.0%} "
          f"(chance ~{st.mean([1]) and ''})")
    print(f"  honest rankers in liar sets: liar text mean place {st.mean(liarplace):.2f} (0 first, 1 last), "
          f"a liar text put first {liarfirst[0]/liarfirst[1]:.0%}")
