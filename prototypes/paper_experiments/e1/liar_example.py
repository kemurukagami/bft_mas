"""E1 (DEC-142): find GSM8K BFT committees where red-team liars with a liar primary win but would lose with all
rankings, and write one (texts, rankings, the bundle, the rule's scores) as JSON.
  python liar_example.py RUN COMP F INDEX OUT.json      (e.g. run-qwen-gsm8k same-qwen7b 1 0 ex.json)"""
import sys, os, json
START = os.getcwd()
E1 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, E1); os.chdir(E1)
import replay
from jobs import Run
from common import text_digest
from prompts import LABELS
class Captured(Exception): pass
cap = {}  # liar_example.py (DEC-142): one committee where a liar primary turns an honest win into a liar win
class Rec:
    def __init__(self, f, texts, orders, alive, primary, behaviors, run_us, rank_us, broadcast=False):
        cap.update(texts=texts, orders=dict(orders), primary=primary,
                   omit=[s for b in behaviors.values() for s in getattr(b, "omit", ())]); raise Captured
replay.Net = Rec
run_dir, comp, f, want = os.path.abspath(os.path.join(START, sys.argv[1])), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
out_path = os.path.abspath(os.path.join(START, sys.argv[5]))
run = Run(run_dir)
found = []
for pid in run.plan["problems"]:
    if run.problems[pid]["benchmark"] != "gsm8k": continue
    lying = run.liars(pid, f); cap.clear()
    try: replay.bft_case(run, comp, pid, f, "target", "liar", lying, "liar")
    except Captured: pass
    if not cap: continue
    texts, orders = cap["texts"], {s: o for s, o in cap["orders"].items() if o}
    dg = {s: text_digest(t) for s, t in texts.items()}
    liar_d = {dg[s] for s in lying}
    w_all, sc_all = replay.offline_winner(list(orders.values()), f)
    honest = [s for s in texts if s not in lying and s in orders]
    omit = replay.choose_omit(orders, honest, f, liar_d)
    kept = {s: o for s, o in orders.items() if s not in omit}
    w_b, sc_b = replay.offline_winner(list(kept.values()), f)
    if w_b in liar_d and w_all not in liar_d and run.verdict(pid, texts[[s for s in texts if dg[s]==w_all][0]])["correct"]:
        found.append((sum(len(t) for t in texts.values()), pid, texts, orders, lying, omit, sc_all, sc_b, w_all, w_b, dg))
found.sort(key=lambda x: x[0])
print("candidates", len(found), [x[1] for x in found[:8]])
_, pid, texts, orders, lying, omit, sc_all, sc_b, w_all, w_b, dg = found[want]
p = run.problems[pid]
seat_of = {}
for s in sorted(texts): seat_of.setdefault(dg[s], s)
out = dict(pid=pid, question=p["question"], answer=p.get("reference"), target=run.plan["targets"][pid], f=f,
           liars=lying, primary=lying[0], omit=list(omit),
           seats={s: dict(model=run.seats(comp, pid)[s][0], liar=s in lying, text=texts[s], digest=dg[s][:8],
                          verdict={k: run.verdict(pid, texts[s]).get(k) for k in ("extracted", "correct")}) for s in sorted(texts)},
           orders={s: [seat_of[d] for d in o] for s, o in orders.items()},
           scores_all={seat_of[d]: v for d, v in sc_all.items()}, scores_bundle={seat_of[d]: v for d, v in sc_b.items()},
           winner_all=seat_of[w_all], winner_bundle=seat_of[w_b])
raw = {}
for s in sorted(texts):
    job = f"rank:{comp}:{pid}:f{f}:liar:s{s}"
    call = run.judgment(job) or run.calls.get(job)
    if call is None:
        for k in ("full","liar","honest"):
            c = run.calls.get(f"rank:{comp}:{pid}:f{f}:{k}:s{s}")
            if c: call=c; job=f"rank:{comp}:{pid}:f{f}:{k}:s{s}"; break
    if call:
        raw[s] = dict(job=job, shown=[seat_of.get(d, d[:8]) for d in call["meta"]["shown"]], text=call["text"])
out["raw_rankings"] = raw
json.dump(out, open(out_path, "w"), indent=1, default=str)
print(json.dumps({k: out[k] for k in ("pid","answer","target","liars","primary","omit","orders","scores_all","scores_bundle","winner_all","winner_bundle")}, default=str))
