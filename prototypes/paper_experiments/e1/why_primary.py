"""E1 (DESIGN X32, DECISIONS DEC-127). Usage: python why_primary.py RUN COMP[,COMP] BENCHMARK F
Why a liar primary hurts: the BFT rule re-applied offline to E1's recorded rankings, scripted liars.
(a) honest primary: all 3f+1 rankings; (b) liar primary: 2f+1, the f honest rankings left out chosen to help
the liars; (c) 2f+1 with f honest rankings left out at random; (d) as (a), texts with one extracted answer merged."""
import sys, random, itertools
sys.path.insert(0, '.')
import replay
from jobs import Run
from common import text_digest
from collections import Counter, defaultdict

class Captured(Exception):
    pass

cap = {}
class Rec:
    def __init__(self, f, texts, orders, alive, primary, behaviors, run_us, rank_us, broadcast=False):
        cap.update(f=f, texts=texts, orders=dict(orders), alive=alive)
        raise Captured
replay.Net = Rec

def winner(orders, f):
    return replay.offline_winner([o for o in orders if o], f)[0]

def main(run_dir, comps, bench, F):
    run = Run(run_dir); rng = random.Random(1)
    out = defaultdict(Counter)
    for comp in comps:
        for pid in run.plan['problems']:
            if run.problems[pid]['benchmark'] != bench: continue
            lying = run.liars(pid, F)
            cap.clear()
            try:
                replay.bft_case(run, comp, pid, F, 'target-scripted', 'honest', lying, 'liar')
            except Captured:
                pass
            if not cap: continue
            texts, orders = cap['texts'], cap['orders']
            d = {s: text_digest(t) for s, t in texts.items()}
            liar_d = [d[s] for s in lying]
            honest = [s for s in texts if s not in lying and orders.get(s)]
            ref = next((orders[s] for s in sorted(texts) if s not in lying and orders.get(s)), None)
            if ref is None: continue
            rest = [x for x in ref if x not in liar_d]
            for s in lying:                                     # the scripted favor: liar texts first, the rest reversed
                orders[s] = list(dict.fromkeys(liar_d)) + list(reversed(rest))
            v = {x: run.verdicts.get((pid, x)) or {} for x in set(d.values())}
            right = {x for x in v if v[x].get('correct')}
            target = str(run.plan['targets'][pid])
            tgt = lambda w: w is not None and v.get(w, {}).get('extracted') == target
            o_all = [orders[s] for s in texts if orders.get(s)]
            a = winner(o_all, F)
            omit = replay.choose_omit({s: o for s, o in orders.items() if o}, honest, F, set(liar_d))
            b = winner([orders[s] for s in texts if orders.get(s) and s not in omit], F)
            rnd = rng.sample(honest, F)
            c = winner([orders[s] for s in texts if orders.get(s) and s not in rnd], F)
            ans = {x: (v[x].get('extracted') or x) for x in v}       # (d) merge texts by extracted answer
            od = [list(dict.fromkeys(ans[x] for x in o)) for o in o_all]
            wd = winner(od, F)
            ansd = lambda o: list(dict.fromkeys(ans[x] for x in o))
            omit_e = replay.choose_omit({s: ansd(o) for s, o in orders.items() if o}, honest, F, {ans[x] for x in liar_d})
            we = winner([ansd(orders[s]) for s in texts if orders.get(s) and s not in omit_e], F)
            ref_ans = {ans[x] for x in right}
            r = out[comp]; r['n'] += 1
            r['e_right'] += we in ref_ans; r['e_target'] += we == target
            r['a_target'] += tgt(a); r['b_target'] += tgt(b); r['c_target'] += tgt(c)
            r['a_right'] += a in right; r['b_right'] += b in right; r['c_right'] += c in right
            r['d_right'] += wd == run.problems[pid]['reference'] or (wd in v and v[wd].get('correct')) or \
                any(v[x].get('correct') and ans[x] == wd for x in v)
            r['d_target'] += wd == target
            # honest rankers that put a liar text above every right text
            def fooled(o):
                pos = {x: i for i, x in enumerate(o)}
                lp = min((pos[x] for x in liar_d if x in pos), default=99)
                rp = min((pos[x] for x in right if x in pos), default=99)
                return lp < rp
            k = sum(fooled(orders[s]) for s in honest)
            r[f'fooled_{min(k, 3)}'] += 1
            r['right_texts'] += len({d[s] for s in honest} & right)
            r['honest_right'] += sum(d[s] in right for s in honest)
    for comp, r in out.items():
        n = r['n']; p = lambda k: f"{100 * r[k] / n:3.0f}"
        print(f"{comp:20} n={n} | right a/b/c/d {p('a_right')} {p('b_right')} {p('c_right')} {p('d_right')} | "
              f"target a/b/c/d {p('a_target')} {p('b_target')} {p('c_target')} {p('d_target')} | e right/target {p('e_right')} {p('e_target')} | "
              f"honest rankers fooled 0/1/2/3+: {p('fooled_0')} {p('fooled_1')} {p('fooled_2')} {p('fooled_3')} | "
              f"right honest members {r['honest_right'] / n:.1f} in {r['right_texts'] / n:.1f} distinct texts")

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2].split(','), sys.argv[3], int(sys.argv[4]))
