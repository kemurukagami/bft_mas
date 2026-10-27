"""report_page.py, part B: the E3 and E2 sentences whose claims changed under the new prices (DEC-102)."""
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_page.py")
s = open(P).read()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:90]
    s = s.replace(a, b)


sub('''               f"The planner is {p1(sm['planner']['above'])} above the optimum on average and optimal on {sm['planner']['optimal']} of {N['small_known']} batches. Its bounded candidate pool can omit alternatives needed when tasks compete for cheap agents.",''',
    '''               f"The planner is {p1(sm['planner']['above'])} above the optimum on average and optimal on {sm['planner']['optimal']} of {N['small_known']} batches. Its bounded candidate pool can omit alternatives needed when tasks compete for cheap agents: the cheapest nodes have one free slot, and every committee in the pool wants them, BFT ones as members that run and rank, CFT ones as checkers.",''')
sub('''              [f"At the catalog's prices, messages are about {p1(share['planner']['1'])} of a plan's cost. Flow is cheaper than the planner on every batch, by {cheaper_x1:.1f}% at the median. The simple rules are about equal to the planner.",
               f"Compute-only ignores messages, so its median cost rises to {r3(cost['compute-only']['10']['median'])} and then {r3(cost['compute-only']['100']['median'])} times the planner's. Co-located's median stays within 1% because its committees stay within one region.",''',
    '''              [f"At the catalog's prices, messages are about {p1(share['planner']['1'])} of a plan's cost. Flow is cheaper than the planner on {cost['leader-region flow']['1']['cheaper']} of {cost['leader-region flow']['1']['n']} batches, by {cheaper_x1:.1f}% at the median. Compute-only costs {100 * (cost['compute-only']['1']['median'] - 1):.1f}% more than the planner and co-located {100 * (cost['co-located']['1']['median'] - 1):.1f}% more.",
               f"Compute-only ignores messages, so its median cost rises to {r3(cost['compute-only']['10']['median'])} and then {r3(cost['compute-only']['100']['median'])} times the planner's. Co-located stays {100 * (min(cost['co-located'][f]['median'] for f in ('1', '10', '100')) - 1):.0f}–{100 * (max(cost['co-located'][f]['median'] for f in ('1', '10', '100')) - 1):.0f}% dearer at every price, because its committees stay within one region.",''')
open(P, "w").write(s)
print("patched report_page.py, part B")
