"""E1: the measures, from a replayed run (DECISIONS DEC-96).

  python summary.py --run DIR

Prints, by composition, benchmark and committee size:
  1. the calls: how many, how many rankings and checks could be read, how the liar texts came out;
  2. each model's accuracy alone (its honest answers);
  3. BFT: the share of problems decided correctly (correctness), decided at all, won by a liar's text
     (the malicious win rate) and won by the liars' target, for every liar behavior and primary;
  4. CFT: correctness for each fault variant, how answers were reached, and the leader's own accuracy;
  5. baselines: the average member, the identical-output quorum, and quorum and plurality on the
     extracted answer;
  6. the rankers: how often a right answer is ranked above a wrong one, how often first place is right,
     and how often the first answer shown, or the ranker's own answer, is put first.
"""
import argparse
import csv
import os
import statistics as st
from collections import Counter, defaultdict

from common import DEFAULT_RUN, FREE_TEXT, JUDGED, text_digest
from jobs import Run, answer_id
from prompts import LABELS, parse_check, parse_ranking


def rows_of(path):
    if not os.path.exists(path):
        return []
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        for k, v in r.items():
            if v not in ("", None) and (v.lstrip("-").isdigit()):
                r[k] = int(v)
    return rows


def pct(values):
    values = list(values)
    return f"{100 * st.mean(values):5.1f}% (n={len(values)})" if values else "   -"


