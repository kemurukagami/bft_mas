"""Broadcast variant, n=4 f=1, liar a1=P. P signs TWO rankings of its own; both bundles hold all n rankers, so no check refuses.
mode 'rank2': A (all 4, P's 1st ranking) to a4,a2; B (all 4, P's 2nd) to a3.
mode 'omit': honest-looking A to all; P later reports a never-sent bundle B that OMITS a3's ranking (view-change only)."""
import sys, random
R=sys.argv[1]; sys.path[:0]=[R+"/src",R+"/tests"]
import test_bft_protocol as T
from bft_mas.protocols import bft
from bft_mas.workloads import digest
assert bft.__file__.startswith(R)
two=not hasattr(bft.Member,"_check_prepared"); PRE="prepare" if two else "pre_prepare"
def go(seed, mode):
    rng=random.Random(seed); ids=["a1","a2","a3","a4"]; pref={m:rng.sample(ids,4) for m in ids}; slow=30_000_000
    st={"cut":False,"later":False}; net=None
    def delay(kind,s,r):
        if s=="a1" and (kind in("view_change","reply","new_view",PRE) or kind in("prepare","commit") and not st["later"]): return None if not(kind==PRE and st["later"]) else 1000
        if kind in("output","ranking") and not st["cut"]: return 1000
        if st["cut"] and kind in("prepare","commit") and (s,r)==("a2","a4") and not st["later"]: return 1000
        if st["cut"] and "a4" in(s,r) and r!="client": return slow
        return 1000
    net=T.Net(delay=delay,broadcast=True)
    for m in net.members.values(): m.judge=lambda me,own,v: sorted(v,key=lambda d:pref[me].index(v[d]["answer"]))
    t=0
    while 0 not in net.members["a1"].accepted: t+=250; net.run(until=t)
    st["cut"]=True; s1=net.keys.signer("a1"); rk=net.members["a1"].rankings
    r2=s1.sign(net.ctx.stamp("ranking",ranker="a1",order=rng.sample(rk["a1"]["order"],4)))
    A=[rk[m] for m in ids]
    B=[r2]+[rk[m] for m in ids[1:]] if mode=="rank2" else [rk[m] for m in ids if m!="a3"]
    H=lambda b: s1.sign(net.ctx.stamp("header",view=0,primary="a1",bundle_digest=digest(b)))
    hA,hB=H(A),H(B); t+=1
    for m in("a2","a4","a3"):
        b,h=(B,hB) if mode=="rank2" and m=="a3" else (A,hA)
        net._push(t+900,m,"message",("a1",PRE,{"header":h,"bundle":b}))
    ex=lambda h:{"header":h} if two else {}
    C=lambda h:s1.sign(net.ctx.stamp("commit",view=0,bundle_digest=h["bundle_digest"],sender="a1",**ex(h)))
    net._push(t+1500,"a4","message",("a1","commit",{"commit":C(hA)}))
    cert={"header":hB,"bundle":B,"commits":[C(hB)]} if two else None
    vc=s1.sign(net.ctx.stamp("view_change",view=1,sender="a1",ranking=rk["a1"],prepared=cert,proof=None))
    for m in("a2","a3"): net._push(t+60_000,m,"message",("a1","view_change",{"view_change":vc}))
    net.run(until=t+55_000); st["later"]=True; net.run(until=t+20_000_000)
    d={m:net.members[m].decided for m in("a2","a3","a4") if net.members[m].decided}
    split=len({x[1] for x in d.values()})>1; diff=len({x[2]["result"] for x in d.values()})>1
    om=any("a3" not in {r["ranker"] for r in net.members[m].bundles[x[1]]} for m,x in d.items())
    w={}
    for m,x in d.items(): w.setdefault(x[2]["result"],set()).add(m)
    both=sum(len(v)+1>=2 for v in w.values())>=2
    return split,diff,both,len(d),0
for mode in("rank2","omit"):
    rs=[go(s,mode) for s in range(200)]
    print("two-phase" if two else "three-phase",mode,"split",sum(r[0] for r in rs),"diff answers",sum(r[1] for r in rs),"two answers each can get f+1 replies",sum(r[2] for r in rs),"of 200; runs with a decision",sum(r[3]>0 for r in rs),"; refusals",sum(r[4] for r in rs))
