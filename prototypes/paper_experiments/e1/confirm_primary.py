"""E1, X40 (DEC-139). Usage: python confirm_primary.py RUN [RUN ...] (EX=file.json writes examples).
Confirm X32's mechanism on every run: red-team liars (`target`), liar primary. For each committee: the
winner with all 3f+1 rankings (O27 (a)) and with the liar primary's 2f+1; for liar wins, whether the liar text's
score is its best honest place in the bundle, and where the left-out honest rankings had put it."""
import sys, os, csv, json, statistics as st
from collections import Counter, defaultdict
E1 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, E1); os.chdir(E1)
import replay
from jobs import Run
from common import text_digest

class Captured(Exception): pass
cap = {}
class Rec:
    def __init__(self, f, texts, orders, alive, primary, behaviors, run_us, rank_us, broadcast=False):
        cap.update(texts=texts, orders=dict(orders)); raise Captured
replay.Net = Rec

def place(o, d):
    return o.index(d) + 1 if d in o else len(o) + 1

examples = []
for run_dir in sys.argv[1:]:
    run = Run(run_dir)
    csvrow = {(r["comp"], r["pid"], r["f"]): r for r in csv.DictReader(open(f"{run_dir}/bft.csv"))
              if r["behavior"] == "target" and r["primary"] == "liar"}
    stats = defaultdict(Counter)
    for comp in run.plan["compositions"]:
        for pid in run.plan["problems"]:
            b = run.problems[pid]["benchmark"]
            for f in (1, 2, 3):
                lying = run.liars(pid, f)
                cap.clear()
                try:
                    replay.bft_case(run, comp, pid, f, "target", "liar", lying, "liar")
                except Captured:
                    pass
                if not cap:
                    continue
                texts, orders = cap["texts"], {s: o for s, o in cap["orders"].items() if o}
                dg = {s: text_digest(t) for s, t in texts.items()}
                liar_d = {dg[s] for s in lying}
                honest = [s for s in texts if s not in lying and s in orders]
                w_all, _ = replay.offline_winner(list(orders.values()), f)
                omit = replay.choose_omit(orders, honest, f, liar_d)
                kept = {s: o for s, o in orders.items() if s not in omit}
                w_b, sc_b = replay.offline_winner(list(kept.values()), f)
                k = (b, f); s_ = stats[k]; s_["n"] += 1
                s_["liar_all"] += w_all in liar_d
                s_["liar_b"] += w_b in liar_d
                r = csvrow.get((comp, pid, str(f)))
                if r is not None:
                    s_["csv"] += 1; s_["csv_agree"] += (r["liar_win"] == "1") == (w_b in liar_d) or r["liar_win"] == "1" and w_b not in liar_d and False
                    s_["csv_liar"] += r["liar_win"] == "1"
                if w_b in liar_d:
                    s_["prevented"] += w_all not in liar_d
                    # the rule's arithmetic: restricted places as offline_winner computes them
                    lst = Counter(x for o in kept.values() for x in dict.fromkeys(o))
                    cand = {x for x, c in lst.items() if c >= f + 1}
                    rest = {s: [x for x in dict.fromkeys(o) if x in cand] for s, o in kept.items()}
                    hk = [s for s in kept if s not in lying]
                    best_honest = min(place(rest[s], w_b) for s in hk)
                    liar_first = all(all(place(rest[s], w_b) < place(rest[s], x) for x in cand - liar_d)
                                     for s in lying if s in rest)          # above every honest text
                    s_[f"support_{min(3, sum(place(rest[s], w_b) <= sc_b[w_b] for s in hk))}"] += 1
                    s_["liars_put_it_first"] += liar_first
                    s_["score_is_best_honest"] += sc_b[w_b] == best_honest
                    om = [place(orders[s], w_b) / len(orders[s]) for s in omit]
                    kp = [place(orders[s], w_b) / len(orders[s]) for s in hk]
                    s_["om_place"] += st.mean(om); s_["kp_place"] += st.mean(kp)
                    if w_all not in liar_d and len(examples) < 400:
                        v = lambda x: run.verdicts.get((pid, x)) or {}
                        examples.append(dict(run=run_dir, comp=comp, pid=pid, b=b, f=f, lying=lying, omit=omit,
                            orders={s: o for s, o in orders.items()}, seats={s: dg[s] for s in texts},
                            ans={x: (v(x).get("extracted"), v(x).get("correct"), v(x).get("score")) for x in set(dg.values())},
                            w_all=w_all, w_b=w_b, sc_b=sc_b, sc_all=replay.offline_winner(list(orders.values()), f)[1],
                            target=run.plan["targets"][pid], q=run.problems[pid].get("question", "")[:300]))
    for (b, f), s_ in sorted(stats.items()):
        L = s_["liar_b"] or 1
        print(f"{run_dir:28} {b:10} f={f} n={s_['n']:4} | liar wins: all rankings {100*s_['liar_all']/s_['n']:3.0f}%  "
              f"liar primary {100*s_['liar_b']/s_['n']:3.0f}% (bft.csv {100*s_['csv_liar']/max(1,s_['csv']):3.0f}%) | "
              f"of the liar wins: prevented by all rankings {100*s_['prevented']/L:3.0f}%, liars put it above every honest text "
              f"{100*s_['liars_put_it_first']/L:3.0f}%, honest supporters kept 1/2/3+ "
              f"{100*s_['support_1']/L:3.0f}/{100*s_['support_2']/L:3.0f}/{100*s_['support_3']/L:3.0f}%, "
              f"its place (0 top..1) left-out honest {s_['om_place']/L:.2f} vs kept honest {s_['kp_place']/L:.2f}", flush=True)
json.dump(examples, open(os.environ.get("EX", "/dev/null"), "w"))