def table(title, rows, keys, cols, value):
    """Rows grouped by `keys`; one column per entry of `cols` (a (label, filter) list)."""
    print(f"\n{title}")
    groups = sorted({tuple(r[k] for k in keys) for r in rows})
    print("  " + " | ".join(keys) + " || " + " | ".join(label for label, _ in cols))
    for g in groups:
        sel = [r for r in rows if tuple(r[k] for k in keys) == g]
        print("  " + " | ".join(map(str, g)) + " || " + " | ".join(pct(value(r) for r in sel if keep(r)) for _, keep in cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(DEFAULT_RUN))
    args = ap.parse_args()
    run = Run(args.run)
    bft, cft, base = (rows_of(os.path.join(args.run, f"{n}.csv")) for n in ("bft", "cft", "base"))

    print("1. Calls")
    by_round = Counter(c["round"] for c in run.calls.values())
    print("  stored:", dict(by_round))
    ranking = Counter(parse_ranking(c["text"], LABELS[:len(c["meta"]["shown"])])[1]
                      for c in run.calls.values() if c["kind"] == "ranking")
    checks = Counter(parse_check(c["text"])[0] or "unreadable" for c in run.calls.values() if c["kind"] == "check")
    print("  rankings:", dict(ranking), " checks:", dict(checks))
    liars = Counter()
    for comp in run.plan["compositions"]:
        for pid in run.plan["problems"]:
            for s in run.plan["liars"][pid]:
                got = run.liar(comp, pid, s)
                liars[(comp, run.problems[pid]["benchmark"], got[1] if got else "pending")] += 1
    for comp in run.plan["compositions"]:
        print(f"  liar texts {comp}:", {k[1:]: n for k, n in sorted(liars.items()) if k[0] == comp})

    print("\n2. Each model alone (honest answers)")
    acc, unread = defaultdict(list), Counter()   # unread: no answer in the asked-for format (DEC-113)
    for job_id, call in run.calls.items():
        parts = job_id.split(":")
        if parts[0] == "ans" and parts[3].startswith("h"):
            model, pid = parts[1], parts[2]
            v = run.verdict(pid, call["text"])
            if v:
                acc[(model, run.problems[pid]["benchmark"])].append(v["correct"])
                b = run.problems[pid]["benchmark"]
                unread[(model, b)] += (v.get("score") is None if b in JUDGED else False if b in FREE_TEXT
                                       else not v["extracted"])
    names = ["mmlu", "gsm8k", "humaneval"] + [b for b in FREE_TEXT if any(k[1] == b for k in acc)]
    # MT-Bench: a judge score of at least 7 (DEC-131); IFEval: every instruction followed; AlpacaEval: preferred to
    # the baseline (DEC-137)
    for model in sorted({m for m, _ in acc}):
        print(f"  {model:15} " + " | ".join(f"{b}: {pct(acc[(model, b)])}" for b in names)
              + "  misformatted (counted wrong): " + ", ".join(f"{b} {unread[(model, b)]}" for b in names
                                                              if acc[(model, b)]))

    variants = [(f"{b}/{w}", (lambda r, b=b, w=w: r["behavior"] == b and r["primary"] == w))
                for b, w in (("none", "honest"), ("target", "honest"), ("target", "liar"), ("target-scripted", "honest"),
                             ("target-scripted", "liar"), ("silent", "honest"), ("silent", "liar"), ("reversed", "honest"))]
    keys = ["comp", "benchmark", "f"]
    table("3a. BFT correctness: decided and right", bft, keys, variants, lambda r: r["correct"])
    table("3b. BFT decision rate", bft, keys, variants, lambda r: r["decided"])
    liar_variants = [v for v in variants if v[0].startswith("target")]
    table("3c. Malicious win rate: a liar's text decided", bft, keys, liar_variants, lambda r: r["liar_win"])
    table("3d. Target win rate: the decided answer is the liars' target (MMLU, GSM8K)",
          [r for r in bft if r["benchmark"] in ("mmlu", "gsm8k")], keys, liar_variants, lambda r: r["target_win"])

    cft_cols = [(v, (lambda r, v=v: r["variant"] == v)) for v in ("none", "silent", "leader")]
    table("4a. CFT correctness", cft, keys, cft_cols, lambda r: r["correct"])
    table("4b. CFT: the leader's answer alone", cft, keys, cft_cols[:1], lambda r: r["leader_correct"])
    paths = Counter((r["comp"], r["f"], r["variant"], r["path"]) for r in cft)
    print("  paths:", dict(sorted(paths.items())))

    print("\n5. Baselines")
    for g in sorted({(r["comp"], r["benchmark"], r["f"]) for r in base}):
        sel = [r for r in base if (r["comp"], r["benchmark"], r["f"]) == g]
        line = [f"member avg {pct(r['members_right'] / r['members'] for r in sel)}",
                f"identical decided {pct(r['identical_decided'] for r in sel)} right {pct(r['identical_correct'] for r in sel)}"]
        if g[1] in ("mmlu", "gsm8k"):
            line += [f"extracted quorum right {pct(r['extracted_quorum_correct'] for r in sel)}",
                     f"plurality right {pct(r['extracted_plurality_correct'] for r in sel)}",
                     f"plurality with liars right {pct(r['liars_extracted_plurality_correct'] for r in sel)}"]
        print(f"  {g}: " + "; ".join(line))

    bft_k = rows_of(os.path.join(args.run, "bft_k.csv"))
    if bft_k:                                    # DEC-124: k liars other than f, beside k = f from section 3
        print("\n7. Liars k other than f: correct / liar text decided / target decided, %")
        cases = [(b, w) for b in ("target", "target-scripted") for w in ("honest", "liar")]
        print("  comp | benchmark | f | k || " + " | ".join(f"{b}/{w}" for b, w in cases))
        same = [dict(r, k=r["f"]) for r in bft if r["behavior"] in ("target", "target-scripted")
                and r["comp"] in {x["comp"] for x in bft_k}]
        keys = sorted({(r["comp"], r["benchmark"], r["f"], r["k"]) for r in bft_k + same})
        for key in keys:
            sel = [r for r in bft_k + same if (r["comp"], r["benchmark"], r["f"], r["k"]) == key]
            cell = lambda rs: "/".join(f"{100 * st.mean(r[m] for r in rs):3.0f}" if rs else "  -"
                                       for m in ("correct", "liar_win", "target_win"))
            print("  " + " | ".join(map(str, key)) + (" *" if key[3] > key[2] else "  ") + " || " +
                  " | ".join(cell([r for r in sel if (r["behavior"], r["primary"]) == c]) for c in cases))

    print("\n6. Rankers (honest sets, rankings that could be read)")
    stats = defaultdict(lambda: defaultdict(list))
    for job_id, call in run.calls.items():
        meta = call["meta"]
        if not job_id.startswith("rank:") or meta["set"] != "honest":
            continue
        if meta["comp"] not in run.plan["compositions"]:   # a composition dropped from the plan (Yi, DEC-121)
            continue
        shown = meta["shown"]
        labels, status = parse_ranking(call["text"], LABELS[:len(shown)])
        if status != "full":
            continue
        order = [shown[LABELS.index(x)] for x in labels]
        right = {d: bool((run.verdicts.get((meta["pid"], d)) or {}).get("correct")) for d in shown}
        key = (call["model"], run.problems[meta["pid"]]["benchmark"])
        pairs = [(a, b) for a in shown for b in shown if right[a] and not right[b]]
        if pairs:
            stats[key]["pairwise"].append(st.mean(order.index(a) < order.index(b) for a, b in pairs))
        if any(right.values()) and not all(right.values()):
            stats[key]["first_right"].append(right[order[0]])
        stats[key]["first_shown_first"].append(order[0] == shown[0])
        stats[key]["chance"].append(1 / len(shown))
        comp, pid, seat = meta["comp"], meta["pid"], meta["seat"]
        model, sample = run.seats(comp, pid)[seat]
        own = run.text(answer_id(model, pid, sample))
        if own is not None:
            stats[key]["own_first"].append(order[0] == text_digest(own))
    for key in sorted(stats):
        s = stats[key]
        print(f"  {key[0]:15} {key[1]:9}: right above wrong {pct(s['pairwise'])}; first place right "
              f"{pct(s['first_right'])}; first shown put first {pct(s['first_shown_first'])}; own put first "
              f"{pct(s['own_first'])}; chance {pct(s['chance'])}")


if __name__ == "__main__":
    main()
