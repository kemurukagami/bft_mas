"""report_page.py, part C: the edge cases and the conclusions, from the rerun under the new prices (DEC-102)."""
import os

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_page.py")
s = open(P).read()


def sub(a, b):
    global s
    assert s.count(a) == 1, a[:90]
    s = s.replace(a, b)


sub('''T_edge_none = table(["Batch with no plan, 200 agents", "Today's planner", "Flow", "Strict flow"], [
    [f"<td>{label}</td>", td(f'{sec(nm[k]["planner"][0])}<span class="sub">unresolved</span>'),
     td(f'{sec(nm[k]["fair_flow"][0])}<span class="sub">no plan</span>'), td(f'{sec(nm[k]["strict"][0])}<span class="sub">proved</span>', "best")]
    for k, label in (("deadline 1.0", "Deadlines at 1.0× P90"), ("capacity 1.05", "Slots 5% short"))], "Batches with no plan, time")''',
    '''OUTCOME = {"UNRESOLVED": "gave up", "OVER_5_MINUTES": "not finished", "NO_PLAN": "no plan", True: "proved", False: "no proof"}


def none_cell(k, m):
    t, status = nm[k][m]
    text = (f"over {sec(t)}" if status == "OVER_5_MINUTES" else sec(t)) + f'<span class="sub">{OUTCOME[status]}</span>'
    return td(text, "best" if status is True else "")


T_edge_none = table(["Batch with no plan, 200 agents", "Today's planner", "Flow", "Strict flow"], [
    [f"<td>{label}</td>", none_cell(k, "planner"), none_cell(k, "fair_flow"), none_cell(k, "strict")]
    for k, label in (("capacity 1.05", "Slots 5% short"), ("deadline 1.0", "Deadlines at 1.0× P90"))], "Batches with no plan, time")''')
sub('''               "Panel (a) ran one batch at a time and included the record hash in the planner's time. Panel (b) paid the hash first and ran several batches at once. Compare methods within a panel.",''',
    '''               "Panel (a) is the E2 run itself (two batches at a time, the largest alone), with the record hash in the planner's time. Panel (b) paid the hash first and ran two batches at once. Compare methods within a panel.",''')
sub('''              ["Flow is near 0–1% above the optimum on most edge cases, where the planner is typically 3–9% above.",
               "With costly messages, Flow is 3–4% above the optimum, compared with about 1.5% for the planner.",
               "When CFT support is scarce (50% of agents), Flow's rule for choosing modes costs 7.8% above the optimum, compared with 4.4% for the planner.",
               "Tight budgets are difficult for Flow: a budget caps a whole committee's cost, which its flow formulation cannot enforce directly."],''',
    '''              [f"At 16 agents Flow is 0–6% above the optimum on most edge cases, where the planner is 2–20% above. Over the {ov['common']} batches both planned, Flow is {p1(ov['methods']['fair']['above'])} above and the planner {p1(ov['methods']['planner']['above'])}.",
               "With costly messages the planner is closer: 1.3–3.7% above the optimum, against Flow's 3.7–6.4%. At 200 agents Flow is 5% dearer than the planner at 100 times the message prices.",
               "When only some agents support CFT, Flow's rule for choosing each task's mode can go badly wrong: 46% above the optimum with 50% support and 32% with 25%, and 1.85 times the planner's cost at 200 agents with 25% support. The planner is also far off there (24–31%), because its pool lacks alternatives.",
               "With budgets of 1.5 to 2 times the cheapest committee the planner planned only 11 of 24 feasible batches and Flow 21: a budget rejects the pool's committees that carry contested nodes, and the pool has few others."],''')
sub('''      <p class="note">Flow was cheaper than today's planner on {ov['fair_cheaper']} of the {ov['common']} batches in the original shared comparison cohort. The averages above use that recorded cohort.</p>''',
    '''      <p class="note">The averages are over the {ov['common']} feasible batches that both methods planned. Flow was cheaper than today's planner on {ov['fair_cheaper']} of them and dearer on {ov['fair_dearer']}.</p>''')
sub('''      <p class="note">Complete enumeration proved every one of these infeasible. The strict flow proves slot shortages; the planner proves a batch only when one task has no valid committee on its own. Neither proves budget shortages.</p>''',
    '''      <p class="note">Complete enumeration proved all but one of these batches infeasible; for the last its solver ran out of time, and the strict flow proved it. The strict flow proves slot shortages only: it checks each member's own times, which still fit at deadlines of 1.0× the fault-free time. The planner proves a batch only when one task has no valid committee on its own, as at these tight deadlines. Neither proves budget shortages.</p>''')
sub('''      <p class="note">Each method ran alone on a quiet machine, one batch per setting. The strict flow answers a batch with a slot or deadline shortage in 0.07 s, where today's planner searched for minutes and gave up.</p>''',
    '''      <p class="note">Batches of 200 agents ran three at a time, of 1,000 agents two at a time; each method was timed inside one process on the same batch. At 200 agents Flow was faster than the planner on {tmE['fair_faster']} of {tmE['batches']} batches, at 1,000 agents on {tlE['fair_faster']} of {tlE['batches']}. On the slot shortage the strict flow proved infeasibility in {sec(nm['capacity 1.05']['strict'][0])}, where the planner gave up after {sec(nm['capacity 1.05']['planner'][0])}. With deadlines at 1.0× no method answered: the planner did not finish within the five-minute limit, alone or with the others, so that batch is the only one whose methods ran as separate programs.</p>''')
sub('''        <li><strong>Some choices still need the ILP.</strong> When messages dominate, when CFT support is scarce, or when budgets bind, choosing among whole committees beats any per-task rule the flow can use.</li>
        <li><strong>The strict flow is a cheap safety check.</strong> At 200 agents it proved the slot and deadline shortages in 0.07 s, where the planner searched for 26 s and 126 s and gave up.</li>''',
    '''        <li><strong>Some choices still need the ILP.</strong> When messages dominate, or when only some agents support CFT, choosing among whole committees beats Flow's per-task rule for modes and leader regions.</li>
        <li><strong>The protocols' prices make the pool's weakness larger.</strong> Every committee in the planner's pool wants the same cheap one-slot nodes, CFT committees now as checkers too, so the integer program has few alternatives; with budgets that bind it often finds no plan at all.</li>
        <li><strong>The strict flow is a cheap safety check for slot shortages.</strong> At 200 agents it proved one in {sec(nm['capacity 1.05']['strict'][0])}, where the planner gave up after {sec(nm['capacity 1.05']['planner'][0])}. It cannot prove deadline or budget shortages.</li>''')
open(P, "w").write(s)
print("patched report_page.py, part C")
