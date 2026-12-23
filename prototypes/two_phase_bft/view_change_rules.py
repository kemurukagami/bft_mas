"""Could ANY new-primary rule rescue two phases? Enumerate view-0 worlds for one equivocating primary P (member 0).
Each non-P member casts one vote (A or B; honest) or is a liar (votes both, reports either). P votes both.
World "X decided": an honest member that voted X could hold a quorum of votes for X (votes may reach it selectively).
The new primary sees the reports of a set R. A report vector is AMBIGUOUS when some world has A decided and another B.
mode any: R = any n-f members, P may be in R.  mode excl: P is proven faulty by its two headers, R = n-f non-P members."""
import itertools, sys
def run(n, f, mode):
    q = n - f
    others = range(1, n); seen = {}
    for k in range(f):                                  # liars besides P: 0 .. f-1
        for liars in itertools.combinations(others, k):
            honest = [m for m in others if m not in liars]
            for votes in itertools.product("AB", repeat=len(honest)):
                v = dict(zip(honest, votes))
                dec = {x for x in "AB" if any(v[m] == x for m in honest)
                       and 1 + len(liars) + sum(y == x for y in votes) >= q}
                if not dec: continue
                pool = others if mode == "excl" else range(n)
                for R in itertools.combinations(pool, q):
                    L = [m for m in R if m in liars or m == 0]
                    for lie in itertools.product("AB", repeat=len(L)):
                        r = dict(zip(L, lie))
                        key = tuple((m, r.get(m) or v[m]) for m in R)
                        seen.setdefault(key, set()).update(dec)
                        assert len(dec) == 1            # quorum intersection inside one view does hold
    amb = [k for k, d in seen.items() if len(d) == 2]
    return len(amb), len(seen), (amb[0] if amb else None)
for n, f in ((4,1),(7,2),(9,2),(10,3)):
    for mode in ("any","excl"):
        if (n - 1 < n - f): continue
        print(f"n={n} f={f} quorum={n-f} reports={mode}: ambiguous {run(n,f,mode)}", flush=True)
