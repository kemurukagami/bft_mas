"""No bundle agreement: every honest member holds ALL honest rankings plus whatever the f liars sent it, and applies the rule.
R = the results the liars can make an honest member compute by choosing their rankings. Honest rankers put their own output first.
two answers can each get f+1 replies: |R|>=2 (X: 1 honest + f liars; Y: the other 2f honest >= f+1).
client can be starved (liars silent to it): |R|>=3 (2f+1 honest over 3 answers, each <= f)."""
import sys, random, itertools
R=sys.argv[1]
sys.path[:0]=[R+"/src",R+"/tests"]
import test_bft_protocol as T
from bft_mas.protocols import bft
def entry_cache(net):
    c={}
    for a in net.members_ids:
        d=T.digest({"answer":a}); c[a]={"digest":d,"signed_by":[[a,net.keys.signer(a).sign(net.ctx.stamp("output",author=a,digest=d))["sig"]]]}
    return c
def run(f, profiles, tries, fixed_tie, honest_agree):
    net=T.Net(f=f); ids=net.members_ids; liars=ids[:f]; honest=ids[f:]; E=entry_cache(net); two=starve=0
    def rank(m,o): return net.keys.signer(m).sign(net.ctx.stamp("ranking",ranker=m,order=[E[a] for a in o]))
    for s in range(profiles):
        rng=random.Random(s); common=rng.sample(ids,len(ids)); H=[]
        for m in honest:
            o=list(common) if honest_agree else rng.sample(ids,len(ids))
            if not honest_agree: o.remove(m); o=[m]+o
            H.append(rank(m,o))
        res=set()
        opts=itertools.permutations(ids) if f==1 else (None for _ in range(tries))
        for o in opts:
            L=[rank(l, o if f==1 else rng.sample(ids,len(ids))) for l in liars]
            out=bft.rule(net.ctx,L+H)
            if fixed_tie:
                best=min(c["score"] for c in out["candidates"].values()); res.add(min(d for d,c in out["candidates"].items() if c["score"]==best))
            else: res.add(out["result"])
        two+=len(res)>=2; starve+=len(res)>=3
    print(f"f={f} n={3*f+1} tie={'fixed order' if fixed_tie else 'as built'} honest rankings {'identical' if honest_agree else 'own first, rest random'}: two answers can reach f+1 in {two}/{profiles}; client can be starved in {starve}/{profiles}",flush=True)
for f in (1,2):
    for ft in (False,True): run(f,300,60,ft,False)
    run(f,300,60,False,True)
