# The flow-based assignment method: a formal description

Status: a prototype for review (scratchpad code, not in the package). The implementation is
`scratchpad/edge/methods.py` (`flow_rows`, `solve_flow`, `legs`, `repair`, `strict_proof`); the fairer
leader-region flow of section 10 is `scratchpad/edge/flow2.py`. Nothing in the repository uses either.

**Read section 10 first.** Sections 2–9 describe the first version, which does not price the agreement
messages between members. That made its results on costly messages, deadlines and budgets say more about
that version than about flow. Section 10 fixes it, still as a pure min-cost flow, and reruns every batch.

## In short

The planner's problem is to give every task in a batch a committee of agents at the lowest total cost. Each
committee must meet its task's deadline and budget, and no agent may be used more often than it has free
slots. The flow method solves a simpler version of this problem exactly and very fast. In the simpler
version, each task needs a fixed number of members, and each member has a price that depends only on that
member. Finding the cheapest way to pick those members for all tasks at once, within the slots, is a classic
network problem, min-cost flow. Dedicated solvers solve it in well under a second for a thousand agents.

The simplification is also its weakness. Part of a committee's cost depends on its leader, through the
agreement messages between the leader and the other members. Part of a committee's latency depends on how
far apart the members are. Budgets cap a committee's total, not any one member's price. The first version
(sections 2–9) sees none of these, so its committees are checked afterwards. Tasks whose committee fails the
check are handed to the planner, on the slots that are left: this is the "repair" step. The result is always
a valid plan or no plan, but never a proven optimum.

The leader-region flow (section 10) removes most of that weakness. Once each task's leader region is fixed,
the agreement messages become a price per member, so the flow prices every committee exactly. The flow can't
choose the leader region or the mode itself; a rule chooses them, and the flow is solved again with the
leader regions it picked. Budgets remain outside the flow.

A stricter version of the first flow can prove that a batch has no valid plan at all. In the reruns the
leader-region flow was cheaper than today's planner on most batches, and the planner seeded with its
committees was the best method tested.

## 1. The problem, and the words used here

**Parties.**
- *Clients* submit tasks.
- One *orchestrator* receives the tasks and dispatches them.
- *Agents* execute tasks.

Every party sits in a *region*. Regions are derived from coordinates, and the region tables give each pair
of regions $x, y$ a *message price* $p(x,y)$ (credits per message) and a *latency* $l(x,y)$ (ms). The
orchestrator's region is $o$.

**Agents.** Agent $a$ has a region $r_a$ and $s_a$ *free slots*: the number of committees it may join in this
batch.

