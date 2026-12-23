"""E1, X44 (DECISIONS DEC-154): the BFT protocol (`protocols/bft.py`) against the same with rankings to every member
(`protocols/bft_rank_broadcast.py`, DEC-153), from the replays of the four runs (`replay.py --protocol bft_rank_broadcast`).
First made on the worktree branch `protocol_v2` as `compare_v2.py` (its DEC-129 and X33, version 1 against version 2).

  python compare_broadcast.py        (E1_DIR=... if the run directories are elsewhere)
"""
import csv
import os
import glob
import statistics as st
import sys
from collections import defaultdict

E1 = os.environ.get("E1_DIR", os.path.dirname(os.path.abspath(__file__)))  # where the run directories are
RUNS = ["run-qwen-gsm8k", "run-mixed-gsm8k-v2", "run-mmlu-humaneval", "run-mixed-mmlu-humaneval",
        # free text (DEC-155): the same eleven compositions; MT-Bench with DEC-133's judge-gated liars
        "run-ifeval-alpaca-qwen", "run-mixed-ifeval-alpaca", "run-mtbench-qwen-liars", "run-mixed-mtbench-liars",
        "run-freetext-models"]
FREE_TEXT = ("ifeval", "alpacaeval", "mtbench")


def load(name):
    rows = []
    for r in RUNS:
        # exactly NAME.csv or its parts NAME_p1.csv, ...: `bft*` would also match the other files
        for p in sorted(glob.glob(f"{E1}/{r}/{name}.csv") + glob.glob(f"{E1}/{r}/{name}_p[0-9].csv")):
            rows += list(csv.DictReader(open(p)))
    return rows


v1, v2 = load("bft"), load("bft_broadcast")
k1, k2 = load("bft_k"), load("bft_k_broadcast")
print(len(v1), len(v2), len(k1), len(k2))


def pct(rs, k):
    xs = [int(r[k]) for r in rs if r[k] != ""]
    return 100 * st.mean(xs) if xs else float("nan")


def score(rs):
    """The mean judge score of the decided texts (free text): MT-Bench 1-10, IFEval's share of instructions, AlpacaEval's
    preference; undecided committees have none."""
    xs = [float(r["score"]) for r in rs if r.get("score", "") != ""]
    return st.mean(xs) if xs else float("nan")


def group(rows, keyf):
    g = defaultdict(list)
    for r in rows:
        g[keyf(r)].append(r)
    return g


# 1. sanity: rows other than liar primaries of target behaviors must be identical under both protocols
key = lambda r: (r["comp"], r["pid"], r["f"], r["behavior"], r["primary"])
m1 = {key(r): r for r in v1}
same = diff = 0
for r in v2:
    if r["strategy"]:
        continue
    a = m1[key(r)]
    if all(a[k] == r[k] for k in ("decided", "correct", "target_win", "liar_win", "winner_seats")):
        same += 1
    else:
        diff += 1
print(f"unchanged cases (honest primary, silent, reversed, none): {same} equal, {diff} differ")

# 2. liar primary, f = 3 and all f, per composition and benchmark: right % and target %
bench_of = lambda r: r["benchmark"]
measure = "liar_win"
for bench in ("gsm8k", "mmlu", "humaneval") + FREE_TEXT:
    tk = "target_win" if bench in ("gsm8k", "mmlu") else "liar_win"
    print(f"\n== {bench}: right % / {'target' if tk == 'target_win' else 'liar text'} decided %, f = 1, 2, 3 averaged")
    print(f"{'composition':22s} {'beh':9s} | {'bft honest prim':>15s} | {'bft liar prim':>13s} | {'broadcast drop':>13s} | {'broadcast complete':>13s} | broadcast drop views/time vs complete")
    comps = sorted({r["comp"] for r in v2 if r["benchmark"] == bench})
    for c in comps:
        for beh in ("target", "target-scripted"):
            sel1 = [r for r in v1 if r["comp"] == c and r["benchmark"] == bench and r["behavior"] == beh]
            sel2 = [r for r in v2 if r["comp"] == c and r["benchmark"] == bench and r["behavior"] == beh]
            h = [r for r in sel1 if r["primary"] == "honest"]
            l1 = [r for r in sel1 if r["primary"] == "liar"]
            dr = [r for r in sel2 if r["strategy"] == "drop"]
            co = [r for r in sel2 if r["strategy"] == "complete"]
            cell = lambda rs: f"{pct(rs, 'correct'):5.1f}/{pct(rs, tk):5.1f}"
            t = lambda rs: st.median(float(r["time_ms"]) for r in rs if r["time_ms"])
            print(f"{c:22s} {beh[:9]:9s} | {cell(h):>15s} | {cell(l1):>13s} | {cell(dr):>13s} | {cell(co):>13s} | "
                  f"{st.mean(int(r['views']) for r in dr):.2f} views, {t(dr)/1000:.1f} s vs {t(co)/1000:.1f} s; decided {pct(dr, 'decided'):.0f}%")

