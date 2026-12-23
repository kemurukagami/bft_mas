"""n=4, f=1; a1 (primary) is the only liar, signs only as itself; links into/out of a4 are slow (asynchrony) after view 0.
Argument: a tree of 321e826 with two_phase.patch applied. Also variants of the view-change rule."""
import sys, itertools, random
R = sys.argv[1]; sys.path[:0] = [R + "/src", R + "/tests"]          # a tree with two_phase.patch applied
import test_bft_protocol as T
from bft_mas.protocols import bft
from bft_mas.workloads import digest
assert bft.__file__.startswith(R), bft.__file__
print("code:", bft.__file__)
def make(equiv, seed, variant):
    rng = random.Random(seed); pref = {m: rng.sample(["a1","a2","a3","a4"], 4) for m in ["a1","a2","a3","a4"]}
    slow = 30_000_000; state = {"cut": False, "later": False}
    def delay(kind, s, r):
        if s == "a1" and (kind in ("view_change", "reply", "new_view") or kind == "commit" and not state["later"]): return None   # replaced below
        if kind in ("output", "ranking", "prepare", "new_view") and not state["cut"]: return 1_000
        if kind == "commit" and (s, r) == ("a2", "a4"): return 1_000
        if "a4" in (s, r) and r != "client": return slow
        return 1_000
    b = T.byz("a1", equivocate_to=("a3",), equivocate_omit=("a3",)) if equiv else T.byz("a1", favor=())
    net = T.Net(behaviors={"a1": b}, delay=delay)
    for m in net.members.values():
        m.judge = lambda me, own, values: sorted(values, key=lambda d: pref[me].index(values[d]["answer"]))
    t = 0
    while not all(0 in net.members[m].accepted for m in ("a2","a3","a4")):
        t += 500; assert t < 2_000_000
        net.run(until=t)
    state["cut"] = True
    s1 = net.keys.signer("a1"); hA = net.members["a4"].accepted[0]
    A = net.members["a4"].bundles[hA["bundle_digest"]]
    cA = s1.sign(net.ctx.stamp("commit", view=0, bundle_digest=hA["bundle_digest"], sender="a1", header=hA))
    net._push(t + 1_000, "a4", "message", ("a1", "commit", {"commit": cA}))          # commit(A) to a4 only
    B = [r for r in A if r["ranker"] != "a3"]
    if equiv: hB = net.members["a3"].accepted[0]; B = net.members["a3"].bundles[hB["bundle_digest"]]
    else: hB = s1.sign(net.ctx.stamp("header", view=0, primary="a1", bundle_digest=digest(B)))
    cB = s1.sign(net.ctx.stamp("commit", view=0, bundle_digest=hB["bundle_digest"], sender="a1", header=hB))
    cert = {"header": hB, "bundle": B, "commits": [cB]}
    if variant == "lock2f1": cert = None                                # cannot forge 2f+1; reports no lock
    vc = s1.sign(net.ctx.stamp("view_change", view=1, sender="a1", ranking=net.members["a1"].ranking, prepared=cert, proof=None))
    for m in ("a2", "a3"): net._push(t + 60_000, m, "message", ("a1", "view_change", {"view_change": vc}))
    net.reply_times = []
    net.run(until=t + 30_000); state["later"] = True                   # from here the liar votes normally in view 1
    net.run(until=t + 20_000_000)
    return net, hA, hB
ov, oc, ob = bft.valid_certificate, bft.Member._change_view, bft.best_certificate
def setv(variant):
    bft.valid_certificate, bft.best_certificate, bft.Member._change_view = ov, ob, oc
    if variant == "lock2f1":                                            # the paper's text: only a 2f+1 lock is carried
        bft.valid_certificate = lambda ctx,k,c: ov(ctx,k,c) and len(c["commits"]) >= ctx.quorum
        def cv(self, now, w, proof=None):
            keep, self.committed_bundle = self.committed_bundle, None
            oc(self, now, w, proof); self.committed_bundle = keep
        bft.Member._change_view = cv
    if variant == "most_commits":
        def best(vcs):
            certs=[vc["prepared"] for vc in vcs if vc["prepared"] is not None]
            return max(certs, key=lambda c:(c["header"]["view"], len(c["commits"]), c["header"]["bundle_digest"]), default=None)
        bft.best_certificate = best
for equiv in (True, False):
    for variant in ("as_built", "lock2f1", "most_commits"):
        setv(variant); bad = res = cl = 0; ex = None; N = 200
        for seed in range(N):
            net, hA, hB = make(equiv, seed, variant)
            d = {m: net.members[m].decided for m in ("a2","a3","a4") if net.members[m].decided}
            if len({x[1] for x in d.values()}) > 1:
                bad += 1
                rs = {x[2]["result"] for x in d.values()}
                if len(rs) > 1:
                    res += 1
                    if ex is None: ex = {m: ("view %d" % x[0], "bundle "+x[1][:6], "result "+net.members["a2"].texts[x[2]["result"]][0]) for m, x in d.items()}
        print(f"equivocates={equiv} rule={variant}: different bundles {bad}/{N}, different results {res}/{N}; e.g. {ex}", flush=True)