**Tasks.** Task $t$ has:
- a client region $c_t$;
- a set of *allowed modes* $M_t \subseteq \{\text{direct}, \text{CFT}, \text{BFT}\}$;
- a fault tolerance $f_t$;
- a *budget* $B_t$ (credits);
- the time left until its deadline, $D_t$ (computed from the snapshot's planning time).

For each agent there is a *quote*: compute cost $q_{t,a}$ (credits) and execution time $e_{t,a}$ (ms).

**Committee.** A committee for task $t$ is a mode $m \in M_t$ and a set $S$ of distinct agents of size
$n(m,f_t)$:
- direct: 1;
- CFT: $2f_t+1$;
- BFT: $3f_t+1$.

One member is the *leader*: the Paxos leader for CFT, the PBFT primary for BFT, and the agent itself for
direct.

**A valid plan** gives every task exactly one committee such that:

1. every member *individually* passes the eligibility rules for that task and mode (`policies.eligibility_reason`):
   it is available, its heartbeat is fresh, it has the required skills, supports the mode, executor and result
   policy, and has an unexpired quote;
2. no agent is in more than $s_a$ committees;
3. the committee's latency, with its leader, is within the deadline: $\text{latency} \le D_t$;
4. the committee's planned cost, with that leader, is within the budget: $\text{cost} \le B_t$.

**Goal:** a valid plan of least total planned cost.

### Cost of one committee

This is what `estimators.estimate` computes, and what the validator and the test oracle recompute from
message lists. For task $t$, members $S$ (size $n$), mode $m$ and leader $\ell$ (region $r_\ell$):

$$\text{cost} = \underbrace{\sum_{a\in S} q_{t,a}}_{\text{compute}}
 + \underbrace{2p(c_t,o) + \sum_{a\in S} 2p(o,r_a)}_{\text{submit, notice, dispatch, completion}}
 + \text{agreement} + \text{result}$$

| Mode | agreement | result |
| --- | --- | --- |
| direct | 0 | $p(r_\ell, c_t)$ |
| CFT | $5\sum_{a\in S, a\ne \ell} p(r_\ell, r_a)$ (prepare, promise, accept, accepted, decide) | $p(r_\ell, c_t)$ (the leader replies) |
| BFT | $4(n-1)\sum_{a\in S, a\ne \ell} p(r_\ell, r_a)$ (the planned, primary-centric upper bound) | $\sum_{a\in S} p(r_a, c_t)$ (every member replies) |

### Latency of one committee

$$\text{latency} = \sigma + \max_{a\in S}\big(l(o,r_a) + e_{t,a}\big) + \text{network} + g(m,f_t)$$

Here $\sigma$ is the configured setup time and $g(m,f)$ the configured agreement processing time
(`config.agreement_ms`). The radius $R = \max_{a\ne\ell} l(r_\ell, r_a)$ is the leader's farthest follower
(0 if there is none).

| Mode | network |
| --- | --- |
| direct | $l(r_\ell, c_t)$ |
| CFT | $4R + l(r_\ell, c_t)$ (two round trips, then the reply) |
| BFT | $5R + \max_{a\in S} l(r_a, c_t)$ (pre-prepare, prepare, commit, then the slowest reply) |

The planner chooses the leader by `estimators.choose`. Among the members, it takes the leader whose committee
meets the deadline and budget at the lowest cost, with ties going to the lowest agent ID.

## 2. The observation the method rests on

Split the cost into the part that each member causes on its own and the part that needs the leader. Define
each agent's *own cost* for task $t$:

$$w_{t,a} = q_{t,a} + 2p(o,r_a) + p(r_a, c_t)$$

This is its compute price, its dispatch and completion messages, and one reply to the client. Then, exactly:

| Mode | true cost $=$ |
| --- | --- |
| direct ($n=1$, leader = the member) | $w + 2p(c_t,o)$ (**exact**) |
| CFT | $\sum_{a\in S} w_{t,a} + 2p(c_t,o) + 5\sum_{a\ne\ell} p(r_\ell,r_a) - \sum_{a\ne\ell} p(r_a,c_t)$ |
| BFT | $\sum_{a\in S} w_{t,a} + 2p(c_t,o) + 4(n-1)\sum_{a\ne\ell} p(r_\ell,r_a)$ |

The term $2p(c_t,o)$ is the same for every committee of a task, so it cannot change any choice. What
remains outside $\sum w$ is:
- **BFT:** the agreement term, which is never negative. Flow's cost is therefore a lower estimate of a BFT
  committee's cost.
- **CFT:** the agreement term, minus a correction. Flow charges a reply to every member, but only the leader
  replies.

Both remainders depend on the leader's region, so they cannot be written as a sum over members alone. That is
exactly what a flow cannot express. This decomposition was checked on 8,070 committee–leader pairs against
both `estimators.estimate` and `tests/oracle.committee`; all agreed.

## 3. The method, step by step

### Step 1. Fix each task's mode and committee size

A flow needs to know, before it starts, how many members each task takes ($n_t$).
- **$f_t = 0$:** every mode has size 1, so $n_t = 1$, and all allowed modes stay open.
- **$f_t \ge 1$, one allowed mode:** that mode, with its size.
- **$f_t \ge 1$, both CFT and BFT allowed:** a fixed rule, "CFT first". The task takes CFT if at least
  $2f_t+1$ agents pass Step 2's check for CFT; otherwise it takes BFT. CFT is the smaller and faster
  committee, so it is usually the cheaper one, but not always. The rule also ignores the fact that several
  tasks may compete for the same few CFT-capable agents.

Call the modes still open for task $t$ $M'_t$. After this step, all modes in $M'_t$ have the same size $n_t$.

**Different sizes for different tasks are fine. A choice of size within one task is not.** Each task has its
own source → task capacity $n_t$, so one flow can serve sizes 1, 3, 4, 5 and 7 side by side. Every E2 batch
does: at 200 agents, 34 tasks of size 1, 17 of size 3, 17 of size 4, 16 of size 5 and 16 of size 7.

What a flow cannot express is "this task takes 3 CFT-capable members *or* 4 BFT-capable members". Letting
the capacity range from $2f+1$ to $3f+1$ would not work, for two reasons:
- the flow could send any number in between (at $f = 2$, 5, 6 or 7 members, and 6 is no committee size);
- nothing would tie the number of members to the mode they all support.

That either–or is a yes/no decision per task, which needs an integer program. So Step 1 decides it in
advance. When CFT-capable agents are scarce, CFT first can send every such task to the same few agents. The
flow then has no solution, even though a plan that mixes CFT and BFT committees exists (section 9).

### Step 2. Decide which agents may serve which task (the arcs)

Agent $a$ may serve task $t$ in mode $m$ when all three of these hold:

$$\text{ok}(t,a,m):\quad s_a > 0,\quad \text{eligibility\_reason}(a,t,m)=\text{None},\quad
\sigma + l(o,r_a) + e_{t,a} + g(m,f_t) \le D_t$$

The third condition is the deadline check one member can do alone: its own dispatch and execution plus the
agreement processing time. Every member of every valid committee passes it. The true latency takes the
maximum over members, which is at least this member's own term, and adds a network part that is never
negative. So the check is *necessary* but not *sufficient*: the network part is not known until the leader
and the other members are.

An *arc* $(t,a)$ exists when $\text{ok}(t,a,m)$ holds for some $m \in M'_t$. The arc remembers the modes it
holds for, $M_{t,a}$.

### Step 3. Price the arcs

Each arc's price is the agent's own cost from section 2: $w_{t,a} = q_{t,a} + 2p(o,r_a) + p(r_a,c_t)$.

### Step 4. Choose every task's members at once (the min-cost flow)

Choose $x_{t,a} \in \{0,1\}$ (agent $a$ serves task $t$) to

$$\min \sum_{(t,a)} w_{t,a}\,x_{t,a}\quad\text{subject to}\quad
\sum_a x_{t,a} = n_t\ \ \forall t,\qquad \sum_t x_{t,a} \le s_a\ \ \forall a.$$

The constraints say that every task gets exactly its number of members, that no agent exceeds its free slots,
and, since $x$ is 0 or 1, that a task cannot take the same agent twice.

**As a network.** Build:
- a source;
- one node per task and one per agent;
- a sink.

Connect them with:
- source → task $t$: capacity $n_t$, price 0;
- task $t$ → agent $a$, for every arc: capacity 1, price $w_{t,a}$;
- agent $a$ → sink: capacity $s_a$, price 0.

Then send $N = \sum_t n_t$ units of flow from the source to the sink at the least total price. One unit on
task $t$ → agent $a$ means "$a$ serves $t$".

**Why the answer comes out in whole units.** The constraint matrix is the incidence matrix of a network, so
it is totally unimodular. With whole-number capacities, the problem's corner solutions are therefore whole
numbers. Min-cost flow algorithms return such a solution, so no branching is needed.

**If the source cannot send all $N$ units,** no assignment satisfies this model. Section 4 says when that
proves something about the real batch.

**Solver.** OR-Tools' `SimpleMinCostFlow` (C++). In the experiments it took 0.003–0.36 s at 100–1,000
agents. HiGHS's LP took 20–32 s on the 1,000-agent, 500-task batches, and networkx was slower still; a
dedicated flow code is what makes the method fast.

**Ties: a fixed rule.** Many flows can cost the same; for example, two agents in the same region at the same
price. The planner must return a plan that is fixed by rule, so prices are replaced by

$$w'_{t,a} = K\,w_{t,a} + \text{rank}(a),\qquad K = N\cdot|A| + 1,$$

where $\text{rank}(a)$ is the agent's position in ID order, from 0.

*Claim:* every flow that is cheapest under $w'$ is also cheapest under $w$.

*Proof:* take flows $F$ and $G$ with $w(F) < w(G)$. Prices are whole numbers, so $w(G) \ge w(F) + 1$. The
rank terms of any flow add up to at most $N(|A|-1) < K$. Then

$$w'(F) \le K\,w(F) + N(|A|-1) < K\,w(F) + K \le K\,w(G) \le w'(G).$$

Among flows of equal $w$, the rule prefers lower-ranked agents. Ties can remain even after this, as the
worked example in section 5.2 shows; the solver then picks deterministically for identical input, but by no
stated rule. This is weaker than the planner's lexicographic tie-break (`tie_break: LEXICOGRAPHIC`).

### Step 5. Choose each task's leader and mode

For each task, let $S_t = \{a : x_{t,a} = 1\}$, and let $C_t = \bigcap_{a\in S_t} M_{t,a}$ be the modes every
member holds. $C_t$ is never empty:
- at $f_t \ge 1$, $M'_t$ has one mode, and every arc holds it;
- at $f_t = 0$, $S_t$ is one agent.

For each $m \in C_t$, run the planner's own leader rule, `estimators.choose`$(t, S_t, m)$. It returns the
cheapest leader whose committee meets the deadline and budget, or none, with the reason (`OVER_BUDGET`,
`DEADLINE_IMPOSSIBLE`). The task takes the cheapest result over $m$.

If no mode has a valid leader, the task is **missed**. This is where the budget and the network part of the
latency are checked, for the first time.

### Step 6. Repair the missed tasks

Let $R$ be the missed tasks. Give each agent the slots that the served tasks leave,
$s'_a = s_a - |\{t \notin R : a \in S_t\}|$. Then run the planner itself on only the tasks in $R$ with slots
$s'$: exact enumeration if the batch is small enough, otherwise the bounded search, then SCIP.
- If the planner returns a plan, add it to the served tasks' committees.
- If not, the flow method returns **no plan**. It claims nothing about whether a plan exists: the served
  tasks' committees were never reconsidered, and they may be what blocks the missed ones.

### Step 7. Validate

The complete plan goes through the production validator (`optimization/validator.validate_plan`). The
validator rebuilds each committee from message lists, repeats the leader choice, and checks coverage, slots,
deadlines and budgets. In the experiments, every flow plan also passed `tests/oracle.committee` and direct
counts.

### The whole method

```
flow_method(batch):
    for each task t:                                  # Step 1
        M'_t, n_t = modes and size (CFT first when f_t >= 1 and both CFT and BFT are allowed)
    arcs = {(t, a): ok(t, a, m) for some m in M'_t}   # Step 2
    price each arc w = q + 2 p(o, r_a) + p(r_a, c_t)  # Step 3
    x = min-cost flow with prices K w + rank(a)       # Step 4
    if no flow carries all N units: return NO_PLAN
    for each task t:                                  # Step 5
        best = cheapest estimators.choose(t, S_t, m) over m in C_t
        if none: mark t missed
    repaired = planner(missed tasks, slots left)      # Step 6
    if missed tasks and no repaired plan: return NO_PLAN
    plan = served committees + repaired committees
    assert validate_plan(plan)                        # Step 7
    return PLANNED, plan
```

## 4. The strict version: a proof that no plan exists

Change Steps 1 and 2 so that the model allows everything a valid plan could use:
- **Modes:** keep every allowed mode, and set $n_t = \min_{m \in M_t} n(m, f_t)$, the smallest committee
  size.
- **Arcs:** add an arc when $\text{ok}(t,a,m)$ holds for *any* allowed $m$.

**Claim:** if this strict flow cannot carry all $N$ units, the batch has no valid plan.

**Proof.** Take any valid plan. Task $t$'s committee $S$ has some mode $m$ and $n(m,f_t) \ge n_t$ members.
Each member $a$ passes the eligibility rules for $m$ (rule 1), has $s_a > 0$ (it is used), and passes the
one-member deadline check: the committee meets the deadline, and its latency is at least
$\sigma + l(o,r_a) + e_{t,a} + g(m,f_t)$. So every member's arc $(t,a)$ exists. Keep any $n_t$ of these
members for each task. Agent $a$ is then used at most as often as in the plan, which is at most $s_a$. That is
a flow carrying all $N$ units, so if no such flow exists, no valid plan exists either. ∎

**What it can prove:** shortages of slots or eligible agents, including conflicts *between* tasks. For
example, several tasks that each have enough agents alone but together need more slots than those agents have.
The bounded search cannot prove these: a bounded pool with no plan is `UNRESOLVED`, by design.

**What it cannot prove:**
- infeasibility caused by budgets (it ignores them);
- infeasibility caused by the network part of the latency;
- infeasibility caused by mixing modes (a task that needs a larger committee than $n_t$ is still credited
  with only $n_t$).

On the 500 random test batches, it never called a feasible batch infeasible, and it proved 233 of the 272
infeasible ones.

## 5. Worked examples (repository examples, real numbers)

All four examples share one setup:
- regions `east` and `west`, with $p = 1$, $l = 2$ ms within a region and $p = 4$, $l = 40$ ms between them;
- the orchestrator and every client in `east`;
- setup $\sigma = 10$ ms and agreement time $g(\text{BFT},1) = 100$ ms;
- every quote costs 10 credits and takes 500 ms;
- deadline 1,000 ms after the planning time.

So an `east` agent's own cost is $w = 10 + 2\cdot 1 + 1 = 13$, and a `west` agent's is
$w = 10 + 2\cdot 4 + 4 = 22$.

### 5.1 `bft_f1`: flow finds the optimum

**Batch:** one BFT task with $f=1$ (4 members) and four `east` agents a1–a4.

**Step 2:** every agent passes the one-member check: $10 + 2 + 500 + 100 = 612 \le 1000$ ms.

**Step 4:** the flow takes all four agents at $4 \times 13 = 52$.

**Step 5:** with leader a1, the true cost is:

| Part | Credits |
| --- | --- |
| flow's own costs | 52 |
| submit and notice, $2p(c,o)$ | 2 |
| agreement, $4\cdot 3\cdot(1+1+1)$ | 36 |
| **total** | **90** |

The latency is:

| Part | ms |
| --- | --- |
| setup | 10 |
| slowest dispatch plus execution, $2 + 500$ | 502 |
| leader–follower rounds, $5\cdot 2$ | 10 |
| slowest reply | 2 |
| agreement processing | 100 |
| **total** | **624** |

90 is the documented optimum. (Similarly, `cft_f1`: flow 39 → cost 49; `direct`: 13 → 15. Both are optimal.)

### 5.2 `feasible_capacity`: flow fails where the ILP succeeds

**Batch:**
- task-1: BFT, $f=1$ (4 members), budget 100;
- task-2: direct (1 member), budget 100;
- agents a1–a4 in `east` and a5 in `west`, one free slot each.

The batch needs 5 members and has 5 slots, so **every agent must be used, including a5.**

**What flow sees.** Two assignments cost the same to the flow:

| Plan | task-1 | task-2 | flow price | true cost |
| --- | --- | --- | --- | --- |
| A | a1, a2, a3, a4 | a5 | $4\cdot 13 + 22 = 74$ | $90 + 24 = $ **114** (the optimum) |
| B | three of a1–a4, plus a5 | the fourth | $3\cdot 13 + 22 + 13 = 74$ | at least $135 + 15 = 150$, and task-1 is **over budget** |

Both use each agent once, so even the tie rule's rank terms are equal: $0+1+2+3+4$ either way. OR-Tools
returned a plan of type B: task-1 = {a1, a3, a4, a5}, task-2 = {a2}.

**Why plan B is so much dearer.** a5 is far from the others, and in BFT every follower exchanges
$4(n-1) = 12$ messages with the leader. With leader a1:

| Part | Credits |
| --- | --- |
| compute | 40 |
| messages to and from the orchestrator, $2 + 2(1+1+1) + 2\cdot 4$ | 16 |
| agreement, $12\cdot(1+1+4)$ | 72 |
| replies, $1+1+1+4$ | 7 |
| **total** | **135** |

With a5 leading, the agreement term is $12\cdot(4+4+4) = 144$, for a total of 207.

**Step 5:** every leader is over budget (135, 135, 135, 207 > 100), so task-1 is missed with `OVER_BUDGET`.

**Step 6:** only a1, a3, a4 and a5 have slots left, so the only committee is the one that just failed. Repair
reports `INFEASIBLE` on the reduced problem, and the flow method returns **no plan**. The planner finds plan A
(114).

This one example shows three of the limits: flow cannot see the agreement messages, cannot see budgets, and
leaves ties open.

### 5.3 The deadline gap, on the same committee

a5's one-member check is $10 + 40 + 500 + 100 = 650$ ms. The committee {a1, a3, a4, a5}, with either kind of
leader, actually takes:

| Part | ms |
| --- | --- |
| setup | 10 |
| a5's dispatch and execution, $40 + 500$ | 540 |
| leader–follower rounds, $5 \cdot 40$ | 200 |
| a5's reply | 40 |
| agreement processing | 100 |
| **total** | **890** |

If the deadline were 800 ms, a5 would pass flow's check, flow could put it in the committee, and Step 5 would
find no leader in time (`DEADLINE_IMPOSSIBLE`). The 240 ms that flow cannot see are the network part.

### 5.4 `infeasible_capacity`: the strict flow proves infeasibility in one step

**Batch:** the same two tasks, but only a1–a4, with one slot each. The tasks need 5 members and the agents
have 4 slots, so the source cannot send 5 units. By section 4, no valid plan exists. This matches the
documented result: infeasible.

## 6. What the method guarantees, and what it does not

| Requirement | How flow treats it |
| --- | --- |
| Every member individually eligible (skills, mode, executor, result policy, quote, heartbeat) | **Exact**: no arc otherwise |
| Distinct members in a committee | **Exact**: arc capacity 1 |
| Different committee sizes for different tasks | **Exact**: each task has its own capacity $n_t$ |
| Committee size of a task that allows only one size | **Exact** |
| Free slots | **Exact**: agent → sink capacity |
| Compute cost; dispatch and completion messages | **Exact** |
| Submit and notice messages | Left out, harmlessly: a constant per task |
| Replies to the client | Exact for BFT; for CFT, overcharged (every member, not just the leader) |
| Agreement messages | **Not seen**: they depend on the leader's region |
| Deadline | A necessary check per member; the network part is checked only in Step 5 |
| Budget | **Not seen** until Step 5 |
| A choice between sizes within one task (CFT with $2f+1$ or BFT with $3f+1$) | **Not in the flow**: fixed beforehand by the CFT-first rule, not chosen jointly with the other tasks |
| Least total cost | Only for flow's own prices; never proven for the true cost |
| The planner's tie rule | No: it has its own rank rule, and some ties stay open |
| Proving infeasibility | Only the strict version, and only for slot and eligibility shortages |
| Validity of what it returns | Yes: Step 7 rejects anything invalid |

The leader-region flow (section 10) changes three rows: agreement messages and CFT replies become **exact**
for the fixed leader region; the deadline gets a sufficient check as a fallback; and the CFT-or-BFT choice is
made per task from the cheapest committee alone, with a switch when the flow runs short.

Two consequences matter most for the first version:
- **Flow alone is exact only in special cases.** With messages free, or all agents in one region with no
  binding deadline or budget, its prices equal the true costs up to a constant per task. Otherwise its plan
  can be arbitrarily worse than the optimum.
- **Repair is greedy.** It keeps every committee that passed Step 5, even when those committees are what
  leaves no room for a missed task (section 5.2).

## 7. Running time

| Step | Cost |
| --- | --- |
| Arcs and prices (Steps 2–3) | One eligibility check per task–agent pair: 1.3 s at 1,000 agents and 500 tasks |
| Flow (Step 4) | 0.003–0.36 s at 100–1,000 agents |
| Leaders (Step 5) | $\sum_t n_t^2$ committee estimates: 0.04 s |
| Repair (Step 6) | A planner run on the missed tasks: usually the largest part (47–75% of flow's time at E2's sizes) |
| Validation (Step 7) | 0.4 s |

Against today's planner on the same footing (both paying the one-time snapshot hash), the whole method is
1.1–1.5× faster at 500–1,000 agents and 2.2–3.4× faster at 100–200.

## 8. How it could fit with the ILP (proposed, not decided)

- **As a source of committees.** Add flow's committees (after Steps 5–6) to the planner's bounded pool before
  SCIP solves; the "seeded ILP". SCIP then picks the best mix of the planner's and flow's committees. Both
  methods' plans are in that pool, so when SCIP solves the pool to optimality, its plan is never worse than
  either method alone; when flow gives no committees, it is the planner. The planner's guarantees (validation, tie rule, statuses) are
  unchanged.
- **As a fast check before planning.** Run the strict flow first (about 0.1 s at 200 agents). If it finds no
  flow, return `INFEASIBLE` with a proof. Otherwise plan as usual.

## 9. Evidence from the edge-case experiments

These experiments are throwaway scratchpad runs, not recorded in DESIGN §7. Batches are E2's generator with one
setting pushed to an extreme.

**16 agents, 8 tasks, 20 batches per setting (final).** Complete enumeration gives the true optimum.
"Bounded" is the planner's method at scale, run on these batches. "Above" is the average cost over the
optimum, among the batches where the method found a plan.

| Setting | Flow alone (no repair) | Flow + repair | Bounded ILP | Seeded ILP |
| --- | --- | --- | --- | --- |
| E2-like (message prices ×1) | 9 of 19 feasible, 0.3% above | 15/19, 2.1% above | 19/19, 4.7% above | 19/19, 0.8% above |
| Message prices ×100 | 8/19, 33% above | 15/19, 33% above | 19/19, 1.5% above | 19/19, 1.3% above |
| One region, equal prices (ties) | 100/100, all optimal | 100/100, all optimal | 100/100, 5.3% above | 100/100, all optimal |
| Budgets at 1.5–2× the task's cheapest committee | 1 of 26 | 4/26 | 15/26 | 16/26 |
| Only 25% of agents support CFT | 5/17 (7 times the flow model had no solution) | 7/17 | 17/17, 8.6% above | 17/17, 4.0% above |
| Free slots = members needed | 6/18 | 6/18 | 18/18 | 18/18 |
| Deadlines at 1.1× the P90 time | 0/15 | 9/15 | 15/15 | 15/15 |

On infeasible batches:
- **Slot shortage** (5% more members than slots): the strict flow proved 20 of 20; the bounded ILP 2 of 20.
- **Budget-infeasible** (budgets at the cheapest committee): the strict flow proved 0 of 20, the bounded ILP
  1 of 20; only complete enumeration proved them.
- **Exact ILP at its default 30 s limit:** it ended `UNRESOLVED` on 15 of the 100 tie batches and 3 of the
  120 capacity batches, where flow answered in milliseconds.

**200 agents, 100 tasks (E2's size), 3 batches per setting.** Today's planner, at this size the bounded
search, against flow + repair:
- **Message prices ×1:** flow + repair is 6.4% cheaper.
- **Message prices ×100 and ×1000:** it is 7.9% and 13.8% dearer.
- **Tightest deadlines:** the planner took 131–187 s and ended `UNRESOLVED`; the strict flow proved
  infeasibility in 0.1 s.
- **Every $f \ge 1$ task allows CFT or BFT:**

  | Agents supporting CFT | Flow model had no solution | Flow + repair planned | Planner planned |
  | --- | --- | --- | --- |
  | 50% | 2 of 3 | 1 of 3 | 3 of 3 |
  | 25% | 3 of 3 | 0 of 3 | 3 of 3 |

  At 1,000 agents (50% CFT support, one batch), the flow model had no solution and the planner planned.
- **Budgets at 3× or less:** neither planned and neither could prove infeasibility.

**Against a lower bound.** Column generation (one batch per setting) gives a lower bound on the optimum.
Where it converged and message prices were ×1 or free:
- flow + repair came within 0.03–3.1% of the bound;
- today's planner came within 3.6–10.9%.

At ×100 and ×1000 the order flips:

| Method | ×100 | ×1000 |
| --- | --- | --- |
| flow + repair | 12.9% above | 18.0% above |
| today's planner | 5.2% | 4.6% |
| seeded ILP | 4.8% | 2.8% |
| column generation | 0.7% | 0.2% |

On 10 settings (tight deadlines, tight capacity, scarce CFT support, $f \ge 1$ only), column generation did
not converge within its time limit, so those bounds are valid but loose.

**1,000 agents, 500 tasks (one batch per setting).**
- Flow + repair was 6.4–10% cheaper than today's planner on 7 of the 10 settings.
- It was 7% dearer at message prices ×100, where the seeded ILP equalled the planner.
- It found no plan when only 50% of agents support CFT (the flow had no solution), and on the batch with
  many ties (repair failed). In both cases the planner planned.

**Time at 200 agents, one process on a quiet machine, record hash already paid:**

| Method | Time |
| --- | --- |
| Today's planner, usually | 0.2–4.7 s |
| Today's planner, with budgets at 5× | 15 s |
| Today's planner, tightest deadline (ended `UNRESOLVED`) | 127 s |
| Flow + repair | 0.07–2.1 s (the flow solve itself 0.008–0.05 s) |
| Strict flow proof | 0.04–0.15 s |
| Seeded ILP (planner, then flow, then SCIP over both) | 0.5–16 s |

## 10. The leader-region flow: a fairer version, tested

The first version lost by construction wherever messages were costly. It priced each member's compute, its
two orchestrator messages and its reply, but not the agreement messages, which are most of a committee's
message cost: with BFT at $f=1$, each follower exchanges $4(n-1) = 12$ messages with the leader, against 3
of its own. This section removes that blind spot without leaving min-cost flow.

### The observation

Fix the leader's region $R$ of task $t$ (the leader itself is still chosen by the flow, among the agents in
$R$). Then every term of the cost in section 1 belongs to one member:

| Member | Price |
| --- | --- |
| leader $\ell$ (in $R$) | $q_{t,\ell} + 2p(o,R) + p(R,c_t)$ |
| BFT follower $a$ | $q_{t,a} + 2p(o,r_a) + p(r_a,c_t) + 4(n-1)\,p(R,r_a)$ |
| CFT follower $a$ | $q_{t,a} + 2p(o,r_a) + 5\,p(R,r_a)$ |

plus $2p(c_t,o)$, the same for every committee of the task. The sum is the planned cost exactly, including
the primary-centric BFT bound and CFT's single reply. The code asserts it against `estimators.estimate` on
every committee the flow returns, and it held on all of them.

### The network

Per task, two nodes instead of one: a *leader node* that takes 1 unit, with arcs to the eligible agents in $R$
at the leader price, and a *follower node* that takes $n_t-1$ units, with arcs to every eligible agent at the
follower price. An agent that has both arcs gets a small node of capacity 1 in between, so it can't be both
leader and follower of one task. Agents still end in one arc to the sink with capacity = free slots. **This
is still a plain min-cost flow**, so integral solutions and the fast solvers apply. (Section 11 item 2
previously said fixing leader regions needs a side constraint. That was wrong: the split node avoids it.)

### Deadlines

With $R$ fixed, each arc's check adds the network time that member forces on its own: for a BFT follower
$5\,l(R,r_a) + \max(l(r_a,c_t), l(R,c_t))$, for a CFT follower $4\,l(R,r_a) + l(R,c_t)$. That is still only
necessary, because the latency is a sum of maxima over members. As a fallback the method has a **sufficient**
check: choose a cap $\rho$ on the leader-to-follower latency and, for BFT, a cap $C$ on every reply; keep only
arcs within the caps and with $\sigma + l(o,r_a) + e_{t,a} + 5\rho + C + g \le D_t$ (CFT: $4\rho + l(R,c_t)$
in place of $5\rho + C$). Every committee built from those arcs meets the deadline. The caps chosen are the
pair whose cheapest committee alone is cheapest.

### Budgets

An arc is dropped when even the cheapest committee through it would be over budget (a necessary condition).
A budget is a cap on a sum of member prices, a knapsack constraint, so the flow still can't enforce it.

### Choosing the leader region and the mode (the rule)

1. **Options.** For each task, every allowed (mode, $R$) with the cost of its cheapest committee alone, ignoring
   the other tasks. Start every task on its cheapest option.
2. **Shortage.** Solve for the maximum flow at least cost. A task that isn't fully served moves to its next
   untried option: another region of the same mode if its leader node was left empty, otherwise the other mode.
3. **Refine.** Choose leaders with `estimators.choose`. Each task moves to its chosen leader's region; a task
   with no valid leader moves to its next option. Solve again until nothing changes or 20 solves.
4. **Second phase,** only if the best plan so far still has a deadline miss: from that plan, each such task
   takes a deadline-safe option (its own region first, then the others by cost), and steps 2–3 run again.
5. **Repair** as in step 6 of section 3, then keep the cheaper of the two phases' plans.

### Evidence: every batch rerun

Same batches, same checks: every plan passed the validator and the oracle, and none was below the optimum or
on a batch the exact planner proved infeasible.

**16 agents (741 feasible batches).** On the 724 where today's bounded planner, the leader-region flow and
the seeded ILP all found a plan, the average cost above the optimum was:

| Method | Above the optimum | Plans (of 741) | Optimal plans |
| --- | --- | --- | --- |
| Bounded ILP (today's planner at scale) | 4.7% | 728 | 10 |
| First flow + repair | 3.0% (on the 584 it planned) | 589 | 154 |
| **Leader-region flow + repair** | **0.9%** | 728 | 249 |
| Seeded ILP (bounded pool + leader-region flow's committees) | **0.4%** | 732 | 270 |

The leader-region flow was cheaper than the bounded ILP on 663 of those 724 batches. By edge case, as
"plans, average above the optimum":

| Setting | First flow + repair | Leader-region flow + repair | Bounded ILP | Seeded ILP |
| --- | --- | --- | --- | --- |
| E2-like (messages ×1) | 15/19, 2.1% | 19/19, 0.5% | 19/19, 4.7% | 19/19, 0.4% |
| Messages ×10 | 15/19, 8.4% | 19/19, 1.1% | 19/19, 4.3% | 19/19, 0.8% |
| Messages ×100 | 15/19, 33% | 19/19, 3.1% | 19/19, 1.5% | 19/19, 0.4% |
| Messages ×1000 | 15/19, 38% | 19/19, 4.1% | 19/19, 1.6% | 19/19, 0.9% |
| Budgets 1.5–2× | 4/26 | 15/26 | 15/26 | 17/26 |
| CFT support 50% | 7/17, 10.1% | 17/17, 7.8% | 17/17, 4.4% | 17/17, 1.5% |
| CFT support 25% | 7/17, 0.4% | 17/17, 5.3% | 17/17, 8.6% | 17/17, 3.5% |
| Free slots = members needed | 6/18, 0.3% | 18/18, 0.9% | 18/18, 5.5% | 18/18, 0.6% |
| Deadlines 1.1× P90 | 9/15, 1.8% | 14/15, 1.6% | 15/15, 2.9% | 15/15, 1.0% |
| $f=1$ only | 10/20, 1.2% | 20/20, 0.3% | 20/20, 7.5% | 20/20, 0.2% |
| Ties (one region, equal prices) | 100/100, optimal | 100/100, optimal | 100/100, 5.3% | 100/100, optimal |

Its 13 failures on feasible batches: 11 with budgets at 1.5–2×, and 2 with deadlines at 1.05–1.1×.

**200 agents (3 batches per setting), against today's planner:**
- It planned every batch the planner planned, including those where the first flow failed: 25% and 50% CFT
  support, free slots = members needed, and scarce skills.
- It was 6–10% cheaper on most settings.
- At messages ×100 and ×1000 it was 1.7% and 1.1% dearer; the first flow was 7.9% and 13.8% dearer.
- With 50% CFT support it was 0.4% cheaper.
- Against the column-generation bound (one batch per setting, converged), it was 0.08–2.0% above with messages
  free, ×1 or ×10, where the planner was 6.6–8.5% above. At ×100 and ×1000 it was 6.3% and 5.5% above, against
  the planner's 5.2% and 4.6%.
- The infeasible batches are unchanged: the strict flow proves the slot and deadline ones; nothing proves the
  budget ones.

**1,000 agents (one batch per setting):**
- It planned all 10; the first flow planned 8.
- It was 5–11% cheaper than the planner on 8, 1.9% cheaper with 50% CFT support, and 2.8% dearer at
  messages ×100, where the seeded ILP equalled the planner.

**Planning time.** One batch per setting, each method alone on a quiet machine. Every method's time includes
the production validator, and the record hash is paid beforehand. The seeded ILP's time is the planner's
candidate generation, plus the fair flow, plus SCIP over both pools.

| Method | 200 agents: median (range), 40 batches | 1,000 agents: range, 4 batches |
| --- | --- | --- |
| Today's planner | 1.2 s (0.19–14.6 s) | 7.0–24.2 s |
| First flow + repair | 0.27 s (0.16–23.7 s) | 3.6–12.7 s |
| Leader-region flow + repair | 1.4 s (0.33–5.4 s) | 40–60 s |
| Seeded ILP | 3.0 s (0.58–25.2 s) | 74–82 s |
| Strict flow proof | 0.11 s (0.04–0.15 s) | 3.7–5.2 s |

- **The leader-region flow is not faster than the planner.** At 200 agents it is about as fast (faster on 13
  of 40 batches) and has a smaller worst case (5.4 s against 14.6 s). At 1,000 agents it is 2–8× slower.
- **Why.** It solves up to 20 flows instead of one, on a larger network. One solve takes 0.03–0.04 s at 200
  agents and about 1.2 s at 1,000; rebuilding the network in Python each time costs about as much again.
  Its best plan was found at solve 1–18 at 200 agents and 14–16 at 1,000, so capping the rounds would cost
  cost. Even with no Python overhead, 20 solves of 1.2 s exceed the planner's usual time at 1,000 agents.
- **Batches with no plan.** The strict proof took 0.07 s on the slot- and deadline-infeasible batches, where
  the planner took 26 s and 126 s (ending `UNRESOLVED`) and the leader-region flow 4 s and 25 s. Neither
  proves the budget-infeasible ones.

### What is still outside the flow

- **Budgets:** a cap on a sum. 11 of the 13 failures at 16 agents are on batches with budgets at 1.5–2×
  (9 of them a budget miss, 2 a deadline miss).
- **The choice of mode and leader region:** a rule picks them. The ILP stays ahead where that choice matters
  most: 1.5% vs 3.1–4.1% above the optimum at costly messages, and 4.4% vs 7.8% at 50% CFT support.
- **Deadlines:** exact only through the conservative fallback.
- **Proofs:** it proves nothing; the strict flow of section 4 is still the proof.

## 11. Possible tightenings (not implemented, for discussion)

1. **A tighter deadline check for BFT and direct.** Every BFT member's reply is part of the maximum, so
   $l(r_a, c_t)$ can be added to the one-member check, and direct's whole network part is $l(r_a, c_t)$. Both
   checks would remain necessary, so the strict proof stays valid and proves more. CFT cannot be tightened
   this way, because its network part depends on the leader.
2. **Fix each task's leader region first.** Now implemented and tested: section 10. (This item used to say
   it needs a side constraint; a leader node and a follower node per task avoid it.)
3. **Choose the mode by trying both.** For tasks that allow CFT and BFT, solve with CFT and with BFT and keep
   the better result; or hand mode-mixed batches to the ILP.
4. **A repair that can undo.** When repair fails, free the committees that share agents with the missed tasks
   and re-plan them together. Seeding the ILP does this implicitly.

## 12. Questions for review

- Is the leader-region flow's rule for mode and region acceptable, or should mode-mixed batches go straight to
  the ILP?
- Is "CFT first" (the first version's rule) still worth keeping anywhere?
- Should flow ever plan alone? Or only seed the ILP and provide the infeasibility proof?
- If the strict flow becomes a preflight, should its proof report a new reason code (for example
  `SLOT_CONFLICT_PROOF`), or reuse `BATCH_CAPACITY_INFEASIBLE`?
- Is the rank tie rule acceptable inside the seeded ILP? The planner's own tie-break would still decide among
  equal-cost plans.