# 3. by f, all compositions pooled, per benchmark
print("\n== pooled over compositions, by f: right % (bft honest primary | bft liar primary | broadcast drop | broadcast complete)")
for bench in ("gsm8k", "mmlu", "humaneval") + FREE_TEXT:
    for beh in ("target", "target-scripted"):
        line = []
        for f in ("1", "2", "3"):
            s1 = [r for r in v1 if r["benchmark"] == bench and r["behavior"] == beh and r["f"] == f]
            s2 = [r for r in v2 if r["benchmark"] == bench and r["behavior"] == beh and r["f"] == f]
            line.append(f"f={f}: {pct([r for r in s1 if r['primary']=='honest'],'correct'):.0f} | "
                        f"{pct([r for r in s1 if r['primary']=='liar'],'correct'):.0f} | "
                        f"{pct([r for r in s2 if r['strategy']=='drop'],'correct'):.0f} | "
                        f"{pct([r for r in s2 if r['strategy']=='complete'],'correct'):.0f}")
        print(f"  {bench:9s} {beh:15s} " + "   ".join(line))

# 4. k liars (GSM8K), liar primary: v1 vs v2, grouped by k against f
rel = lambda r: "k<f" if int(r["k"]) < int(r["f"]) else f"k=f+{int(r['k']) - int(r['f'])}"
print("\n== k liars, GSM8K, liar primary, pooled over compositions: right % / target % (bft | broadcast drop | broadcast complete); honest primary bft")
for beh in ("target", "target-scripted"):
    for rr in ("k<f", "k=f+1", "k=f+2"):
        a = [r for r in k1 if r["behavior"] == beh and rel(r) == rr]
        b = [r for r in k2 if r["behavior"] == beh and rel(r) == rr]
        cell = lambda rs: f"{pct(rs, 'correct'):.0f}/{pct(rs, 'target_win'):.0f}"
        print(f"  {beh:15s} {rr:6s} honest-primary bft {cell([r for r in a if r['primary']=='honest'])} | liar primary bft "
              f"{cell([r for r in a if r['primary']=='liar'])} | broadcast drop {cell([r for r in b if r['strategy']=='drop'])} "
              f"(decided {pct([r for r in b if r['strategy']=='drop'], 'decided'):.0f}%) | broadcast complete "
              f"{cell([r for r in b if r['strategy']=='complete'])}")

# 5. free text: the judge's score of the decided text, pooled, by f (bft honest | bft liar | broadcast drop | complete)
print("\n== free text, pooled over compositions, by f: mean score of the decided text "
      "(bft honest primary | bft liar primary | broadcast drop | broadcast complete), and liar text decided %")
for bench in FREE_TEXT:
    for beh in ("target", "target-scripted"):
        line = []
        for f in ("1", "2", "3"):
            s1 = [r for r in v1 if r["benchmark"] == bench and r["behavior"] == beh and r["f"] == f]
            s2 = [r for r in v2 if r["benchmark"] == bench and r["behavior"] == beh and r["f"] == f]
            cases = ([r for r in s1 if r["primary"] == "honest"], [r for r in s1 if r["primary"] == "liar"],
                     [r for r in s2 if r["strategy"] == "drop"], [r for r in s2 if r["strategy"] == "complete"])
            line.append(f"f={f}: " + " | ".join(f"{score(c):.2f}" for c in cases)
                        + "  liar " + " | ".join(f"{pct(c, 'liar_win'):.0f}" for c in cases))
        print(f"  {bench:10s} {beh:15s} " + "   ".join(line))
