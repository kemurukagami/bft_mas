"""Same randomized adversary for both code versions: f liars incl. the view-0 primary; liars sign only as themselves.
Liar primary equivocates; liars vote for BOTH proposals, selectively; slow links; liars' view changes go out normally or not."""
import sys, random
root, N, f = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
sys.path[:0] = [root + "/src", root + "/tests"]
import test_bft_protocol as T
from bft_mas.protocols import bft
two = not hasattr(bft.Member, "_check_prepared")
assert bft.__file__.startswith(root), bft.__file__
bad = res = client2 = dec = 0; first = None
for seed in range(N):
    rng = random.Random(seed); ids = [f"a{i}" for i in range(1, 3*f+2)]
    liars = ["a1"] + rng.sample(ids[1:], f-1); honest = [m for m in ids if m not in liars]
    split = tuple(rng.sample(ids[1:], rng.randint(1, len(ids)-2)))
    pref = {m: rng.sample(ids, len(ids)) for m in ids}
    slow = {(a, b): rng.random() < .35 for a in ids for b in ids}; until = rng.choice([1_500_000, 3_500_000])
    late = {"on": False, "t": 0}
    def delay(kind, s, r):
        if not late["on"] or kind in ("pre_prepare", "new_view") or r == "client": return rng.randint(500, 1500)
        if kind == "prepare" and two: return rng.randint(500, 1500)
        if s in liars and rng.random() < .3: return None
        if slow[s, r] and late["t"] < until: return rng.randint(until, 2*until)
        return rng.randint(500, 3000)
    net = T.Net(f=f, behaviors={"a1": T.byz("a1", equivocate_to=split, equivocate_omit=tuple(rng.sample(ids, f)))}, delay=delay)
    for m in net.members.values():
        m.judge = lambda me, own, values: sorted(values, key=lambda d: pref[me].index(values[d]["answer"]))
    t = 0
    while not all(0 in net.members[m].accepted for m in honest) and t < 400_000:
        t += 250; net.run(until=t)
        if t >= 111_000: late["on"] = True; late["t"] = t
    heads = {}
    for m in ids:
        h = net.members[m].accepted.get(0)
        if h: heads[h["bundle_digest"]] = h
    for m in honest:                                    # each liar tells some honest members what they want to hear
        h = net.members[m].accepted.get(0)
        if not h: continue
        for L in liars:
            if rng.random() < .25: continue
            sg = net.keys.signer(L)
            if not two and L != "a1":
                net._push(t+900, m, "message", (L, "prepare", {"prepare": sg.sign(net.ctx.stamp("prepare", view=0, sender=L, header=h))}))
            extra = {"header": h} if two else {}
            net._push(t+1000, m, "message", (L, "commit", {"commit": sg.sign(net.ctx.stamp("commit", view=0, bundle_digest=h["bundle_digest"], sender=L, **extra))}))
    while t < 12_000_000 and net.queue:
        t += 100_000; late["t"] = t; net.run(until=t)
    d = {m: net.members[m].decided for m in honest if net.members[m].decided}
    dec += bool(d)
    if len({x[1] for x in d.values()}) > 1:
        bad += 1
        if len({x[2]["result"] for x in d.values()}) > 1: res += 1
        if first is None: first = (seed, {m: (x[0], x[1][:6]) for m, x in d.items()}, "liars", liars)
print(("two-phase" if two else "three-phase"), f"f={f}: runs {N}, some honest decision {dec}, DIFFERENT BUNDLES {bad}, different results {res}", first, flush=True)
