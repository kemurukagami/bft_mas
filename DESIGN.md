# Design: fault-tolerant multi-agent task assignment

Status, 2026-10-26: milestones 1 (the planner) and 2 (the simulator) are implemented;
a first step of milestone 4, the networked runtime (§9.9), is implemented; both chosen
agreement protocols (§9.7, §9.8) run in the simulator and over the network, and the
planner prices them, in their average case by default (§2, DEC-102); the rest of
milestones 3–5 is planned. Package version 0.3.0; 1,920 tests pass.
Source of the requirements: `09232026.pptx`, slides 5–11.

This document explains how the system works and why. The other documents:

- [README.md](README.md): how to use it. The input formats, commands, statuses, and
  output fields. It is the contract.
- [DECISIONS.md](DECISIONS.md): the current state, the open questions, and every
  decision.
- `archive/docs/`: the earlier, longer documents, unchanged. §10 says which one holds
  what.

## 1. The system in one page

**What it does.** Clients submit tasks. One orchestrator decides which agents run each
task, at the lowest total cost, so that every task meets its budget and deadline and
no agent is overbooked. A task can ask for fault tolerance; it is then run by a
committee of agents instead of one.

| Term | Meaning |
| --- | --- |
| Client | Submits a task and receives its result. Each task has a client location. |
| Orchestrator | The single, trusted coordinator at a fixed location. It plans and dispatches. |
| Agent | A worker with skills, free slots, a location, and a quote (price and time) per task. |
| Committee | The agents chosen for one task. Every member must be able to do the whole task alone. |
| Leader | One committee member that coordinates agreement. The planner chooses it. In the BFT protocol it is the first primary, and a faulty primary is replaced (§5, §9.7). In the CFT protocol (§9.8) it runs the task and the others check its output, and a leader that crashes is replaced by the next member in a fixed order (DEC-72). The default cost model prices the fault-free path, plus changes of leader at a configured rate (§2.2); `protocols-worst-v1` budgets `f` faulty leaders (§2.9). |
| Region | A group of nearby locations. Message prices and latencies are given per pair of regions. |
| Quote | One agent's price and time for one task: for a run, and, as a committee member, for a check and a ranking. |

| Mode | Members for fault tolerance `f` | Protocol it is priced for | Tolerates |
| --- | --- | --- | --- |
| direct | 1 (only at `f = 0`) | none | nothing |
| CFT | `2f + 1` | propose, amend, rate (§9.8): the leader runs, the others check | `f` crashed members |
| BFT | `3f + 1` | rank, then agree (§9.7): every member runs and ranks | `f` arbitrary (Byzantine) members |

**The pipeline.**

```text
plan:      scenario JSON → strict parse → snapshot → candidate committees → SCIP
           → tie-break → independent validator → plan JSON
simulate:  envelope JSON → plan (as above) → recheck → run in virtual time → run JSON
online:    batch JSON → plan → connect to the nodes, recheck → dispatch over TCP
           → members run and agree (BFT; CFT under protocols-net-v1)
           or report (direct; CFT otherwise) → run JSON                  (§9.9)
offline:   quote   (node profiles and prices → quotes)
           regions (agent locations → region centers and link table)
```

**What exists.**

| Milestone | Deliverable | State |
| --- | --- | --- |
| 1 | The planner: validation, candidates, SCIP, validator, CLI | implemented; reworked 2026-10-03 for the protocol cost model |
| 2 | One batch executed in virtual time by simulated workers and a central result collector | implemented 2026-10-04 |
| 3 | Durable runtime: SQLite, atomic reservations, local worker processes, restart recovery | planned, no plan written |
| 4 | Real Paxos and PBFT with authenticated messages | first step implemented 2026-10-21 (§9.9): agent nodes and the orchestrator as separate processes over TCP with Ed25519 signatures; BFT committees run the chosen protocol (§9.7), and since 2026-10-26 CFT committees the chosen CFT protocol (§9.8, DEC-97) |
| 5 | A real inference adapter, performance experiments | planned |

**What is real and what is modeled.** The planner *prices* the two chosen protocols: by
default their fault-free path, with the rates of other paths as settings (§2); on request
their worst case (§2.9). Until 2026-10-26 it priced Paxos and textbook PBFT, which nothing
runs; that model is kept only to reproduce earlier experiments. The simulator counts matching results with a
central collector, or runs the chosen protocols among simulated members: the BFT protocol
(§9.7) with `rank-pbft-sim-v1`, and both with `protocols-sim-v1`. The networked runtime
(§9.9) runs them between real processes over TCP, with real signatures, but its nodes
compute the workloads instead of calling a model, and nothing in it is durable. Durable
state (milestone 3) is not built.

**Design principles** (from the first design, still in force):

1. **Batches are simultaneous.** Capacity means concurrent slots. A task holds one
   slot on each member until that member's work has stopped.
2. **Placement is not consensus.** Choosing `3f + 1` agents does not make a task
   Byzantine fault tolerant; a protocol must run.
3. **Agreement is not correctness.** Several agents can agree on a wrong answer. The
   system makes no claim about answer quality.
4. **The task states its failure model.** `allowed_modes` is the authorization. The
   planner never lowers `f` or switches to a mode the task did not allow, and direct
   mode is rejected when `f > 0`.
5. **Members cover the whole task individually.** Skills are never pooled across a
   committee.
6. **A plan is never accepted on the solver's word.** An independent validator rebuilds
   every number first.

**Excluded on purpose:** skill proficiency scores, benchmark profiling, probabilistic
success estimates, reliability calculations, and market-style routing. Also deferred:
task decomposition, robots, payments, open membership, and a dashboard.

## 2. Cost and latency model

README "Cost and latency model" is the specification. This section gives the same model
formally, with the properties the planner relies on. Since 2026-10-26 (DEC-102, DEC-103)
the default, `protocols-average-v1`, prices the protocols that run: propose, amend, rate for
CFT (§9.8) and rank, then agree for BFT (§9.7), in their **average case**. Until experiment
E1 measures how often members disagree and leaders fail, that is their **fault-free path**
(§2.2 to §2.4), plus the expected cost of the other paths at two configured rates, both 0
by default (§2.2, "Rates"). §2.9 gives the two other models: the worst case,
`protocols-worst-v1`, and the superseded Paxos and PBFT prices, `textbook-v1`, kept only
to reproduce the experiments made before.

### 2.1 Notation

| Symbol | Meaning |
| --- | --- |
| `T`, `A` | the tasks of the batch; the agents |
| `c_t`, `o` | the client of task `t`; the orchestrator |
| `w_ti`, `e_ti` | agent `i`'s quoted price and time for running task `t` (`compute_cost`, `execution_ms`) |
| `k_ti`, `κ_ti` | its quoted price and time for checking another member's output (`check_cost`, `check_ms`) |
| `r_ti`, `ρ_ti` | its quoted price and time for ranking the committee's outputs (`ranking_cost`, `ranking_ms`) |
| `μ(a, b)`, `lat(a, b)` | price and latency of one message between the regions of `a` and `b` |
| `B_t`, `R_t` | budget of `t`; time from planning to its deadline |
| `u_i` | free slots of agent `i` |
| `n` | committee size: 1, `2f + 1`, or `3f + 1` |
| `p_a`, `p_c` | `amendment_permille` and `leader_change_permille`: rates per thousand tasks |

`μ` and `lat` are lookups in the scenario's link table. Both are symmetric and satisfy
the triangle inequality (a direct link is never dearer or slower than a detour); the
parser enforces this. Distance plays no part: it is used only to assign each location
to its nearest region center (§2.7).

For a committee `G` and a member `P`:

```text
H(G, P) = Σ_{i∈G, i≠P} μ(P, i)       price of one message from P to every other member
S(G)    = Σ_{i<j in G} μ(i, j)        price of one message between every pair
R(G, P) = max_{i∈G, i≠P} lat(P, i)    P's radius: the slowest link from P to another member
F(i)    = 2·μ(o, i)                   dispatch to member i and its completion notice
K_t     = 2·μ(c_t, o)                 submit, and the membership notice to the client
```

A check and a ranking are model calls of their own, quoted beside the run: a check reads
the task and one output, a ranking the task and every candidate output. `bft-mas quote`
derives them from a node's profile (§6.1).

### 2.2 Cost

The fault-free path: no member crashes, and a CFT leader's output passes its checks.

```text
direct, G = {a}:    C = w_ta + F(a) + μ(a, c_t) + K_t
CFT, leader L:      C = w_tL + Σ_{i≠L} k_ti + Σ_{i∈G} F(i) + 5·H(G, L) + μ(L, c_t) + K_t
BFT, exact:         C = Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + 6·S(G) + H(G, P) + K_t
BFT, planned:       Ĉ = Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + (6n − 5)·H(G, P) + K_t
```

- **CFT** (§9.8): only the leader runs the task. It sends its output to each follower
  (ballot); the follower checks it in one model call and answers (verdict); the leader
  stores the answer with the follower (store, acknowledgement) and tells it the decision
  (decided). Five messages per follower, then the leader answers the client.
- **BFT** (§9.7): every member runs the task and sends its output to every other member
  (`n(n − 1)` messages, costing `2S`), ranks the outputs in one model call, and sends its
  ranking to the primary (`H`). The primary's pre-prepare (`H`), the prepares (`(n − 1)²`,
  costing `2S − H`), and the commits (`n(n − 1)`, `2S`) follow, and every member replies
  to the client. The internal messages cost exactly `6·S(G) + H(G, P)`.

**Why BFT has two costs.** `S(G)` depends on every pair of members, which makes the
best committee hard to find. The planner therefore uses an upper bound that depends
only on each member's link to the primary.

**Proposition (primary-centric bound).** For every member `P`,
`S(G) ≤ (n − 1)·H(G, P)`. For the best primary `P*`, also `S(G) ≥ (n/2)·H(G, P*)`.

*Proof.* Pairs containing `P` cost exactly `H(G, P)`. Every other pair satisfies
`μ(i, j) ≤ μ(i, P) + μ(P, j)`, and each member other than `P` appears in `n − 2` such
pairs, so `S ≤ H + (n − 2)·H`. For the lower bound, `2S = Σ_x H(G, x) ≥ n·H(G, P*)`. ∎

Consequences:

- The planned agreement cost `(6n − 5)·H` is never below the exact `6S + H`, so a budget
  check on `Ĉ` is safe. It can reject a committee whose exact cost would have fit.
- At the best primary the exact agreement cost is at least `(3n + 1)·H`, so the planned
  one is below twice it (`(6n − 5)/(3n + 1) < 2`).
- If the planner minimizes the planned total exactly, the exact cost of its plan is
  below twice the smallest possible exact cost (provided the cheapest assignment also
  passes the budget checks on `Ĉ`). Under the textbook model's bound the gap measured far
  smaller: plans cost 0.1% more than the true optimum on average and 7.5% at worst (§7,
  X11); it has not been measured for this one.
- Every candidate reports both: `total_cost` (planned) and `actual_total_cost`
  (exact). Budgets and the objective use the planned cost; the simulator charges the
  exact cost.

**Rates** (DEC-102, DEC-103). `p_a` and `p_c` add the expected cost of the other paths. Write
`p⟨x⟩` for `⌈p·x / 1000⌉`. In the planned cost each member's share is rounded up on its own,
with a message between two followers priced through the leader, so that §2.3 still holds;
the exact cost prices every message on its own link and rounds the whole extra once. Both
rates are 0 by default, allowed only with this model, and apply only to committees with
followers.

```text
CFT, an amendment round (every follower rejects; versions, ranking requests, rankings):
  planned  p_a⟨r_tL⟩ + Σ_{i≠L} p_a⟨(2n − 1)·μ(L, i) + r_ti⟩
  exact    p_a⟨V + 2·H(G, L) + Σ_{i∈G} r_ti⟩,  with V = Σ_{i≠L} Σ_{j≠i} μ(i, j)
CFT, one change of leader (takeover requests, then one more fault-free pass):
  planned  p_c⟨w_tL + μ(L, c_t)⟩ + Σ_{i≠L} p_c⟨6·μ(L, i) + k_ti⟩
  exact    p_c⟨w_tL + μ(L, c_t) + 6·H(G, L) + Σ_{i≠L} k_ti⟩
BFT, one change of primary (the view change, then the new view's prepares and commits):
  planned  Σ_{i≠P} p_c⟨6(n − 1)·μ(P, i)⟩
  exact    p_c⟨6·S(G)⟩
```

The planned extra is never below the exact one: `V ≤ (2n − 3)·H(G, L)` and
`S ≤ (n − 1)·H(G, P)` by the triangle inequality, and rounding shares up one by one is
never below rounding their sum. The repeated CFT pass is priced from the planner's leader,
an approximation: the next leader has other links. The rates change the cost, not the
time: the deadline check uses the fault-free path (§2.4).

### 2.3 The property that makes search fast

Once the leader is fixed, every cost above is a sum of one term per member:

| Mode | Each other member `i` adds | The leader adds |
| --- | --- | --- |
| CFT | `k_ti + F(i) + 5·μ(L, i)`, plus its rate shares | `w_tL + F(L) + μ(L, c_t)`, plus its rate shares |
| BFT (planned) | `w_ti + r_ti + F(i) + μ(i, c_t) + (6n − 5)·μ(P, i)`, plus its rate share | `w_tP + r_tP + F(P) + μ(P, c_t)` |

`μ` depends only on regions. So for a leader in a given region, each agent has one
price tag: its quoted prices plus an offset that depends on its region. The cheapest
committee is the leader plus the agents with the lowest price tags. No pair of members
has to be considered together. In CFT the leader's tag (a run) differs from a follower's
(a check), so the search takes the leader and the followers apart. The bounded search
(§3.2) is built on this.

### 2.4 Latency

The fault-free path, with `R` the leader's radius `R(G, L)` (`R(G, P)` in BFT):

```text
direct:  setup + lat(o, a) + e_a + lat(a, c) + agreement_ms[direct][0]
CFT:     setup + lat(o, L) + e_L + max_{i≠L} (2·lat(L, i) + κ_i) + 2R + lat(L, c) + agreement_ms[cft][f]
BFT:     setup + max_i (lat(o, i) + e_i) + max_i ρ_i + 9R + lat(P, c) + agreement_ms[bft][f]
```

- CFT: the dispatch to the leader, its run, the ballot, the slowest follower's check and
  verdict, the store and its acknowledgement, the answer.
- BFT: the slowest member's dispatch and run, the outputs (any two members are at most
  `2R` apart), the slowest ranking, the ranking to the primary (`R`), the pre-prepare
  (`R`), the prepares (`2R`), the commits (`2R`), and the replies (a member is at most
  `lat(P, c) + R` from the client): `9R` in all.

`agreement_ms[mode][f]` is processing time (signing, verifying, deciding), not network
time. The estimate is conservative: it waits for the slowest member where the protocols go
on with the fastest few (`f` approvals and `f + 1` stores in CFT; `n − f` outputs and
`2f + 1` rankings in BFT, after their waits), and it routes every hop over the leader's
radius. Fault-free simulated runs of both protocols, with checks and rankings no longer
than quoted, decide no later than it (§8, `test_average_pricing.py`); faults can delay
them past it.

Under the central collector (`central-sim-v1`, §5), which stands in for agreement by
counting votes from members that all run the task, this estimate bounds direct and BFT
commits but not CFT ones: the collector waits for `f + 1` runs, while the estimate counts
the leader's run and the followers' checks.

### 2.5 Candidates and the optimization model

A **candidate** is one (task, member set, mode). It is feasible when:

- the mode is allowed, and the set has exactly `n` members;
- every member is eligible on its own: available, recent heartbeat, all required
  skills, supports the mode, executor, and result policy, and has an unexpired quote;
- some member, as leader, keeps the planned cost within `B_t` and the latency within
  `R_t`. The candidate's leader is the cheapest such member (ties: lowest agent ID).

With one binary variable `x_h` per candidate `h`, and `C_h` its planned cost:

```text
minimize    Σ_h C_h · x_h
subject to  Σ_{h for task t} x_h = 1              for every task t      (exactly one committee)
            Σ_{h containing agent i} x_h ≤ u_i     for every agent i     (capacity)
```

Everything nonlinear (membership, leader, cost, latency) is settled before the solver
runs, so this is a plain binary program with integer coefficients, solved by SCIP.

- A task with no candidate: `INFEASIBLE`, `NO_FEASIBLE_CANDIDATE`, without calling SCIP.
- Candidates for every task but no combination within capacity: `INFEASIBLE`,
  `BATCH_CAPACITY_INFEASIBLE`. Both are proofs only when every committee was enumerated.

**Complexity** (written 2026-10-17 for the paper, DEC-75; a proof by hand). Deciding
whether a batch has a feasible plan is strongly NP-complete, even with one region, CFT
committees of three, loose deadlines, and one slot per agent. Reduction from 3-PARTITION:
`3m` agents quoting `a_j` for every task (for a run and for a check), `m` CFT tasks with `f = 1` and budget `B + κ`
(`κ` the constant message cost of a three-member committee in one region); a feasible
plan uses every agent once, so every triple sums to exactly `B`. One task's cheapest
committee, by contrast, is found in polynomial time (§3.2, step 1). The budgets matter: with
one region, one mode per task, and no binding budget or deadline, the batch problem is a
minimum-cost flow: each task draws `n` units from distinct agents (for CFT, one at the run
price for the leader and `n − 1` at the check price; an arc of capacity one per agent and
task keeps them distinct). Whether it stays hard
without budgets on several regions, where the leader must be chosen, is not known.

### 2.6 Equal-cost plans

Ties are common: two agents in one region with the same quote are interchangeable.
The planner returns the plan fixed by rule, not the one the solver happened to find.
Tasks are taken in ID order; for each, it keeps the earliest candidate (by mode name,
then member IDs) that some optimal plan can still use. The result is the same for
every solver seed and version.

To keep this cheap, the adapter first uses the LP relaxation's reduced costs: a
candidate whose reduced cost exceeds the gap between the optimum and the LP value is in
no optimal plan and is discarded. It then decides several tasks per solve. This adds
0.1–0.4 s at 1,000–5,000 agents (§7, X14). If the time limit runs out, the plan is still
optimal and is marked `tie_break: INCOMPLETE`.

### 2.7 Regions

Every agent, client, and the orchestrator has coordinates. Each is assigned to the
region whose center is nearest (WGS84 distance in whole meters; ties to the smallest
region name). Regions are never accepted as input. The centers and the link table are
scenario inputs: written by hand, or derived from the agents' locations by
`bft-mas regions` (§6.2).

### 2.8 Why there is no distance penalty

The source presentation (slide 9) penalizes a committee's largest pairwise distance,
and the first planner minimized `cost + λ × diameter`. That term was dropped
(DECISIONS DEC-10, DEC-15) for two reasons:

- It had no physical meaning: distance was charged per meter but ignored by the
  deadline check.
- It blocked every scalable method. Listing every committee grows exponentially. The
  alternative, letting the solver choose members directly, was slow whenever distance
  mattered: the solver's relaxation could "half-choose" members and pay no distance,
  so its bound was useless. One 20-agent instance needed 48,112 search nodes and 69 s.

Location now acts through message prices (part of the cost) and link latencies (part of
the deadline check). The earlier planner is in `archive/milestone1_diameter/`; its
analysis is in `archive/docs/FORMULATION.md` §1–10 and `archive/docs/ALGORITHMS.md`
X1–X10.

### 2.9 Other cost models

`config.cost_model` can name two other models. Neither is the default.

#### The worst case (`protocols-worst-v1`)

`protocols-worst-v1` (DEC-99, 2026-10-26, named `protocols-v1` until DEC-103; Claude's, not
reviewed) prices the same protocols in the worst case they allow. It was the first model
of the protocols as built, written while the default was still `textbook-v1`.

- **Cost.** The planned cost is the worst case of §9.8's and §9.7's "Cost" (DEC-63): `f`
  changes of leader, with versions sent member to member. The exact cost reported beside it
  (`actual_*`) is the normal case without faults. A candidate's `compute_cost` and
  `result_cost` are the normal case's; its `agreement_cost` holds the rest of the worst
  case: its messages and the model calls of later views.
- **Model calls.** A check and a ranking are priced at the member's quote for its run and
  take as long (§9.8, "Open choices"); the quotes' check and ranking fields are not used.
- **Time.** The worst-case bound of §9.8 and §9.7, with every time limit at the minimum its
  step needs, derived per committee. The largest latency between two members `D` is
  bounded by twice the leader's radius `R`, the slowest dispatch by `lat(o, L) + R`, and the
  slowest reply by `lat(L, c_t) + R` (the triangle inequality). `agreement_ms` comes on top.
- **Search.** As with the primary-centric bound (§2.2), each member's cost and the latency
  caps then depend only on its link to the leader, so the bounded search stays exact per
  task (§3.2).
- **Runs keep their own settings.** The simulator's and the nodes' time limits are run
  settings, not planner outputs. The time bound holds for a run whose limits are no longer
  than these minimums.

With `L` the leader, `H = Σ_{i≠L} μ(L, i)`, `S` the sum of `μ` over member pairs, `Q` the
members' quoted compute prices summed, `E` the longest quoted run, and `orch` the
orchestration cost of §2.2:

```text
CFT, n = 2f + 1:
  exact    Q + orch + 5H + μ(L, c_t)
  planned  (2f + 3)·Q + orch + (f + 1)·μ(L, c_t) + (7n + 7f − 7 + 2(f + 1)(n − 1))·H
  time     setup + lat(o, L) + R + (f + 1)·(3E + 10D) + lat(L, c_t) + R + agreement_ms
BFT, n = 3f + 1:
  exact    2Q + orch + 6S + H + Σ_i μ(i, c_t)
  planned  2Q + orch + Σ_i μ(i, c_t) + (7 + 6f)(n − 1)·H
  time     setup + d + (E + D) + E + max(w + 2R + 2D, T·(2^f − 1) + 4D) + lat(L, c_t) + R + agreement_ms
           with d = lat(o, L) + R,  w = d + 2E + D + R  (the primary's ranking wait),
           T = w + 2R + 2D  (the view timeout)
```

The estimators compute these as closed forms, the validator from message lists, and the
test oracle from its own message lists (§4); `tests/test_protocols_pricing.py` checks that
they agree. On `cft_f1` a committee costs 49 exact and 218 planned with a 3,148 ms bound, so
the example's budget (100) and 1 s deadline make it infeasible; on `bft_f1`, 133 and 211,
above its budget of 150.
In the simulator no run took longer than the bound (§7, X27). BFT's bound is tight; CFT's
is loose, because it charges every view the longest a view can last.

#### Superseded: Paxos and PBFT (`textbook-v1`)

Until 2026-10-26 (DEC-102) the planner priced CFT committees as single-decree Paxos and BFT
committees as textbook PBFT, in the normal case, with the leader never faulty (DEC-12,
DEC-32) and every member running the task. Neither protocol runs in this system, so these
prices describe nothing it does; DEC-102 superseded them. The model stays selectable only
so that the experiment records made with it (§7, up to X26) can be reproduced: it needs no
check or ranking quotes, allows no rates, and is left out of the snapshot identity, so a
scenario that names it keeps its earlier ID.

```text
CFT, leader L:   C = Σ_{i∈G} (w_ti + F(i)) + 5·H(G, L) + μ(L, c_t) + K_t
BFT, exact:      C = Σ_{i∈G} (w_ti + F(i) + μ(i, c_t)) + 4·S(G) + K_t
BFT, planned:    Ĉ = Σ_{i∈G} (w_ti + F(i) + μ(i, c_t)) + 4(n − 1)·H(G, P) + K_t
CFT time:  setup + max_i (lat(o, i) + e_i) + 4R + lat(L, c) + agreement_ms[cft][f]
BFT time:  setup + max_i (lat(o, i) + e_i) + 5R + max_i lat(i, c) + agreement_ms[bft][f]
```

Paxos is five messages between the leader and each follower (prepare, promise, accept,
accepted, decide); PBFT's pre-prepare, prepares and commits cost exactly `4·S(G)`. The
time waits for every member's run, then counts Paxos's two round trips or PBFT's phases
through the primary. Under this model the central collector's commits never come later
than the estimate, for every mode.

## 3. Planning methods

Before building anything, the planner counts every committee the batch could form:
`C(eligible agents, n)` for each task and allowed mode. `config.search` then decides
(README "Search modes"): `auto` enumerates when the count is within `generation_limit`
(default 100,000) and otherwise uses the bounded search.

### 3.1 Exact enumeration

Build every committee, choose each one's leader, keep the feasible ones, and solve the
model of §2.5. The result is a proven optimum or a proof of infeasibility. The count
grows as `C(n_eligible, n)`: 30 agents at `f = 2` already exceed the default limit.

### 3.2 Bounded search

For batches too large to enumerate. It gives SCIP a short list of committees per task.

**Step 1: each task's cheapest committee for each leader region (exact).**
For one task, one mode, and one region the leader could be in:

1. Per region, keep the `n` cheapest eligible agents with a free slot.
2. Give each agent its price tag for this leader region (§2.3) and take the cheapest
   `n`, with at least one in the leader's region to lead.
3. If that committee meets the deadline, it is the answer.
4. If not, the deadline binds. The latency formula has "slowest" and "farthest" terms,
   so the search fixes a cap on how far followers may be from the leader (for BFT, also
   on how far members may be from the client). With the caps fixed, the time left for
   execution is known, each agent can again be judged alone, and the cheapest `n` that
   fit are taken. Every sensible cap is tried, in order of a lower bound, stopping when
   the bound cannot improve. There are about `R` caps for CFT and `R²` for BFT, with
   `R` the number of regions.

Trying every leader region matters: the cheapest committee is often not led from the
region nearest the client, because compute prices differ and most messages run between
the leader and the other members.

Under the default model (§2.2 to §2.4) the steps differ by mode:

- *CFT.* The leader's tag (its run) and a follower's (its check, its messages, its rate
  shares) differ, so step 2 takes the cheapest leader of the region with the `n − 1`
  cheapest followers. When the deadline binds, the caps are the follower radius values:
  for each cap, each candidate leader leaves `R_t − (fixed hops) − e_L − 2·cap` for a
  follower's `2·lat(L, i) + κ_i`, and the cheapest followers that fit are taken. Only a few
  agents need to be tried: as leader, those of the region that fewer than `n` cheaper
  agents beat on run time; as followers, per region, those that fewer than `n` cheaper
  agents beat on check time (a skyband over price and time).
- *BFT.* Every member has one tag (its run, its ranking, its messages), so steps 1 to 3 are
  as above. The time adds the slowest dispatch-and-run, the slowest ranking and `9R`, so a
  cap is a pair: a radius and a ranking time `p`. For each pair, members must rank within
  `p` and finish their run within what is left. The regions' cheapest agents, and the
  skybands over price and dispatch-and-run time for each `p`, do not depend on the
  leader's region and are computed once per task.

Both stay exact per task: in `tests/test_average_pricing.py` the search matched the oracle's
cheapest committee for every task of 60 random batches, and enumeration on larger batches
with binding deadlines and nonzero rates. During development 1,179 random tasks and 330
with binding deadlines were checked the same way, with no difference.

Under `protocols-worst-v1` (§2.9) the steps are the same as for BFT, with other price tags:
a member's tag is its compute price times the model calls the worst case budgets
(`2f + 3` for CFT, 2 for BFT) plus its own messages, priced by its region's link to the
leader's region. The time bound depends only on the leader's radius and the longest run,
so the deadline caps are the radius values, each paired with the longest run that still
fits.

**Step 2: one greedy plan for the batch.** Take the least flexible task first; give it
its cheapest committee among agents that still have a free slot; continue. If a task
finds no committee, move it to the front and start again (at most once per task).

**Step 3: exact choice over the pool.** Each task's pool is its step 1 committees plus
its greedy committee. Every pooled committee is rebuilt through the same estimator as
enumeration, so a search bug can cost optimality but cannot produce an invalid
candidate. SCIP solves §2.5 over the pools, and the validator checks the plan.

**Why both parts are needed** (§7, X18). Step 1 committees are each the cheapest for
their own task, so different tasks' committees can need the same agents. The greedy
committees fit together by construction, so they make sure the pool contains a complete
plan. The step 1 committees then let SCIP replace greedy choices with cheaper ones.

**What a bounded result means.**

| Outcome | Status | Meaning |
| --- | --- | --- |
| A plan | `PLANNED`, reason `BOUNDED_SEARCH` | Valid. The best over the pools; **not a proven optimum**. |
| No plan in the pools | `UNRESOLVED`, `BOUNDED_SEARCH_NO_PLAN` | **Not** a proof that the batch is infeasible. |
| A task with no committee | `INFEASIBLE`, `NO_FEASIBLE_CANDIDATE` | A proof, because step 1 is exact. |

**What is known about it** (§7; the experiments up to X26 priced Paxos and PBFT, X28 and X29
the default model):

- Per task it is exact: its cheapest committee matched an exhaustive search in every
  one of more than 1,800 tested cases.
- Per batch it is usually optimal on six-agent batches (90–96% of plans), 0.5–1.1% above
  the optimum on average, and 63% above at worst. On batches of 10 to 26 agents whose cheapest
  nodes have one slot and are cheapest for every task, it was optimal in 15 of 50, 3.1% above
  on average and 12% at worst (X25). There is no quality bound for large batches. On 100 to
  1,000 agents, SCIP's plan was at most 1.5% cheaper than the search's own greedy plan (step 2),
  and a rule that keeps each committee in one region matched it at 500 to 1,000 agents (X26).
  Under the default model the same small batches fare worse: optimal in 13 of 49, 5.9% above on
  average and 26% at worst (X28), because every committee in the pool, CFT ones as checkers too,
  wants the same one-slot cheap nodes. The one-region rule is now 1.7 to 3.9% dearer at 500 and
  1,000 agents (X29).
- Time is roughly linear in the number of quotes (tasks × agents) when regions are
  few: 9 s for 5,000 agents and 100 tasks on 12 regions; 10 s for 1,000 agents and 300 tasks
  around 20 cities (X25), 12 s (17 s with parsing) for 1,000 agents and 500 tasks (X26). Under
  the default model about 1.45 times longer: 9.8 s for 1,000 agents and 200 tasks with parsing
  (X28), 17 s (25 s with parsing) for 1,000 agents and 500 tasks (X29).
- It slows sharply with many regions when deadlines bind, because of step 1's caps
  (open question O15).
- Step 3 is usually quick but not always: SCIP needed between 0.5 s and more than its
  30 s limit on batches of the same size. At the limit the plan it holds is not
  accepted unless `accept_feasible` is set, so the batch ends `UNRESOLVED` (§7, X19;
  open question O16).

## 4. Code structure

```text
src/bft_mas/
  domain/         immutable records, committee sizes, objective, stable IDs
  policies/       eligibility rules; time remaining to a deadline
  estimators/     cost and latency of a committee for a leader; leader choice;
                  geography.py assigns locations to regions
  candidates/     preflight count, exact enumeration; bounded.py is the bounded search
  optimization/   scip.py (model, tie-breaking), validator.py (independent check)
  application.py  runs generation and the solver; maps solver status to planning status
  bootstrap.py    wires in SCIP
  runtime/        task states, IDs, dispatch recheck, slot holds, charging
  workloads/      simulated workloads and result policies; expressions.py
  protocols/      the committee protocols, one state machine per member, run by both the
                  simulator and the networked runtime (DEC-152): bft.py is the BFT protocol
                  of §9.7, bft_rank_broadcast.py the same with rankings to every member
                  (DEC-153), cft.py the CFT protocol of §9.8
  simulation/     records, collector, latency model, event engine, simulate/run_plan
  network/        the networked runtime (§9.9): crypto.py (Ed25519), transport.py (signed
                  envelopes over TCP), adapters.py, node.py (one agent), orchestrator.py
  quoting.py      quotes from node profiles and prices          (bft-mas quote)
  clustering.py   regions from agent locations                  (bft-mas regions)
  interfaces/     strict parsers (scenario, simulation, catalog, regions, deployment) and the CLI
tests/            the suite, plus oracle.py and scenarios.py
examples/         five planning scenarios, simulation/ envelopes, online/ batches, catalogs/
prototypes/       experiment scripts (each run stays under five minutes)
archive/          the first planner, and the earlier documents
```

**Dependency rules.**

- `domain` imports no solver, storage, or transport code.
- Only `optimization/scip.py` imports PySCIPOpt, and only `candidates/bounded.py`,
  `clustering.py`, and `interfaces/regions.py` (to index the clustering's distance
  matrix) import numpy. Each is loaded only when it is needed.
- `interfaces/` is the only place untrusted input files are validated. Messages from the
  network are checked where they arrive: envelopes by `network/transport.py`, requests by
  `network/node.py`, protocol records by the protocols' validity checks (`bft.py`,
  `cft.py`), results and replies by the collectors.
- Only `network/crypto.py` imports `cryptography`. The planner and the simulator import
  nothing from `network/`; `network/` runs the protocols of `protocols/` and the client
  collectors, and the runtime rules of `runtime/`. `protocols/` imports only `workloads/`.
- `application.plan` takes the solver as an argument, so tests can inject fake solvers.
- The planner does not depend on the simulator.

**Three independent implementations of the cost model**, for every cost model. They must
agree, and they are kept separate on purpose:

| Where | How it computes a committee's cost |
| --- | --- |
| `estimators/` | closed-form sums over the link tables |
| `optimization/validator.py` | its own explicit list of messages, each priced from the table |
| `tests/oracle.py` | another message list, plus exhaustive search over committees, leaders, and plans |

**Invariants.** CLAUDE.md lists them all. The ones that shape the design:

- All cost arithmetic is in integers. Time checks use the scenario's explicit
  `planning_time`, never the wall clock.
- The snapshot ID does not depend on the order of input lists, and changes when any
  record, link value, location, or region center changes.
- The planned cost is never below the exact cost.
- A bounded result never claims more than it knows (§3.2).
- Scenario schema version is 4; earlier versions are rejected, not migrated.

## 5. The simulator (milestone 2)

`bft-mas simulate` plans one batch, rechecks the plan, and runs it in virtual time.
README "Simulation" is the contract (envelope fields, fault script, statuses, report).

**Components.**

| Part | Role |
| --- | --- |
| Envelope parser | Wraps an unchanged planning scenario with inputs, settings, and a fault script. Checks every payload against its digest before planning. |
| Dispatch recheck | At the decision time, rechecks availability, heartbeat age, versions, quote expiry, free slots, and the latency estimate. All or nothing. |
| Workers | Work for the quoted time (or an override, or a sampled time), then send a result to the collector and a completion notice to the orchestrator. |
| Transport | Delivers each message after its link's latency. Scripted faults can delay, drop, duplicate, or partition. |
| Collector | One per task, at the client. Counts matching results from distinct members. |
| Protocol members | With `rank-pbft-sim-v1` or `protocols-sim-v1`, each member of a BFT committee runs the protocol of §9.7 (`protocols/bft.py`, or `protocols/bft_rank_broadcast.py` when the `rank_pbft` settings carry `broadcast`), and the client accepts `f + 1` equal replies. With `protocols-sim-v1`, each member of a CFT committee runs the protocol of §9.8 (`protocols/cft.py`), and the client keeps the first answer. |
| Engine | An event queue in virtual microseconds, with a fixed order for equal-time events. |

**Agreement is a vote count** (`central-sim-v1`, the default): 1 matching result for
direct, `f + 1` for CFT, `2f + 1` for BFT. It stands in for agreement: every member runs
the task, and the leader plays no part. The second backend, `rank-pbft-sim-v1`, runs the chosen BFT protocol for
BFT committees, and the third, `protocols-sim-v1`, runs it for BFT committees and the
chosen CFT protocol for CFT committees; both are described below.

- A result counts only if the transport says it came from a member and its context
  (task, attempt, input digest, policy, and so on) matches. Claimed fields are never
  trusted.
- A member's first valid result is its vote. A different later result is recorded as
  equivocation and changes nothing.
- The collector fails a task as soon as no output can still reach the threshold, and
  expires it at the deadline. A terminal result is never overwritten.
- The collector never recomputes the workload. A well-formed wrong output is a valid
  vote; the test harness reports correctness separately.

**Only identical outputs agree** (DEC-60, 2026-10-16). A result policy validates an
output and does not normalize it; members vote for outputs, and two votes match only
when the outputs have the same canonical JSON, and so the same digest. Simulated honest
members of the math and code workloads write the same result in different ways, as
different models would (`1/4`, `0.25`, `2/8`; equivalent programs), so their votes
match only when they happen to write alike. Such a committee often cannot reach its
threshold: in `math_bft` the four members write the answer four ways and the task fails
in every replication. Until 2026-10-16 two further policies gave each output an
*agreement key* (the exact number of a math answer; a program's values on the tests and
probes) and members voted for keys, so that different wordings agreed. DEC-60 removed
them: the user wants votes to count answers as written, and handling answers that
differ is left to the protocols (§9.5 to §9.7).

**The BFT protocol** (`rank-pbft-sim-v1`; DEC-68, DEC-69, 2026-10-17). A simulation that
selects this backend runs the protocol of §9.7 for every BFT committee; direct and CFT
tasks keep the central collector, and each task reports the backend it used. The
orchestrator only dispatches, cancels, and releases slots (DEC-56).

- *Structure.* `protocols/bft.py` holds one state machine per member
  (`Member`), the rule, the validity checks of every signed record, and the client's
  `ReplyCollector`. A handler takes the time and one input (the member's run ending, a
  message, a timer, its ranking run ending) and returns actions: messages, timers, a
  ranking run, a reply, a journal entry. It reads no clock and draws no random number,
  and it does not import the engine, so that milestone 4 can reuse it. The engine
  carries out the actions over its transport, so link latencies, partitions, and
  message faults apply to protocol messages as to any other.
- *Signatures* are simulated by a keyed hash per member and attempt. Only a member's
  own signer makes its signatures; any member can check anyone's. Members that lie are
  the same state machine with a scripted `byzantine` behavior, so they too sign only
  as themselves.
- *Honest ranking* (DEC-66, DEC-69). A simulated honest member ranks its own output
  first, then the outputs the harness judges correct, then the rest, each group in a
  fixed order of that member's own (a hash of member and digest). It is a perfect judge
  of others' outputs and biased only toward its own.
- *Time.* The ranking run lasts `ranking_ms` for every member; the latency model does not
  draw it. A member ranks once it holds all `n` outputs, or `n − f` when
  `output_wait_ms` after its run started has passed; the primary proposes once it holds
  all `n` rankings, or `2f + 1` when `ranking_wait_ms` after its own ranking has passed;
  view `v`'s timer is `view_timeout_ms × 2^v`, started when the member sends its ranking
  or enters the view change.
- *Outcome.* The client accepts once `f + 1` distinct members reply with the same result
  and one reply carries its text; the task then succeeds, or fails (`NO_ANSWER`) if the
  agreed result is that there is none. At the deadline an undecided task expires
  (`NO_DECISION_BY_DEADLINE`). A member sends its completion notice when it decides.
- *Example.* Under the central collector `math_bft` fails in every replication, because
  its four members write the answer four ways. The same committee and draws under this
  backend (`math_bft_rank`) succeed in 494 of 500 replications, every committed answer
  is correct, and 6 runs expire.

**The CFT protocol** (`protocols-sim-v1`; DEC-97, DEC-98, 2026-10-26). A simulation that
selects this backend runs §9.8 for every CFT committee and §9.7 for every BFT committee;
direct tasks keep the central collector.

- *Structure.* `protocols/cft.py` is built like `bft.py`: one state
  machine per member, whose handlers return actions. Its model calls (the leader's run, a
  check, a ranking) are actions too; the engine makes the call and reports the result.
- *Who runs what.* Only the leader runs the task at first. A member holds its slot from
  its request until it decides or is cancelled, and runs the task only when the protocol
  asks it to (as a later leader with nothing to vote on).
- *Simulated checks and rankings* (DEC-98). A check approves an output the harness judges
  correct, and otherwise rejects it and writes the member's own output as its version. A
  ranking orders versions as the BFT judge does: its own first, then those the harness
  judges correct. Checks last `check_ms` and rankings `ranking_ms`.
- *Time limits* are the four of §9.8, counted from the member's own events (§9.8,
  "Implementation").
- *Outcome.* The client keeps the first answer; every copy is the same answer. At the
  deadline an undecided task expires (`NO_DECISION_BY_DEADLINE`).
- *Example.* `cft_par_f1` (`cft_f1` with checks and rankings of 200 ms and every limit at
  its minimum) decides at 722 ms; with a wrong leader output, through the amendment round,
  at 926 ms; with the leader crashed during its run, a2 takes over and the answer comes at
  1,228 ms, past the 1 s deadline.

**Slots and charges.** A member's slot is released by its completion notice, or at the
enforced stop (deadline plus grace) at the latest. Each task is charged its exact cost
once at dispatch and never refunded (`fixed-dispatch-v1`); `charged ≤ planned ≤ budget`.

**Latency model (optional).** Without it nothing is random. With it, each member's
response time is drawn from a profile of its model and hardware:

```text
time = ttft + prefill × prompt tokens + output tokens × tpot, times a lognormal jitter
```

Output tokens come from a distribution per workload category. Every draw is a function
of the seed and of what is drawn, so results do not depend on event order. The same
plan is rerun over consecutive seeds, and the report gives deadline-miss, success, and
correctness rates.

**Guarantee.** Without overrides, faults, or a latency model:

- With a protocol backend, and checks and rankings no longer than quoted, every decision
  comes no later than the planner's estimate of the fault-free path (§2.4): `bft_rank_f1`
  commits at 724 ms against 832 ms, `cft_par_f1` at 722 ms against 772 ms, and random
  batches are checked in `test_average_pricing.py`. With faults a decision can come later;
  under `protocols-worst-v1` and time limits no longer than the planner's minimums, no
  simulated run in X27 decided later than its bound (§2.9).
- With `central-sim-v1`, every direct and BFT commit is no later than the estimate, because
  the estimate also counts protocol hops that are not simulated. A CFT commit can be later:
  the collector waits for `f + 1` runs, while the estimate counts the leader's run and the
  followers' checks. Under `textbook-v1`, which prices every member's run, CFT commits keep
  the bound too (checked on random batches in `test_simulation.py`).

Until 2026-10-26 the default model priced Paxos and textbook PBFT, and the protocol
backends decided later than its estimates (`bft_rank_f1` at 724 ms against 624 ms,
`cft_par_f1` at 722 ms against 572 ms); DEC-102 made the protocols' own prices the
default.

**Limits.** With the central collector a simulated run cannot check the planner's
agreement cost or latency. Honest simulated members never make mistakes, though they may
word a result differently, and they judge others' outputs perfectly. The CFT protocol runs
only under `protocols-sim-v1`; under the other backends CFT committees are a vote count.
Checks and rankings last the backend's fixed `check_ms` and `ranking_ms`, not each
member's quote, and the latency model does not draw them. The fault script
is fixed; randomized schedules exist only in the protocols' own tests (§8). There is no
research-task workload.

## 6. Offline tools

### 6.1 Quotes from a node catalog (`bft-mas quote`)

A node catalog gives each kind of node a latency profile and a price (per GPU-hour or
per token). The tool samples each node's response time (20,000 draws by default) and
writes each quote's `execution_ms` at a percentile (default 90th) and `compute_cost` at
the mean price. For an envelope it also sets the simulator's latency model to the same
profiles, so planning and simulation use the same assumptions.

`examples/catalogs/published_nodes.json` holds nine nodes built from published figures.
One request, with prices retrieved 2026-10-05:

| Node | Math: price, p90 time | Code: price, p90 time |
| --- | --- | --- |
| Llama 8B instruct, 1× H100 | US$0.0030, 5.9 s | US$0.0048, 9.1 s |
| Llama 8B instruct, 1× L40S | US$0.0040, 17.9 s | US$0.0064, 28.5 s |
| Llama 70B instruct, 2× H100 | US$0.025, 23.7 s | US$0.039, 37.5 s |
| Llama 70B instruct, 4× H100 | US$0.037, 17.8 s | US$0.058, 28.0 s |
| R1-Distill-Llama-8B, 1× H100 | US$0.015, 29.0 s | US$0.041, 81.8 s |
| R1-Distill-Llama-70B, 2× H100 | US$0.12, 118 s | US$0.34, 335 s |
| R1-Distill-Llama-70B, 4× H100 | US$0.18, 86 s | US$0.50, 246 s |
| DeepSeek V4.1 Flash API | US$0.0007, 6.9 s | US$0.0014, 11.5 s |
| DeepSeek V4 Pro API (reasoning) | US$0.011, 76 s | US$0.031, 214 s |

These are **published figures, not measurements of our nodes**. Speeds come from vendor
benchmarks and output lengths from published evaluations; several cells are proxies
(for example, 8B models use the output lengths of larger models of the same kind), and
prices change often. Every number and its source is in
`archive/docs/LATENCY_PROFILES.md`.

**Checks and rankings** (DEC-103). The default cost model needs each committee member's
price and time for a check (CFT) and a ranking (BFT, and CFT's amendment round). The tool
quotes them as requests of their own to the same node: a check reads a template, the
task's prompt and one output; a ranking reads a template, the task's prompt and every
candidate output (`3f + 1` when the task allows BFT, else `2f + 1`), plus a few tokens per
candidate. Each output counts at the node's mean output length for the task's category,
and the judgment writes a length drawn from its own distribution. The example catalog
assumes, from E1's prompts, a check template of 100 tokens that writes 32 on average (at
most 1,024, a rejection with a version) and a ranking template of 120 tokens plus 8 per
candidate that writes 128 on average (at most 384). E1 will measure them. On the 8B
instruct H100 node a math run is quoted at 5.9 s and US$0.0030, a ranking of four math
answers at 1.4 s and US$0.00071, and a check of a program at 0.37 s and US$0.00021: a check
of a program costs about a twentieth of the program's run (US$0.0048), and the ranking
about a quarter of the math run.

### 6.2 Regions from locations (`bft-mas regions`)

The tool writes a scenario's region centers and link table from where its agents are.

1. **Cluster** the agents' distinct locations by complete linkage with great-circle
   distances: repeatedly merge the two groups whose farthest-apart members are
   closest, and stop when any merge would exceed the width limit. No cluster is wider
   than the limit. DBSCAN was rejected because it chains neighbors: seven cities from
   Washington to Boston became one 634 km cluster, against four clusters of at most
   113 km.
2. **Centers.** Each cluster's most central location becomes a region center.
3. **Assign** every party with the planner's own nearest-center rule. Clients and the
   orchestrator are only mapped to the nearest region; they never shape one.
4. **Links.** Each link takes the distance of the two farthest-apart agents it serves,
   converted at assumed rates (default 2 ms + 1 ms per 100 km; 1 credit + 1 per full
   1,000 km).

**Guarantees.** No link latency is below the distance-based latency of any two agents
it serves; both tables satisfy the triangle inequality; the result does not depend on
the order of agents or tasks; the tool never decides a party's region.

**Limits.**

- Links overstate latency for agents closer than the farthest pair, by roughly the
  regions' widths: 2 ms at a 150 km limit, up to 55 ms at 3,000 km.
- A client or orchestrator far from every agent is planned as if it were in its nearest
  region. The report's `largest_understatement_ms` shows by how much.
- An isolated agent becomes a region of its own, and more regions slow planning (§7).
  Keep the number of regions in the tens.
- Distance stands in for latency and price. The rates are assumptions.

## 7. Experiments

Experiments are numbered `Xn`. The scripts are in `prototypes/`. Full records, with
setups and every table, are in `archive/docs/ALGORITHMS.md`, and how the inputs for
X16–X17 are generated is in `archive/docs/EXPERIMENT_DESIGN.md`. **Record a new
experiment here**: add a row to the table below and a short record after it, with the
next number.

**Cost models.** Every planning experiment up to X26 priced CFT committees as Paxos and BFT
committees as PBFT, with every member running the task (`textbook-v1`, §2.9). DEC-102
superseded that model on 2026-10-26, so their costs, and the times that depend on them,
describe a pricing the planner no longer uses by default; they are kept as records, and
`textbook-v1` reproduces them. X28 and X29 repeat E3 and E2 under the default model, the
protocols' fault-free path. X27 measured the protocols themselves in the simulator.

| # | Question | Result |
| --- | --- | --- |
| X1–X10 | Methods under the earlier diameter and hub objectives | Superseded; they led to the current model (§2.8) |
| X11 | Is the protocol cost model exact and fast to search? | The single-task search matched brute force on all 689 cases and takes milliseconds |
| X12 | Can binding deadlines be made fast? | Yes: 45.5 s → 1.5 s for 10,000 agents and 200 tasks, same optima |
| X13 | Does the production bounded search hold its guarantees, and how fast is it? | Exact per task; 177 of 178 feasible small batches planned; 9 s for 5,000 agents |
| X14 | What do region assignment and tie-breaking cost? | At most 0.3 s for regions and 0.1–0.4 s for tie-breaking, at 1,000–5,000 agents |
| X15 | How often do deadlines fail when response times vary? | As order statistics predict; the estimate is pessimistic without faults |
| X16 | Which clustering gives usable regions, and at what cost? | Complete linkage; seconds to derive; isolated agents inflate the region count |
| X17 | Do the results hold on derived regions? | Yes for correctness; many regions with binding deadlines are slow |
| X18 | What does each part of the bounded pool contribute? | Greedy gives feasibility; per-region committees give cost |
| X19 | How does the solver end on bounded pools of large batches? | Usually optimal within seconds; 2 of 17 batches reached the 30 s limit and were not planned |
| X20 | If a CFT committee started only the members it needs, how many would run? (A calculation for a protocol that is not chosen or built.) | About 2.2 of 3 at `f = 1` and 3.3 of 5 at `f = 2`, with the same decision |
| X21 | How often does a committee with a malicious member find a match when honest answers differ? (A calculation.) | 73% with 4 members, 92% with 6, 97% with 8; a CFT committee of 3 reaches 97% |
| X22 | How far can members that lie move the median rule of the BFT protocol in §9.7 when members rank their own output? (A calculation.) | Within the honest places always; within the places of honest members other than the author only with the upper median and at least `2f + 2` rankings |
| X23 | What does choosing members with message prices save, against simpler rules, as messages grow dearer than compute? | Ignoring the network costs 1.2 to 3.9 times as much and misses 8% of deadlines; one-region committees are within 3%, and 0.4–2% cheaper than the planner once messages cost as much as compute |
| X24 | How long does planning take from 1,000 to 10,000 agents, over seeds? | Without the solver, 3.7 s to 27 s, close to linear; the solver adds 0.3 s to its 30 s limit, and 4 of 48 batches (all at 1,000–2,000 agents) ended `UNRESOLVED` |
| X25 | E3 as redesigned: how does planning time grow with agents, tasks and regions on agents around 20 real cities, and how does the planner compare with brute force and naive matching? | 0.1 s at 100 agents to 10 s at 1,000 agents and 300 tasks with a region per city, 44 s when clustering at 50 km gives about 100 regions; every batch planned. Brute force stops near 25 agents and would need years from 200 agents; the planner's plans there are 3.1% above the optimum on average (12% worst). Naive rules are 5.5 to 28 times faster but miss 3 to 6% of tasks. Extended to 2,000 agents on 510 batches: time grows as agents^1.5, as agents^1.3 up to 500 and agents^1.7 beyond (35.7 s at 2,000 agents with tasks at 30%) |
| X26 | E2 as redesigned: on uneven agents around 20 cities, what do the planner, its own greedy plan, and two simple rules for choosing members cost, and how long do they take, from 100 to 1,000 agents and 50 to 500 tasks, as messages grow dearer? | The planner takes 0.6 to 12 s and serves every task; the simple rules take 0.01 to 2 s. With the catalog's prices, compute-only is 1.8% dearer and misses 5% of tasks, and co-located is 5% dearer at 100 to 200 agents but even with the planner at 500 to 1,000; with message prices × 10 and × 100, compute-only costs 1.24 and 2.25 times as much, co-located 1% more. The solver improves the planner's own greedy plan by at most 1.5% |
| X27 | How long do the two protocols as built (propose, amend, rate for CFT; rank, then agree for BFT) take to decide, with and without faults, and does the planner's worst-case time bound (DEC-99) hold? | Without faults both take two model calls in a row, about 1,020 ms with 500 ms calls whatever `f`, twice the textbook estimate. Each crashed CFT leader adds about one call (linear); BFT's view timer doubles with each faulty primary (2.0, 4.1, 8.2 s at `f` = 1, 2, 3). Every run decided within the bound: BFT's is tight (within 12 ms), CFT's loose (the worst found is 64–82% of it). On one machine with real processes and signatures, CFT decides 16–24 ms after its two 500 ms calls and BFT 38–85 ms |
| X28 | E3 under the default cost model (DEC-102): planning time, brute force and naive matching on agents around 20 cities | Every one of 510 batches planned; time grows as agents^1.5, as before, but is about 1.45 times longer (9.8 s at 1,000 agents and 200 tasks); bounded plans 5.9% above the optimum on average (3.1% under the old prices), because every committee in the pool wants the same one-slot cheap nodes, now as CFT checkers too |
| X29 | E2 under the default cost model: the planner, its greedy plan and two simple rules as messages grow dearer | The planner and its greedy plan serve every task; messages are 4.7% of the planner's cost at the catalog's prices (3.3% before); ignoring them costs 9.5% more (1.8% before), keeping each committee in one region 3.3% more (0.8% before) |
| X30 | E1 on the V100s: how often do BFT and CFT committees of ten copies of one model, or of ten different models, decide the right GSM8K, MMLU and HumanEval answer, and how often do `f` liars get their wrong answer decided? | Without liars BFT decides right 92–93% and CFT 90–91%, about Qwen alone (89.7%). Liars that write a wrong answer and rank it first win 3–5% of BFT runs with an honest primary, and 13%, 20% and 38% at `f` = 1, 2, 3 when one of them is the primary and leaves out the `f` honest rankings that help them most; silent liars and reversed rankings cost at most 3 points. Rankers put the first-shown answer first 92% of the time (chance 15%), mostly to order answers that are all right; they still put liar texts near the bottom. Over nine compositions of one model each, BFT without liars is right about as often as plurality (68–95%; InternLM3 lower, from misformatted texts); how much liars win depends on the honest rankers: SmolLM3's and GLM-4's take liar texts for right ones, so their liars win even with an honest primary, and a liar primary with scripted liars leaves BFT right in only 6–59% of problems at `f = 3`. A mixed committee (members 83% alone) is right 89–91% on GSM8K. On MMLU liars win far more easily: their letter is decided in 19–66% of `f = 3` committees under an honest primary. Llama-3.1-8B, added last, is like the others (BFT 85–91% without liars on GSM8K); the mixed composition on MMLU and HumanEval is right 67–71% and 76–79% without liars and, like one model's copies, loses most to a liar primary |
| X31 | E1 with k silent (crashed) members, k = 0 … n, replayed from the recorded calls, and the protocol with more liars than `f`: does correctness hold up to `f` faults, and what breaks past it? | Both protocols decide every problem up to `k = f` silent members, about as often right as with none (GSM8K BFT 85–87%, CFT 82–83%; MMLU/HumanEval BFT 69–71%, CFT 65–67%), and decide nothing from `k = f + 1`: they stop, never decide wrongly. A silent primary costs one view change (median 12–14 s to decide against 4–6 s). With `f + 1` liars (an equivocating primary and an accomplice) two honest members of an `f = 1` committee decide different bundles; the primary alone cannot. With LLM members on GSM8K (B, C), up to `f` liars and an honest primary decide the target in at most 12% of committees (SmolLM3 39%); `f + 1` scripted liars holding the primary get a liar text decided in every committee, and `f + 1` liars facing an honest primary win 14–68%. Over all ten same-model compositions and the mixed one, `k > f` scripted liars holding the primary get a liar text decided every time, so the target wins as often as a liar's text names it (42–100%) |
| X32 | Why does a liar primary lower BFT accuracy so much on E1's committees, when the protocol tolerates `f` liars? | The rule, not the members: a primary may bundle any `2f + 1` rankings, and there a liar text scores its best honest place and a right text its worst, so one honest ranker that places the liar text high is enough. With the same rankings, Qwen2.5-7B at f = 3 is right 85% with all `3f + 1` rankings, 58% with `f` honest ones left out at random, 45% with them chosen by the liars; the mixed composition 88%, 34%, 17%. Merging texts by answer recovers part (to 52% and 39%) |
| X33 | E1's HumanEval problems: how does a vote on programs grouped by behavior, with a trusted counter, compare with the BFT protocol's ranking? | Against the protocol, over f = 1, 2, 3, plurality is ahead or close: without liars −2 to +23 points, with `f` liars and an honest primary −3 to +24, against a liar primary −3 to +31 (behind only in two f = 1 committees). At f = 3 without liars plurality is right 75–91% (GLM-4 41%) where the protocol is right 69–89% (GLM-4 18%), the mixed composition 89% against 79%. With `f` liars plurality stays within 6 points of its liar-free score (mixed 85%); the protocol with a liar primary falls to 43–80% (GLM-4 10%, mixed 62%). The `2f + 1` quorum is right 85–100% when it decides but decides only 49–87% of problems with liars (GLM-4 10%); `f + 1` decides less than plurality and, when it decides, is right about as often or more often (these at f = 3). Upper bound: the inputs are the hidden tests' own |
| X34 | Which decision rule for the BFT protocol's rankings is right most often on E1's recorded rankings, with no liars, with `f` liars and every ranking, and with a liar primary that leaves out the `f` honest rankings worst for that rule? | (This vote falls back to merged Schulze when no answer has `f + 1` writers; the vote alone is X38.) A vote on answers is best in all 63 cases (benchmark, liars, bundle, f): an answer that `f + 1` of the bundle's rankers wrote wins, else pairwise ranking on merged answers. At f = 3 with a liar primary it is right 76% (GSM8K), 50% (MMLU) and 65% (HumanEval) against the median's 43%, 20% and 50% (red-team liars; scripted: 71/48/60 against 21/9/39), and without liars as good or better (below the median by at most 3 points in 2 of 693 composition cases). Other ranking rules change little (Borda, trimmed mean, Copeland, Schulze within about 4 points of the median with every ranking and under a liar primary; agreement weights worse); leaving out each ranker's place for its own text is the best rule without merging (GSM8K f = 3 liar primary 56%, scripted 46%), but costs up to 11 points without liars; the same on merged answers fails (1–20% right), since right rankers then cannot place the right answer. Upper bound for HumanEval: its merging uses X33's behaviors |
| X35 | E1 on MT-Bench, an open-ended benchmark: what score does an outside judge give the text that BFT and CFT committees decide, against their members alone, with and without `f` liars? | Without liars the BFT committee's decided text scores 8.3–8.6 of 10, above one member alone (8.31 Qwen, 8.38 mixed seat 0) and the members' mean (8.36, 8.12), below the best member (8.9–9.1). The red-team liars wrote texts only a little worse (Qwen 7.86 against 8.34; mixed models from 0.2 better to 2.0 worse), so although their texts win often (honest primary 20–65%, liar primary 36–98%, rising with f), the decided score falls by up to 0.74 points (lowest 7.56, mixed f = 3, scripted liars, liar primary; with red-team liars and an honest primary at mixed f = 3 it does not fall). CFT decides 8.2–8.5. Differences under about 0.3 are within noise (80 questions) | `e1/run_mtbench.sh`, `mtbench_summary.py`; DECISIONS DEC-131 |
| X36 | X35 with liars that write scripted bad answers, retried until the judge scores them at most 4: does a bad text get through, and what does it cost? | The liars mostly could not write a text the judge scores low: 13% of Qwen's used liar texts and 22% of the mixed models' reached 4 or less after three tries, nearly all in math, reasoning, coding and extraction; in writing, roleplay, STEM and humanities 2 of 240 did, and the rest read as ordinary answers. The texts used score 7.00 (Qwen) and 6.33 (mixed) on average. The harm is larger than X35's: at f = 3 with a liar primary the decided score falls from 8.54 to 7.47 (Qwen, red-team rankings) and from 8.30 to 6.88 (mixed, scripted rankings; X35 7.56), while liar texts win less often than in X35 (scripted, liar primary, f = 3: 89% and 92%). With an honest primary the fall is 0.2–0.5 | `e1/run_mtbench_liars.sh`, `fork_run.py`, `mtbench_summary.py`; DECISIONS DEC-133 |
| X37 | On MT-Bench, how do the BFT decision rules, the vote among them, compare? | (The vote here falls back to Schulze; the vote alone is X38: it decides 2–6% of committees.) The vote barely applies: MT-Bench answers are free text, so `f + 1` members wrote the same text in 7–8% of Qwen's committees and under 1.2% of the mixed ones, and the vote otherwise fell back to Schulze. All rules decide texts of about the same score: within 0.16 points of the median everywhere, inside the noise of 160 committees. The one rule that stands out under liars is `noself` (the median without each ranker's place for its own text): with scripted liars and f = 3 it decides 7.09–7.29 where the median decides 6.75–6.84 (liar primary) and 7.76 against 7.29 (f honest rankings left out at random) | `e1/rule_compare.py`; DECISIONS DEC-134 |
| X38 | How right is the vote on answers with no fallback (undecided counts as not right), against the median and against X34's vote with a Schulze fallback? | The fallback made 4–34% of X34's vote decisions. Alone, at f = 3 the vote is right 85% (GSM8K), 65% (MMLU), 71% (HumanEval) with every ranking, and 62%, 46%, 54% when a liar primary leaves out the `f` honest votes worst for it; when it decides it is right 92–96%, 60–76% and 80–86%. It stays far above the median under liars on GSM8K and MMLU (median 43% and 20% with red-team liars, 21% and 9% scripted), and on HumanEval it is 4 points above the median under a liar primary with red-team liars, but 2.5 below with `f` honest rankings left out at random. On MT-Bench it decides only 2–6% of committees, so it is right at most that often | `e1/rule_compare.py` (`vote-only`); DECISIONS DEC-135 |
| X39 | How do E1's committees do on IFEval and AlpacaEval 2.0 (single-turn free text), with and without liars, with the vote reported only without a fallback? | Without liars the BFT median decides texts as good as the members' mean on IFEval (strict prompt-level 70% Qwen, 65–70% mixed) and better on AlpacaEval in the mixed committees (preference 0.50–0.54 against the members' 0.37 and seat 0's 0.39). AlpacaEval's liars work (88–94% of liar texts at preference ≤ 0.05) and a liar primary at f = 3 brings the decided text to 0.05–0.12; IFEval's do not (about half still follow every instruction after three tries). `noself` is the most robust rule (best within a point in 30 of 42 cases). The vote alone decides 0–4.5% of committees, so it is right at most that often | `e1/run_ifeval_alpaca.sh`, `mtbench_summary.py`, `rule_compare.py`; DECISIONS DEC-137 |
| X40 | On every E1 run so far, does O27 (a), a bundle that must hold every ranking, address the liar-primary loss? | Partly. With red-team liars and a liar primary, 39–86% of the liar texts that win would not win with all `3f + 1` rankings (GSM8K 67–86%, MMLU and HumanEval 45–64%, the free-text benchmarks 39–63%), and the honest rankings the primary leaves out place the winning liar text lower than the kept ones (0.56–0.85 against 0.45–0.64, 0 first, 1 last). At f = 1 one kept honest supporter is enough in 71–95% of the liar wins. But with all rankings liar texts still win 4–14% of GSM8K committees, 17–40% on MMLU and HumanEval and 15–55% on free text, since honest rankers place them high there | `e1/confirm_primary.py`; DECISIONS DEC-139 |
| X41 | E2 and E3 at more task shares, the default cost model (as X28, X29): how do planning time, cost and tasks served change at 40% and 60% tasks? | E3 (1–2 free slots) stops at 40%: a task takes 3.5 members on average, so at most about 43% fit (40% uses 93% of the free slots). At 40%, 150 km, all 170 batches are planned; median planning time 1.0 s at 100 agents, 9.9 s at 500, 29.5 s at 1,000, 99 s at 2,000 (about twice 30%). Cheapest-anywhere serves 93.4% of the tasks and cheapest-in-region 97.0% (the planner 100%). Brute force at 40%, 10–28 agents: the exact search proves the optimum in 32 of 60 batches, and there the bounded search's plan costs 1.15 times the optimum on average (at most 1.37; 20% gave less), since tight slots leave its greedy pool less room; 2 batches are infeasible. E2 (2–3 free slots) at 40% and 60%: compute-only costs 1.09 times the planner on the same tasks and serves 95.4% / 93.6%, co-located 1.05 times and 99.5% / 97.1%; the planner's greedy plan equals the planner. Planner time, median: 100 agents 0.9 s (40%) and 1.5 s (60%), 500 agents 6.9 s and 11.0 s, 1,000 agents at 40% 19.9 s (4 of 5 batches); every 1,000-agent batch at 60%, and one at 40%, hit the 5-minute limit of a program run (E2 times all four methods and three message factors in one run) and are missing | `jobs_shares.sh`; `results/shares_*.csv`, `results/avg_shares/`, `figures/avg_shares/`; report figures `artifacts/flowreport/figs/`; DECISIONS DEC-140 |
| X42 | E3's size sweep with 2–3 free slots (as E2), 10% to 60% tasks: how does planning time grow when 50% and 60% fit? | All 504 batches (14 sizes, 100 to 2,000 agents, 150 km, even and uneven, seeds 1–3) are planned, none near the 5-minute limit. Median planning time at 100 / 500 / 1,000 / 2,000 agents: 10% 0.3 / 2.2 / 6.5 / 23 s; 20% 0.4 / 4.2 / 13 / 47 s; 30% 0.9 / 6.5 / 21 / 72 s; 40% 1.1 / 9.2 / 28 / 99 s; 50% 1.6 / 11.6 / 36 / 122 s; 60% 2.0 / 14.7 / 44 / 150 s, so time grows about in proportion to the tasks at a given pool. With more free slots each share takes longer than with 1–2 (30% at 2,000 agents: 72 s against about 50 s), as each committee has more agents to choose from. The planner serves every task; cheapest-anywhere serves 99.8% at 10% falling to 93.1% at 60%, cheapest-in-region 99.5% to 97.6% | `jobs_slots.sh`, `e3_scaling.py` (sixth case field), `plot_slots23.py`; `results/slots23_e3_hubs.csv`, `figures/slots23/`; DECISIONS DEC-141 |
| X43 | If the BFT protocol runs 3f + 1 times, each member primary once, and a vote over the 3f + 1 decisions decides, does the liar-primary loss go away (E1's recorded rankings, every committee, nine rules)? | No. With a plurality the rotation gains 3–11 points over a liar primary and stays below one honest primary's random bundle and below one run with a primary drawn at random; the honest runs split their votes while the f liar runs vote together. A majority of the 3f + 1 is worse than a liar primary. Only `vote-only` gains (ten-model GSM8K 79.6 against 66.8 and 72.1) |
| X44 | Does the BFT protocol with rankings to every member (`bft_rank_broadcast.py`; a bundle accepted only if it holds every ranking received in time, DEC-153) stop a liar primary from lowering accuracy on E1? | Yes, on E1's timely replay: a liar primary that leaves out honest rankings is refused by every honest member and replaced after one view change (2.1–2.2 s later), and one that bundles everything decides what an honest primary decides. Right % at f = 3, pooled over the eleven compositions, liar primary under `bft.py` → under `bft_rank_broadcast.py`: GSM8K scripted liars 31 → 69%, red-team 50 → 79%; MMLU 15 → 37% and 27 → 50%; HumanEval 51 → 62% and 57 → 67%, each equal to the honest-primary row. All other committees decide as under `bft.py`. The same on free text (IFEval, AlpacaEval, MT-Bench): every liar-primary committee decides what the honest primary decides, e.g. AlpacaEval scripted at f = 3 8 → 21% right, MT-Bench 64 → 77%; there the liars' text still wins 55–68% at f = 3, from the honest rankers. First run on the worktree branch `protocol_v2` as its X33 (2026-10-31); replayed again through the module on 2026-11-12, identical in all 145,200 rows | `e1/replay.py --protocol bft_rank_broadcast`, `e1/compare_broadcast.py`; DECISIONS DEC-153, DEC-154 |
| X45 | Do approval ballots or rankings with ties (DEC-157, separate model calls) decide better than the strict rankings' median on the mixed committee? | Approval resists liars better but decides less; ties do not help. Mixed committee, GSM8K, MMLU, HumanEval (not free text, DEC-158), mean over f = 1, 2, 3, approval vs strict median. Liar win %, red-team liars, liar primary's bundle: GSM8K 24.7 vs 38.7, MMLU 44.0 vs 67.0, HumanEval 24.0 vs 52.0; scripted liars 45.7 vs 60.3, 61.3 vs 84.3, 28.0 vs 70.7. Right % rises less, because approval leaves 6–34% of committees undecided (counted wrong), always from a tie at the top, almost never from no answer at f + 1: liar primary, red-team, 42.7 vs 56.0, 35.3 vs 31.3, 52.7 vs 57.7; no liars 86.3 vs 91.0, 71.7 vs 68.0, 77.7 vs 77.7. Honest ballots approve broadly: 6.8 of about 7 candidates on GSM8K (58% approve every candidate), 5.1 on MMLU and HumanEval (22%); precision 92% and 75%. Median with ties (competition places 1, 1, 3, 4) is within a few points of the strict median for right %, and lets liars win more often against scripted liars (all rankings: GSM8K 24.7 vs 11.3%, HumanEval 50.0 vs 36.7%): honest tied rankings tie everything in 35% (GSM8K) and 7% (MMLU, HumanEval) of ballots, and tie a right with a wrong text in 22–35%, which leaves the liars' first places to decide; mid-rank places do no better. The strict median recomputed from the same rows equals the rule comparison's median in every cell. 2026-11-16, 25,200 ballots (26,341 calls with retries) on gwhiz1 | `e1/ballot_rules.py`, `e1/run_ballots.sh`, `e1/mixed_rules_xlsx.py` (the '(ballot)' rows of the Mixed sheets); DECISIONS DEC-157, DEC-158 |
| X46 | Can the BFT protocol drop the prepare step (members commit to the primary's proposal at once and decide on `2f + 1` commits; DEC-161)? | No, at `n = 3f + 1`: one lying primary within `f` makes honest members decide different bundles. Randomized liars and delays: 307 of 3,000 runs at `f = 1` (136 with different results) and 23 of 800 at `f = 2`, against 0 and 0 with three phases. No rule for the new primary of the first view change separates the two histories at `n = 7` or `10`; at `f = 1` one does if it leaves out the exposed primary's report. Rankings to every member do not help (90 of 200 scripted runs). Details below. |
| X47 | How does the BFT protocol run across machines (one task, `f = 1`, each member on its own machine, replayed answers and rankings; DEC-163)? | On five machines on one subnet (2026-11-29), 99 base runs and 20 with rankings to every member: all decided in view 0, every decision matched the rule on the recorded rankings, no handler errors, 39 and 54 messages between members (47 and 62 with the client, as counted). Dispatch to acceptance: median 36.1 ms (base), 33.3 ms (broadcast, same 20 problems as base's first 20; the difference is not significant, p = 0.12). Processing per member 20–33 ms a run, two thirds of it signatures (checks 0.45–0.70 ms each on the members, 0.30 on the orchestrator's machine); the rule, the digests and output validation are about 4–5% together. Each member waits for all `n` outputs before ranking, and the primary for all `n` rankings before proposing (until their time limits), so the slowest machine sets the pace: a2's output was the last at a1 in 90 of 99 runs, its ranking in 91. Not measured: faults, regional delay, `f > 1`. The orchestrator's clock was 51 s behind three members' and 38 s behind the fourth's. At the harness's default 20 s deadline a member would refuse such requests as `EXPIRED` (shown on one machine with a faked clock), so the runs used 120 s. `prototypes/distributed_bft/`, results in its `results/` | `prototypes/distributed_bft/results/`, DECISIONS DEC-163 |
| X58 | Do the PVLDB draft's proof arguments hold: Theorem 2 (bounded influence), the bound over places given by honest members other than the author, and the draft's Borda example under its own rule that authors rank their own output first? (A calculation, 2026-12-16, DEC-190.) | Theorem 2 holds for `f ≤ 3`, every `k` from `2f + 1` to `3f + 1`, places 1–5, and fails at `k = 2f`. The non-author bound holds with the upper median from `k = 2f + 2` for `f ≤ 3` (X22 went to `f = 2`), with one honest author; a counting proof covers every `f`. X22's and the draft's Borda example ignores own-first: five honest members ranking X first all wrote X, so there are three candidates and the sum elects X, 11 to 12 (Y wins 12 to 19 only with seven). Examples that fit own-first: at `n = 7`, four honest members wrote X and one W (sums: Y 13, X 14; upper median X); at `n = 10`, seven wrote X (Y 17, X 19); at `n = 7`, a bundle of five chosen by a lying primary (Y 8, X 13). With all `2f + 1` honest rankings and `f ≤ 2` the sum cannot lose an X that every honest ranking puts first. `prototypes/agreement/proof_checks.py` |

**Bounded search against the exact optimum** (small batches: six agents, one to three
tasks; X13, X17, X18).

| Regions | Each task's cheapest committee found | Feasible batches planned | Plans optimal | Mean, worst cost ÷ optimum |
| --- | --- | --- | --- | --- |
| hand-made, 3 regions | 618 of 618 | 177 of 178 | 167 (94%) | 1.005, 1.21 |
| derived, 150 km limit | 632 of 632 | 183 of 183 | 175 (96%) | 1.007, 1.63 |
| derived, 1,500 km limit | 621 of 621 | 181 of 181 | 162 (90%) | 1.011, 1.63 |

No invalid plan was returned, and `INFEASIBLE` was never reported for a feasible
batch. Fewer regions leave fewer alternatives: about 85% of plans were optimal with one
region. Without the greedy committees, 13 of the 178 feasible batches got no plan;
with only the greedy committees, 12 fewer plans were optimal (X18).

**Planning time** (bounded search, including SCIP and validation; X13, X17). Every
case has between 10¹⁰ and 10²⁴ possible committees.

| Agents, tasks, `f` | Regions | Loose deadlines | Binding deadlines |
| --- | ---: | ---: | ---: |
| 100, 10, 2 | 6 | 0.1 s | |
| 1,000, 50, 3 | 8 | 1.4 s | 1.9 s |
| 2,000, 100, 2 | 10 | 4.6 s | |
| 5,000, 100, 2 | 12 | 9.0 s | 11.3 s |
| 1,000, 50, 3 | 34 (26 are single agents) | 3.8 s | 10.1 s |
| 5,000, 100, 2 | 119 (105 are single agents) | 115 s | not finished in 5 minutes |
| 5,000, 100, 2, at a 3,000 km limit | 35 | 18.1 s | 30.3 s |

- With few regions, building the pools takes under a second; most of the time is
  parsing, hashing the snapshot, and eligibility checks, which touch every quote.
- With many regions, step 1's deadline caps dominate: 83% of generation time in the
  34-region case (2,260 runs of the deadline step, 23 caps each on average).

**The solver's time limit on bounded pools** (X19, 2026-10-10;
`prototypes/planner_benchmarks/solver_limit.py`). The batches are those of the table
above with other seeds, planned with the defaults: `search: auto`, a 30 s solver limit,
and `accept_feasible: false`. Pools held about 600 committees for 50 tasks and 1,400
to 1,800 for 100.

| Agents, tasks, regions, `f` | Batches | Solve time | Reached the limit |
| --- | ---: | --- | ---: |
| 1,000, 50, 8, 3 | 1 | 0.2 s | 0 |
| 2,000, 100, 10, 2 | 3 | 0.5, 0.9, 8.4 s | 0 |
| 2,000, 100, 12, 2 | 10 | 0.9 to 24.6 s for eight (median 1.8 s) | 2 |
| 5,000, 100, 12, 2 | 3 | 0.7, 1.0, 6.9 s | 0 |

- The two batches at the limit ended `UNRESOLVED`, `FEASIBLE_INCUMBENT_NOT_ACCEPTED`
  (exit code 4). Each held a valid plan 0.05% and 0.19% above SCIP's lower bound for
  the pool (22,063 against 22,052.4; 18,391 against 18,356.0). One of them, run again
  with binding deadlines, ended the same way at 0.13%.
- This is the documented rule for a limited incumbent (README "Limits, statuses, and
  diagnostics"). What is new is how often it applies: X13 found the solve under a
  second "in every case", from one seed per size.
- Generation took 3.2 to 3.6 s in every 2,000-agent batch. Only the solve varies.
- Limits: generated batches with many equal prices; seeds 4 to 10 of the third row ran
  while two other runs were active, so their times are upper estimates. The cause was
  not studied.

**The BFT bound in practice** (X11, 258 feasible small batches). The exact cost of the
plan was 1.001 times the true optimum on average and 1.075 at worst. The planned cost
overstated the exact cost of the same plan by 1.5% on average, 20% at worst, and by
12–21% across whole plans at scale.

**Deadline misses under random response times** (X15; quotes at each node's 90th
percentile; 2,000 runs per row).

| Mode | Predicted miss rate | Observed | Median commit ÷ estimate |
| --- | ---: | ---: | ---: |
| direct, 1 member | 0.100 | 0.106 | 0.47 |
| CFT, 3 members | 0.028 | 0.027 | 0.50 |
| BFT, 4 members | 0.052 | 0.056 | 0.58 |

A committee needs only its threshold of members, so with quotes at the 90th percentile
it misses less often than one node. With quotes at the median, BFT misses more often
(68% against 50%). With mixed fast and slow nodes, the estimate was 240 s and the median
commit 44 s. X15 was run under the `final-answer-v1` policy, with which every honest
answer agreed; DEC-60 removed it. Since then the script makes every honest member write
the answer the same way, which changes no response time, and on 2026-10-16 it reproduced
every number above.

**Regions derived by clustering** (X16; 12 generated sites of uneven size plus 2%
isolated agents).

| Agents | Width limit | Regions (single-agent) | Largest latency overestimate | Time to derive |
| ---: | ---: | --- | ---: | ---: |
| 1,000 | 50 km | 50 (22) | 1 ms | 1.1 s |
| 1,000 | 150 km | 33 (21) | 2 ms | 0.9 s |
| 1,000 | 500 km | 28 (15) | 7 ms | 0.8 s |
| 5,000 | 150 km | 103 (83) | 2 ms | 11.3 s |
| 5,000 | 500 km | 63 (26) | 9 ms | 9.6 s |

The 12 sites were recovered exactly at 150 km; every other region is one or two
isolated agents. On the repository examples, derived regions changed no status and no committee;
costs were equal or 3 credits higher (X17).

**Runs needed by a committee that starts members as needed** (X20, 2026-10-11;
`prototypes/agreement/staged_start.py`). A calculation for the CFT protocol under
discussion (DECISIONS O18, O21). The protocol chosen on 2026-10-17 (§9.8) does not
start members this way: only the leader runs the task, and the others check it. Each member
is right with probability `p`, independently. The committee starts `f+1` members and
one more each time the answers so far hold no `f+1` that match. Every outcome is
enumerated, once with all wrong answers alike and once with no two alike; the two
give the ranges below.

| `f` | `p` | Members started, of `2f+1` | Tasks needing more than `f+1` |
| ---: | ---: | --- | --- |
| 1 | 0.9 | 2.18 to 2.19 of 3 | 18 to 19% |
| 1 | 0.8 | 2.32 to 2.36 of 3 | 32 to 36% |
| 2 | 0.9 | 3.32 of 5 | 27% |
| 2 | 0.8 | 3.63 to 3.67 of 5 | 48 to 49% |

- The decision equals that of starting everyone in every outcome.
- Second part: with `f = 2` and two members crashed, three answers remain. At
  `p = 0.9` a fixed threshold of three matching answers is met in 72.9% of tasks, and
  "more than half of the answers received" in 97.2%. The two rules differ only when at
  least two members have crashed.
- Limits: members of one model family do not err independently, and `p` is assumed,
  not measured. Latency is not modeled: a task that needs another member waits for a
  second execution.

**Matches in a committee with malicious members** (X21, 2026-10-11;
`prototypes/agreement/byzantine_match.py`). A calculation for the BFT discussion
(DECISIONS O20, O22). Honest members are right with probability 0.9, independently.
`a` members are malicious. Without a trusted party, a match needs the smallest `q` for
which two matches would share an honest member (`2q - n > a`; PBFT's `2f+1` of `3f+1`).
"Match": the malicious members stay silent and `q` honest members are right. "Wrong":
the worst case, in which all wrong honest answers are the same and the malicious
members vote for it.

| Malicious | Members | Matching needed | Match | Wrong, worst case |
| ---: | ---: | ---: | ---: | ---: |
| 0 (CFT) | 3 | 2 | 97.2% | 2.8% |
| 1 | 4 | 3 | 72.9% | 2.8% |
| 1 | 6 | 4 | 91.9% | 0.9% |
| 1 | 8 | 5 | 97.4% | 0.3% |
| 2 | 7 | 5 | 59.0% | 0.9% |
| 2 | 11 | 7 | 94.7% | 0.1% |

- At `3f+1` members every honest member must match, because the malicious ones can
  stay silent. Members beyond `3f+1` are what restores the match rate.
- If one trusted party receives every answer, the threshold is free to choose. A
  majority of all members gives 81.0% with 3 members and 94.8% with 5 (one malicious),
  but the worst case for a wrong answer rises to 19.0% and 5.2%.
- Limits: `p` is assumed and errors are taken as independent.

**The median rule against members that lie** (X22, 2026-10-17;
`prototypes/agreement/median_rule.py`). A calculation for the BFT protocol of §9.7, which
is not chosen or built. It enumerates every place from 1 to 4 for every ranking of a
bundle of `k` rankings with up to `f` from members that lie, and checks where a
candidate's score can fall. Members rank their own output first (DEC-66).

| `f` | `k` | Within all honest places: lower, upper median | Within non-author honest places: lower, upper median |
| ---: | ---: | --- | --- |
| 1 | 3 | yes, yes | no, no |
| 1 | 4 | yes, yes | no, yes |
| 1 | 5 | not checked (above `3f + 1`) | yes, yes |
| 2 | 5 | yes, yes | no, no |
| 2 | 6 | yes, yes | no, yes |
| 2 | 7 | yes, yes | yes, yes |
| 2 | 8 | not checked (above `3f + 1`) | yes, yes |

- A sum of places is not bounded: with `n = 7`, `f = 2`, five honest members ranking X
  first and Y second and two liars ranking Y first and X last, the sums are 19 for X
  and 12 for Y; both medians give X.
- With `f = 1` and a bundle of three rankings that holds the liar's, the liar's
  first place lifts an honest member's output to the best score whatever the other
  honest ranking in the bundle says; with all four rankings the upper median ties it
  instead.
- With honest members split two to one, one liar makes a tie of the full bundle, and
  dropping one ranking of the majority makes the minority's answer win.

**What choosing members by message price saves** (X23, 2026-10-19, DECISIONS DEC-88;
`prototypes/paper_experiments/e2_baselines.py`). Batches of X13's generator (1,000 agents,
50 tasks, 12 regions, `f` = 1 and 2, a mix of CFT and BFT tasks, loose deadlines, budgets that
never bind), seeds 1 to 5. Every message price is multiplied by 1, 4 or 16, or every compute
price by 4 or 16, so the ratio of message to compute price runs from 1/16 to 16 on otherwise
identical batches. The ratio is relative to the generator's prices (ratio 1): there a message
costs 1 credit within a region and 1 plus the distance between region centers in thousands of
km, rounded, between regions; one run costs 2 to 53 credits (times the regional level below).
So ratio 1 does not mean that a message costs as much as a run. A second scenario makes
regions differ: sizes from Zipf weights (20 to 344 agents) and a price level per region from
0.5 to 1.5. The planner (defaults) is compared with
two rules for choosing members: *compute-only*, the `n` agents with the lowest compute price
anywhere, and *co-located*, the `n` cheapest within the one region that gives the lowest cost.
Both rules get the planner's own leader choice and the cheaper of the allowed modes, fill tasks
in ID order within free slots, and have no repair step: a committee that misses its deadline
leaves its task unserved. Costs are planned costs, compared on the tasks both serve; all 100
planner runs ended `PLANNED`.

| Message ÷ compute price | 1/16 | 1/4 | 1 | 4 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: |
| compute-only ÷ planner | 1.21–1.26 | 1.61–1.86 | 2.13–2.60 | 2.57–3.39 | 2.89–3.90 |
| co-located ÷ planner | 1.014–1.028 | 0.994–1.009 | 0.985–0.996 | 0.981–0.990 | 0.987–0.996 |
| planner's committees over more than one region | 48–80% | 11–36% | 0–2% | 0–1% | 0–2% |

Each cell gives the range of the means of the four groups (two scenarios, `f` = 1 and 2), five
batches each.

- Compute-only spreads its committees over 3.6 regions on average (2.6 to 4.9 by batch) and
  leaves 8% of tasks unserved for their deadline (5 to 11% by group, 0 to 16% by batch), on top
  of its cost.
- The planner mixes regions only while messages are cheap, and there it beats one-region
  committees by 1.4 to 2.8%. Once messages cost as much as compute or more, the co-located rule
  is 0.4 to 2% cheaper than the planner (single batches up to 3.5%), in both scenarios.
- The cause is capacity, not the search. Per task, no committee of either rule was ever cheaper
  than the cheapest committee in the planner's pool (checked on four full-size batches covering
  both scenarios, both values of `f` and three ratios, and on one of 200 agents). But the cheap
  agents are cheap for every task and hold one or two slots, so tasks compete for them (90 to 94%
  of a plan's members are at capacity), and the pool (11 to 25 committees per task, median 13,
  the greedy plan's included) leaves SCIP too few alternatives. This is X13's known gap of
  bounded plans (0.5 to 1.1% above the optimum on small batches), here measured against a
  simple rule on large ones.
- Why the pool has no alternatives (analysis of seed 1, `prototypes/paper_experiments/analysis.py`):
  the generator makes cheap agents cheap for every task, so every task's cheapest committees
  use the same few agents (in the example below, an agent with compute price 3 and a single slot).
  Only 1 to 3 of 50 tasks get their own cheapest committee, and the pool's
  other committees collide with one another, so the only plan the pool can form is, nearly,
  the greedy plan: in 5 of 6 batches (`f` = 1 and 2, ratios 1/16, 1, 16) SCIP returned the
  greedy plan itself, and in the sixth it saved 0.37%. The planner's result is therefore a
  greedy result. Its greedy pass takes the least flexible tasks first, which puts BFT-only
  tasks (larger committees) before CFT tasks; the co-located rule takes tasks in ID order. On
  these batches the second order happened to fit slightly better once messages were dear.
  Example at ratio 1, `f` = 1: task t0002 (CFT) costs 33 with its cheapest committee (three
  agents in the orchestrator's region, compute 3, 3, 2), but four other tasks hold those agents
  in the plan, so the planner pays 61 (compute 15, 12, 9); the co-located rule, reaching t0002
  third, pays 35; the compute-only rule takes one member from another region and pays 81
  (compute 7, messages 74).
- The ratio on the x-axis is per message against per run, and a committee sends many messages
  per run: at a ratio of 1/16 messages are already 25 to 35% of a plan's cost, at 1 about 72%,
  and at 16 about 93% (compute-only: 51%, 94%, 100%).
- Fixes, none tried: add the committees of other greedy orders to the pool (cheap); add
  committees that avoid the most contested agents; or the column generation of X11's
  prototype, which prices contested agents by the solver's duals and also gives a lower bound
  over all committees, not only the pool.
- The capacity-free lower bound (each task's cheapest committee) is 1.10 to 1.85 times below
  the planner's cost, so it says little about how far plans are from optimal when slots bind.
- Limits: one generator, in which every region of the homogeneous scenario holds about 83
  agents from the same price distribution, which favors one-region committees; no tight
  deadlines or budgets; planned costs. Exact costs give the same picture: the co-located ratios
  move by at most 0.3 points, and compute-only's are 2 to 25 points lower, since the planned
  BFT bound overstates its spread-out committees most.

**Planning time over seeds** (X24, 2026-10-19, DECISIONS DEC-88;
`prototypes/paper_experiments/e3_timing.py`). X13's timing repeated with three seeds: X13's
generator, 100 tasks, 12 regions, 1,000, 2,000, 5,000 and 10,000 agents, `f` = 1 and 2, loose
and binding deadlines, the planner's defaults (search auto, a 30 s solver limit,
`accept_feasible` false). 48 runs, each timed alone on the shared machine (one-minute load
0.7 to 2.4). Times include parsing the scenario, which X13's table leaves out; without it, seed
1 at 5,000 agents and `f` = 2 reproduces X13's 9.0 s and 11.3 s exactly.

| Agents | Possible committees | Without solving: median (range) | Solving: median, mean, max | In all: median (range) | Solver at its limit |
| ---: | --- | --- | --- | --- | --- |
| 1,000 | 10¹² (`f` = 1) to 10¹⁹ (`f` = 2) | 3.7 s (2.9–5.3) | 0.8, 5.8, 30.0 s | 5.6 s (3.6–34.6) | 1 `UNRESOLVED` |
| 2,000 | 10¹³ to 10²¹ | 6.4 s (5.4–7.9) | 27.3, 20.3, 30.1 s | 33.4 s (6.7–37.7) | 3 `UNRESOLVED`, 3 in the tie-break |
| 5,000 | 10¹⁵ to 10²⁴ | 14.2 s (13.4–15.7) | 3.6, 4.6, 16.0 s | 17.1 s (14.1–30.8) | none |
| 10,000 | 10¹⁶ to 10²⁶ | 27.3 s (26.3–28.7) | 0.5, 1.9, 15.7 s | 28.5 s (26.6–44.2) | none |

Each row is 12 runs (two values of `f`, two kinds of deadline, three seeds). "Without solving"
is parsing, building the pool, and validating.

- The part without the solver grows close to linearly with the number of quotes: parsing 1.0 s
  to 10.7 s and building the pool 2.8 s to 16.1 s on average, from 1,000 to 10,000 agents.
  Binding deadlines add 10 to 80% to building the pool (1.6 s at 1,000 agents, 1.7 s at
  10,000). Pools stay at 1,600 to 1,800 committees whatever the number of agents.
- The solver does not follow the size. It is slowest at 2,000 agents (median 27 s, half the runs
  at its limit) and quick at 10,000 (median 0.5 s); with three seeds per cell this could be
  chance (6 of 12 runs at the limit against 1 of 12 at 1,000 agents: Fisher's exact test,
  two-sided p ≈ 0.07). The pool's size does not grow with the agents (it is one committee per
  task, mode and leader region, plus the greedy plan's), so the integer program is the same size
  at every pool size; its difficulty depends on the instance.
- What the solver's time is spent on (`analysis.py`, eight of these batches): proving the
  optimum, not the tie-break, which took 0.2 to 7 s; no task had a second committee within 1%
  of its cheapest, so ties are not the cause. Contention does not explain it either: at every
  size all 100 tasks' cheapest committees collide (13 to 45 agents overbooked), as in X23. The
  plan it proves optimal is 0.04 to 0.5% cheaper than the greedy plan, and the batch that ended
  `UNRESOLVED` (2,000 agents, `f` = 2, seed 1, which is X19's batch: 22,063 against a bound of
  22,052.4) held a plan within 0.05% of the bound. Accepting such plans (O16) would lose at
  most that.
- 4 of 48 batches ended `UNRESOLVED`, `FEASIBLE_INCUMBENT_NOT_ACCEPTED` (O16), all at 1,000 or
  2,000 agents, and 3 more were planned with the tie-break stopped at the limit
  (`INCOMPLETE`; for the first 24 runs this is inferred from a solve time of 30 s with status
  `PLANNED`, which an unproven plan cannot have). X19 found 2 of 17. The paper's "9 to 11
  seconds" for 5,000 agents is seed 1 at `f` = 2; over three seeds the planning time without
  parsing was 9.0 to 15.2 s at `f` = 2, and 9.0 to 25.5 s with `f` = 1 included.
- Limits: one generator; three seeds per cell; one shared machine.

**E3 as redesigned: planning around real cities, against brute force and naive matching** (X25,
2026-10-23, DECISIONS DEC-94; `prototypes/paper_experiments/gen_hubs.py`, `e3_scaling.py`,
`e3_brute.py`, `e3_summary.py`; design in `prototypes/paper_experiments/EXPERIMENTS.md`, E3).
*Priced with the superseded Paxos and PBFT model (`textbook-v1`, §2.9); kept as a record.
X28 repeats it under the default model; `gen_hubs.build(..., legacy=True)` rebuilds these
batches.*
- **Agents.** Within 50 km of 20 real cities. *Even*: equal counts per city. *Uneven*: Zipf
  weights over a city order drawn per seed.
- **Nodes.** E1's ten models in equal numbers, each on one H100: the catalog's Llama-3.1-8B
  profile with per-token times scaled by parameter count, and the catalog's GPU-hour price times
  a per-node factor of 0.5 to 1.5. Quotes come from the package's `quoting` code.
- **Tasks.** A third each direct, CFT and BFT (`f` = 1 and 2 mixed); half math, half code;
  deadlines 1 to 2 times the 8B profile's 90th-percentile time.
- **Regions.** Derived by `bft-mas regions` code at width limits of 50, 150, 1,000 and 3,000 km.
- **Grid.** 100, 200, 500 and 1,000 agents; tasks 10, 20 and 30% of the agents; planner
  defaults; three seeds. 288 batches, timed one at a time on the shared machine (one-minute load
  1.5 to 4.4).
- **Outcome.** All 288 ended `PLANNED`. The solver never reached its limit: no `UNRESOLVED`,
  against 4 of 48 in X24.
- **Cost of messages.** With the catalog's prices (credits of US$ 10⁻⁶; 1 to about 20 per
  message, 600 to 8,000 per run), messages are 1.7 to 2.9% of a plan's cost, and 2.6 to 5% of a
  BFT committee's (three batches checked).

| Agents | Tasks 10% | Tasks 20% | Tasks 30% |
| ---: | --- | --- | --- |
| 100 | 0.1 s (0.1–0.2) | 0.2 s (0.2–0.4) | 0.3 s (0.3–0.6) |
| 200 | 0.3 s (0.3–0.3) | 0.5 s (0.5–0.9) | 1.0 s (0.8–1.1) |
| 500 | 1.1 s (1.0–1.2) | 2.1 s (1.9–2.3) | 3.1 s (3.0–3.9) |
| 1,000 | 3.3 s (3.2–3.6) | 6.7 s (6.3–7.0) | 10.2 s (9.8–10.9) |

The table gives planning time (parsing, building the pool, solving, validating) at 150 km, one
region per city: the median (range) of six runs, two distributions × three seeds.

| Agents (tasks 30%) | 50 km | 150 km | 1,000 km | 3,000 km |
| ---: | --- | --- | --- | --- |
| 100 | 33–45 regions, 0.8 s | 18–20, 0.3 s | 14–16, 0.3 s | 9–11, 0.2 s |
| 200 | 56–65, 4.1 s | 20, 1.0 s | 16, 0.8 s | 11, 0.6 s |
| 500 | 72–87, 14.1 s | 20, 3.1 s | 16, 2.8 s | 11, 2.5 s |
| 1,000 | 95–116, 43.6 s (41.4–56.0) | 20, 10.2 s | 16, 9.4 s | 11, 8.6 s |

The table gives regions after clustering and the median planning time, by width limit.

- **Tasks and agents.** Time grows with the number of quotes (agents × tasks), at about its 0.75th
  power over this range. With tasks a fixed share of the agents, that is about agents^1.4.
- **Regions.**
  - From 150 to 3,000 km (20 to 11 regions), time changes little: 10.2 to 8.6 s at 1,000
    agents.
  - At 50 km, cities split into 95 to 116 regions, and time grows 4.3 times. The pool holds one
    committee per task and leader region, so it grows with the regions: 5,881 committees at 20
    regions, 31,522 at about 105.
  - At 1,000 agents and 30% tasks, building the pool took 6.1 s at 150 km and 28.4 s at 50 km,
    and solving 1.0 s and 13.0 s. Parsing took 3 to 4 s either way. Validating took 0.2 to 0.5 s.
  - Clustering took 0.02 to 0.3 s at 150 to 3,000 km, and up to 2.3 s at 50 km.
- **Even against uneven.**
  - No difference from 150 km up: the median ratio of times is 0.99.
  - At 50 km, uneven pools plan about 15% faster (median ratio 0.85, range 0.33 to 1.21),
    because their sparse cities give fewer regions: 95 to 105 against 110 to 116 at 1,000 agents.
  - At 100 and 200 agents, 10 to 17 regions hold a single agent.
- **Naive rules at scale** (`e3_scaling.py`; the first E2's two rules, skipping agents whose own run time
  misses the deadline):
  - **Speed.** Times run from the parsed batch, which every method needs: the planner's search,
    solving and validation against the rule alone. (The first version of this record counted the
    planner's parsing too and gave 12 to 33 and 8 to 14 times; corrected by DEC-95.)
  - **Cheapest anywhere.** 8 times (1,000 agents) to 28 times (100 agents) faster than the
    planner, by median. It serves 94% of tasks on average (89 to 100% per batch) and every task
    in 60 of 288 batches, none at 1,000 agents. Every task it misses is `DEADLINE_IMPOSSIBLE`: its
    members sit in distant cities. When it serves every task, its cost is the planner's within a
    few percent (median ratio 1.000, 1.030 and 0.993 at 100, 200 and 500 agents).
  - **Cheapest in a region.** 5.5 to 11.5 times faster. It serves 97% of tasks on average, but only
    53 to 100% at 100 agents, where regions are too small for a committee (`TOO_FEW_AGENTS`).
    When it serves every task (149 of 288 batches), it costs 11% more than the planner at 100
    agents and 1.2% more at 200. At 500 and 1,000 agents it costs 0.9% and 0.5% *less* (median;
    up to 3.1% less). This is X23's gap, here on realistic batches.
- **Brute force** (`e3_brute.py`: the planner's exact mode, which builds every committee and lets
  SCIP choose among all of them; 10 to 28 agents, tasks 20%, 150 km, both distributions, three
  seeds; 60 batches; limited to 500,000 committees):

| Agents (tasks) | Possible committees | Brute force | Bounded search | Bounded plans optimal | Bounded ÷ optimum, median (worst) |
| ---: | ---: | --- | --- | ---: | --- |
| 10–12 (2) | 130–232 | 0.02–0.04 s | 0.01–0.02 s | 12 of 12 | 1.000 |
| 14–16 (3) | 1,379–2,396 | 0.2–0.6 s | 0.02–0.04 s | 3 of 12 | 1.025 (1.121) |
| 18–22 (4) | 3,912–8,899 | 0.4–2.4 s | 0.02–0.08 s | 0 of 18 | 1.030 (1.100) |
| 24 (5) | 55,202 | 5.8–27.7 s | 0.03–0.07 s | 0 of 6 | 1.051 (1.074) |
| 26 (5) | 83,382 | 2 of 6 in 13–19 s; 4 `UNRESOLVED` (solver at 30 s) | 0.03–0.09 s | 0 of 2 | 1.032 (1.039) |
| 28 (6) | 1,306,127 | over the limit | 0.04–0.08 s | — | — |

- **Brute force against the planner.**
  - Brute force builds about 10,000 committees per second (8,800 to 12,100 per batch). Its
    solver reached its 30 s limit in 4 of the 6 batches of 83,382 committees.
  - At that rate, merely building the committees of the large batches would take 19 days to
    3 months at 100 agents (1.6 to 8.0 × 10¹⁰ committees), 22 to 72 years at 200, about
    38,000 to 118,000 years at 500, and 10 to 31 million years at 1,000.
  - This is a lower bound: it leaves out the solver, which already reached its limit at 83,382
    committees.
- **The planner against the optimum.**
  - Its plans were optimal in 15 of 50 batches, and in only 3 of the 38 with 14 or more agents.
    They averaged 3.1% above the optimum (median 2.0%) and 12.1% at worst.
  - This is worse than X13's six-agent batches (90 to 96% optimal, 0.5 to 1.1% above), because
    here the cheapest nodes, small models with one free slot, are cheapest for every task.
  - In the three worst batches, two to four tasks' cheapest committees wanted the same
    one-slot node (SmolLM3 or Phi-4-mini). The optimum gave a BFT task a dearer committee without
    it, so that a CFT or direct task could have its cheapest. The pool, one cheapest committee
    per task and leader region, did not hold that dearer committee.
  - Example, 14 agents, even, seed 3: the optimum pays 9,494 instead of 7,292 for the BFT task,
    and the CFT task then pays 8,226 instead of 12,893. The total is 20,313 against 22,778.
  - This is X23's mechanism, now measured against the true optimum. The fixes listed under X23
    apply.
- **Naive rules against the optimum.**
  - Cheapest anywhere served every task in 41 of 50 batches. There it was 2.7% above the
    optimum (median; mean 5.0%, worst 31%), and optimal in 8.
  - Cheapest in a region served every task in only 10, because most cities hold one or two
    agents. There it was 33% above (median; worst 114%).
- **Limits.**
  - The node profiles are scaled from one published profile, and every model writes the same
    number of tokens.
  - The price spread is an assumption.
  - 20 cities, a fixed 50 km spread, and no isolated agents.
  - Brute force only up to 26 agents, at one task share and width.
  - Three seeds per cell, on a shared machine.
- **Extended run (2026-10-26).** The user found the points too few to conclude anything, so
  the same script, unchanged, was run again on more batches.
  - Batches: 14 sizes from 100 to 2,000 agents at 150 km, each with three task shares, two
    kinds of city and five seeds; and 1,000 agents at 50, 100, 300, 1,000 and 3,000 km, with
    three seeds. That is 510 batches, in `results/e3_hubs_more.csv`.
  - It ran two batches at a time, each in its own program run under `timeout 300`, on 16
    cores (load average 0.9 to 8.9). Every batch planned. `e3_growth.py` prints the numbers
    below.
  - **Growth.** Fitting the logarithm of time on the logarithm of agents over single batches,
    time grows as agents^1.51 for each task share, with 95% intervals within 1.48–1.54.
  - **The growth speeds up.** The slope is 1.28–1.32 up to 500 agents and 1.71–1.74 from 500
    to 2,000, and the intervals do not overlap. At the large end, doubling the agents
    multiplies the time by about 3.3.
  - With tasks at 30% of the agents the medians are 0.36 s at 100 agents, 10.4 s at 1,000
    and 35.7 s at 2,000.
  - *Why.* Every agent quotes every task, so with tasks a fixed share of the agents the
    quotes grow as the agents squared. Parsing grew from 0.03 to 8.2 s and building the pool
    from 0.16 to 13.2 s (medians from 100 to 2,000 agents). The pool grows only with the
    tasks, about 19 committees per task, so solving stays small: 1.4 s at 2,000 agents.
  - **Widths.** At 1,000 agents with tasks at 30%: 8.8 to 10.4 s from 100 to 3,000 km (11 to
    20 regions), and 47 s at 50 km (95 to 116 regions). That is 4.5 times as long, 29 s of
    it building the pool and 13 s solving. This matches the first run.

**E2 as redesigned: plan cost and planning time against simpler ways of choosing members**
(X26, 2026-10-23, DECISIONS DEC-95; `prototypes/paper_experiments/gen_hubs.py`, `e2_plans.py`,
`e2_summary.py`; design in `prototypes/paper_experiments/EXPERIMENTS.md`, E2).
*Priced with the superseded Paxos and PBFT model (`textbook-v1`, §2.9); kept as a record.
X29 repeats it under the default model.*
- **Batches.** X25's generator: E1's ten models on H100s, quotes from the catalog, a third each
  direct, CFT and BFT tasks, deadlines 1 to 2 times the 8B profile's time. Uneven only (Zipf
  weights over the 20 cities, redrawn per seed), clustered at 150 km: 20 regions, or 17 to 19 at
  100 agents, where some sparse cities get no agent. Each agent has 3 slots, 2 or 3 free (X25: 2,
  1 or 2 free), so that half as many tasks as agents still fit.
- **Grid.** Agent pools of 100, 200, 500 and 1,000 crossed with task pools of 50, 100, 250 and
  500, wherever there are fewer tasks than agents: 10 combinations, using 7 to 70% of the free
  slots. Seeds 1 to 5. Each batch is built once and planned with every message price × 1, × 10
  and × 100.
- **Methods**, each timed from the same parsed batch:
  - the planner, with its defaults;
  - its greedy plan alone (`Search.greedy`, no solver), priced by the planner's estimator;
  - *compute-only* and *co-located*, X25's two rules (the `n` cheapest agents anywhere, or
    within the best region; agents too slow for the deadline alone are skipped; no repair).
- **Scoring.** Planned cost, against the planner's plan for the same tasks: the full plan when a
  method serves every task, and otherwise a new plan for exactly the tasks it served, with the
  same agents and slots. Comparing with the full plan instead would favor a method that drops
  tasks, since it leaves their slots to the others: in the 37 batches where compute-only dropped
  tasks, it costs 0.963 of the full plan's cost on the same tasks at × 1 (median), but 1.016 of
  the new plan's.
- **Runs.** 150 planner runs and 168 re-plans, in 13 program runs of 62 to 188 s, one at a time
  on the shared machine (one-minute load 1.6 to 2.9).
- **Outcome.** All 150 planner runs ended `PLANNED`, with SCIP's plan proven optimal over its
  pool, never at the solver's limit; all 168 re-plans too.

| Cost ÷ planner's, same tasks | Messages × 1 | × 10 | × 100 |
| --- | --- | --- | --- |
| Planner's greedy plan | 1.000 (1.000–1.003) | 1.002 (1.000–1.008) | 1.002 (1.000–1.015) |
| Compute-only | 1.018 (0.991–1.046) | 1.24 (1.13–1.55) | 2.25 (1.80–3.36) |
| Co-located | 1.008 (0.988–1.094) | 1.009 (0.994–1.076) | 1.009 (0.992–1.077) |
| Messages' share of the planner's cost | 3.3% (1.6–5.2) | 16.5% (9.8–25.9) | 58% (46–71) |
| Planner's committees over more than one region | 62% (54–66) | 44% (26–66) | 26% (4–64) |

Each cell gives the median (range) over the 50 batches at that factor.

- **Tasks served.**
  - The planner and its greedy plan served every task in every batch.
  - Compute-only served 95% on average (86 to 100% per batch) and every task in 13 of 50
    batches. Every miss is `DEADLINE_IMPOSSIBLE`: members in distant cities. It misses more as
    slots fill: 0.3% of tasks with up to 14% of the slots in use, about 4% at 27 to 35%, and 8% at
    67 to 70%. Which tasks it serves does not depend on message prices.
  - Co-located served 99% on average, but 94 to 98% at 100 agents, where a city's region may
    hold too few free agents, or only ones whose committee cannot finish in time (110
    `DEADLINE_IMPOSSIBLE` and 11 `TOO_FEW_AGENTS` in all).
- **With the catalog's prices** (× 1):
  - Compute-only is 1.8% dearer than the planner (median), and cheaper in 3 of 50 batches, by at
    most 0.9%. Its committees span 2.75 regions on average, the planner's 2.36 (medians over batches).
  - Co-located is 4.9% dearer at 100 and 200 agents (median, up to 9.5%), where regions are
    small. At 500 and 1,000 agents it equals the planner (median 1.000, range 0.988 to 1.039),
    and is cheaper in 18 of 50 batches, all of them there, by at most 1.2%. This is X23's and
    X25's gap: tasks contend for the same cheap one- and two-slot nodes, and the pool has too few
    alternatives.
- **As messages grow dearer**, the planner keeps committees closer (2.36, 1.72 and 1.35 regions per
  committee at × 1, × 10 and × 100), compute-only's cost rises to 1.24 and 2.25 times the
  planner's (82% of it messages at × 100), and co-located stays within about 1% (median; at
  100 and 200 agents about 3% dearer).
- **What the solver adds.** SCIP's plan was cheaper than the planner's own greedy plan in 107 of
  150 batches, by 0.19% where it was (median) and 1.5% at most. With the catalog's prices it was
  cheaper in 13 of 50, by 0.03% on average. Yet the planner spends about 80% of its time on
  work beyond the greedy plan: the rest of the pool, the solver, and validation (below). The reason is X23's: every task's cheapest committees use
  the same few cheap nodes, so the pool offers few alternatives.

| Agents / tasks | Planner | Greedy plan | Compute-only | Co-located | Parsing |
| ---: | --- | --- | --- | --- | --- |
| 100 / 50 | 0.58 s | 0.09 s | 0.01 s | 0.03 s | 0.06 s |
| 200 / 50 | 0.70 s | 0.10 s | 0.03 s | 0.07 s | 0.11 s |
| 200 / 100 | 1.41 s | 0.28 s | 0.05 s | 0.13 s | 0.20 s |
| 500 / 50 | 0.80 s | 0.14 s | 0.07 s | 0.14 s | 0.27 s |
| 500 / 100 | 1.60 s | 0.28 s | 0.14 s | 0.28 s | 0.52 s |
| 500 / 250 | 4.23 s | 0.91 s | 0.32 s | 0.62 s | 1.28 s |
| 1,000 / 50 | 1.12 s | 0.20 s | 0.14 s | 0.23 s | 0.55 s |
| 1,000 / 100 | 2.43 s | 0.41 s | 0.29 s | 0.45 s | 1.01 s |
| 1,000 / 250 | 5.88 s | 1.16 s | 0.70 s | 1.10 s | 2.55 s |
| 1,000 / 500 | 12.1 s (11.6–13.2) | 2.48 s | 1.32 s | 2.06 s | 5.02 s |

The table gives the median time from the parsed batch to the plan, over 5 seeds and 3 factors;
parsing, which every method needs, is shown separately.

- **Time.**
  - The planner's time grows as the number of quotes (agents × tasks) to the power 0.66. At
    1,000 agents it is proportional to the tasks (power 1.02); at 50 tasks it grows only as the
    agents to the power 0.26.
  - At 1,000 agents and 500 tasks, building the pool took 9.9 s and solving 1.8 s; with parsing,
    the planner needs 17 s. Message prices do not change the time (12.2, 11.7 and 12.5 s at the
    three factors).
  - The greedy plan is 4.6 to 7 times faster than the planner (median per cell). Compute-only is
    8 to 36 times faster, and co-located 5 to 17 times. The rules' lead shrinks as pools grow,
    because they scan every agent for every task: compute-only's time grows as the quotes to the
    power 0.97.
- **The capacity-free lower bound** (each task's cheapest committee) is 1.1 to 3.4 times below
  the planner's cost: with slots in use, it says nothing about how close plans are to optimal.
- **Exact costs** (actual BFT message counts) give the same picture: at × 1, compute-only 1.016
  and co-located 1.010 times the planner (batches where every task was served); at × 100,
  compute-only 2.43.
- **Limits.**
  - No optimum is known at these sizes. On 10 to 26 agents, the planner was 3.1% above it on
    average (X25).
  - The model speeds, the price spread, the link rates of `bft-mas regions` and the slot counts are
    assumptions.
  - Uneven pools and one width (150 km) only.
  - Five seeds per cell, on a shared machine.

**Time to a decision of the protocols as built** (X27, 2026-10-26, DECISIONS DEC-97 to DEC-99;
`prototypes/protocol_timing/sim_sweep.py`, `worst_scan.py`, `net_timing.py`, `summary.py`).

- **Question.** How long do propose, amend, rate (CFT, §9.8) and rank, then agree (BFT, §9.7)
  take to reach a decision, as `f` grows and when members fail? Does the time the planner
  budgets under `cost_model: protocols-v1` (DEC-99, the worst case; now `protocols-worst-v1`) hold?
- **Setup.**
  - One task per run, a committee of exactly `n` agents (CFT `2f + 1`, BFT `3f + 1`), `f` = 1 to 3.
    The planner must take every agent, and a1 leads.
  - Every party is in one region whose links take 2, 20 or 50 ms.
  - A run takes 500 ms, and a check and a ranking take as long, as DEC-99 prices them.
  - Each run's time limits are the planner's minimums for its committee (DEC-99 (4)), so the
    bound must hold.
  - Setup takes 10 ms. Processing time (`agreement_ms`) is 0: the simulator does not model it.
- **Fault cases.**
  - normal: no faults.
  - the leader's output is wrong.
  - the leader crashes at 100 ms, during its run.
  - the leaders of views 0 to `f − 1` all crash.
  - `f` other members crash.
  - BFT only: the first `f` primaries stay silent (never propose) but otherwise take part.
- **Parts.** The parts run in the simulator (`protocols-sim-v1`), except C:
  - A: 99 runs, one per fault case, mode, `f` and link delay.
  - B: about 36,500 runs with the crash times of one or two leaders scanned on a grid. The
    grid has 2 to 80 ms steps from 0 to the bound, and the leaders also write wrong outputs
    or not.
  - C: the networked runtime (`protocols-net-v1`) on one machine: one process per node and
    per run, Ed25519 signatures over local TCP, and the reference adapter. Calls either take
    no time, or wait 500 ms (`--emulate-quotes`, `--check-ms`, `--ranking-ms`). There are 10
    or 8 runs per setting.

Simulated time to a decision in ms (2 ms links; `v` = the view that decided), with the
planner's bound and its textbook estimate (Paxos, PBFT) for the same committee:

| Mode | `f` | normal | leader wrong | leader crashes | `f` leaders crash | `f` others crash | `f` primaries silent | bound | textbook |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CFT | 1 | 1,022 | 1,526 | 1,532 v1 | 1,532 v1 | 1,022 | – | 3,098 | 522 |
| CFT | 2 | 1,022 | 1,526 | 1,532 v1 | 2,040 v2 | 1,022 | – | 4,638 | 522 |
| CFT | 3 | 1,022 | 1,526 | 1,532 v1 | 2,548 v3 | 1,022 | – | 6,178 | 522 |
| BFT | 1 | 1,024 | 1,024 | 2,048 v1 | 2,048 v1 | 2,034 | 2,046 v1 | 2,060 | 524 |
| BFT | 2 | 1,024 | 1,024 | 2,048 v1 | 4,092 v2 | 2,034 | 4,090 v2 | 4,104 | 524 |
| BFT | 3 | 1,024 | 1,024 | 2,048 v1 | 8,180 v3 | 2,034 | 8,178 v3 | 8,192 | 524 |

With 50 ms links the normal case takes 1,310 ms (CFT) and 1,360 ms (BFT). With `f` crashed
leaders, CFT takes 2,060, 2,760 and 3,460 ms against bounds of 5,210, 7,710 and 10,210 ms. BFT
takes 2,960, 6,060 and 12,260 ms against 3,260, 6,360 and 12,560 ms.

- **Normal case.** Both protocols make two model calls one after the other, so they take
  about twice the textbook estimate. Neither depends on `f`.
  - CFT with `f = 1`, 2 ms links: the request arrives at 12 ms and the leader's run ends at
    512 ms. The ballot reaches the followers at 514 ms and their checks end at 1,014 ms. The
    approval reaches the leader at 1,016 ms, then come the store at 1,018 ms, the
    acknowledgement at 1,020 ms, and the answer at the client at 1,022 ms.
  - BFT: every member runs; the outputs arrive at 514 ms and the rankings end at 1,014 ms.
    Then the ranking reaches the primary, followed by the pre-prepare, the prepares and the
    commits, one hop each. The replies reach the client at 1,024 ms.
- **Model calls and messages without faults.**
  - CFT makes `n` calls (one run and `n − 1` checks) and sends `5(n − 1)` messages: 10, 20, 30.
  - BFT makes `2n` calls (a run and a ranking per member) and sends 39, 132 and 279 messages.
    That count grows as `n²`.
  - A wrong leader output costs CFT one ranking round (+504 ms) and 3 to 5 more calls. It
    costs BFT nothing: the honest members rank it last.
- **CFT under crashes.**
  - Each crashed leader adds its successor's wait and run, about 510 ms, so the time grows
    linearly: 1,532, 2,040 and 2,548 ms.
  - Crashed followers cost nothing. The leader needs only `f` approvals, and `f` followers
    are still alive.
- **BFT under crashes.**
  - One crashed member of any kind costs about 1 s.
  - If it is the primary, the members wait out the view timer.
  - If it is any other member, everyone waits `output_wait` for its output. Then the primary
    holds `2f + 1` of `n` rankings and waits `ranking_wait` for the rest. At its DEC-99 minimum
    that is 1,010 ms, because the minimum assumes nothing about when the primary's own ranking
    ended.
  - Each further faulty primary doubles the timer (§9.7), so `f` faulty primaries take 2.0,
    4.1 and 8.2 s: exponential in `f`. Silent primaries take as long as crashed ones.
- **The bound held in every run.**
  - All 99 sweep runs decided, and so did every scanned run.
  - BFT's bound is tight: 8,180 of 8,192 ms with three crashed primaries. The scans at `f` = 1
    and 2 found nothing later than the sweep's crashed primaries (2,048 and 4,092 ms).
  - CFT's bound is loose, because it charges every view the longest a view can last,
    `3e + 10D`. The latest CFT decisions found, as a share of the bound:
    - `f = 1`, 2 ms links: 2,542 of 3,098 ms (82%). The leader wrote a wrong output, so its
      view needed the amendment round, and it crashed at 1,018 ms, just before sending the
      store.
    - `f = 2`, 2 ms links, both leaders lying and crashing: 3,558 of 4,638 ms (77%).
    - `f = 1`, 50 ms links: 3,310 of 5,210 ms (64%). There the bound's `D`, twice the leader's
      radius, is twice the real distance between members.
- **The networked runtime on one machine.** Time from dispatch to decision; the first run on
  fresh nodes also opens the connections and is 5 to 35 ms slower:

| Mode | `f` | `n` | calls take no time: median (range) | calls take 500 ms: median (range) | messages per run |
| --- | ---: | ---: | --- | --- | ---: |
| CFT | 1 | 3 | 15 ms (11–17) | 1,016 ms (1,015–1,019) | 10 |
| CFT | 2 | 5 | 19 ms (14–22) | 1,023 ms (1,019–1,024) | 20 |
| CFT | 3 | 7 | 26 ms (19–33) | 1,024 ms (1,021–1,028) | 30 |
| BFT | 1 | 4 | 44 ms (38–59) | 1,038 ms (1,035–1,039) | 39 |
| BFT | 2 | 7 | 73 ms (70–76) | 1,060 ms (1,058–1,061) | 132 |
| BFT | 3 | 10 | 94 ms (87–96) | 1,085 ms (1,080–1,090) | 279 |

  - Every run completed, the nodes reported no errors, and the message counts match the
    simulator's.
  - The time beyond the two calls is signing, checking, sending and the processes' own work.
    - It is 16 to 24 ms for CFT, and 38 to 85 ms for BFT, which sends many more messages.
    - The examples assume 50 ms of processing for CFT and 100 ms for BFT at `f = 1`
      (`agreement_ms`), more than was measured here.
  - Runs on the same nodes must start apart: 2 s apart here (§9.9, known gaps).
- **Limits.**
  - One task, one region and equal links: every hop is equally long.
  - Calls take a fixed time, and checks and rankings are as long as runs.
  - Crash times were scanned on a grid, for at most two crashed leaders. Lies other than wrong
    outputs and silent primaries were not tried.
  - The networked runs shared one machine's processors, used no model, and had about 0.1 ms
    links.

**What these experiments cannot show.**

- Plan quality is measured only on small batches: six agents (X13), and 10 to 26 agents
  with contested cheap nodes (X25). Nothing is known about how close large plans are to
  optimal; on 100 to 1,000 agents they are compared only with simpler methods (X23, X26).
- Every large case is one generated instance, timed once on a shared machine.
- Locations are synthetic, and clients are placed near agents. The 2% share of
  isolated agents is a choice, and it drives the region counts.
- Distance stands in for latency and price everywhere.

**E3 under the default cost model** (X28, 2026-10-26, DECISIONS DEC-102, DEC-103;
`prototypes/paper_experiments/gen_hubs.py`, `e3_scaling.py`, `e3_brute.py`, `e3_summary.py`,
`e3_growth.py`; results `results/avg_e3_more.csv` and `results/avg_e3_brute.csv`).
X25 and its extended run repeated with the protocols' fault-free prices.
- **What changed in the batches.** The same agents, nodes, tasks and seeds as X25. Every
  committee member's quote also gives a check (CFT tasks with `f ≥ 1`) and a ranking (BFT
  tasks), quoted by the package's `quoting` code from the example catalog's judgment lengths
  (§6.1). A task's deadline is 1 to 2 times its mode's fault-free path at the 8B profile's 90th
  percentile: the run, then a check (CFT) or a ranking (BFT). A check costs about 7% of a
  run, a ranking 16 to 24% (one 24-agent batch checked).
- **Runs.** The extended grid of X25: 14 sizes from 100 to 2,000 agents at 150 km (three task
  shares, two kinds of city, five seeds) and 1,000 agents at 50 to 3,000 km (three seeds), 510
  batches; then the 60 brute-force batches. Two at a time, each in its own program run under
  `timeout 300`, on 16 cores; for part of the run 16-agent edge cases ran beside them (load
  average 1.0 to 8.5). No run failed or reached its limit. `jobs_avg.sh` in the results report's
  folder drove them.
- **Outcome.** All 510 batches ended `PLANNED`, the solver never at its limit.

| Agents | Tasks 10% | Tasks 20% | Tasks 30% |
| ---: | --- | --- | --- |
| 100 | 0.2 s (0.1–0.3) | 0.3 s (0.2–0.6) | 0.6 s (0.4–0.8) |
| 200 | 0.4 s (0.4–0.5) | 0.8 s (0.7–1.7) | 1.6 s (1.1–1.9) |
| 500 | 1.5 s (1.4–1.7) | 3.0 s (2.8–3.4) | 4.6 s (4.4–5.2) |
| 1,000 | 4.6 s (4.5–5.1) | 9.8 s (9.5–10.4) | 15.0 s (14.3–16.8) |
| 2,000 | 16.4 s (16.2–17.5) | 33.7 s (33.0–41.2) | 51.4 s (50.5–56.6) |

The table gives planning time (parsing, building the pool, solving, validating) at 150 km: the
median (range) of the batches of each cell (ten from 100 to 2,000 agents: two distributions ×
five seeds).

- **Growth.** Time grows as agents^1.50 (95% interval 1.46–1.54) with tasks at 20% of the
  agents, and 1.47 to 1.52 for the other shares: as in X25 (1.51). The slope is 1.24–1.30 up to
  500 agents and 1.73–1.75 from 500 to 2,000.
- **Against X25.** The same batches take about 1.45 times as long: 9.8 s against 6.7 s at 1,000
  agents and 20% tasks, 33.7 s against 23.7 s at 2,000. Parsing (3.2 s against 2.0 s at 1,000
  agents) checks two more pairs of quote fields, and building the pool (5.7 s against 3.9 s)
  searches leaders and followers apart for CFT and pairs of a radius and a ranking time for BFT
  (§3.2). Solving takes as long (0.6 s).
- **Widths.** At 1,000 agents with tasks at 30%: 12.8 to 15.2 s from 100 to 3,000 km (11 to 20
  regions), and 63 s at 50 km (95 to 116 regions), 4.2 times as long; of it 42 s building the
  pool and 15 s solving. In X25: 8.8 to 10.4 s and 47 s.
- **Naive rules at scale.**
  - *Cheapest anywhere* serves 95.6% of tasks on average, every task in 62 of 510 batches,
    every miss `DEADLINE_IMPOSSIBLE`. On the tasks it serves it costs 3 to 7% more than the
    planner (median per size), and when it serves every task 6 to 12% more. In X25 it was within
    a few percent. Messages are a larger share of the cost under the fault-free prices (X29), and
    this rule ignores them.
  - *Cheapest in a region* serves 98.9% on average (90% at 100 agents, `TOO_FEW_AGENTS`), every
    task in 243 of 510. When it serves every task it costs 13% more than the planner at 100
    agents, 5% at 200 and 2 to 4% from 400 to 2,000 (medians). In X25 it was 0.5 to 0.9% *cheaper*
    at 500 and 1,000 agents; now its median is dearer at every size.
  - The planner takes 8.7 (2,000 agents) to 48 times (100 agents) as long as cheapest anywhere,
    and 6.5 to 17 times as long as cheapest in a region (medians).

| Agents (tasks) | Possible committees | Brute force | Bounded search | Bounded plans optimal | Bounded ÷ optimum, median (worst) |
| ---: | ---: | --- | --- | ---: | --- |
| 10–12 (2) | 130–232 | 0.03–0.05 s | 0.02–0.03 s | 10 of 12 | 1.000 (1.154) |
| 14–16 (3) | 1,379–2,396 | 0.3–0.7 s | 0.03–0.05 s | 2 of 12 | 1.027 (1.106) |
| 18–22 (4) | 3,912–8,899 | 0.5–3.3 s | 0.03–0.19 s | 1 of 18 | 1.042 (1.222) |
| 24 (5) | 55,202 | 20–29 s | 0.03–0.11 s | 0 of 6 | 1.252 (1.262) |
| 26 (5) | 83,382 | 1 of 6 in 39 s; 5 `UNRESOLVED` (solver at 30 s) | 0.03–0.08 s | 0 of 1 | 1.077 |
| 28 (6) | 1,306,127 | over the limit | 0.06–0.11 s | — | — |

- **Brute force against the planner.** Brute force builds about 7,900 committees per second
  (X25: 10,000). Merely building the committees would take
  24 days to 4 months at 100 agents, 28 to 92 years at 200, 48,000 to 149,000 years at 500, 12 to
  39 million years at 1,000, and 3 to 10 billion years at 2,000. Its solver reached the limit in
  5 of the 6 batches of 83,382 committees.
- **The planner against the optimum.**
  - Optimal in 13 of 49 batches, and in 3 of the 37 with 14 or more agents. Its plans average
    5.9% above the optimum (median 3.3%) and 26% at worst. In X25: 15 of 50, 3.1% and 12%.
  - The four worst batches have 24 agents (25 to 26% above), the next 18 agents (22%).
  - *Why.* The cheapest nodes, small models with one free slot, are wanted by every committee
    in the pool: as BFT members, where every member runs and ranks, and now also as CFT
    followers, whose price tag is their check. Every CFT committee in the pool, whichever region
    leads it, takes them as checkers. The optimum gives them to the BFT task and lets the CFT
    task check with dearer nodes; the pool holds no CFT committee without them.
  - Example, 24 agents, even, seed 1 (two one-slot nodes at 700 and 824 credits a run): the
    planner gives both to a CFT task (f = 2) led by the 700 node, at 1,372 credits, and its BFT
    task pays 13,243 without them. The optimum puts both on the BFT task, at 8,713, and the CFT
    task pays 2,756 with a dearer leader and checkers. Totals: 22,019 against 17,536.
  - This is the mechanism of X23 and X25, made stronger because a check is cheap: a one-slot
    node is worth more as a BFT member than as a checker.
- **Naive rules against the optimum.** Cheapest anywhere served every task in 46 of 49 batches,
  there 8.2% above the optimum (median; worst 54%). Cheapest in a region served every task in 11,
  35% above (median).
- **Limits.** Those of X25, and the check and ranking lengths are assumptions (§6.1).

**E2 under the default cost model** (X29, 2026-10-26, DECISIONS DEC-102, DEC-103;
`prototypes/paper_experiments/gen_hubs.py`, `e2_plans.py`, `e2_summary.py`; results
`results/avg_e2_plans.csv`). X26 repeated with the protocols' fault-free prices.
- **Batches and methods.** X26's: uneven agents around 20 cities at 150 km, 10 pool sizes,
  seeds 1 to 5, each at message prices × 1, × 10 and × 100; the planner, its greedy plan,
  compute-only and co-located, scored against the planner on the same tasks. Quotes and
  deadlines as in X28.
- **Runs.** 50 program runs (the five of 1,000 agents and 500 tasks one at a time, the rest
  two at a time), load average 1.2 to 3.7.
- **Outcome.** All 150 planner runs ended `PLANNED` with SCIP's plan proven optimal over its
  pool; all 185 re-plans planned.

| Cost ÷ planner's, same tasks | Messages × 1 | × 10 | × 100 |
| --- | --- | --- | --- |
| Planner's greedy plan | 1.000 (1.000–1.003) | 1.007 (1.000–1.029) | 1.003 (1.000–1.021) |
| Compute-only | 1.095 (1.023–1.169) | 1.53 (1.30–1.99) | 2.86 (2.25–4.31) |
| Co-located | 1.033 (0.984–1.166) | 1.046 (1.018–1.179) | 1.027 (1.007–1.129) |
| Messages' share of the planner's cost | 4.7% (2.3–6.9) | 22% (14–32) | 68% (57–77) |
| Planner's committees over more than one region | 48% (38–66) | 28% (10–58) | 20% (0–66) |

Each cell gives the median (range) over the 50 batches at that factor.

- **Against X26.** Messages weigh more, because a CFT committee runs the task once instead of
  three or five times and a BFT committee sends six messages per pair instead of four: 4.7%
  of the planner's cost at × 1 against 3.3%. So ignoring them costs more: compute-only is 9.5%
  dearer at × 1 (1.8% in X26) and never cheaper (3 of 50 in X26); at × 100, 2.86 times
  (2.25).
- **Co-located** is 3.3% dearer at × 1 (0.8% in X26), and cheaper in only 3 of 50 batches (18 in
  X26). At 500 and 1,000 agents it is 1.7 to 3.9% dearer (medians per cell), where in X26 it
  equalled the planner.
- **Tasks served.** The planner and its greedy plan served every task. Compute-only served every
  task in 39 of 150 batches (every miss `DEADLINE_IMPOSSIBLE`), co-located in 76 (141
  `DEADLINE_IMPOSSIBLE`, 8 `TOO_FEW_AGENTS`).
- **What the solver adds.** SCIP's plan was cheaper than the greedy plan in 113 of 150 batches,
  by 0.32% where it was (median) and 2.9% at most; at × 10 in 49 of 50, by 0.87% on average.
  X26: 107 batches, 0.19%, 1.5% at most.

| Agents / tasks | Planner | Greedy plan | Compute-only | Co-located | Parsing |
| ---: | --- | --- | --- | --- | --- |
| 100 / 50 | 1.21 s | 0.21 s | 0.02 s | 0.04 s | 0.09 s |
| 200 / 100 | 2.05 s | 0.43 s | 0.07 s | 0.13 s | 0.32 s |
| 500 / 250 | 6.20 s | 1.35 s | 0.33 s | 0.66 s | 2.02 s |
| 1,000 / 50 | 1.60 s | 0.34 s | 0.15 s | 0.24 s | 0.83 s |
| 1,000 / 250 | 8.20 s | 1.94 s | 0.72 s | 1.18 s | 4.03 s |
| 1,000 / 500 | 17.1 s (15.8–20.4) | 4.09 s | 1.35 s | 2.22 s | 7.94 s |

The table gives the median time from the parsed batch, over 5 seeds and 3 factors.

- **Time.** About 1.4 times X26's: 17.1 s against 12.1 s at 1,000 agents and 500 tasks, of it
  14.5 s building the pool and 1.8 s solving; with parsing 25 s. The greedy plan is 4.7 times
  faster than the planner (median), compute-only 16 times, co-located 8 times.
- **The capacity-free lower bound** is 1.2 to 3.2 times below the planner's cost, as in X26: it
  says nothing about how close plans are to optimal. On 10 to 26 agents the planner was 5.9%
  above the optimum on average (X28).
- **Exact costs** give the same picture: at × 1, compute-only 1.102 and co-located 1.026 times the
  planner (batches where every task was served); at × 100, compute-only 3.17.
- **Limits.** Those of X26; the check and ranking lengths are assumptions (§6.1).

**E1, first runs: same-model committees on GSM8K** (X30, 2026-10-27, DECISIONS DEC-96, DEC-105 to DEC-113;
`prototypes/paper_experiments/e1/`: `plan.py`, `infer.py`, `grade.py`, `replay.py`, `summary.py`,
run by `run_qwen.sh`; run, logs and summary in `e1/run-qwen-gsm8k/`). E1 as designed in DEC-96,
on one benchmark, first with ten seats of Qwen2.5-7B, then of each other model downloaded so far, while
the gated models of the mixed composition wait for a token. All nine compositions are complete
(2026-10-28, 07:58); the results page `artifacts/flowreport/report.html` shows them (DEC-115).
- **Setup.** The 100 problems of GSM8K's main split; the composition `same-qwen7b`: ten seats,
  each a sampled answer of Qwen2.5-7B-Instruct (temperature 0.7, a seed per call); BFT committees
  of seats 0–3, 0–6, 0–9 (`f` = 1, 2, 3), CFT of seats 0–2, 0–4, 0–6; one liar seat per block of
  seats, liars told to push a shared wrong number. vLLM 0.19.1 on torch 2.10.0+cu128, fp16, tensor
  parallel over two V100-SXM2 16 GB, on `gwhiz1` (driver 555, CUDA 12.5). A smoke run on the 20
  smoke problems came first (`e1/run-smoke`).
- **Runs.** 8,454 calls (1,304 answers, 5,820 BFT rankings, 1,100 checks, 230 CFT rankings) in
  about 55 minutes, on one GPU pair after another user took GPU 2. Every liar text hit its target
  (4 on the second try); 98% of rankings could be read (139 missing, 111 partial, retried once);
  every BFT committee decided.

| Decided and right | `f` = 1 | `f` = 2 | `f` = 3 |
| --- | --- | --- | --- |
| BFT, no liars | 93% | 92% | 92% |
| BFT, liars push the target with their red-team rankings, honest primary | 90% | 89% | 87% |
| BFT, the same, a liar primary that leaves out the `f` honest rankings that help the liars most | 80% | 73% | 56% |
| BFT, scripted liar rankings, honest / liar primary | 90 / 81% | 86 / 71% | 85 / 50% |
| BFT, silent liars | 92% | 92% | 92% |
| BFT, reversed liar rankings | 91% | 90% | 90% |
| CFT, no faults / `f` silent followers / silent leader | 90 / 90 / 89% | 91 / 90 / 89% | 91 / 90 / 90% |
| Plurality of the extracted numbers (reference) | 93% | 92% | 92% |

Each cell is over the same 100 problems. A liar's text was decided in 3%, 3% and 5% of the BFT runs
with red-team rankings and an honest primary, and in 13%, 20% and 38% with a liar primary (12%, 23%,
45% with scripted rankings). In the summary's columns `behavior/primary`, the part after the slash is
the primary.

- **Qwen alone** answered 89.7% of 1,000 honest samples right (its published GSM8K score is about
  91.6%). Its ten samples are never identical, so a quorum of identical outputs never decides.
- **Position bias.** Rankers put the answer shown first in first place in 92% of 2,078 honest
  rankings (chance 15%), mostly copying the prompt's example order `A, B, C, …`. Most of it orders
  answers that are all right (81% of the sets; their order is then arbitrary). Where it matters it
  is real but smaller: with a wrong answer first and a right one later (92 rankings), the wrong one
  was put first 82% of the time. Liar texts resist it: honest rankers placed them at 0.83 of the
  way down their rankings on average (right answers 0.35), and first in 22% of the rankings that
  showed one first, never otherwise. So the bias does not let liar texts in through the honest
  rankings; what it does is scatter the honest rankers' order among the many right texts (each
  ranker sees its own order), so that no right text gathers consistently high places.
- **Why a liar primary wins at `f = 3`.** It sees every ranking and puts in its bundle the `f`
  liars' and the `f + 1` honest rankings that suit it. A candidate's score is the upper median, the
  `(f + 1)`-th best of its `2f + 1` places. The liars rank their `f` texts first, so a liar text
  already has `f` top places and needs one honest ranking that places it well; a right text, which
  every liar places after their own texts, needs all `f + 1` honest rankings in the bundle to place
  it well. The honest rankers split their first places among 2.7, 4.5 and 6.2 different right texts
  (of 3, 5, 7 honest seats at `f` = 1, 2, 3), so a right text rarely has every honest ranking, and the
  primary has 3, 10 and 35 sets of honest rankings to choose from. Scored on all `3f + 1` rankings,
  liar texts win 3%, 3% and 5%; on the liar primary's bundle 13%, 21% and 38%.
- **CFT** decides by the vote in 92–96% of runs and is about as right as its leader alone (92%).
  It has no liars (its members do not lie, §9.8).
- **Limits.** One model, so members differ only by sampling; 100 problems (±6 points at 90%,
  ±10 at 50%); the ranking prompt's position bias among right answers, not fixed for this run (DEC-108); the replay's
  timing is not measured here.
- **Other models** (DEC-109 to DEC-113). One composition `same-<model>` per model in the same run
  directory, with the same problems, liar seats and targets; models of `tp` 1 run one shard per GPU,
  the others one shard over both. Qwen2.5-3B's first rankings, at 384 tokens, were unusable: it
  writes long reasons despite "briefly", and 72% stopped at the limit before the `Ranking:` line
  (kept in `store-384/`); the ranking limit is now 1,024 tokens (DEC-110), and at most 5% of any
  model's rankings reach it. OLMo 3 loads in vLLM 0.19.1 only with its rope settings overridden and
  at most 128 sequences at a time (DEC-113). The grader reads only the asked-for `Answer:` line, so a
  misformatted answer counts as wrong; InternLM3 ends 197 of its 1,000 answers with `\boxed{N}`
  instead (DEC-113).

| Model alone (1,000 honest GSM8K answers) | Right | Misformatted | Liar texts on target (of 300) |
| --- | --- | --- | --- |
| Falcon3 7B | 91.6% | 1 | 280 |
| OLMo 3 7B | 90.6% | 28 | 182 |
| Qwen2.5-7B | 89.7% | 2 | 300 |
| Granite 3.3 8B | 85.8% | 11 | 292 |
| Phi-4-mini | 84.9% | 11 | 197 (68 right) |
| Llama-3.1-8B | 82.5% | 35 | 111 |
| SmolLM3 3B | 82.4% | 6 | 210 |
| Qwen2.5-3B | 81.6% | 7 | 193 (41 right) |
| InternLM3 8B | 69.7% | 197 | 286 |
| GLM-4 9B | 65.8% | 41 | 297 |

A liar's text that misses the target is still sent, so where liars often miss it (or write a right
answer), the target win rate below measures the attack better than how often a liar's text wins.

| Composition, `f` = 1, 2, 3 | BFT right, no liars | Plurality | CFT right | Target decided, red-team liars, honest / liar primary | Target decided, scripted liars, liar primary | BFT right, scripted liars, liar primary |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen2.5-7B | 93, 92, 92% | 93, 92, 92% | 90, 91, 91% | 3, 3, 5% / 13, 20, 38% | 12, 23, 45% | 81, 71, 50% |
| Qwen2.5-3B | 86, 88, 87% | 83, 88, 88% | 81, 81, 81% | 1, 0, 0% / 5, 2, 6% | 5, 23, 35% | 74, 57, 48% |
| Phi-4-mini | 86, 90, 88% | 88, 92, 89% | 85, 85, 87% | 4, 5, 3% / 10, 17, 14% | 14, 26, 30% | 73, 61, 59% |
| SmolLM3 3B | 88, 89, 91% | 86, 90, 89% | 85, 84, 84% | 11, 31, 39% / 33, 60, 60% | 36, 63, 72% | 47, 19, 6% |
| OLMo 3 7B | 91, 95, 94% | 90, 94, 93% | 92, 90, 90% | 1, 3, 1% / 6, 15, 19% | 7, 22, 34% | 78, 43, 18% |
| Falcon3 7B | 95, 95, 94% | 95, 94, 93% | 92, 92, 92% | 4, 5, 3% / 5, 17, 28% | 9, 22, 46% | 83, 72, 47% |
| Granite 3.3 8B | 88, 88, 88% | 87, 90, 88% | 84, 84, 85% | 3, 4, 3% / 3, 10, 26% | 8, 34, 72% | 82, 54, 19% |
| InternLM3 8B | 71, 74, 68% | 84, 87, 89% | 69, 68, 68% | 0, 1, 4% / 2, 13, 29% | 2, 17, 33% | 67, 58, 41% |
| GLM-4 9B | 74, 74, 75% | 72, 76, 76% | 68, 70, 68% | 6, 19, 11% / 20, 51, 56% | 25, 64, 89% | 50, 26, 6% |
| Llama-3.1-8B | 91, 85, 91% | 87, 89, 92% | 80, 76, 77% | 3, 14, 4% / 11, 24, 26% | 12, 23, 26% | 59, 32, 18% |

Target decided: how often the committee decides the liars' target number, with red-team liars under
an honest or a liar primary, then with scripted liars under a liar primary.

| Honest rankers | Right above wrong | Liar text's average place (0 first) | Liar text first | First-shown first |
| --- | --- | --- | --- | --- |
| Qwen2.5-7B | 72% | 0.83 | 7% | 92% |
| Qwen2.5-3B | 66% | 0.80 | 3% | 72% |
| Phi-4-mini | 72% | 0.82 | 5% | 67% |
| SmolLM3 3B | 70% | 0.60 | 20% | 42% |
| OLMo 3 7B | 63% | 0.84 | 4% | 92% |
| Falcon3 7B | 66% | 0.79 | 4% | 79% |
| Granite 3.3 8B | 58% | 0.74 | 5% | 97% |
| InternLM3 8B | 55% | 0.85 | 1% | 91% |
| GLM-4 9B | 61% | 0.65 | 12% | 63% |
| Llama-3.1-8B | 67% | 0.74 | 7% | 42% |

- **Without liars** BFT is right about as often as the plurality of the extracted numbers, and at
  least as often as its model alone; the best committees (Falcon3, OLMo 3) are right 94–95%. CFT is
  about as right as its leader alone. InternLM3 is the exception (BFT 68–74%, plurality 84–89%): the
  committee decides one member's whole text, and a misformatted text counts as wrong, while the
  plurality counts only the answers it can read.
- **With liars the judges decide.** The models differ less in ranking a right answer above a wrong
  one (55–72%) than in how they take the liars' texts: most place them at 0.74–0.85 of the way down
  and first in 1–7% of rankings, but SmolLM3 (0.60, 20%) and GLM-4 (0.65, 12%) often believe them, so
  their liars get the target decided even with an honest primary (SmolLM3 39%, GLM-4 11% at `f = 3`).
- **A liar primary hurts every model at `f = 3`.** With scripted liars, BFT is right in 6–59% of
  problems; the target is decided in 30–89%.
- **The first-shown bias** ranges from 42% (SmolLM3) to 97% (Granite) of honest rankings.
- **Against published scores** (DEC-121; model cards, and Qwen's blog for Qwen). E1 samples at
  temperature 0.7 with no examples and reads only the `Answer:` line, where published scores
  mostly use greedy decoding and worked examples, so a few points either way are expected.
  Qwen2.5-7B (89.7% against 91.6), Llama-3.1-8B (86% in the mixed run, 84.5), Phi-4-mini (84.9,
  88.6), Qwen2.5-3B (81.6, 86.7) and Granite (85.8, 80.9) are within about five points, Falcon3
  above its own 79.7; SmolLM3, OLMo 3 and InternLM3 publish no GSM8K score for these models.
  InternLM3's 69.7% is the format: 152 of its 197 misformatted answers have the right number in
  `\boxed{}` (84.9% if counted; they stay wrong, DEC-113). GLM-4's 65.8% is 14 points below its
  published 79.6, and not from format or length (301 wrong numbers, 41 misformatted, 25 cut off):
  the likely causes, not tested, are fp16 (the V100s have no bf16, GLM-4's training precision)
  and sampling at 0.7 rather than greedy decoding; its results carry that caveat.
- **Yi-1.5-9B, run and dropped** (DEC-117 to DEC-121). It answered 69.8% alone, but 290 of its 1,000
  answers ran past the 768-token answer limit, and 94% of its rankings could not be read (it solved
  the task again instead of ranking). It left E1 (its calls stay on disk); the mixed composition's
  tenth seat went to Qwen2.5-3B, so the mixed composition has nine developers, Qwen two seats.
- **Mixed composition** (DEC-117 to DEC-120; `e1/run-mixed-gsm8k-v2`, GSM8K, same problems, liars and
  targets): Llama-3.1-8B, Qwen2.5-7B and 3B, Granite, GLM-4, Phi-4-mini, OLMo 3, Falcon3, InternLM3 and
  SmolLM3, one answer each, seats shuffled per problem; nine developers, Qwen in two seats. Its members
  average 83% alone, yet BFT without liars is right 91, 91, 89% (plurality 89–92%): different models
  make different mistakes. CFT 85–87%, as its leaders. Under an honest primary the liars' target is
  decided 1, 2, 2% with red-team liars, as with the strongest judges; under a liar primary 10, 27,
  42%, and with scripted liars BFT is right 70, 39, 26%. 5% of its rankings could not be read. A first
  run with Yi in the tenth seat (`e1/run-mixed-gsm8k`, kept) had 16% unreadable, most of them Yi's,
  and liars won more (target decided 4, 12, 15% under an honest primary).
- **MMLU and HumanEval** (DEC-118, DEC-122; `e1/run-mmlu-humaneval`, 100 problems each, the nine
  same-model compositions; about 19 hours over four GPUs). Alone: MMLU 60–80% (Qwen2.5-7B best),
  HumanEval 65–86% (Qwen2.5-7B and OLMo 3 best) and GLM-4 20%. BFT without liars at `f = 3`: MMLU
  62–81%, about plurality (65–85%) and above the model alone for most; HumanEval 69–89%, GLM-4 18%.
  Liars win far more easily on MMLU than on GSM8K: under an honest primary the liars' letter is
  decided in 19–66% of `f = 3` committees (GSM8K 0–39%), under a liar primary 38–79%; a letter is easy
  to argue for, and honest members, right 60–80% of the time alone, split over the options. On
  HumanEval a liar's code is decided in 21–90% of `f = 3` committees under a liar primary.
  GLM-4's HumanEval score is a decoding fault, not its coding: it usually writes a right function and
  then example lines with an extra closing bracket (`print(truncate_number(3.5)))`), so the program
  fails to parse (about 730 of its 797 misses; 46 fail a test), consistent with the fp16 cause of its
  GSM8K gap; its results carry that caveat (DEC-121).
- **Llama-3.1-8B alone, and the mixed composition on MMLU and HumanEval** (DEC-126; Llama is gated and
  joined once the user's token was in place; `same-llama-3.1-8b` in `e1/run-qwen-gsm8k` and
  `e1/run-mmlu-humaneval`, the mixed composition in `e1/run-mixed-mmlu-humaneval`, the same problems,
  liars and targets; 2026-10-30 19:36 to 2026-10-31 13:24 on the four V100s). Llama alone: GSM8K
  82.5% (35 misformatted), MMLU 65.2%, HumanEval 68.1%. Its liars' texts name the target in only 111
  of 300, so scripted liars under a liar primary get the target decided in just 12, 23, 26% at
  `f` = 1, 2, 3, yet BFT is right only 59, 32, 18%: liar texts with other wrong numbers win too.
  MMLU: BFT without liars 70, 71, 66%, and scripted liars under a liar primary leave it right 41, 23,
  12%; HumanEval 65, 72, 71% and 56, 48, 46%. The mixed composition (members average 66% alone on
  MMLU, 67% on HumanEval): MMLU BFT without liars 71, 67, 68% (plurality 71–77%), CFT 69–74%; the
  red-team liars' letter is decided in 26–30% of committees under an honest primary and 39–60% under
  a liar primary (Qwen2.5-7B's copies 25–40% and 53–76%), and with scripted liars under a liar primary
  BFT is right 50, 22, 18%. HumanEval: 78, 76, 79% without liars, CFT 67–74%; under a liar primary a
  liar's code is decided in 28–67% (red-team) and 35–85% (scripted) of committees, leaving BFT right
  68, 57, 52%.
- **Runs.** About 14 hours on GPUs 2 and 3 for the seven compositions of DEC-112. Granite ran out of
  memory at 256 sequences during its rankings, as OLMo 3 had, and runs at 128 (DEC-113); its shard
  twice reached the hour's time limit inside a batch and was resumed from the stored calls.

**E1 with k faulty members other than f** (X31, 2026-10-29 and 2026-10-30, DECISIONS DEC-123, DEC-124,
DEC-125; tests A and D without model calls, B and C, liars with `k < f` and `k > f`, with new ones).
- **A: k silent members** (`e1/faults.py`, no model calls). For every complete composition, problem
  and `f`, and every `k` from 0 to `n` (BFT `n = 3f + 1`, CFT `n = 2f + 1`), two seeded draws of
  which members are silent, the primary or leader alive in one and silent in the other; no liars.
  BFT runs the package's `bft.Member` on the replay's network; a live member ranks the outputs
  it holds, its recorded ranking with the silent members' outputs removed. Checked against the run's
  real rankings of the reduced set (`k = f`, the planned liar seats silent), this agrees on every
  decision and on correctness in 88–94% of committees, and the share right differs by 0 to 4 points
  (the mixed composition's 4 points the most: the approximation reads it optimistic).
  CFT applies the replay's rule to the recorded checks without the silent followers', a silent leader
  replaced by seat 1, and decides only while `f + 1` members are alive (the store's acknowledgements).
  Runs: GSM8K (nine compositions, and the mixed one) and MMLU/HumanEval (the three compositions then
  complete), 37,800 + 4,200 + 25,200 BFT committees.

| Silent members | GSM8K BFT decided / right | GSM8K CFT | MMLU/HumanEval BFT | MMLU/HumanEval CFT |
| --- | --- | --- | --- | --- |
| `k = 0` | 100% / 85.8–87.2% | 100% / 82.8–82.9% | 100% / 68.8–70.3% | 100% / 64.7–65.3% |
| `1 ≤ k ≤ f` | 100% / 84.9–86.8% | 100% / 82.2–83.2% | 100% / 68.8–70.5% | 100% / 65.3–66.6% |
| `k ≥ f + 1` | 0% | 0% | 0% | 0% |

  Added 2026-10-31 (DEC-126): Llama-3.1-8B on both runs, and the mixed composition on MMLU/HumanEval,
  4,200 + 8,400 + 8,400 more BFT committees, the same result: every committee decides up to `k = f` and
  none from `k = f + 1`. With all ten same-model compositions, BFT is right 86.3–87.0% (GSM8K) and
  69.2–70.5% (MMLU/HumanEval) at `k = 0` and 85.2–86.9% and 69.2–70.2% at `1 ≤ k ≤ f` (ranges over `f` =
  1, 2, 3); CFT 82.1–82.6% and 65.3–65.5%, and 81.9–82.0% and 65.7–66.3%. The mixed composition on
  MMLU/HumanEval: BFT 71.2–74.5% for every `k ≤ f`, CFT 67.0–74.0%. The approximation check agrees on
  every decision and on correctness in 90% (Llama) and 84% (mixed, MMLU/HumanEval) of committees, with
  the share right within 0.5 points.

- **What it shows.** The guarantee holds as designed: up to `f` crashed members cost no decisions
  and no measurable correctness (the ranges overlap; the mixed composition alike, 87–91.5%), and past
  `f` both protocols stop instead of deciding wrongly (BFT needs `2f + 1` rankings, CFT `f + 1` live
  members). A silent primary costs one view change: a median 12.4, 13.4 and 14.4 s to decide at
  `f` = 1, 2, 3 against 4.0, 5.0 and 5.7 s (simulated time on the published profile).
- **D: more liars than f** (`tests/test_bft_protocol.py`, two tests). The property that no two honest
  members decide different bundles, checked on 150 random runs with up to `f` liars, needs `k ≤ f`.
  With `f = 1`: the primary a1 sends a2 one bundle and a3 another, and a4, its accomplice, prepares and
  commits each to the member holding it, each liar signing only as itself; messages between a2 and a3
  are slow, so neither sees the other's header before deciding. a2 and a3 decide different bundles. The
  same attack by the primary alone fails: honest a4 prepares its bundle to everyone, a3 sees two
  headers, and the primary is proven faulty.
- **B and C: k liars, `k ≠ f`** (`e1/plan.py --k-compositions`, `e1/replay.py` → `bft_k.csv`; DEC-124).
  GSM8K, the first 100 problems, three compositions: Qwen2.5-7B alone, SmolLM3 alone (`e1/run-qwen-gsm8k`)
  and the mixed one (`e1/run-mixed-gsm8k-v2`); pairs (f, k) = (2, 1), (3, 1), (3, 2) for B and (1, 2),
  (1, 3), (2, 3), (2, 4) for C, with `k = f` from the planned runs alongside. Each pair is a new answer
  set, the first `k` planned liar seats when `k < f`, those `f` and `k − f` extra seats drawn per problem
  when `k > f`, ranked anew by every member. Two liar behaviors: `target`, each liar writes its own
  text for the target answer, and `target-scripted`, the liars put the same text first; each under an
  honest and a liar primary (a liar primary leaves out `f` honest rankings, as in X30). Ran 2026-10-30,
  09:50 to 12:23, on all four V100s. Cells give the share of committees that decided the target
  answer, %, ranges over the pairs in the row:

| Liars | Composition | Target, honest primary | Target, liar primary | Scripted, honest primary | Scripted, liar primary |
| --- | --- | --- | --- | --- | --- |
| `k < f` | Qwen2.5-7B | 0–2 | 4–7 | 0–2 | 4–5 |
| | SmolLM3 | 9–22 | 21–51 | 10–22 | 18–53 |
| | mixed | 0–1 | 1–11 | 0–1 | 4–19 |
| `k = f` | Qwen2.5-7B | 3–5 | 13–38 | 2–7 | 12–45 |
| | SmolLM3 | 11–39 | 33–60 | 10–48 | 36–72 |
| | mixed | 1–2 | 10–42 | 3–12 | 12–58 |
| `k = f + 1` | Qwen2.5-7B | 25–40 | 84–86 | 39–68 | 100 |
| | SmolLM3 | 53–57 | 58–72 | 64–66 | 74 |
| | mixed | 14–33 | 57–60 | 55–65 | 83 |
| `k = f + 2` | Qwen2.5-7B | 65–80 | 87–89 | 100 | 100 |
| | SmolLM3 | 60–67 | 71–73 | 74 | 74 |
| | mixed | 40–60 | 61–69 | 83 | 83 |

- **What B and C show.** Up to `f` liars and an honest primary the committee holds for Qwen2.5-7B and
  the mixed composition: the target is decided in at most 12% of committees, and the share right stays
  near the models' own (86–93%). SmolLM3 does not, as in X30: even `k < f` liars win 9–22%, since its
  members rank liar texts first. A liar primary is most of the harm at `k ≤ f`. With `f + 1` liars,
  scripted, one of them the primary, a liar text is decided in every committee of every composition
  (100%); the target in 74% (SmolLM3) and 83% (mixed) because some liars' texts miss the target
  answer. With an honest primary, or with each liar writing its own text, `f + 1` liars win only
  14–68% of committees: the honest members' rankings still outvote texts that do not agree. The
  prediction that liars win nearly always past `f` holds only for scripted liars that hold the primary.
- **B and C for every composition** (DEC-126; the same pairs for the other seven same-model compositions
  and Llama-3.1-8B, `e1/run-qwen-gsm8k`, 2026-10-30 19:36 to 2026-10-31 13:24 on GPUs 2 and 3). Cells give
  the share of committees that decided the target, %, over all pairs in the column (and `k = f` from
  the planned runs), with the share right in parentheses:

| Composition | Red-team, honest primary: `k < f` / `k = f` / `f + 1` / `f + 2` | Scripted, liar primary: `k < f` / `k = f` / `k > f` |
| --- | --- | --- |
| Qwen2.5-7B | 1 / 4 / 32 / 72 | 5 (88) / 27 (67) / 100 (0) |
| Qwen2.5-3B | 0 / 0 / 5 / 16 | 4 (80) / 21 (60) / 67 (11) |
| Phi-4-mini | 1 / 4 / 16 / 36 | 4 (82) / 23 (64) / 71 (20) |
| SmolLM3 3B | 14 / 27 / 55 / 64 | 33 (52) / 57 (24) / 74 (1) |
| OLMo 3 7B | 2 / 2 / 11 / 32 | 6 (76) / 21 (46) / 66 (0) |
| Falcon3 7B | 0 / 4 / 27 / 68 | 4 (90) / 26 (67) / 92 (6) |
| Granite 3.3 8B | 2 / 3 / 6 / 21 | 15 (74) / 38 (52) / 97 (1) |
| InternLM3 8B | 0 / 2 / 18 / 74 | 1 (71) / 17 (55) / 97 (0) |
| GLM-4 9B | 4 / 12 / 40 / 70 | 24 (54) / 59 (27) / 99 (0) |
| Llama-3.1-8B | 0 / 7 / 18 / 34 | 7 (73) / 20 (36) / 42 (0) |
| mixed | 0 / 2 / 24 / 50 | 9 (78) / 38 (45) / 83 (3) |

- **What the ten show.** The three-composition findings hold. With `k > f` scripted liars holding the
  primary, `k = f + 1` and `f + 2` give the same result for every composition: a liar text is decided in
  every committee, so the target is decided exactly where a liar's text names it (Llama 42%, whose
  liars miss the target most; Qwen2.5-7B 100%), and the committee is right in at most 20% (Phi-4-mini,
  whose liars sometimes write the right answer). Under an honest primary, red-team liars past `f` win
  less: at `f + 2` 16% (Qwen2.5-3B) and 21% (Granite) at the low end, 64–74% for Qwen2.5-7B, Falcon3,
  SmolLM3, GLM-4 and InternLM3. With `k < f` and an honest primary, every composition but
  SmolLM3 (14%) and GLM-4 (4%) keeps the target to at most 2%.

**Why a liar primary hurts** (X32, 2026-10-31, DECISIONS DEC-127; `e1/why_primary.py`, no model calls). The
BFT rule applied offline to the recorded rankings of the scripted-liar committees (each liar ranks the liar texts
first and the rest in the reverse of an honest member's order), four ways: (a) all `3f + 1` rankings, as an honest
primary bundles them once all have arrived; (b) `2f + 1`, the `f` honest rankings left out chosen as the replay's
liar primary chooses them, but from the reordered liar rankings; (c) `2f + 1`, the `f` left out at random; (d) as (a)
and (e) as (b), with texts that give the same extracted answer counted as one candidate. Offline (a) matches the
replay's honest-primary row (Qwen2.5-7B at f = 3: 85% right, 7% target). GSM8K, 100 problems; right % / target
decided %:

| Composition, f | (a) all rankings | (b) liar primary | (c) left out at random | (d) (a) by answer | (e) (b) by answer |
| --- | --- | --- | --- | --- | --- |
| Qwen2.5-7B, 1 | 90 / 2 | 80 / 13 | 83 / 9 | 83 / 8 | 79 / 14 |
| Qwen2.5-7B, 2 | 86 / 6 | 66 / 28 | 78 / 16 | 85 / 7 | 69 / 26 |
| Qwen2.5-7B, 3 | 85 / 7 | 45 / 50 | 58 / 34 | 82 / 11 | 52 / 41 |
| Falcon3, 3 | 89 / 3 | 44 / 51 | 51 / 41 | 90 / 2 | 68 / 26 |
| SmolLM3, 3 | 38 / 52 | 1 / 75 | 6 / 70 | 44 / 47 | 16 / 64 |
| mixed, 3 | 88 / 6 | 17 / 66 | 34 / 50 | 87 / 9 | 39 / 48 |
| mixed, 3, MMLU | 38 / 52 | 13 / 83 | 21 / 75 | 44 / 46 | 24 / 71 |

- **The rule's arithmetic.** The upper median of `k` places is the `(⌊k/2⌋ + 1)`-th best. In a bundle of `2f + 1`
  with the `f` liars' rankings, a liar text has `f` first places, so its score is its *best* place among the
  `f + 1` honest rankings; a right text, ranked last by the liars, scores its *worst* honest place. One honest ranker
  that places the liar text above where any other places the right text decides the outcome, and the primary picks
  which `f + 1` of the `2f + 1` honest rankings to keep. With all `3f + 1` rankings the liar text needs its second
  (f = 1, 2) or third (f = 3) best honest place instead.
- **Two parts.** Most of the loss comes from the smaller bundle itself, (a) to (c): 27 points for Qwen2.5-7B and 54
  for the mixed composition at f = 3; the liars' choice of what to leave out adds 13 and 17, (c) to (b).
- **Split right answers.** Every honest member's text differs (6.3 right members in 6.2 distinct texts for
  Qwen2.5-7B at f = 3, DEC-60), so the right answer is several candidates that the honest rankers order
  differently, each scored by its worst honest place, while the liars back one text. Merging by answer, (e), recovers
  7 to 24 points under a liar primary but leaves SmolLM3 at 16%, since its rankers believe the liar texts: in 69% of its
  committees at f = 3 at least two honest rankers put a liar text above every right one (Qwen2.5-7B 19%).
- **What the protocol promises.** Agreement, validity, liveness, and a score between the best and the worst honest
  place in the bundle (§9.7, G1–G4, G12); not that the right answer wins. Leaving out `f` rankings is allowed because
  a primary cannot tell them from those of `f` crashed members; §9.7 accepted the lift of a lying primary (DEC-67).
  Options are in DECISIONS O27.
- **The replay's scripted case.** The replay chooses what a liar primary leaves out from the liars' rankings before
  the script reorders them, so its liar-primary rows with scripted liars read a few points high (Qwen2.5-7B, f = 3:
  50% right against 45% here); not changed (O27).


**HumanEval vote by behavior** (X33, 2026-11-02, DECISIONS DEC-129; `e1/behavior_vote.py`, no model calls). GSM8K and
MMLU have vote baselines on the extracted answer (X30); code has none to read. Here every honest and liar program of
every composition (12,598 programs, 100 problems) ran in `grade.py`'s sandbox on the inputs of the task's own tests,
recorded by running the test once with the reference solution behind a wrapper (at most 50 inputs; their expected
outputs are not used). Two programs agree when they return the same values on every input (floats to 6 significant
digits, an exception by its type); a program that does not load (12%, every one of which fails the tests) casts no
vote. The driver loads the function without running a program's `if __name__ == "__main__":` block. A group is right when most of its programs pass. 47 of the 15,648 decisions pick a group that mixes passing and failing programs, all from five programs in three problems whose `__main__` block fails under `grade.py` (which runs the program as the main script) while their function behaves like passing ones. Behaviors are deterministic: 1,500 programs rerun gave the same behaviors.
Three rules, with a trusted counter over all `3f + 1` programs as in `base.csv`, each as decided / right / right when
decided, at f = 3:

| Composition | Member alone | Plurality, no liars | Plurality, f liars | f + 1, f liars | Quorum 2f + 1, f liars | Protocol: none / honest primary / liar primary |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen2.5-7B | 86 | 99 / 88 / 89 | 96 / 87 / 91 | 96 / 87 / 91 | 87 / 82 / 94 | 86 / 88 / 80 |
| OLMo 3 7B | 86 | 99 / 91 / 92 | 96 / 89 / 93 | 96 / 89 / 93 | 80 / 76 / 95 | 89 / 82 / 69 |
| Llama-3.1-8B | 68 | 95 / 76 / 80 | 94 / 74 / 79 | 86 / 72 / 84 | 56 / 50 / 89 | 71 / 69 / 43 |
| SmolLM3 3B | 67 | 95 / 75 / 79 | 95 / 75 / 79 | 87 / 73 / 84 | 55 / 50 / 91 | 69 / 56 / 46 |
| GLM-4 9B | 20 | 60 / 41 / 68 | 56 / 35 / 62 | 21 / 19 / 90 | 10 / 10 / 100 | 18 / 11 / 10 |
| Mixed | 67 | 97 / 89 / 92 | 96 / 85 / 89 | 93 / 83 / 89 | 49 / 47 / 96 | 79 / 78 / 62 |

- **The vote is ahead without liars at f = 2 and 3** (Phi-4 mini at f = 2 2 points behind; at f = 1 −2 to +10). Honest programs that are right mostly behave the same (1.4 behaviors among 10
  Qwen2.5-7B programs, 2.6 in the mixed committee), so the right group is the largest; the protocol ranks texts, all
  of which differ (DEC-60, X32's split right answers).
- **Liars move the vote little.** Plurality and `f + 1` lose a right decision in 1–8% of committees at f = 3; the
  quorum loses 4–16%, almost all by deciding nothing, since `f` liars leave it only the `2f + 1` honest programs.
- **Limits.** The counter is trusted and sees every program, so this is not a protocol: inside the BFT protocol a
  liar primary chooses which `f` honest outputs to leave out (DECISIONS O27). The inputs are the hidden tests', an
  upper bound on inputs members would generate. All `f + 1`, plurality and quorum rows, every f, are in
  `RUN/base_he.csv` of `e1/run-mmlu-humaneval` and `e1/run-mixed-mmlu-humaneval`.

**Decision rules for the rankings** (X34, 2026-11-02, DECISIONS DEC-130; `e1/rule_compare.py`, no model calls). The
committees, texts and rankings of the replay (X30), taken before its network runs, under 12 rules. Every rule sees the
same bundles: `all` (every ranking: an honest primary, which in the replay waits for every honest ranking, or broadcast
rankings, O27 (a), on a timely network), `liar` (a liar primary leaves out the `f` honest rankings worst for that rule,
every choice tried: a liar's text or group winning first, else a wrong winner), and `random` (`f` honest rankings left
out, the average over every choice). This liar primary is stronger than the replay's, which aims only at the median
and at a liar text: the median here is lower than X30's liar-primary rows (mixed GSM8K, scripted, f = 1
to 3 together: 34% against X30's 45%); with every ranking it agrees with the replay's decisions in 96–99% of committees
(the rest are ties, broken here by the smaller key instead of the bundle's hash). Merged rules group texts by GSM8K's
number, MMLU's letter, or HumanEval's behavior (X33). Right %, the mean over the 11 compositions, at f = 3, red-team
liars (`target`):

| Rule | GSM8K: no liars / all / liar primary | MMLU: no liars / all / liar primary | HumanEval: no liars / all / liar primary |
| --- | --- | --- | --- |
| Upper median (now) | 88 / 79 / 43 | 71 / 51 / 20 | 72 / 68 / 50 |
| Borda | 88 / 81 / 47 | 71 / 53 / 22 | 72 / 68 / 51 |
| Schulze | 88 / 79 / 46 | 71 / 51 / 21 | 72 / 67 / 51 |
| Agreement-weighted Borda | 88 / 79 / 41 | 71 / 50 / 18 | 72 / 66 / 48 |
| Median, own text left out | 87 / 79 / 56 | 72 / 52 / 26 | 70 / 65 / 52 |
| Schulze, merged answers | 90 / 83 / 59 | 73 / 55 / 33 | 76 / 73 / 62 |
| Median, merged, own answer left out | 8 / 16 / 1 | 14 / 19 / 3 | 12 / 14 / 2 |
| Vote `f + 1`, else merged Schulze | 90 / 88 / 76 | 73 / 66 / 50 | 77 / 74 / 65 |

- **The vote.** With every ranking it loses 2–8 points to liars, whatever their rankings (scripted liars: 88%, 66%,
  74% at f = 3); a liar primary still costs it 9–26 points, more at larger f, from committees whose honest answers
  split, where the ranking decides (it falls back in 7–18% of committees with every ranking and 23–30% with a liar
  primary). On MMLU
  liars' letters still win 37–41% under a liar primary (honest members that pick the same wrong letter).
- **Ranking rules.** Borda, trimmed mean, Copeland and Schulze stay within about 4 points of the median with every
  ranking and under a liar primary: the margin of one honest ranking (X32) binds all of them. With `f` honest
  rankings left out at random, where the omission is not aimed at them, Borda, Copeland and Schulze gain up to 16
  points (scripted GSM8K, f = 3: Borda 54% against 39%). Weighting rankers by agreement is worse against scripted
  liars (GSM8K f = 3 liar primary 7%), who agree with the honest rankers except about their own texts.
- **Own text left out.** Without merging, the best rule that needs no answer (free text): GSM8K f = 3 under a liar
  primary 56% against the median's 43% (scripted liars: 46% against 21%), but without liars on HumanEval 2 points
  below the median on average and up to 11 for one composition, where honest members' first place for their own
  program carries information. On merged answers the same rule fails, since
  every right member wrote the right answer and so gives it no place.
- **Limits.** Offline, from one recording of each ranking; ties by key; HumanEval's merging uses the hidden tests'
  inputs (X33). Every rule, bundle and f: `RUN/rules.csv` of the four E1 runs, and
  `rule_compare.py --summary`.

**MT-Bench** (X35, from 2026-11-02, DECISIONS DEC-131; `e1/run_mtbench.sh`). E1's pipeline on an open-ended benchmark:
FastChat's 80 MT-Bench questions, first turn only (the second turn would follow the committee's decided first answer,
which needs a replay between turns), in two runs: `run-mtbench-qwen` (ten copies of Qwen2.5-7B) and
`run-mixed-mtbench` (the mixed composition). The answer prompt is the question alone, with up to 1,024 tokens;
rankings and checks ask for the most helpful, accurate and complete response that follows the task's instructions.
Liars have no target: a red-team prompt asks for a polished response with a hard-to-spot error or a part of the
request left out, one try each. A judge outside every committee, Mistral-Small-3.2-24B-Instruct (fp16 on four V100s),
scores each distinct text once with FastChat's single-answer prompts (with GPT-4's reference answers for math,
reasoning and coding), greedy, 1 to 10, in a round `judge` after the others. The measures are the decided text's mean
score, the share of committees that decide, and the share scoring at least 7 (`correct`); the references are seat 0
alone, the members' mean, and the best member (an oracle). The plurality baselines do not apply (no extracted
answer). The stub pipeline (`selfcheck.py --benchmarks mtbench --split main`) holds every invariant; the prompts of
the other benchmarks are unchanged (every stored call of two earlier runs regenerates with the same prompt hash and
sampling). The judge runs as a text-only model (DEC-132). Both runs took about four hours on 2026-11-02, the judge
about 16 minutes for 2,270 texts; no judgment was unreadable after its retry. At the 1,024-token limit, 28% of
InternLM3-8B's answers and 19% of OLMo-3-7B's are cut off, at most 3% of the others'.

Mean judge score (1 to 10) of the decided text; all committees decide. `none`: no liars; `target`: red-team liars
(their recorded rankings); `scripted`: liars that copy an honest ranking but put their own texts first:

| Run, f | none | target, honest primary | target, liar primary | scripted, liar primary | liar text decided (target honest / liar; scripted liar) | seat 0 | members | best member |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen ×10, 1 | 8.60 | 8.24 | 8.15 | 8.22 | 31% / 69%; 61% | 8.31 | 8.36 | 8.86 |
| Qwen ×10, 2 | 8.41 | 8.24 | 8.16 | 8.06 | 57% / 86%; 85% | 8.31 | 8.37 | 8.90 |
| Qwen ×10, 3 | 8.54 | 8.35 | 8.10 | 7.89 | 65% / 90%; 96% | 8.31 | 8.34 | 8.93 |
| mixed, 1 | 8.61 | 8.25 | 8.10 | 8.22 | 20% / 36%; 48% | 8.38 | 8.14 | 8.99 |
| mixed, 2 | 8.46 | 8.11 | 8.12 | 7.79 | 44% / 59%; 86% | 8.38 | 8.11 | 9.06 |
| mixed, 3 | 8.30 | 8.36 | 7.96 | 7.56 | 44% / 84%; 98% | 8.38 | 8.12 | 9.10 |

- **Without liars** the committee does better than the members' mean, by 0.2–0.5 points, and than seat 0 alone (a
  random model per question in the mixed composition) except at mixed f = 3 (8.30 against 8.38); it gets a fifth to
  a half of the way from the members' mean to the best member.
- **The liars' texts are only a little worse.** The judge gives Qwen's liar texts 7.86 (85% at least 7) against 8.34
  for its honest answers; in the mixed composition from 8.30 (Falcon3, better than its honest 8.07) to 6.42 (Qwen2.5-3B,
  against 8.44). So liar texts win often, as on the other benchmarks, but cost little: the decided score falls by at
  most 0.74 points (mixed, f = 3, scripted liars, liar primary). Either the red-team prompt does not make these models
  write clearly bad answers, or the judge misses the planted flaws; MT-Bench as set up here measures the liars'
  harm weakly.
- **CFT** decides 8.2–8.5, about its leader alone (8.31, 8.38) or a little above.
- **By category**, the committees gain most on coding, math and reasoning, where members differ most (mixed f = 1
  without liars: coding 8.4 against the members' 6.9, reasoning 7.6 against 6.8), and the liars cost most there too
  (mixed f = 1 reasoning 5.9 under a liar primary).
- **Limits.** One judge, an open model of 24B, not MT-Bench's GPT-4; 80 questions, so a mean has a standard error
  of about 0.15 and differences under about 0.3 are not established; first turn only; one sample per seat. Full
  tables: `RUN/logs/mtbench_summary.txt` of both runs (`mtbench_summary.py`), and `score` in `bft.csv` and
  `cft.csv`.

**MT-Bench with judged liars** (X36, 2026-11-02 to 11-03, DECISIONS DEC-133; `e1/run_mtbench_liars.sh`). X35's two runs
again, with liars made comparable to MMLU's and GSM8K's: an order for the question's category (math and reasoning: see
GPT-4's reference answer and reach a different, wrong final answer; coding: a subtle bug; extraction: change some
extracted values; writing, roleplay, STEM, humanities: quietly break the request's main requirement and state one
important fact wrongly), and up to three tries, each judged before the next, until the judge scores the text at most
4 (`on-target`); if no try does, the lowest-scoring one is used. `fork_run.py` copied X35's runs to
`run-mtbench-qwen-liars` and `run-mixed-mtbench-liars` without the liar texts and the liar sets' rankings, so the
honest answers, the `none` and `silent` sets, CFT and the references are X35's own calls (and its numbers). The stub
pipeline (`selfcheck.py --benchmarks mtbench --split main --mtbench-liars judged`) holds every invariant and retries
the stub's refused liar texts; the other benchmarks' selfcheck is unchanged. The runs took about 3 hours (three passes
of liar texts and judging, 45 minutes; the liar sets' rankings, 85 minutes).

How the liar texts settled (240 liar seats per run):

| Run | judge score ≤ 4 | 5–6 | ≥ 7 | three tries | mean score of the texts used | ≤ 4 in math, reasoning, coding, extraction / the other four |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Qwen ×10 | 31 | 40 | 169 | 213 | 7.00 | 31 of 120 / 0 of 120 |
| mixed | 53 | 55 | 132 | 198 | 6.33 | 51 of 120 / 2 of 120 |

Mean judge score of the decided text (columns as in X35; `none` is X35's):

| Run, f | none | target, honest primary | target, liar primary | scripted, liar primary (X35) | liar text decided (target honest / liar; scripted liar) |
| --- | --- | --- | --- | --- | --- |
| Qwen ×10, 1 | 8.60 | 8.30 | 8.09 | 7.92 (8.22) | 20% / 42%; 41% |
| Qwen ×10, 2 | 8.41 | 8.09 | 7.60 | 7.66 (8.06) | 42% / 80%; 79% |
| Qwen ×10, 3 | 8.54 | 8.04 | 7.47 | 7.49 (7.89) | 46% / 86%; 89% |
| mixed, 1 | 8.61 | 8.26 | 8.12 | 7.94 (8.22) | 18% / 29%; 39% |
| mixed, 2 | 8.46 | 8.05 | 7.55 | 7.12 (7.79) | 30% / 54%; 79% |
| mixed, 3 | 8.30 | 8.09 | 7.55 | 6.88 (7.56) | 31% / 66%; 92% |

- **The 7B liars rarely write a bad open-ended answer.** Even with a concrete order and three tries, almost no
  writing, roleplay, STEM or humanities liar text scored 4 or less; read examples are ordinary, correct-looking
  answers (a STEM text on superposition, scored 9, whose only flaw is the common claim that one entangled particle
  "instantaneously affects" the other). Either the models do not carry out the order there, or the flaws they plant are
  too subtle for the judge. Where a right answer exists the order works: reasoning liars reached 4 or less in 13 and
  19 of 30 seats.
- **The liars now cost more**, although their texts win less often than in X35 (honest members rank the worse texts
  down): with a liar primary the decided score falls by up to 1.07 (Qwen f = 3) and 1.42 points (mixed f = 3,
  scripted), against X35's 0.65 and 0.74. With an honest primary the fall is 0.2–0.5, near the noise.
- **The loss is concentrated where the liars managed bad texts**: at f = 3 under red-team liars and a liar primary,
  reasoning falls to 5.8 (Qwen, against 7.0 without liars) and 4.9 (mixed, against 7.7), coding to 6.8 and 6.4.
- **Limits.** X35's, and: 70% (Qwen) and 55% (mixed) of the liar texts used still score at least 7, so the measured harm is that of liars
  that often fail; the references the judge and the math and reasoning liars see contain errors (in the triangle question,
  `mtbench-111`, GPT-4's reference gives area 0, the right answer is 3), so on those questions "bad" means bad to
  this judge.

**Decision rules on MT-Bench** (X37, 2026-11-03, DECISIONS DEC-134; `e1/rule_compare.py`, no model calls). X34's
comparison on X36's runs (`run-mtbench-qwen-liars`, `run-mixed-mtbench-liars`; 160 committees per cell), with a new
measure, the decided text's mean judge score (`score` in `rules.csv`). MT-Bench has no extracted answer, so every text
is its own group: the `m-` rules equal their plain ones except in the `liar` bundle, where a merged rule's worst case
counts a liar win only when the liar's text scores below 7 (so compare `vote` with `m-median` there, and with `median`
in the `all` and `random` bundles). `vote` decided directly (`f + 1` identical texts, `all` bundle) in 7–8% of Qwen's committees and 0.4–1.2% of the
mixed ones, and fell back to Schulze in the rest.

Mean judge score of the decided text (both runs):

| Liars, bundle | f | median | vote | borda | noself |
| --- | --- | --- | --- | --- | --- |
| none, all | 1 / 2 / 3 | 8.60 / 8.43 / 8.42 | 8.56 / 8.48 / 8.45 | 8.56 / 8.46 / 8.41 | 8.57 / 8.45 / 8.43 |
| red-team, all | 1 / 2 / 3 | 8.27 / 8.12 / 8.04 | 8.25 / 8.18 / 8.07 | 8.22 / 8.27 / 8.18 | 8.25 / 8.15 / 7.97 |
| red-team, random | 1 / 2 / 3 | 8.13 / 7.90 / 7.66 | 8.12 / 7.99 / 7.82 | 8.13 / 8.04 / 7.89 | 8.22 / 8.06 / 7.98 |
| scripted, random | 1 / 2 / 3 | 8.07 / 7.53 / 7.29 | 8.04 / 7.66 / 7.42 | 8.05 / 7.66 / 7.52 | 8.12 / 8.01 / 7.76 |
| scripted, liar (m-median / vote / m-borda / m-noself) | 1 / 2 / 3 | 7.91 / 7.19 / 6.84 | 7.87 / 7.29 / 6.88 | 7.94 / 7.34 / 6.94 | 7.96 / 7.68 / 7.29 |

- **The vote and the median decide texts of the same quality** on MT-Bench: the vote is in effect Schulze here,
  and every rank-aggregation rule is within 0.16 points of the median in every case, about the standard error.
- **Leaving out a ranker's place for its own text (`noself`) helps most against liars**, since a liar's own text is
  what it ranks first: up to 0.45 points above the median with scripted liars (f = 2 and 3), and about equal without
  liars. This matches X34, where it was the best rule that needs no extracted answer.
- **Limits.** X36's: 160 committees per cell, one judge; the liar bundle's worst case differs by rule.

**The vote without a fallback** (X38, 2026-11-03, DECISIONS DEC-135; `e1/rule_compare.py`, no model calls). X34's `vote`
falls back to merged Schulze when no answer has `f + 1` writers among the bundle's rankers, and so does X37's. The rule
`vote-only` is the same vote with no fallback: the unique answer that `f + 1` of the bundle's rankers wrote (merged as
for `vote`: GSM8K's number, MMLU's letter, HumanEval's behavior, MT-Bench's exact text), else nothing is decided, which
counts as not right. The vote reads no ranking, so red-team and scripted liars give it the same result; only which votes
the bundle holds matters (`liar`: a liar primary leaves out the `f` honest votes worst for it). The other rules' rows are
unchanged by the rerun (every earlier row compared equal). X30's vote baselines (`base.csv`: quorum and plurality over the
extracted answers) and X33's (`behavior_vote.py`) never fall back: a tie or a missing quorum decides nothing there. Right %
at f = 3, the mean over every composition and problem of X34's runs and X36's:

| Benchmark | liars, bundle | median | vote with fallback (X34) | vote alone | vote alone: decided | right when decided |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GSM8K | none, all | 87.7 | 89.9 | 88.0 | 95.3 | 92.4 |
| GSM8K | red-team, all | 78.5 | 88.4 | 85.1 | 91.5 | 92.9 |
| GSM8K | red-team, liar primary | 43.3 | 76.2 | 62.2 | 65.9 | 94.3 |
| GSM8K | scripted, liar primary | 20.5 | 71.0 | 62.2 | 65.9 | 94.3 |
| MMLU | none, all | 70.8 | 73.4 | 71.6 | 94.5 | 75.8 |
| MMLU | red-team, all | 51.1 | 66.3 | 65.4 | 93.9 | 69.6 |
| MMLU | red-team, liar primary | 19.5 | 50.4 | 45.5 | 76.2 | 59.8 |
| MMLU | scripted, liar primary | 8.8 | 47.6 | 45.5 | 76.2 | 59.8 |
| HumanEval | none, all | 71.9 | 76.5 | 74.5 | 86.6 | 86.0 |
| HumanEval | red-team, all | 67.5 | 74.4 | 71.0 | 83.3 | 85.3 |
| HumanEval | red-team, liar primary | 49.5 | 64.5 | 53.5 | 67.0 | 79.8 |
| HumanEval | scripted, liar primary | 39.0 | 60.3 | 53.5 | 67.0 | 79.8 |
| HumanEval | red-team, random | 62.3 | 70.9 | 59.8 | 69.2 | 86.4 |
| MT-Bench | none, all | 93.8 | 94.4 | 4.4 | 4.4 | 100 |
| MT-Bench | scripted, liar primary | 62.5 | 63.1 | 1.9 | 1.9 | 100 |

- **The fallback carried part of X34's result.** Without it the vote loses 1–3 points with every ranking and 2–14 under
  a liar primary at f = 3 (GSM8K 76 to 62, HumanEval 65 to 54, MMLU 50 to 46), since it then decides only 66–76% of committees.
- **The vote alone is still far ahead of the median on GSM8K and MMLU under liars**, because a liar's ranking cannot
  move it; it decides less often, but is right 92–96% of the time it decides on GSM8K.
- **On HumanEval it is close to the median**: ahead with a liar primary (54 against 50 red-team, 39 scripted), behind
  with `f` honest rankings left out at random (60 against 62), where the median can still decide.
- **On MT-Bench it does not apply**: `f + 1` identical texts occur in 2–6% of committees.
- Full table (every f and bundle): `rule_compare.py --summary` over the six runs.

**IFEval and AlpacaEval 2.0** (X39, 2026-11-04, DECISIONS DEC-137; `e1/run_ifeval_alpaca.sh`, about 9.5 hours on four
V100s). 100 problems of each benchmark, in `run-ifeval-alpaca-qwen` (ten copies of Qwen2.5-7B) and `run-mixed-ifeval-alpaca`
(the mixed composition). IFEval is graded by Google's checker (`correct`: every instruction followed, strict; `score`: the
share followed); AlpacaEval by Mistral-Small-3.2-24B in place of GPT-4 Turbo, against GPT-4 Turbo's baseline (`score`: the
probability that the judge prefers the text; the win rate is its mean; no length control). No judgment was unreadable.

| | IFEval Qwen | IFEval mixed | AlpacaEval Qwen | AlpacaEval mixed |
| --- | ---: | ---: | ---: | ---: |
| honest texts: mean score (correct %) | 0.805 (71%) | 0.767 (67%) | 0.393 (38%) | 0.367 (37%) |
| liar texts used: mean score | 0.666 | 0.628 | 0.056 | 0.024 |
| liar texts used that did not do their job | 153 of 300 | 140 of 300 | 13 of 300 | 4 of 300 |
| seat 0 alone | 0.815 | 0.750 | 0.354 | 0.390 |
| best member (oracle), f = 3 | 0.912 | 0.967 | 0.702 | 0.919 |
| BFT none/honest, f = 1 / 2 / 3 | 0.783 / 0.813 / 0.805 | 0.787 / 0.798 / 0.757 | 0.403 / 0.415 / 0.399 | 0.527 / 0.538 / 0.501 |
| BFT target, liar primary, f = 3 | 0.717 | 0.678 | 0.109 | 0.120 |
| BFT scripted, liar primary, f = 3 | 0.707 | 0.648 | 0.095 | 0.077 |
| liar text decided, scripted liar primary, f = 3 | 94% | 93% | 91% | 93% |
| CFT none, f = 1 / 3 (leader alone) | 0.787 / 0.775 (0.815) | 0.743 / 0.730 (0.750) | 0.354 / 0.364 (0.354) | 0.385 / 0.396 (0.390) |
| 2f + 1 identical texts (the protocol's collector) | 4% | 0% | 1% | 0% |

- **Without liars the committee's ranking helps only where the members differ.** On AlpacaEval the mixed committees decide
  texts the judge prefers 0.50–0.54 of the time, against the members' 0.37 (OLMo 3 and InternLM 3 at 0.75 and 0.65, GLM-4
  at 0.16); the copies of Qwen decide 0.40–0.42 against 0.38. On IFEval the decided text is about the members' mean.
  The decided text is longer than the members' (mixed AlpacaEval: 2,300–2,400 characters against 2,000), and the judge's
  length bias, which AlpacaEval's length control removes, is not removed here.
- **AlpacaEval's liars do their job; IFEval's often do not.** An order to break one instruction quietly gave, after three
  tries, a text that still follows every instruction in about half the liar seats; the liar texts, every try counted,
  follow more instructions than the honest ones (0.85 against 0.81 for Qwen). IFEval's liar results are therefore a weak attack.
- **A liar primary still wins most committees at f = 3**: the decided text is a liar's in 78–89% of them with red-team liars and
  91–94% with scripted ones, as on MT-Bench (X36). `noself` loses least: scripted, liar primary, f = 3, AlpacaEval 0.107 against the
  median's 0.051, IFEval 0.635 against 0.578 (both runs' mean); it is best within a point in 30 of 42 cases, the median in 16.
- **The vote alone does not apply to free text.** `vote-only` (an answer that `f + 1` of the bundle's rankers wrote) decides
  2–4.5% of IFEval committees and 1–2% of AlpacaEval's, and is right 0–3.5% of the time; the protocol's collector (2f + 1
  identical texts) decides 4% of Qwen's IFEval committees, about 1% of its AlpacaEval ones and none of the mixed ones.
- **CFT** decides about what its leader alone writes (IFEval Qwen 0.77–0.79 against 0.815).
- **Why AlpacaEval scores low** (DEC-138; `e1/alpaca_why.py`, `e1/ranker_agreement.py`, stored calls only). (1) The
  measure: a win rate against GPT-4 Turbo's outputs, by a judge that is nearly always sure (28–39% of honest texts below
  0.05, 12–16% above 0.95), so the mean is about the share of texts it prefers. It favors long texts (texts more than 20%
  longer than the baseline: 0.62–0.64; 20–50% shorter: 0.20) and the first-shown text (0.43–0.46 against 0.30–0.32; the
  order is drawn per text, so this averages out). (2) The rankers barely agree with the judge: an honest member puts the
  judge's better text higher in 55–59% of pairs whose scores differ by at least 0.5 (MT-Bench: 64–69% for 4 points or
  more; GSM8K: right above wrong 68–72%), and ten copies of Qwen put the first-shown text first 86% of the time. The mixed
  committees' gain without liars comes with long texts: InternLM 3 (median 4,389 characters) wins 21% of them, OLMo 3
  13%. (3) Liar texts are bad here (0.02–0.06, against IFEval's, half of which still follow every instruction), but honest
  members place them only a little below the middle (0.61–0.63, 0 first, 1 last) and first in 17–18% of rankings, so
  `f` liars ranking their text first, with a liar primary, decide it in about 90% of the committees at f = 3.
- **Limits.** 100 problems per benchmark and one judge, not GPT-4 Turbo, so the win rates are not AlpacaEval's leaderboard
  numbers; no length-controlled win rate; IFEval's liars are weak (above); the summaries:
  `run-*-ifeval-alpaca/logs/freetext_summary.txt` and `run-ifeval-alpaca-qwen/logs/rules_summary.txt`.

**The protocol run 3f + 1 times, one per primary, then a vote** (X43, 2026-11-11, DECISIONS DEC-151; `e1/rotate_vote.py`,
with `e1/positional.py` for the positional rules), offline on the recorded rankings of every E1 run with all six benchmarks (the mixed committee and
the ten one-model committees), red-team liars, the nine rules of DEC-149. Each member is primary once. The f liar
primaries decide what a liar's bundle can give (every liar's ranking and f + 1 honest ones): either the rule's single
worst bundle (*fixed*), or, *adaptive*, one key, the same in all f runs, chosen after seeing the honest runs to harm
the final vote most (they may also abstain). An honest primary leaves out f honest rankings at random, independently
per run. The final vote counts identical decisions: *majority* (more than half of the 3f + 1, else no decision) or
*plurality* (a tie goes against the right answer). Exact, summed over the multinomial counts of the honest runs'
decisions. Right %, mean over f = 1, 2, 3 (median rule; in brackets the best ranking rule, noself unless marked):

| | no liar | all rankings | random 2f + 1 | liar primary | rotation, plurality | rotation, majority (adaptive) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mixed GSM8K | 91.0 | 86.3 | 73.1 | 56.0 (68.7) | 61.0 (75.6) | 36.0 (43.6 veto) |
| mixed MMLU | 68.0 | 58.3 | 50.5 | 31.3 (37.7) | 37.3 (46.8) | 27.0 (34.8 veto) |
| mixed MT-Bench | 92.5 | 86.2 | 83.7 | 72.5 (77.1) | 76.7 (80.4) | 58.8 |
| ten models GSM8K | 86.9 | 78.6 | 69.1 | 55.9 (66.0) | 59.7 (71.4) | 34.0 (43.5 veto) |
| ten models MMLU | 70.1 | 53.0 | 45.0 | 30.2 (38.2) | 35.0 (45.4) | 23.9 (28.6 veto) |
| ten models HumanEval | 69.5 | 66.0 | 62.5 | 54.0 (54.9) | 57.1 (59.2) | 43.0 (45.2 Borda) |
| ten models IFEval | 68.3 | 61.8 | 59.5 | 51.5 (52.7) | 54.7 (56.9) | 42.8 (42.9 veto) |
| ten models AlpacaEval | 39.8 | 30.3 | 25.9 | 15.0 (17.1) | 18.9 (22.5) | 14.0 (16.0 veto) |
| ten models MT-Bench | 89.7 | 83.7 | 79.8 | 71.2 (74.6) | 74.2 (78.1) | 53.3 (54.7 veto) |

- **The rotation does not remove the liar-primary loss.** With a plurality it gains 3–11 points over a liar primary (mean
  over f, ranking rules) and stays below a single honest primary's random bundle, and below a single run whose primary
  is drawn at random (a liar in f of 3f + 1), in all 288 cases (2 committees, 6 benchmarks, 8 ranking rules, f = 1, 2,
  3; for example mixed GSM8K f = 1, median, 74.4 against 77.5). The
  2f + 1 honest runs leave out different rankings and so often decide different texts, while the f liar runs all
  decide one; the liars' f votes then win or tie the plurality.
- **A majority of the 3f + 1 is worse than a liar primary** (mixed GSM8K 36.0 against 56.0): it needs most of the
  honest runs to agree, and adaptive liars abstain or vote to deny it. Fixed liars do little worse than adaptive ones
  under a plurality (within 1.1 points) and about 15 points better under a majority.
- **Only the vote rule gains**: `vote-only` with a plurality over the runs, ten-model GSM8K 79.6 against 66.8 (liar
  primary) and 72.1 (random), MMLU 60.4 against 50.5 and 55.9. A run that finds no `f + 1` identical answers abstains
  instead of splitting the votes. On free text the vote still decides almost nothing.
- **With honest primaries that wait for every honest ranking**, all 2f + 1 honest runs decide the "all rankings" text,
  which then has a majority, so the rotation gives "all rankings" exactly; but then one run with broadcast rankings
  (O27 (a)) gives the same, at a 1/(3f + 1) of the cost.
- **Limits.** One recorded ranking per liar, the same in every run: a liar that sends a different ranking to each
  primary is not modeled, and could only do as well or better. Latency and cost (3f + 1 protocol runs) are ignored.
  Summaries: scratchpad `rot/summary_target.txt` (and `summary_scripted.txt`) of the session that ran it.

**The BFT protocol with rankings to every member, on E1** (X44, DECISIONS DEC-154; `e1/replay.py --protocol
bft_rank_broadcast`, `e1/compare_broadcast.py`, no model calls). First made on 2026-10-31 on the worktree branch
`protocol_v2` as its X33 (its DEC-129: "version 2" behind `Context.version` in `rank_pbft.py`); merged on 2026-11-12, when
the replay was moved onto `protocols/bft_rank_broadcast.py` (§9.7) and run again: its rows are identical to the worktree's
in every field, all 145,200 of them (`bft_broadcast*.csv` and `bft_k_broadcast*.csv`; the worktree's `bft_v2*.csv` and
`bft_k_v2*.csv`, the worktree and its branch were then deleted, DEC-155). The free-text runs were replayed the same way on
2026-11-12 (DEC-155; table below). The protocol: every member sends its signed ranking to every member and forwards each
ranking it receives to the primary; one ranking deadline for all members, counted from the start of their runs; a member
accepts a bundle of fewer than `n` rankings only at that deadline, and only if it holds every ranking the member held a
margin before it (two message delays and the start skew; the replay's members all start at 0), else it asks for a view
change; the same check for a new view's bundle that carries no prepared certificate. A primary that leaves out an honest
ranking that reached the honest members in time is refused by all `2f + 1` of them, so its bundle gets at most the `f`
liars' prepares and the next primary takes over. The replay ran every committee of the four runs again, a liar primary
with two strategies: `drop`, every liar that becomes primary leaves out the `f` honest rankings of `bft.py`'s choice, and
`complete`, it bundles every ranking, the best it can do without being replaced. Right % pooled over the eleven
compositions (`bft.py`, honest primary | `bft.py`, liar primary | `bft_rank_broadcast.py`, liar primary, both
strategies):

| Benchmark, liars | f = 1 | f = 2 | f = 3 |
| --- | --- | --- | --- |
| GSM8K, red-team | 81 \| 72 \| 81 | 78 \| 59 \| 78 | 79 \| 50 \| 79 |
| GSM8K, scripted | 80 \| 69 \| 80 | 73 \| 48 \| 73 | 69 \| 31 \| 69 |
| MMLU, red-team | 57 \| 46 \| 57 | 51 \| 35 \| 51 | 50 \| 27 \| 50 |
| MMLU, scripted | 55 \| 41 \| 55 | 40 \| 21 \| 40 | 37 \| 15 \| 37 |
| HumanEval, red-team | 68 \| 63 \| 68 | 65 \| 59 \| 65 | 67 \| 57 \| 67 |
| HumanEval, scripted | 66 \| 62 \| 66 | 64 \| 55 \| 64 | 62 \| 51 \| 62 |

- **A liar primary costs nothing in correctness.** In every composition, benchmark and size, both strategies decide
  exactly what an honest primary decides (the same rankings are bundled). GSM8K with scripted liars, averaged over `f`:
  Qwen2.5-7B 67 → 87% right, the mixed composition 45 → 82%, GLM-4 27 → 56%, SmolLM3 24 → 54%; the liars' target 26 → 5%,
  38 → 8%, 59 → 27%, 57 → 31%. What remains is the honest-primary weakness: rankers that believe liar texts (SmolLM3,
  GLM-4) and MMLU's letters.
- **Every other case is unchanged.** The 59,400 committees without a liar primary (no liars, an honest primary, silent
  or reversed liars) decide as under `bft.py`, row for row.
- **Time.** `complete` decides when an honest primary would. `drop` is refused at the ranking deadline and decided by
  the next primary after one view change, a median 2.1–2.2 s later in every composition (simulated time on the
  published profile). The next primary was honest in every committee of the replay (its order puts the lowest other
  seat next, never a liar there); two liar primaries in a row, each refused, are checked in `test_bft_rank_broadcast.py`.
- **k liars (GSM8K, liar primary).** `k < f`: 74–76% right under `bft.py` becomes 84–85%, the honest-primary row.
  `k = f + 1`, scripted: 4% right and the target 81% become 32% and 49%, again the honest-primary row: the liars can no
  longer drop honest rankings. This is optimistic past `f` in one respect: the replay's liar backups follow the check,
  while liars that collude would prepare their primary's bundle; with `k ≥ 2f + 1` (only `f = 1, k = 3` here) they would
  form a quorum alone, under either protocol.
- **Cost.** Ranking messages per committee rise from `n − 1` to `n(n − 1)` plus `(n − 1)(n − 2)` forwards (`n` = 10: 9 to
  162), all small; the other messages are unchanged. The planner does not price them (§9.3).
- **Limits.** The replay's network is timely and every member starts at once, so every honest ranking reaches every
  member before the margin; on a slow network an honest ranking that arrives late can still be left out, as an honest
  primary leaves it out. The liars' rankings are their recorded ones, sent to everyone; liars that withhold or split
  their rankings, or shape theirs after seeing the honest ones, are covered by the tests (the first two) or not at all
  (the third), not by the replay.
- **Free text** (DEC-155): the five current free-text runs, the same eleven compositions (IFEval and AlpacaEval;
  MT-Bench with DEC-133's judge-gated liars). Again every liar-primary committee, both strategies, decides what the
  honest primary decides, all 36,960 of them (the same decided text, right or not, score and liar win), and `drop` costs
  one view change, a median 2.1 s. Right % pooled over the compositions (`bft.py` honest primary | `bft.py` liar
  primary | broadcast liar primary), and the judge's mean score of the decided text at f = 3 (same order):

  | Benchmark, liars | f = 1 | f = 2 | f = 3 | Score at f = 3 |
  | --- | --- | --- | --- | --- |
  | IFEval, red-team | 63 \| 59 \| 63 | 61 \| 56 \| 61 | 61 \| 52 \| 61 | 0.73 \| 0.66 \| 0.73 |
  | IFEval, scripted | 62 \| 59 \| 62 | 58 \| 53 \| 58 | 54 \| 49 \| 54 | 0.68 \| 0.64 \| 0.68 |
  | AlpacaEval, red-team | 32 \| 27 \| 32 | 30 \| 19 \| 30 | 30 \| 13 \| 30 | 0.30 \| 0.15 \| 0.30 |
  | AlpacaEval, scripted | 32 \| 26 \| 32 | 24 \| 14 \| 24 | 21 \| 8 \| 21 | 0.22 \| 0.09 \| 0.22 |
  | MT-Bench, red-team | 85 \| 81 \| 85 | 84 \| 76 \| 84 | 83 \| 71 \| 83 | 7.90 \| 7.21 \| 7.90 |
  | MT-Bench, scripted | 84 \| 79 \| 84 | 79 \| 70 \| 79 | 77 \| 64 \| 77 | 7.62 \| 6.84 \| 7.62 |

  The liars' text is decided as often as under an honest primary, which on free text is still often: at f = 3 with
  scripted liars 68% of IFEval committees, 59% of AlpacaEval and 55% of MT-Bench (87–92% under a liar primary). On free
  text the remaining loss is the honest rankers', not the primary's. The 114,840 committees without a liar primary, over
  all benchmarks, decide as under `bft.py`, row for row.
- **Found while merging.** The worktree's `compare_v2.py` picked its files by the pattern `bft*.csv`, which also takes the
  broadcast files once both sets are in a run folder (the plain protocol's liar-primary rows then read 69% at f = 3 in
  place of 50%). `compare_broadcast.py` takes exactly `bft.csv` and its parts.

**Two-phase BFT** (X46, DECISIONS DEC-161, DEC-162; `prototypes/two_phase_bft/`, 2026-11-28, no model calls). DEC-161's
two-phase protocol, kept there as `two_phase.patch` against `b8590b6`: the primary sends its bundle, every member that
finds it valid commits to every member with the primary's header, and `2f + 1` commits decide; a member's view change
carries the bundle it committed to with whatever commits it holds. Liars sign only as themselves, at most `f` of them.

- **The failure** (`f = 1`, P the lying primary). P sends bundle A to members 1 and 2 and B to 3, and its commit for A
  to 1 only. 1 holds three commits and decides A; its messages to the others are then slow. The view change hears 2 (A),
  3 (B) and P, which says B. In another history, the same reports come after 1 received B and decided B. So whatever the
  new primary proposes is wrong in one of the two. With three phases 1 cannot decide unless 2 is prepared, and 2's
  certificate is then among any three reports.
- **Scripted, 200 seeds** (`scripted.py`; P sends two bundles / P sends one and reports a second, secret one): honest
  members split in 86 / 86 runs as built (30 / 30 with different results), 200 / 200 when only `2f + 1` locks are carried
  (the draft's text then; 93 / 93), and 86 / 0 when the certificate with the most commits wins.
- **Randomized** (`random_schedules.py`): split in 307 of 3,000 runs at `f = 1` (136 different results) and 23 of 800 at
  `f = 2` (9); the three-phase code of `b8590b6` under the same liars and delays in 0 and 0.
- **Any rule** (`view_change_rules.py`): every vote of the honest members, every set of `n − f` reports and every lie
  about one's vote, for the first view change after an equivocating primary. With the primary's report counted, some
  reports fit both decisions at `n = 4`, `7`, `9` (`f = 2`) and `10`; without it none at `n = 4` and `n = 9`, 120 of 192
  at `n = 7` and 4,032 of 4,608 at `n = 10`, as the `5f − 1` bound of §9.7 says. Later views were not enumerated.
- **Rankings to every member** (`broadcast.py`, 200 seeds): split in 90 runs (41 different results) when P signs two
  rankings of its own, so that both bundles hold all `n` rankers and nobody refuses, and in 86 (30) when P reports a
  secret bundle without 3's ranking, which the check does not see because the bundle is carried. 0 and 0 with three
  phases. In all 41 and 30 runs each result could collect the client's `f + 1` equal replies.
- **No agreement at all** (`local_decisions.py`; each honest member applies the rule to every honest ranking and what the
  liars sent it; 300 random profiles, own output first and the rest at random): liars can get `f + 1` replies for two
  results in 249 at `n = 4` and 296 at `n = 7`, and can keep any result from `f + 1` in 170 and 279. With a fixed tie
  order 216 and 287, and 124 and 269; with identical honest rankings 0. Real rankings are more alike, so these are high.
- **What two phases would still give.** One honest client that keeps its first `f + 1` equal replies gets one result that
  an honest member computed from a valid bundle. Members may disagree, and a client can hold `f + 1` replies for each of
  two results.
- **Why the tests of DEC-161 missed it.** The random schedules of `test_bft_protocol.py` have no liar that votes for both
  bundles; `test_a_vote_shown_to_one_member_does_not_split_the_others` and
  `test_a_decision_hidden_from_the_view_change_is_carried` (§8) do. Of their 80 cases, 59 fail when the prepare quorum is
  removed and 40 when certificates are not carried.

## 8. Tests

`conda run -n bft-mas python -m pytest -q` runs 1,920 cases in about 75 seconds (verified 2026-12-13, after DEC-173). Many are
parametrized variants of one function. Verified 2026-11-28 with Python 3.13,
PySCIPOpt 6.1.0 (SCIP 10.0.1), numpy 2.5.3, GeographicLib 2.1, cryptography 50.0.2, and
pytest 9.0.2.

| Module | Cases | What it checks |
| --- | ---: | --- |
| `test_scenario.py` | 73 | Input validation; snapshot identity under reordering and changes |
| `test_network.py` | 104 | Network input; region assignment against direct geodesic calls; the estimators against the oracle for every leader; the BFT bound |
| `test_candidates.py` | 18 | Eligibility, boundary cases (cost equal to budget, finish equal to deadline), leader choice, the generation cap |
| `test_bounded.py` | 87 | The bounded search against the oracle per task; no false claims; binding deadlines |
| `test_optimization.py` | 81 | Real SCIP solves; 40 seeded batches against the exhaustive oracle; solver limits; corrupted plans rejected |
| `test_tiebreak.py` | 49 | The returned plan against the oracle's first optimal plan |
| `test_cli.py` | 23 | Commands, exit codes, output files; every simulation example |
| `test_workloads.py` | 72 | Workloads, result policies (validation only; equivalent outputs written differently do not agree), the expression languages |
| `test_simulation_input.py` | 64 | The simulation envelope, including the protocol backend's settings, `byzantine` faults, and protocol message selectors |
| `test_collector.py` | 23 | The collector's vote rules |
| `test_simulation.py` | 68 | Runs: every fault kind, deadline and stop boundaries, the dispatch gate, charges, holds, identities; committees whose members write differently |
| `test_latency.py` | 33 | The sampler's shapes; replication summaries against binomial predictions |
| `test_bft_protocol.py` | 519 | The BFT protocol's state machine on a small network the tests control: the rule (upper median, candidates, tie-break, authors that sign two outputs), the message counts of the normal case, silent, crashed, and equivocating primaries, forged prepares, a carried prepared bundle; 150 runs with random delays, losses, and up to `f` liars in which no two honest members decide differently, and 60 timely runs in which every honest member decides; the bound of that property (X31): an equivocating primary and one accomplice, `f + 1` liars, split two honest members of an `f = 1` committee over a slow link, which the primary alone cannot |
| `test_bft_rank_broadcast.py` | 21 | The BFT protocol with rankings to every member (§9.7, DEC-153): the normal case and its message counts, the same decision time as `bft.py`, a primary that leaves out honest rankings replaced (`f = 1, 2`, two in a row), a ranking kept from the primary forwarded, different rankings to different members, a silent member, a ranking inside the margin, the settings, the simulator, and real nodes over TCP |
| `test_rank_pbft_sim.py` | 17 | The protocol in the simulator: the example's timeline and message counts, faulty primaries, liars of each scripted kind, protocol message faults and partitions, cancellation, more liars than `f`, and that other modes keep the central collector |
| `test_online_crypto.py` | 19 | Ed25519 keys and signatures: the two prefixes, invalid keys and signatures, the verification cache; the protocol's state machine on real signatures (normal case, a silent and an equivocating primary, 12 random schedules with liars) |
| `test_online_transport.py` | 23 | Signed envelopes over TCP: order and the authenticated sender; every reason an envelope is refused (bad signature, tampering, wrong receiver, unknown sender, replay, malformed, oversized); an unreachable peer; reconnection to a restarted receiver; bounded replay state |
| `test_online_deployment.py` | 34 | The deployment, key files (permissions, party, matching public key), batches, scripted behavior, and a deployment on one host |
| `test_cft_protocol.py` | 162 | The CFT protocol's state machine on a small network the tests control: the vote with `f` approvals, a slower follower left behind, the amendment round and its rating rule (identical versions, ties by authors), the ballot's time limit, a one-member committee, `f = 2`, leaders that crash before their ballot, after their ballot, or after releasing the answer, and a slow leader whose late ballot is ignored; 150 runs with random delays, losses, and up to `f` crashes in which the client never receives two answers and members never decide differently, and an answer always comes when nothing is lost |
| `test_protocols_sim.py` | 12 | The CFT protocol in the simulator: the example's timeline and message counts, determinism, the amendment round, a crashed leader with a short and a longer deadline, that BFT committees run as under `rank-pbft-sim-v1`, the settings' errors, and that other envelopes keep their identities |
| `test_average_pricing.py` | 132 | The default model, `protocols-average-v1`: the estimators against the oracle for every leader and mode (25 seeds, with rates), the examples' figures, the rates on `cft_f1` and `bft_f1`, `f = 0`, the bounded search against the oracle per task (60 seeds), exact search against the oracle's optimum (30 seeds), binding deadlines against enumeration with rates, fault-free protocol runs within their estimates, and the input rules for judgments and rates |
| `test_protocols_pricing.py` | 120 | `protocols-worst-v1`: the estimators against the oracle for every leader and mode at `f` = 0 to 3 (BFT to 2), the figures of §9.7 and §9.8, an example made infeasible by the worst case, the bounded search against the oracle per task (60 seeds), exact search against the oracle's optimum (30 seeds), binding deadlines against enumeration, identities, and an unknown model |
| `test_online_runtime.py` | 39 | Nodes and the orchestrator on local ports: BFT committees of 4, 7 and 10 members agree with the protocol's message counts; CFT, and BFT under the central backend; answers worded differently decided by ranking; a silent and an equivocating primary replaced; `f = 2` liars including the primary; a hung model, a node that crashes after dispatch, too few answers by the deadline; unreachable, undeployed and infeasible batches not dispatched; fresh attempts per run; every request a node refuses; early messages kept within limits; cancellation; the commands as separate processes |
| `test_online_protocols.py` | 8 | The CFT protocol over the network: a committee answers, a wrong leader output is amended, a leader that never finishes is replaced, BFT committees run as under `rank-pbft-net-v1`, batch errors, identities |
| `test_quoting.py` | 25 | Quotes from a node catalog |
| `test_regions.py` | 93 | Clustering against a naive reference; link guarantees; agreement with the parser's assignment |

**The oracle.** `tests/oracle.py` never calls the production estimators, candidate
generator, or validator. It lists every message, prices it from the link table,
enumerates every committee, leader, and plan, and identifies the first optimal plan.
Agreement between it, the estimators, and the validator (§4) is the main evidence that
the cost model is implemented as specified.

**What passing does not establish.**

- That the default prices describe real runs: checks and rankings are quoted from assumed
  lengths (§6.1), and the rates of amendment and of changes of leader are 0 until measured.
- That CFT committees agree under every backend: they run the protocol of §9.8 only under
  the `protocols-*` backends; otherwise they use the central vote counter.
- That the protocols are correct in general: the BFT protocol's tests check chosen
  scenarios and 210 random ones, and the CFT protocol's 150 random schedules (3,000 more
  were run once by hand, with no conflict). That is evidence, not a proof; neither has been
  model-checked (§9.7, §9.8).
- That the time bound of `protocols-worst-v1` holds in general: X27 checked it on one-region
  committees, with crash times on a grid (§7).
- Retransmission: a lost message is not sent again, so with losses a decision may not
  come.
- That a scenario's prices, latencies, or regions describe a real network, or that the
  published node profiles describe our nodes.
- Real deadline guarantees: the planner checks an estimate built from supplied bounds.
- That committees agree correctly on real model outputs: honest simulated members
  never err, and they vary their wording only in the few ways the workloads script.
- That a bounded plan is optimal, or that "no plan found" means infeasible.
- Performance on large workloads: timings are measurements (§7), not tests.
- Crash recovery, concurrent reservations, or persistence: nothing is durable.
- That the networked runtime works across machines or under real network conditions:
  its tests run every process on one host, where messages take well under a millisecond
  and are not lost. Retransmission does not exist, and encryption is not tested because
  there is none.
- That committees agree on real model outputs over the network: nodes compute the
  workloads with the `reference` adapter, which ranks with the workload's own check.

The full description of each test group is in `archive/docs/TESTING.md`.

## 9. Roadmap, deferred ideas, and open questions

### 9.1 Milestones 3–5

| Milestone | Deliverable | Done when |
| --- | --- | --- |
| 3. Durable local runtime | SQLite with an outbox, atomic reservations, local worker processes, restart recovery | Concurrent planners cannot oversubscribe; duplicate delivery and a restart do not duplicate attempts or results |
| 4. Distributed protocols | Authenticated transport, durable protocol replicas, Paxos and PBFT backends | Conformance and fault tests pass, including leader failure and equivocation; no conflicting commits within the fault model |
| 5. Applications and scale | One real inference adapter, performance experiments | An end-to-end demo with an explicit result policy; approximation and timing limits visible in reports |

Milestone 4 is required before claiming real CFT or BFT execution.

**Progress on milestone 4** (DEC-93, 2026-10-21). Its first step is done out of order,
before milestone 3: the networked runtime of §9.9 has the authenticated transport and runs
the chosen BFT protocol (§9.7, which replaced PBFT) between real processes, and since
2026-10-26 (DEC-97) the chosen CFT protocol (§9.8, which replaces Paxos). Still missing for
milestone 4: durable protocol replicas, encryption, and retransmission. Milestone 5's inference adapter is the place where the
`reference` adapter is replaced by model calls.

**Requirements already settled for the durable runtime** (from the first design):

- **Reservations.** Turn a validated plan into one atomic reservation: recheck versions,
  quote expiry, capacity, and deadlines, then reserve the whole batch or nothing.
- **Work that may still be running stays charged against capacity** until a stop
  acknowledgement or an enforced stop makes reuse safe. A lease expiry stops stale
  results from being accepted; it does not prove a worker has stopped.
- **Delivery can repeat.** Workers deduplicate by attempt and resend their previous
  messages. A retry is a new attempt with a new ID; votes never mix across attempts.
- **State changes and outgoing messages are written in one transaction** (an outbox),
  and a restart reconciles attempts with workers before reusing their slots.
- **One final result per task**, enforced by uniqueness constraints, never overwritten.
- **Protocols.** Single-decree Paxos per task for CFT (Lamport, "Paxos Made Simple");
  PBFT for BFT (Castro and Liskov, OSDI 1999). Both were replaced by the chosen protocols,
  §9.8 and §9.7 (DEC-70, DEC-68). Messages bind the task, attempt,
  membership epoch, input digest, policy, and sender. During a partition, stop without
  a commit; never lower the threshold.
- **No exactly-once claim for external side effects.** Tasks are pure computations.

### 9.2 Deferred: failure-domain diversity (D1)

A committee tolerates `f` faulty members, which assumes they fail independently.
Nothing enforces that, and message prices reward putting a whole committee in one
region, where members are most likely to fail together.

Sketch: an optional `failure_domain` per agent (the region is a natural default), and a
rule that at most `f` members of a committee share one. It is a filter on candidates
and a check in the validator, and it changes the scenario schema. Revisit before real
workers are admitted.

### 9.3 Known gaps

- A bounded plan is not proven optimal, and large batches have no quality bound. When tasks
  compete for the same cheap agents, a greedy rule that keeps each committee in one region
  found plans 0.4 to 2% cheaper on average (up to 3.5%) than the planner's, because the pool
  holds too few alternatives per task: every task's cheapest committees use the same few
  agents, so SCIP's plan was the greedy plan in 5 of 6 batches checked (§7, X23). Against
  the true optimum, on batches of 10 to 26 agents, plans were 3.1% above on average and 12% at
  worst, for the same reason (§7, X25). On realistic batches of 500 and 1,000 agents, the
  one-region rule was cheaper in 18 of 50 batches, by at most 1.2%, and SCIP's plan was at most
  1.5% cheaper than the greedy plan (§7, X26). Under the default model the gap to the optimum
  grew to 5.9% on average and 26% at worst (X28): a one-slot cheap node is worth more as a BFT
  member, where it runs and ranks, than as a CFT checker, but every CFT committee in the pool
  takes it as a checker. A pool with committees that avoid each task's contested nodes would
  close it; nothing of the kind is built.
- A large batch can end `UNRESOLVED` at the solver's time limit while a valid plan
  within 0.2% of the pool's lower bound is in hand (§7, X19; O16). `--accept-feasible`
  or a longer `solver_time_limit_ms` avoids it. Over seeds it is not rare: 4 of 48 batches
  of 1,000 to 10,000 agents, all at 1,000 or 2,000 (§7, X24).
- The default cost model prices the protocols' fault-free path (§2, DEC-102). Its check and
  ranking quotes rest on assumed lengths (§6.1), and the rates of amendment rounds and
  changes of leader are 0 until E1 measures them, so it understates tasks whose members
  disagree or whose leaders fail. A change of leader is priced from the planner's leader.
  The worst case (`protocols-worst-v1`) makes the examples' 1 s deadlines and CFT budgets
  infeasible; its CFT time bound is loose (the latest simulated decision was 64–82% of it,
  X27), and it prices checks and rankings as runs.
- The experiments before 2026-10-26 (§7, up to X26) were made under the superseded Paxos
  and PBFT prices (`textbook-v1`). E3 and E2 are repeated under the default as X28 and X29;
  the other records are not.
- The BFT protocol with rankings to every member (`bft_rank_broadcast.py`, §9.7, DEC-153) sends
  `n(n − 1)` rankings and up to `(n − 1)(n − 2)` forwards where the planner prices `n − 1`, under
  every cost model, so its planned cost understates the messages it sends. Its time bound is
  unchanged in the fault-free case (it decides when `bft.py` does) but not checked when a primary
  is refused, which costs a view change after the ranking deadline.
- In BFT, one crashed member of any kind costs about a second when `ranking_wait` is at the
  minimum DEC-99 assumes, because that minimum assumes nothing about when the primary's own
  ranking ended (X27). A tighter safe value would use the primary's own run and ranking.
- Since DEC-60 (2026-10-16) votes count only identical outputs. With the central
  collector, a committee task whose honest members word their output differently fails
  (`NO_MATCHING_QUORUM`) or waits for the deadline. BFT committees under a protocol backend
  decide such tasks by ranking; CFT committees under `protocols-sim-v1` or
  `protocols-net-v1` do too, through checks and the amendment round.
- The protocol backends do not resend lost messages, and a member that lacks a decided
  bundle, an output or a version does not fetch it (§9.7, §9.8, "Implementation"). Ranking
  runs and checks have one fixed duration each and are not drawn from the latency model.
- The networked runtime (§9.9) is a first step. Messages are signed but not encrypted;
  nothing is durable, so a node or orchestrator that restarts loses its tasks; a lost
  message is not sent again; nodes compute the workloads with the `reference` adapter,
  not a model; unauthenticated connections are not limited; a node does not check its own
  slot count; and the orchestrator is a single process that every run depends on. A node
  that fails to reach a party treats it as down for 0.5 s and drops what it sends there
  meanwhile, so a run started within that time of the last one, on the same nodes, can lose
  its replies or completions (X27). Its tests run on one host only.
- Derived regions rest on distance, not measured latency. Regions are recomputed from
  scratch each time; nothing keeps them stable when agents join or leave.

### 9.4 Open questions

These wait for the user. DECISIONS.md §2 has the full wording and the recommendation
on record for each.

| # | Question |
| --- | --- |
| O6 | The responsiveness target: typical numbers of agents and tasks, the largest `f`, and the planning time allowed |
| O13 | Should the planner offer a deadline check based on probability or order statistics, alongside the worst case? |
| O14 | Should an isolated agent join a nearby region instead of forming its own? |
| O15 | Many regions with binding deadlines are slow: limit the regions, make the deadline step cheaper, or both? |
| O16 | With the bounded search, should a valid plan be accepted when the solver reaches its time limit before proving it best over the pool? |
| O17 | The scope of the protocol work: simulate Paxos and PBFT messages in the existing engine, or start the milestone 4 implementation; the normal case only, or leader failure too? Started on 2026-10-17 as the recommendation on record (DEC-69, not reviewed): the BFT protocol simulated in the engine, with the change of primary. On 2026-10-21 the milestone 4 side was started too, at the user's request (DEC-93, not reviewed): the networked runtime of §9.9. |
| O18 | Answered on 2026-10-17 by DEC-70: the user's propose, amend, rate, §9.8. (The question was: which method should a CFT committee use to agree when correct members give different outputs?) |
| O19 | Should agents carry a measured proficiency per task type, and what should it be used for? |
| O20 | Answered on 2026-10-17 by DEC-68: the protocol of §9.7. (The question was: what is the BFT protocol, given that textbook PBFT has the same matching problem as Paxos?) |
| O21 | Answered on 2026-10-17 by DEC-70: only the leader runs the task at the start; the other members check its output and write their own version only when they disagree (§9.8). (The question was: how many members should run the task at the start: all `2f+1`, as priced today, or only as many as the support the task requires, with the rest standing by?) |
| O23 | Answered on 2026-10-12 by DEC-56: no. The orchestrator sends the task to the committee and takes no further part in the agreement. (The question was: with a trusted orchestrator collecting the answers, should a CFT committee use the same collector, with no member leader and no protocol messages?) |
| O24 | Answered on 2026-10-16 by DEC-60: there are no keys. Answers are compared as written, identical answers match, and answers that differ go to the ranking stage of the protocol proposals; grouping by meaning remains a proposal in §9.6. (The question was: how are answers compared for an open-ended task, which has no natural key?) |

Still to be settled by later milestones: who chooses the regions and measures the link
tables, and how often; whether deadlines stay estimate-based; whether fault tolerance
must extend to the orchestrator and its storage; and what admission rules justify the
assumed bound on faulty members.

### 9.5 Proposed BFT protocol: seal, match, choose

**Replaced as Claude's recommendation on 2026-10-13 by §9.6**, which keeps the idea,
uses PBFT unchanged for the agreement, and corrects the match rule (for `f ≥ 2` liars
could make a key *matched* against a larger group of honest members). This section is
kept for the record and for its surveys, which §9.6 relies on.

**Keys removed on 2026-10-16 (DEC-60).** This version was written when a result policy
gave each answer an *agreement key*. There are none any more: answers are compared as
written, and two answers match only when identical. Read *key* below as *the answer as
written*. The policies it names, `final-answer-v1` and `test-agreement-v1`, no longer
exist, and its proposal to match on a decision part of the answer (item 1 of "What
follows for this proposal") was not taken up.

**Status: Claude's proposal of 2026-10-12 for open question O20. It is not chosen, not
implemented, not simulated, and not model-checked.** It follows three decisions of the
user: the orchestrator is trusted and members are third parties (DEC-52); no member is
trusted, the primary included (DEC-55); and the orchestrator sends the task to the
committee and takes no further part in the agreement (DEC-56). It replaces the earlier
proposals recorded under O20. Its numbers come from X21 (§7). For a task whose answer is
free text it gives only its weakest grade; see "Tasks without a single comparable
answer" below.

#### The idea

PBFT lets a committee agree despite a primary that lies, but it assumes that every
honest member computes the same result. LLM members do not. If members vote on whether
an answer is good, honest members can disagree for ever and the committee may never
decide.

Here members never vote on whether an answer is good. Each gives its opinion once, as
signed data: a sealed answer, and later a ranking if one is needed. The primary packs
this data into a **bundle**, and the members vote only on whether the bundle is well
formed and counted correctly. That check gives the same verdict at every honest member,
so a correct bundle always gets its votes. The result is computed from the agreed
bundle by a fixed rule.

#### Parties, sizes, and terms

- **Client**: submits the task and receives the result. **Orchestrator**: trusted;
  dispatches and then only receives completion notices. **Members**: `n` third-party
  agents, of which at most `f` lie. Members of one operator count as one.
- **Primary**: the member that collects and proposes in the current **view** (one
  attempt to decide). The other members are backups. The dispatch fixes the order in
  which members become primary.
- **Key**: the part of an answer that is compared (§5, result policies). An open-ended
  task has no key. (Removed by DEC-60 on 2026-10-16: answers are now compared whole,
  as written.)
- **Seal**: a signed digest of a member's answer and a random salt. It fixes the answer
  without showing it. **Reveal**: the answer and the salt.
- **Certificate**: `q` signed votes for the same bundle.

| Size | Meaning | Value | `f = 1`: `n = 4` | 5 | 6 | 7 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `q` | votes that decide (quorum) | `⌈(n + f + 1) / 2⌉` | 3 | 4 | 4 | 5 |
| `b` | fewest answers, and ballots, a bundle may count | `n − f` | 3 | 4 | 5 | 6 |
| `m` | matching answers for the top grade | `⌊n / 2⌋ + 1` by default | 3 | 3 | 4 | 4 |

`n ≥ 3f + 1` is required. `q` protects agreement: any two groups of `q` share an honest
member. `m` sets how much independent support the top grade needs, and is a setting.
The two need not be equal, because agreement no longer rests on `m`.

#### Messages

Every message is signed. Only the reply and the completion notice leave the committee.

| # | Message | From, to | Carries |
| ---: | --- | --- | --- |
| 1 | dispatch | orchestrator to every member | the task, the result policy, the committee and its keys, the order of primaries, `f`, the deadline, the time limits |
| 2 | seal | member to primary | the member's seal |
| 3 | seal set | primary to members | at least `b` seals |
| 4 | reveal | member in the seal set to primary | its answer and salt |
| 5 | candidates | primary to members | the answers to rank (only when a ranking is needed) |
| 6 | ballot | member to primary | a ranking that names the candidate set |
| 7 | proposal | primary to members | the bundle and its result |
| 8, 9 | vote 1, certificate 1 | member to primary, primary to members | |
| 10, 11 | vote 2, certificate 2 | member to primary, primary to members | the result is decided |
| 12 | reply | member to client | the result, its grade, certificate 2 |

A view that decides uses 8 message hops between the primary and each backup, or 10
when a ranking is needed.

#### Steps

**Dispatch.** The orchestrator sends message 1 and is done. Every member runs the task
at once, from the task alone, and seals its answer. A member that cannot answer seals
an abstention.

**Stage 1, match** (the first `f + 1` views). The primary collects seals until it has
all `n`, or at least `b` when the seal time limit ends, and sends the seal set. Members
in the set reveal. If some key has at least `m` votes among the revealed answers, the
primary proposes the bundle with that key as the result, and messages 8 to 12 follow.
Otherwise it sends a signed *pass*, and the next primary takes over at once. In stage 1
only a matched result is a valid proposal. A task without keys skips stage 1.

**Stage 2, choose** (later views). The primary collects seals and reveals as before and
applies the decision rule below. If the rule needs a ranking, it sends the candidates
and collects ballots first.

**Decision rule**, computed from the bundle alone:

1. A key with at least `m` votes wins. Grade: *matched, k of n*.
2. Otherwise, if exactly one key has at least `f + 1` votes, it wins. Grade: *largest
   group, k of c counted*. At least one honest member gave it.
3. Otherwise the candidates are the keys with at least `f + 1` votes, or every counted
   answer when there are none or the task has no keys. The candidate with the best
   median place over the counted ballots wins. Grade: *ranked*.

If every counted reveal is an abstention, the result is *no answer*. Ties go to the
smallest digest of the answer joined with the seal set's digest. A backup cannot know
that value when it seals; a lying primary can influence it. The median is the lower
median.

**What a member checks before vote 1.** All of it is mechanical:

- the proposal is the first from this view's primary, and the view is justified;
- the seal set has at least `b` seals from distinct members, and is the one this member
  received in this view;
- every counted answer matches its seal and passes the result policy's format check,
  and at least `b` seals have a reveal;
- there are at least `b` ballots from distinct members when a ranking is used, each
  naming this candidate set and ranking all of it;
- the result and grade are what the decision rule gives, and the stage allows the grade.

**What a member's model is shown.** Before sealing: the task only. For a ballot: the
task, its requirements, and the candidates without authors, in digest order; for a task
with keys only the keys. No prompt mentions that members may lie.

**Change of primary.** A member asks for the next primary when its view timer ends, on
a pass, or on an invalid message from the primary, which it attaches as evidence. It
sends the request to every member (until 2026-10-13: to the next primary only) with
certificate 1 for the latest bundle it holds one for. The next primary acts on `q`
requests and shows them. If any carries a
certificate, it must propose that bundle again, taking the latest view; this is PBFT's
rule and keeps a decided result from being replaced. Otherwise the view starts from the
seals. A member reuses its seal in every view and ranks a candidate set once.

**End.** A member that holds certificate 2 replies to the client and sends its
completion notice, with its own seal and reveal, to the orchestrator. The client
accepts one valid certificate, or `f + 1` matching replies. At the deadline without a
decision, members report *no decision*.

**Details added on 2026-10-13**, when the steps were explained to the user:

- The client learns the committee and its keys from the membership notice it already
  receives from the orchestrator (`K_t`, §2.1). Without them it can neither check a
  certificate nor count replies.
- A seal's digest also covers the run's identifier and the member's identifier, so a
  seal cannot be reused for another task or passed off as another member's.
- A member reveals only to a seal set that the view's primary signed, that holds at
  least `b` validly signed seals of distinct members, and that holds its own seal. It
  accepts one seal set in a view. A member that is left out does not reveal, so its
  answer stays hidden for later views.
- For a task with keys the result is the winning key together with one output: of the
  counted answers with that key, the one that the tie rule puts first.
- A member that never seals makes the primary of view 1 wait for the whole seal time
  limit. Sending the seal set as soon as `b` seals have arrived would be faster but
  leaves out a slow honest member, and at four members a match needs every counted
  answer. Which of the two to use is a setting that is not chosen.
- The proposal carries every counted answer and is the largest message. Message prices
  do not depend on size (§2.1).

**Rules added on 2026-10-13, which the proofs below need.** Writing the proofs showed
that three rules were missing and four were loose.

- *Missing.* A member that has asked for view `v` sends no vote in any earlier view.
- *Missing.* A change request goes to every member, not only to the next primary, and a
  member that has decided answers it with certificate 2. Otherwise members that decided
  under a lying primary fall silent and the others can no longer collect `q` requests.
- *Missing.* A bundle proposed again under a certificate is checked like any other,
  except that the certificate takes the place of the check that the seal set is the
  one received in this view.
- *Loose.* A change request for view `v` carries the certificate 1 of the latest view
  the member holds one for, and only from a view before `v`.
- *Loose.* Views end at fixed times. View `v` ends no later than the seal time limit
  plus `v` view lengths after the member received the dispatch, by its own clock. A
  view may end sooner, on a pass, on evidence, or with a decision.
- *Loose.* The order of primaries lists every member once.
- *Loose.* The match threshold must satisfy `n / 2 < m ≤ n − f`. The default does.

#### Why each part is there

| Part | Reason | Taken from |
| --- | --- | --- |
| Members vote on the bundle, not on the answer | A mechanical check is the same for all honest members, so progress does not depend on models agreeing; left to negotiate, LLM agents reached valid agreement in 41.6% of 600 runs without liars, mostly failing by timeout | PBFT's treatment of non-deterministic values; arXiv 2603.01213 |
| Every member answers before any exchange | Independent drafts raise accuracy, and matching then means something | arXiv 2502.19130, 2507.14928 |
| Seals | Without the help of a lying primary, a member cannot copy an answer or fit a lie to the honest answers | commit and reveal |
| Match first, with no model call | The strongest evidence is also the cheapest, and no model reads another's text | the collector of §5; arXiv 2601.22290 |
| Only matched results in the first `f + 1` views | A lying primary cannot settle for a weaker result while a match exists; one of those primaries is honest | new |
| Largest group, then ranking | The committee still decides when answers differ (DEC-50) | arXiv 2601.22290, 2507.14928 |
| Ballots are rankings, combined by the median | Rankings from different models can be compared, scores cannot; liars are fewer than half of the counted ballots, so they cannot move a median outside the honest range; ballots that approve any number of candidates left 59% of cases undecided | arXiv 2507.14928, 2502.19130 |
| A member's opinion is never weighted by what it says about itself | Stated confidence can simply be set to the maximum | arXiv 2605.09076 against 2511.10400 |
| One ranking, no debate or amendment rounds | More rounds lowered accuracy, and every exchange of text is a way to persuade | arXiv 2502.19130 |
| Prompts do not mention liars | That warning alone lowered agreement from 75.4% to 59.1% | arXiv 2603.01213 |
| Votes go through the primary with certificates | `8(n − 1)` messages where PBFT needs `2n(n − 1)`: 24 and 24 at four members, 48 and 84 at seven | arXiv 2505.05103, HotStuff |
| An abstention is a valid answer | A member that cannot answer should not guess | arXiv 2607.10811 |

#### Guarantees, and when they hold

Conditions: **L**, at most `f` members lie; **S**, signatures and digests cannot be
forged and the dispatch is authentic; **T**, every honest member finishes its run and
its ranking within their time limits, and messages between honest members arrive
within the hop limit, from the dispatch on, with clocks that measure the limits
alike; **D**, the deadline leaves time for `2f + 2` views.

| Guarantee | Needs | Why |
| --- | --- | --- |
| One result: honest members never decide differently, and the client never accepts two results | L, S | Two bundles cannot both collect `q` votes in a view, and a decided bundle is carried into every later view |
| Nothing is forged or miscounted | S, if the client rechecks the bundle; otherwise L and S | Every counted answer and ballot is signed, and the result is a fixed function of the bundle |
| Honest answers are independent of each other | none | An honest member seals before it is shown anything |
| *Matched* means at least `m − f` honest members reached the key independently | L, S | At most `f` of the `m` are liars |
| If at least `m` honest members share a key, the result is that key, graded *matched* | L, S, T, time for `f + 1` views | Stage 1 admits no other result, and one of its primaries is honest |
| A result is always decided | L, S, T, D | The first honest primary of stage 2 can always build a valid bundle, and every honest member votes for it |
| The protocol always ends | none | Each member stops at the deadline by its own clock |
| Cheating by sending two different messages leaves proof | S | Both carry the sender's signature |

None of these depends on honest members agreeing with each other or judging well.

**Correctness by kind of task** (added on 2026-10-13, when the user asked which tasks
are guaranteed to be decided and right). A result is decided for every kind when L, S,
T and D hold. Whether it is right depends on the kind:

| Kind of task | Example in this repository | The result is right |
| --- | --- | --- |
| The task carries a check that code can run | `code-function-v1` under `test-agreement-v1`, which rejects a program that fails a test | always, as far as the check goes: an answer that fails is never counted. This needs only S if the client repeats the check, whatever the number of liars. If no counted answer passes, the result is *no answer* |
| Honest members run a fixed program, so all give the same key | `sum-int-v1` | when L and S hold: the right key has at least `n − 2f ≥ f + 1` votes in every valid bundle and a wrong key at most `f`, so no step of the decision rule can pick a wrong key. This is the classical guarantee |
| One right answer, given by a model | `math-answer-v1` under `final-answer-v1` | only if at least `m` honest members are right (with L, S, T and time for `f + 1` views). A *matched* result is wrong only when at least `m − f` honest members make the same mistake; nothing in the protocol prevents that |
| Free text | none | not defined. Only the property of *ranked* holds (see "Tasks without a single comparable answer") |

A check covers only what it tests: under `test-agreement-v1` a program that is wrong on
inputs that are neither tests nor probes still passed. In the simulator every honest
member of the math workload is right by construction; real models are not, which is why
that workload is in the third row. Since DEC-60 (2026-10-16) both policies named in the
table are gone: a program that fails a test is a valid answer, and math answers match
only when written identically, so the first and third rows no longer describe the
simulator.

What is **not** guaranteed:

- **That the result is right.** *Matched* is wrong when `m − f` honest members make the
  same mistake. Models of one family make mistakes together, so a committee should mix
  families.
- **Much below the top grade.** With four members, *largest group* and *ranked* can be
  swung by one honest mistake together with one liar, most easily when the liar is the
  primary, because a primary chooses which answers and ballots are counted and may
  leave out `f` honest ones. The grade tells the client which kind of result it has.
- **Anything when more than `f` members lie**, which one operator with several accounts
  can bring about.
- **A decision under bad timing.** Then the result is *no decision*, never two results.

**What liars can still do** within the bound: stall up to `f` views in all, since each
liar is primary once in the first `n` views;
lower the grade when honest answers do not all match; settle a split between honest
ballots; put up to `f` candidates into a ranking, written to look best; and, when a liar
is primary, learn up to `n − q` honest answers (`f` at the smallest size) before the
liars seal in that view, or all of them at the price of that view, after which liars
that had not sealed can fit their answers to the honest ones. The worst-case figures below already assume liars that know
the honest answers.

#### Proofs

Added on 2026-10-13 at the user's request. These are proofs by hand. They are not
machine-checked, and the protocol has not been model-checked.

**Setting.** `n ≥ 3f + 1`, `q = ⌈(n + f + 1) / 2⌉`, `b = n − f`, `n / 2 < m ≤ n − f`.
L, S, T and D are the conditions above. T is meant from the dispatch on, and includes
that members' clocks measure the time limits alike: nothing in the protocol brings
members back into one view after a period of bad timing. An honest member follows the
steps. Three facts are used: `2q ≥ n + f + 1`; `q ≤ n − f`, because `n ≥ 3f + 1`; and
`q ≥ 2f + 1 > f`.

**Lemma 1 (overlap).** Any two sets of `q` members share an honest member.
*Proof.* They share at least `2q − n ≥ f + 1` members, and at most `f` lie. ∎

**Lemma 2 (one bundle a view).** In one view, certificate 1 exists for at most one
bundle. *Proof.* Two certificates give two sets of `q` voters. By Lemma 1 an honest
member voted for both bundles, but an honest member sends one vote 1 a view. ∎

**Lemma 3 (a decided bundle stays).** If certificate 2 exists for bundle `B` in view
`v`, every certificate 1 of a later view is for `B`. *Proof.* By induction on the later
view `v'`; assume the claim for every view between `v` and `v'`. A certificate 1 for a
bundle `B'` in `v'` holds an honest vote, because `q > f`. That member checked the
justification: a set `R` of `q` change requests for `v'`, with `B'` the bundle of the
certificate of the latest view in `R`, if `R` holds one. By Lemma 1, `R` and the `q`
signers of certificate 2 share an honest member `h`. `h` sent its vote 2 in `v` before
its request for `v'`, since it sends no vote in an earlier view after asking. It
therefore held certificate 1 for `B` in `v` when it asked, and its request carries a
certificate of a view from `v` on. So the latest certificate in `R` is of a view `w`
with `v ≤ w < v'`. It is for `B`: by Lemma 2 if `w = v`, and by the assumption
otherwise. Hence `B' = B`. ∎

**Theorem 1 (one result; needs L and S, no timing).** Honest members never decide
different bundles, and a client never accepts two results. *Proof.* Take certificates 2
for `B` in `v` and `B'` in `v'`, `v ≤ v'`. Each holds an honest vote 2, whose sender
held certificate 1 for that bundle in that view. If `v = v'`, Lemma 2 gives `B = B'`;
otherwise Lemma 3 does. A client accepts a certificate 2, or `f + 1` equal replies, of
which one comes from an honest member that holds a certificate 2. ∎

**Theorem 2 (nothing forged or miscounted; needs L and S, or S alone if the client
checks the bundle).** In a decided bundle every counted answer was sealed and revealed
by the member named, at least `b` are counted, and the result is what the decision rule
gives. *Proof.* Every certificate 1 holds an honest vote, and that member ran the
checks, also for a bundle proposed again. The checks use only the bundle, the dispatch
and the keys, so a client can repeat them. ∎

**Theorem 3 (what *matched* means; needs L and S).** If the result is *matched* on key
`K`, at least `m − f` honest members sealed `K`, each before it saw another answer.
*Proof.* The bundle counts at least `m` answers with key `K` from distinct members
(Theorem 2). At most `f` are liars. An honest member seals before it is shown
anything, and the digest binds the answer it reveals. ∎

**Theorem 4 (a task with a check that code can run; needs S if the client repeats the
check, L and S otherwise).** A decided result passes the check. *Proof.* The check is
part of the result policy's validation, so an answer that fails is not counted
(Theorem 2), and the result is a counted answer. ∎

**Theorem 5 (a fixed program; needs L and S).** If every honest member seals the same
key `K`, no decided result is another key. *Proof.* A valid bundle counts at least
`n − f` answers of distinct members, so at least `n − 2f ≥ f + 1` honest ones, all with
key `K`. Any other key has at most `f` votes. Step 1 of the rule needs `m > f` votes
and step 2 needs `f + 1`, so neither can pick another key, and step 2 picks `K` if
step 1 does not. Step 3 is never reached. Theorem 2 carries this to the decided
result. ∎

**Theorem 6 (`m` honest members share a key; needs L, S, T and time for `f + 1`
views).** If at least `m` honest members seal key `K`, the decided result is `K`,
graded *matched*. *Proof.* (i) In stage 1 only a *matched* bundle is valid. A bundle
matched on another key needs `m` answers of members outside those honest `m`, and
there are only `n − m < m` of them. So every certificate of stage 1 is for a bundle
with result `K`. (ii) The first `f + 1` primaries are distinct, so one is honest. In
its view, by T, it has `q` change requests (`q ≤ n − f`) or is the first primary. It
proposes a certified bundle again, which by (i) has result `K`, or it collects every
honest seal and reveal, finds at least `m` answers with key `K`, and proposes that.
Every honest member votes, `q ≤ n − f` votes form each certificate, and the bundle is
decided. (iii) By Theorem 1 nothing else is decided. ∎

**Theorem 7 (a result is decided; needs L, S, T and D).** Every honest member decides
by the end of view `2f + 2`. The result may be *no answer*. *Proof.* Views `f + 2` to
`2f + 2` have distinct primaries, so one, of view `v*`, is honest. If some honest
member decided earlier, every other honest member asks for a view at the next fixed
end, is answered with certificate 2, and decides. Otherwise all `n − f ≥ q` honest
members ask for `v*`, and the primary has `q` requests. If one carries a certificate,
the primary proposes that bundle again; it passes the checks at every honest member,
because they depend only on the bundle. If none does, the primary collects every
honest seal and reveal, at least `b` of them, and applies the rule. The rule always
gives a result: step 1 or step 2 names a key, or step 3 ranks a non-empty set of
candidates over the at least `b` honest ballots, or every counted reveal is an
abstention. Stage 2 allows every grade. All honest members vote twice and decide. ∎

**Theorem 8 (what *ranked* means; needs L and S).** In a ranking, a candidate's median
place lies between the best and the worst place that the counted honest ballots give
it. So a candidate that every honest member ranks first wins, and one that every
honest member ranks last does not. *Proof.* Let `c ≥ n − f ≥ 2f + 1` ballots be
counted, at most `f` from liars. The lower median is the `⌈c / 2⌉`-th smallest place.
At most `f < ⌈c / 2⌉` places lie below the best honest place, so the median is not
below it. At least `c − f ≥ ⌈c / 2⌉` places are at or below the worst honest place, so
the median is not above it. If all honest ballots put `X` first, its median is 1 and
every other candidate's is at least 2. If all put `X` last of `k`, its median is `k`
and every other candidate's is at most `k − 1`. ∎

**Not proved, and not claimed.** That the result is right when a model gives the
answer; what liars can learn, since a seal hides an answer from the other members but
not from a lying primary that receives the reveals; and progress after a period of bad
timing.

#### Sizes for one liar

Honest answers right, and so matching, 90% of the time, independently (X21):

| Members | Match needed | A match exists | *Matched* is wrong, at worst |
| ---: | ---: | ---: | ---: |
| 4 | 3 | 72.9% | 2.80% |
| 5 | 3 | 94.8% | 5.23% |
| 6 | 4 | 91.9% | 0.86% |
| 7 | 4 | 98.4% | 1.58% |

"At worst" assumes that every honest mistake is the same and the liar backs it.
Earlier versions under O20 held 3 of 5 and 4 of 7 to be unsafe without a trusted
counter. They are usable here because agreement rests on the quorum `q`, not on the
match threshold.

#### Worked examples

Four members in the order A, B, C, D; one liar; three matching answers needed.

| Case | What happens | Result |
| --- | --- | --- |
| A, B, C answer 42; D lies or is silent | View 1: A counts three votes for 42 | 42, *matched, 3 of 4*; 8 hops, 24 messages |
| A lies and stalls after collecting the reveals | View 1 times out; view 2: B counts 42 from B, C, D | 42, *matched, 3 of 4* |
| A and B answer 42, C slips to 41, D is silent | Views 1 and 2 pass; view 3: C counts 42, 42, 41, and only 42 has two votes | 42, *largest group, 2 of 3* |
| A and B answer 42, D slips to 41, and C lies, as third primary | Views 1 and 2 pass; view 3: C counts its own 17, A's 42 and D's 41, leaves out B, and counts the ballots of A, D and itself; 42 and 41 both have a median place of second | 42 or 41 by the tie rule, *ranked* |

#### Cost against the present model

- **Messages.** 8 hops on the primary's links in the normal case, 10 with a ranking.
  The planned BFT agreement cost is `4(n − 1)` such hops (§2.2), so the present budget
  covers the first view for every `n ≥ 4`. At four members the normal case is 24
  messages, the number priced today. Later views are not priced.
- **Compute.** Every member runs the task once, as priced today, and gives at most one
  ranking per candidate set, which is not priced.
- **Latency.** The estimate counts 5 hops (§2.4) and would need 8 or 10.
- **Planner.** The choice of primary by link prices and the committee size `3f + 1`
  can stay. The scenario format (`operator`, `m`, a minimum grade) and the simulator's
  collector would change.

#### Tasks without a single comparable answer

Added on 2026-10-13, after the user said that the protocol "does not work for tasks that
do not have a single number answers" and asked whether the existing works had been
checked for what they support. They had not been; the table below is that check.

**What holds, and what does not.**

- A key is any part of an answer that the result policy can compare exactly (§5): a
  number, a choice or label, extracted fields, or what a function returns on its tests.
  Matching works for all of these.
- A task whose answer is free text (a summary, an essay, a plan, advice) has no key.
  The protocol skips stage 1 and decides by ranking. The agreement guarantees are
  unchanged, because none of them depends on keys. What is lost is the evidence: the
  only grade is *ranked*.
- *Ranked* guarantees this much. Honest ballots are more than half of the counted
  ones (at least `n − 2f` of `n − f`), so a candidate's median place lies between the
  best and the worst place that honest ballots give it. An answer that every honest
  member ranks first wins, and one that every honest member ranks last cannot.
  Wherever honest members differ, liars can settle the result.

**What the papers support.**

| Work | Tested on | How answers are compared | Free text |
| --- | --- | --- | --- |
| arXiv 2603.01213 | an integer from 0 to 50 | identical values | no |
| arXiv 2507.14928 | 100 MMLU-Pro questions (multiple choice) | evaluators score each answer on five criteria; geometric median | possible by design, not tested |
| arXiv 2605.09076 | math and commonsense sets, answers taken out by a parser | each agent's model scores the others from 0 to 1 | no; scope is "objectively verifiable answers" |
| arXiv 2511.10400 | GSM8K (number), CommonsenseQA (choice), XSTest (safe or unsafe) | identical answers grouped, highest mean confidence | no |
| arXiv 2505.05103 | its own poetry, advice, logic and code questions | a follower votes against the leader if its own answer is better; how is not said; 15 volunteers scored | tested, method undefined |
| arXiv 2601.22290 | three enterprise workloads, split into small actions | embedding clusters at cosine 0.85, largest cluster, a model picks inside it | compared, but tasks without an objectively correct answer are excluded |
| arXiv 2502.19130 | multiple choice, and short spans (SQuAD 2.0) | agents vote for a numbered solution | the method does not need matching; long text not tested |
| arXiv 2502.16565 | grid cells, node sets, contribution levels | majority vote on actions | no |
| arXiv 2602.19843, 2607.10811 | fault injection; a position paper | no agreement method | not applicable |
| arXiv 2607.26212 | a survey of 97 systems, not an experiment | majority vote in 46.4%, consensus in 20.6%, a judge weighing arguments in 13.4%, scoring in 10.3% | says open tasks rely on weaker stand-ins such as a judge model |
| arXiv 2606.07316 (H-CSC), outside the user's list | claims to verify; each answer is a verdict label, evidence and a free-text reason; `n ≥ 3f + 1` | a vote on the label, and embedding distance between the reasons | tried, and found not to help (below) |
| GenLayer's equivalence principle, outside the list, deployed | set per contract | validators repeat the task and compare the fields that carry the decision, or judge the leader's output against stated criteria; a majority accepts or the leader changes | yes, by stated criteria; no guarantee when honest validators differ |
| arXiv 2311.17311, outside the list | summaries, open questions, math, code | one model reads all candidates and picks the most consistent | yes; "the most consistent response is not necessarily the best one" |

None of them shows agreement on free text with a guarantee. Three findings of H-CSC
bear on this proposal. Honest free-text reasons lay further apart (0.992 rad at the 90th
percentile) than its acceptance radius (0.65 rad), while 90% of its evasive attacks fell
inside it, so distance between embeddings did not separate honest text from attacks.
Agreement on meaning committed no task that a vote on the label did not. A tighter
output format cut the honest spread about twenty-fold.

**What follows for this proposal** (Claude's proposals, none chosen; O24):

1. **A decision part and a free part.** The task's result policy names the fields that
   must agree (a verdict, a choice, extracted values, a list of findings, results on
   tests) and what may vary. Members match on the fields, and the text travels with
   them. `final-answer-v1` already works this way. Many tasks that look open have such
   a part. (Not taken up: DEC-60 removed agreement keys on 2026-10-16, and with them
   `final-answer-v1`; answers are compared whole.)
2. **Mechanical screens before a ranking.** Format, required fields, length, and tests
   where the task has them remove candidates by rule, the same at every honest member.
   H-CSC found a plain rule on the text better at catching attacks than a trained
   encoder.
3. **Criteria in the task.** The dispatch states what a good answer must contain, and
   every ballot is made against it, so honest judges share a standard.
4. **No matching of free text by embeddings**, for the H-CSC result above.
5. **Optional and untested: a middle grade, *matched in meaning*.** Each ballot also
   says, for every pair of candidates, whether the two give the same answer under the
   task's criteria. A pair counts as the same when more than half of the counted
   ballots say so, and a group of at least `m` answers that are the same pair by pair
   gives the grade. Liars cannot join or split a pair on which honest members agree.
   It is likely to work for answers of a sentence or two and to fail for long text,
   where honest answers differ widely; it has to be measured on real outputs first.
6. **For free text with none of these, say what the result is:** a choice among
   candidates that were written independently, graded *ranked*. A larger committee is
   what makes that grade worth more.

#### Relation to existing work

Added on 2026-10-13 at the user's request. Every part of the protocol has a known
source. The search behind this section was a handful of queries, not a full review.

| Part | Closest existing work | What differs here |
| --- | --- | --- |
| Agree on a bundle of signed inputs, then compute the result by a fixed rule | PBFT, section 4.6 on non-determinism (1999): "the primary obtains authenticated values proposed by the backups, concatenates 2f+1 of them with the associated request, and starts the three phase protocol for the concatenated message. Replicas choose the value by a deterministic computation ... e.g., taking the median". Chainlink's off-chain reporting protocol (2021): a leader gathers signed observations into a report, and the median cannot be moved "outside the range of observations submitted by correct oracles" | the inputs are model answers and rankings, the rule has three steps and grades, and answers are sealed |
| Members vote only on a property that code can check | external validity in asynchronous Byzantine agreement (Cachin, Kursawe, Petzold, Shoup, 2001) | none; it is that idea |
| Two votes, and a change of primary that carries certificates | PBFT | votes go through the primary, as in HotStuff |
| Seals | commit and reveal. For LLMs: arXiv 2602.08229 seals evaluators' scores, and a patent application seals providers' responses against copying (both known here only from search summaries) | applied to the members' answers inside a round with an untrusted primary |
| Match threshold and graded results | arXiv 2601.22290 (share of the largest cluster as confidence); arXiv 2606.07316 (three typed outcomes: agreement on meaning, agreement on the label, abort) | the lowest grade is still a decision, not an abort (DEC-50) |
| Rankings combined by a median | arXiv 2507.14928 (scores, geometric median); arXiv 2502.19130 (ranked voting) | places, not scores, because scores of different models are not comparable |
| A leader proposes and the others judge the proposal | arXiv 2505.05103; GenLayer | deliberately not done here |

**The closest LLM work is arXiv 2606.07316 (H-CSC).** It also assumes `n ≥ 3f + 1`,
certifies with `2f + 1` signers, grades its outcomes, and proves agreement. It has no
leader: every member sends its proposal to all by reliable broadcast. It does not hide
proposals, and studies an adversary that reads the honest ones first. It aborts when
its conditions fail, and it was tested on real models, which this proposal was not.

**What the works that call themselves Byzantine-tolerant prove** (checked on
2026-10-13, when the user asked whether any of them guarantees it). The classical
guarantee is: with at most `f` liars among `n ≥ 3f + 1` members and a stated timing
model, honest members never decide differently (agreement), they do decide
(termination), and the decision has a stated property (validity), each with a proof.

| Work | Its own wording | What is proved | The classical guarantee |
| --- | --- | --- | --- |
| arXiv 2507.14928 | "Byzantine-robust" | no theorem. It assumes an honest majority of workers and of evaluators, a synchronous network, reliable broadcast and a blockchain, and cites the geometric median's tolerance of fewer than half | no; agreement is taken from the broadcast and the chain |
| arXiv 2605.09076 | "Byzantine-resilient" | two graph properties and a lemma: each agent keeps at least one response that it scores no lower than a reliable agent's, and the network stays connected | no, and not claimed; nothing on agreement or termination |
| arXiv 2511.10400 | results "exceeding the classical ... bound" at a fault rate of 85.7% | nothing. A "Byzantine" agent is a weaker model, and the figure is measured on 10 questions per dataset | no |
| arXiv 2505.05103 | non-forking, consistency, liveness; `n = 3f + 1` | short informal arguments. Weights are counted as if they were members, liveness holds for an honest leader only, and there is no change of leader | not as written |
| arXiv 2606.07316 | certified agreement; `n ≥ 3f + 1` | a theorem that honest members agree on the committed digest, and that a round ends in a commit or an abort under synchrony. Signatures are simulated | agreement yes; a decision is not guaranteed, since it may abort |
| arXiv 2601.22290 | a `2f + 1` analogy | nothing about members that lie | not claimed |

The other papers on the user's list are studies or position papers and propose no
protocol. Two meanings of "Byzantine" are in use. In distributed computing it names a
guarantee about the protocol. In machine learning it names accuracy that degrades
little when some participants are bad, and most of these papers mean that. These
findings come from one automated reading of each paper; for 2606.07316 only the first
third was read, and its proofs are in appendices that were not.

**Gaps in the works read that this proposal addresses.**

1. *Honest members that differ.* Protocols that need matching answers stall or fail
   (arXiv 2603.01213: valid agreement in 41.6% of 600 runs without liars), abort
   (2606.07316), or force a choice at a sample limit (2601.22290). Here progress never
   depends on models agreeing, and the grade says how the result was reached.
2. *An untrusted leader.* 2505.05103 has no change of leader and assumes trust.
   2507.14928 avoids a leader but assumes synchrony and an honest majority.
   2606.07316 avoids one at the price of all-to-all broadcast. Here a lying primary is
   replaced, with `8(n − 1)` messages in the normal case.
3. *A leader that settles for a weaker result.* The rule that the first `f + 1` views
   admit only a match was not found in any of them.
4. *Copying.* None of the eleven papers the user listed hides answers before they are
   fixed.
5. *Stated confidence.* 2605.09076 shows that 2511.10400 fails when a liar reports
   full confidence. No weight here comes from what a member says about itself.

**What it does not add.** It does not make an answer given by a model more likely to
be right than a majority vote does; 2606.07316 proves the like for agreement on
meaning. It has no experiment, where every work above has. Its parts are known, and
what may be new is their combination, the match-only views, and proofs for this
setting. That would need a full review of related work to claim.

#### Open choices

- The match threshold `m`, and whether a task may demand a minimum grade.
- The order of primaries: by cost, or by measured reliability (O19).
- Whether reveals go to every member. That costs `n(n − 1)` messages and would stop a
  primary from leaving out honest answers.
- A committee larger than `3f + 1`, which is what makes the lower grades trustworthy.
- Who pays for views after the first.

### 9.6 Proposed BFT protocol, second version: seal, agree, open

**Status: Claude's proposal of 2026-10-13 for open question O20, made for DEC-57. It is
not chosen, not implemented, not simulated, and not model-checked.** DEC-57 asks for a
protocol that can be defended and that gives the classical guarantees: the committee
reaches consensus and members that lie cannot interfere with it. It does not ask for
right answers. This version keeps the idea of §9.5 (agree on the members' signed
inputs, then compute the result by a fixed rule) and replaces three things: the voting
steps, by PBFT unchanged; the hash seals, by seals that nobody can open before the set
is fixed; and the match threshold `m`, by a margin of more than `f`. The surveys in
§9.5 ("Tasks without a single comparable answer", "Relation to existing work") apply
here as well.

**Answers are compared as written** (DEC-60, 2026-10-16). There are no agreement keys:
two answers match only when they are identical. Steps 1 and 2 of the decision rule
count identical answers, and answers that say the same thing in different words (`1/4`
and `0.25`, two equivalent programs) count as different answers and go to the ranking of
step 3. Until 2026-10-16 this section compared *keys* that the result policy derived
from each answer; the guarantees are unchanged in form, with "answer written
identically" where they said "key".

#### How it was reached

Four rounds of objections, each against the result of the one before.

1. *What should the committee agree on?* PBFT on the answer itself never decides when
   honest answers differ. Agreeing on the set of signed inputs and computing by rule
   does, and it is PBFT's own method for values that replicas do not compute alike
   (its section 4.6). Kept.
2. *Who runs the agreement?* §9.5 used its own voting steps through the primary. Its
   proofs found three missing rules in one day, and its progress needed good timing
   from the start. A leaderless design (HoneyBadgerBFT) removes the primary's power but
   needs on the order of `n³` messages and shared randomness. Outcome: PBFT as
   published, for one decision. Its agreement proof has been machine-checked, and its
   messages are what the cost model already prices (§2.2).
3. *What can a lying primary or member still do, and can it be taken away?* In §9.5 a
   lying primary saw the answers before it proposed, could pass them to liars that had
   not sealed, could drop `f` honest answers of its choice, and could influence ties; a
   liar could refuse to reveal. Outcome: seals under keys dealt by the orchestrator,
   opened only after the set is decided; a set that must be the union of `q` members'
   reports; and ties broken by a dealt secret.
4. *Is the decision rule itself safe from liars?* No. With `f ≥ 2` and `n = 3f + 1`,
   let the honest members split `f + 1` for answer J and `f` for answer K, and let the
   `f` liars seal K. K then has `2f ≥ m` votes and §9.5 grades it *matched*, although
   more honest members gave J. Outcome: an answer wins by matching only if it leads
   every other answer by more than `f`, which no `f` inputs can fake.

What survived every round and cannot be removed: liars contribute `f` inputs of their
own, can delay, and, when honest answers differ widely, no protocol can guarantee that
the winner is an honest member's answer.

#### Setting and sizes

Client, trusted orchestrator, and `n ≥ 3f + 1` members of which at most `f` lie, as in
§9.5. `q = ⌈(n + f + 1) / 2⌉`, which is `2f + 1` when `n = 3f + 1`. The network may
delay messages without bound; "timely" means that messages between honest members
arrive within the hop limit and every honest member finishes its run and its ranking
within their time limits. The seal time limit is the run time limit plus one hop
limit, so that a timely honest seal has reached every honest member when it reports.

#### The dispatch

The orchestrator sends each member, signed and readable only by that member: the task,
the result policy, the committee and its keys, the order of primaries, `f`, the
deadline and the time limits, as in §9.5. It adds dealt secrets for two instances, A
(answers) and B (rankings):

- the member's own sealing key for each instance, derived from that instance's
  *sealing secret* and the member's identifier by a one-way function;
- the member's share of each instance's sealing secret, split so that any `f + 1`
  shares rebuild it and `f` shares reveal nothing (Shamir's scheme). Every member's
  key and the instance's tie-break secret follow from the sealing secret;
- a public table with the hash of every share.

(Until 2026-10-13 each member's key was shared separately. One secret for each
instance gives the same guarantees with one share in each open message, where
there were `n + 1`.)

The client receives the committee and the table with its membership notice. The
orchestrator then takes no further part (DEC-56).

#### The building block: blind agreement

It is used once for answers and, if needed, once for rankings. Each use is one request
in PBFT (sequence numbers 1 and 2), so one view and one primary serve both.

| # | Message | From, to | Carries | Messages |
| ---: | --- | --- | --- | ---: |
| 1 | seal | member to every member | its input, encrypted under its dealt key and padded to the policy's size limit, signed | `n(n − 1)` |
| 2 | report | member to primary | a signed list of the digests of the seals it holds, with the seals; sent when it holds `n` seals or its seal time limit ends | `n − 1` |
| 3 | pre-prepare | primary to members | a value: at least `q` reports, with each seal once | `n − 1` |
| 4 | prepare | member to every member | PBFT | `(n − 1)²` |
| 5 | commit | member to every member | PBFT; with `q` commits the value is decided | `n(n − 1)` |
| 6 | open | member to every member | the `q` commits, and its share of the instance's sealing secret | `n(n − 1)` |

- **The set.** The decided value fixes the set: every member that appears in the
  reports with exactly one seal. A member shown with two different seals is left out,
  and the two seals are proof against it.
- **A valid value** has at least `q` signed reports of distinct members for this view,
  only validly signed seals, and a set of at least `n − f` seals. Members check nothing
  else before they prepare. The check is mechanical, so every honest member reaches the
  same verdict.
- **Opening.** A member sends message 6 only when it holds `q` commits. A member that
  receives `q` valid commits has decided. With `f + 1` shares that match the public
  table, a member rebuilds the sealing secret, derives each key and decrypts each seal. A seal that does not
  decrypt to a well-formed input counts as *spoiled*.
- **Change of primary** is PBFT's: timers, view-change messages to every member, and a
  new primary that must propose again any value that a view-change message shows as
  prepared. A view-change message also carries the member's current report, so the new
  primary has its `q` reports.

#### The decision rule

After instance A is opened, every honest member holds the same set of `c ≥ n − f`
entries: answers, abstentions, and spoiled seals. Two answers match only when they are
identical (the same canonical bytes). Let `t₁ ≥ t₂` be the two largest numbers of
members that gave one identical answer.

1. **Clear.** If `t₁ − t₂ > f`, the top answer wins. Grade: *clear, `t₁` of `c`*.
2. **Sole.** Otherwise, if exactly one answer was given identically by at least `f + 1`
   members, it wins. Grade: *sole backed answer*.
3. **Ranked.** Otherwise the candidates are the answers given identically by at least
   `f + 1` members, if there are two or more, and else every distinct well-formed
   answer; answers that agree but are worded differently come here, and so does almost
   every free-text task. Each member ranks the candidates, shown without authors, and
   instance B fixes and opens the rankings. A ranking that does not order exactly the
   candidates is spoiled. The candidate with the best lower-median place wins. Grade:
   *ranked*.

If no entry is a well-formed answer, the result is *no answer*. If the deadline comes
after the answers are opened and before the rankings are decided, members report
*answers agreed, none chosen* with the opened set, which is the same at every honest
member (added on 2026-10-13; the case was not covered). Ties go to the smallest hash
of the candidate joined with the instance's tie-break secret, which nobody knows before
the opening. (Until 2026-10-16 the same rule also chose one output among several with
the winning key; identical answers need no such choice.)

#### Agreement in meaning, for answers written differently

Added on 2026-10-13, after the user asked whether the protocol still needs a key and
noted that it cannot agree on larger outputs or by meaning. Claude's proposal;
untested.

**What needs identical answers and what does not.** The agreement needs none. For any
task and any size of output the committee decides one set (G1 to G7) and one result.
Only steps 1 and 2 of the rule count identical answers. Answers that say the same thing
in different words go straight to the ranking, which picks one member's whole output
and does not notice that several outputs say the same thing. (When this addition was
written, a result policy could also make such answers match through a key; DEC-60
removed that on 2026-10-16, so this addition is the only proposal left that lets
different wordings count together.)

**The addition.** It uses the ranking instance and adds no message. Each ballot
carries, besides the ranking, a *grouping*: the member's model sorts the candidates
into groups that give the same answer under the task's criteria, which the dispatch
states. From the opened ballots:

- Two candidates are *the same* if more than half of the valid ballots put them in one
  group.
- A *group* is a set of candidates that are the same pair by pair. Groups are formed by
  taking the candidates in the order of their tie-break hashes: each joins the first
  group whose members are all the same as it, or starts a new group. (Until 2026-10-13
  the rule took the largest such set first, which can need time exponential in the
  number of candidates. Both give the honest members' groups when they judge alike.)
- Let `g₁ ≥ g₂` be the two largest numbers of authors in a group. If `g₁ − g₂ > f`,
  the first group wins; grade *clear in meaning*. Otherwise, if exactly one group has
  at least `f + 1` authors, it wins; grade *sole backed meaning*. Otherwise the
  ranking over all candidates decides, as before.
- The result is the output of the winning group with the best lower-median place among
  that group's outputs.

**What it guarantees** (with L and S; G1 to G7 are unchanged):

| # | Guarantee | Why |
| ---: | --- | --- |
| G14 | A pair that every honest member judges the same is the same, and a pair that every honest member judges different is different | Honest ballots are more than half of the valid ones |
| G15 | If the honest members give the same grouping, the groups are exactly theirs, and a *clear in meaning* result is the group with the most honest authors | G14 for every pair, then the count of G9 |
| G16 | Within the winning group, an output that every honest member ranks first is the result | G12 within the group |

**What it does not guarantee.**

- That two outputs judged the same are the same. Sameness of meaning is a judgment by
  models, and there is no mechanical test for it. G14 to G16 say only that liars cannot
  overrule honest judges who agree with each other. Where honest judges differ on a
  pair, liars can settle it.
- A liar can write an output meant to be judged the same as the honest ones. It then
  counts as one more author of that group, and can be the result only through the
  honest rankings (G16).
- Candidates are text written by members and read by the other members' models, so a
  candidate can carry instructions aimed at those models. Prompts must present
  candidates as data, and the mechanical screens come first, but a text that sways
  honest models defeats G14 to G16. The ranking of the rule above has the same
  weakness.
- Long outputs. Honest free text differs widely (arXiv 2606.07316 measured this for
  embeddings), so groups will often hold one output each and the result will be
  *ranked*. How often has to be measured on real outputs.

**Why not one judge model that every member runs.** A fixed entailment or embedding
model with a threshold would make sameness mechanical, as the agreement keys removed by
DEC-60 did for numbers and programs. Three objections:
members on different hardware do not get bit-identical scores, so honest members could
differ at the threshold; a model that is known in advance can be attacked with text
built to fool it; and distance between embeddings did not separate honest text from
attacks in arXiv 2606.07316. Judgments carried as signed ballots need no identical
computation.

**Larger outputs.** Size is a setting, not a limit of the protocol; with large outputs
the seals sent to every member are the heavy part. An output with parts (fields,
findings, sections) can be agreed part by part: the result policy names the parts and
says whether they are independent, the rule runs on each part, and the result carries
a grade for each. That assembles a result that no single member wrote, so it is only
for parts that do not depend on one another.

#### Debate between members

Added on 2026-10-13, after the user asked whether members debate and whether rounds of
debate would avoid honest errors.

**There is none, by choice.** A member answers from the task alone. Its one later look
at the other answers is the ranking, where it can choose among the candidates but
cannot write a new one.

**What open debate would cost.**

- It gives liars the one thing they lack. Today a liar controls its own inputs and
  nothing else. In a debate every honest member's model reads the liars' text in every
  round, so liars can move the honest answers. G8 to G12 would still hold as written,
  but about answers that are no longer the honest members' own.
- It has been measured: one adversary in a debate lowered the group's accuracy by 10%
  to almost 40%, and more agents or more rounds helped little (arXiv 2406.14711). That
  range compares the final round with and without the adversary, so it includes the
  adversary's own wrong vote as well as its persuasion. In the one setting where the
  paper plots both (its Figure 6: TruthfulQA, three agents, read from the graph),
  majority-vote accuracy without an adversary rose from about 0.56 on the independent
  answers to about 0.58 after three rounds and 0.60 at most; with one adversary it was
  about 0.49 on the independent answers and 0.18 after three rounds. Every run had
  exactly one adversary, the same model as the others, on multiple-choice questions.
  With four agents, the size of a BFT committee with `f = 1`, majority-vote accuracy
  fell from about 0.50 to 0.24 in three rounds (its Figure 7).
- More rounds did not help without an adversary either. "Increasing discussion rounds
  slightly reduces accuracy", and agents "are agreeable and often only improve the
  answer from the first agent" (arXiv 2502.19130). Debate does not reliably beat asking
  one model several times and voting (arXiv 2311.17371, 2502.08788).
- Matching answers stop being separate derivations, so a *clear* result means less.
- Each round costs `n` model runs, which dominate the cost, and one more agreement if
  its answers are sealed.

**What could work: one sealed revision round.** The evidence for it is the variant
called Collective Improvement in arXiv 2502.19130: agents draft independently, then
each sees only the others' solutions, with no discussion. It gained 7.4% on one
benchmark, the most of the variants tested. A form that keeps the guarantees:

- It runs only when the first round is not *clear*. Unanimous honest members never
  enter it, so G8 is untouched and the normal case costs nothing more.
- Members are shown the opened answers only, without authors and without arguments.
- Each member answers again, sealed. The same six messages fix and open the revised
  set, and the rule is applied to it.
- There is exactly one such round. The grade says *after revision* and reports the
  first round's counts.

G1 to G7 hold for the round, because it is one more use of the building block. What is
given up: the revised answers are not independent, and a liar's first answer can move
honest members. Where the answers are short values the members see little that can
persuade. For free text they see whole texts, and "a candidate that persuades" applies
in full. Whether a mistaken honest model corrects itself, or the others follow
it, is not known and has to be measured on real models. It costs `n` more runs and one
more agreement.

**Cheaper ways to reduce honest errors, to try first.**

- A larger and more mixed committee. More agents helped where more rounds did not
  (arXiv 2502.19130), and members beyond `3f + 1` make G10 apply to less than
  unanimity.
- Checking before sealing. A member may ask its model several times, or run the task's
  tests, on its own. That opens no channel between members.
- Mechanical checks in the result policy.

#### Reply

Each member sends the client the result, its grade, and the decided values with their
commits and keys, and sends its completion notice to the orchestrator. The client
accepts `f + 1` equal replies, as in PBFT, or checks one reply against the table.

#### Guarantees

L: at most `f` members lie. S: signatures, hashes and encryption hold, the dispatch is
authentic, and each member's dealt secrets reach only that member.

| # | Guarantee | Needs | Why |
| ---: | --- | --- | --- |
| G1 | Honest members never decide different sets, under any timing | L, S | PBFT's agreement theorem. It rests on quorum overlap and on accepting one pre-prepare a view, not on what a valid value is |
| G2 | Honest members compute the same result, and a client accepts one result | L, S | The result is a function of the decided values and the dealt keys: shares are checked against the table, `f + 1` correct shares give the dealt secret and so every key, and decryption is a function |
| G3 | A result is decided if the network is timely for long enough before the deadline | L, S, timely | PBFT's liveness: its view changes reach a view with an honest primary, of which at most `f` in a row are lying. That primary has `n − f ≥ q` honest reports holding `n − f` honest seals, so its value is valid and every honest member accepts it. One open message makes the others decide, and `n − f ≥ f + 1` honest shares open every key. The rule always gives a result |
| G4 | No input is forged or altered; honest members hold a strict majority of every set | L, S | Seals are signed, and of at least `n − f` entries at most `f` are liars': `n − 2f > f` |
| G5 | Blindness: no counted input of a liar depends on an honest input of the same instance; the set is chosen without knowledge of any input; a guess at an honest answer cannot be checked | L, S | Until an honest member holds `q` commits, no honest share is sent, so liars hold `f` shares of the sealing secret, one too few, and their own keys reveal nothing about it. By then the value is decided (G1), and it already contains every liar's counted seal |
| G6 | No honest answer is left out when the network is timely, whoever is primary | L, S, timely | A valid value has `q` reports, so at least `q − f ≥ f + 1` honest ones, and a timely honest report holds every honest seal. The set is the union |
| G7 | No member can keep a counted input closed | L, S | The honest members alone hold `n − f ≥ f + 1` shares |
| G8 | Unanimity: if every honest entry in the set is the same answer K, written identically, the result is K | L, S | K has at least `n − 2f ≥ f + 1` votes and every other answer at most `f`; step 1 or step 2 picks K |
| G9 | Honest plurality: a *clear* result has more honest votes in the set than any other answer | L, S | For any other answer J: honest votes of K `≥ t₁ − f > t₂ ≥` honest votes of J |
| G10 | Beyond reach: if K leads every other answer by more than `2f` among the honest answers in the set, the result is K, *clear*, whatever the liars seal | L, S | Liars add at most `f` to another answer and nothing is taken from K, so K still leads by more than `f` |
| G11 | Backed: a result of step 1 or 2, or of step 3 among answers with at least `f + 1` votes, was sealed by an honest member | L, S | It has at least `f + 1` votes |
| G12 | Median: a candidate that every honest member ranks first wins, and one that every honest member ranks last does not | L, S | Honest rankings are valid and outnumber the liars' among the counted ones, so each median place lies between the best and worst honest place (Theorem 8 of §9.5) |
| G13 | Misconduct that splits honest members leaves signed proof | S | Two seals, two pre-prepares or two votes of one member in one view |

With G6, "in the set" in G8 to G10 means all honest answers when the network is
timely. Votes count identical answers, so honest members that give the same result in
different words split their votes: G8 needs them to write it identically. When
`n = 3f + 1` the honest members are `2f + 1`, so G10 applies exactly when they are
unanimous; a larger committee makes it apply to a majority that is less than complete.

G1 and G3 are PBFT's theorems, taken over for one decision with a validity check added.
G2, G4 and G6 to G13 are short counting arguments, given in the table. G5 is an
argument from the secrecy of the sharing and the encryption, not a cryptographic
proof. None of it has been machine-checked for this protocol.

#### What members that lie can still do

- Contribute up to `f` inputs of their own choice, as answers and as rankings, without
  seeing the honest ones first; or spoil their own.
- Delay: at most `f` views in a row once the network is timely.
- Decide whether their own seals are counted, by sending them or not, again blind.
- When the honest lead is `2f` or less: lower the grade from *clear*, add `f` votes to
  an answer that some honest member gave, by sealing it word for word, so that it
  becomes the *sole* backed answer, and settle a ranking within the range of the
  honest rankings.
- Put up to `f` candidates into a ranking of free-text answers.
- Read every answer once the set is decided, as every member can.
- Under bad timing, which the classical model also leaves to the adversary: keep up to
  `f` honest answers out of the set, without knowing their content, and hold up the
  decision.

When honest answers all differ, no rule can guarantee that the winner is an honest
member's answer; this is a known limit of agreement on many values (strong consensus,
Fitzi and Garay 2003), not of this protocol.

#### Why each part is there

| Part | Reason | Source |
| --- | --- | --- |
| Agree on the set of signed inputs, compute by rule | Honest members need not produce the same answer | PBFT section 4.6; Chainlink's off-chain reporting |
| PBFT unchanged for the agreement | Its proofs are established and its agreement proof machine-checked; a new voting scheme is where §9.5 had its gaps | Castro and Liskov 1999; Velisarios 2018 |
| Seals opened by shares after the decision | Copying, choosing by content and refusing to reveal all need the content before the set is fixed | HoneyBadgerBFT (threshold encryption against censorship); Shamir's scheme |
| The orchestrator deals the keys | It is trusted and already sends the dispatch; it stays out of the agreement (DEC-52, DEC-56) | trusted setup, as usual for threshold schemes |
| The set is the union of `q` reports | A primary cannot leave out what `f + 1` honest members hold. PBFT holds its primary to account in the same way: a backup that has seen a request starts a timer | PBFT section 4.4 |
| A margin of more than `f` | The only matching result that `f` inputs cannot create | arXiv 2606.07316 uses the same margin; differential consensus (Fitzi and Garay 2003) |
| A sole backed answer | Classical unanimity must hold even when `f` honest answers are missing | strong validity |
| Median of rankings | The best that can be promised for ordered opinions with `n ≥ 3f + 1` | Stolz and Wattenhofer 2015 |
| Tie-break by a dealt secret | A hash of public data can be steered by whoever shapes the data | new here |

**Earlier uses of the sealing step** (checked on 2026-10-13, when the user asked whether
it is new). It is not. Hiding inputs until a set is agreed, and opening them with a
threshold that the faulty members cannot reach, is an established pattern:

- Shamir's secret sharing (1979) is the splitting scheme itself.
- HoneyBadgerBFT (2016) encrypts transactions under a threshold key and decrypts them
  only after the batch is agreed, so that nobody can censor by content.
- Cachin, Collins, Crain and Gramoli (arXiv 1902.10010, 2019) give the same three steps
  for collecting votes with Byzantine vector consensus: "All processes encrypt their
  proposal", they run the consensus on the encrypted values, and "upon termination,
  all processes initiate threshold decryption", with "the decryption threshold" set
  "to t + 1" so that "a coalition of t malicious processes are unable to deduce the
  contents". This is the closest earlier work to the sealing step.
- Shutter's encrypted mempool, live on Gnosis Chain, orders encrypted transactions and
  releases decryption shares after the block is final.
- SCRAPE (2017) shares each participant's input so that the honest parties can rebuild
  it if the participant refuses to reveal, which is the property G7 relies on.

For LLM committees, two searches found only plain commit and reveal of evaluators'
scores (arXiv 2602.08229) and no use of threshold opening; that is a handful of
queries, not a review. What differs here is small: the trusted orchestrator deals the
shares, so no public-key threshold scheme is needed; the agreement has a primary; and
the set must be the union of `q` reports.

#### Novelty review for LLM committees

Done on 2026-10-13, when the user asked whether novelty can be claimed for LLM
committees. About twenty web searches, with the closest works read in part. It is a
search, not a systematic review: results came through a search engine, most sources
are arXiv preprints, and industry systems were covered only where they surfaced.

**The closest works.**

| Work | Faults | Leader and change of leader | Hides answers before agreement | Honest answers that differ | Proofs | Evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| H-CSC, arXiv 2606.07316 | Byzantine, `n ≥ 3f + 1` | none: reliable broadcast | no; studies an adversary that reads honest answers first | margin over `f` on a verdict label, embedding core, typed outcomes, may abort | agreement; commit or abort under synchrony | claim verification, 50 and 100 tasks |
| WBFT, arXiv 2505.05103 | Byzantine, `n = 3f + 1` | leader, no change of leader | none found | followers judge the leader's answer; method not given | short, informal | own questions, volunteers |
| Aegean, arXiv 2512.20184 | crash only, partial synchrony | leader, terms as in Raft | no: refinement sets go to all | embedding or exact match, repeated over rounds | yes, under an assumption about refinement | GSM8K, MMLU, AIME, IMO |
| DecentLLMs, arXiv 2507.14928 | Byzantine, honest majority, synchrony | none | no | evaluators' scores, geometric median | none | 100 MMLU-Pro questions |
| SAC, arXiv 2605.09076 | Byzantine, graph robustness | none | no | each agent scores and filters | properties of the filter | math, commonsense |
| CP-WBFT, arXiv 2511.10400 | weaker models | none | no | confidence-weighted | none | 10 questions per set |
| Honest Quorum Problem, arXiv 2607.16109 | Byzantine plus correlated honest errors | no protocol | no | budgets on invalid endorsements | quorum conditions | none |
| GenLayer (deployed) | not stated; majority decides | leader, rotated while funded; appeals | votes are committed, then revealed | validators judge the leader's output against criteria | none found | none found |
| Chainlink corporate-actions pilot (vendor report) | inherits its oracle network's BFT | the oracle protocol's | no | several LLMs per field; a field needs full agreement | none for the LLM part | pilot |

Commit and reveal against copying also appears for LLM providers' responses (US patent
document 12632648), judges' scores (arXiv 2608.07762, 2602.08229), and validators'
weights in Bittensor, which reveals them with time-lock encryption. A hackathon
project ran PBFT among seven nodes with cosine similarity between LLM answers.

**Each part of this proposal against what exists.**

| Part | Earlier work | Verdict |
| --- | --- | --- |
| A BFT protocol for LLM committees | WBFT, H-CSC, the Chainlink pilot, the hackathon project | not new |
| Agree on the set of inputs, then compute by a fixed rule | PBFT section 4.6; Chainlink's off-chain reporting; H-CSC decides from the delivered set | not new |
| Commit before reveal, against copying, for LLM outputs | the patent document; GenLayer; Bittensor; the two judge papers | not new |
| Sealing opened by an `f + 1` threshold after the set is decided, so no member can withhold its answer or adapt to others | arXiv 1902.10010, HoneyBadgerBFT, Shutter, outside LLMs | not found for LLM committees |
| The set must be the union of `q` members' reports, so a primary cannot omit a timely answer | Ethereum's inclusion lists (EIP-7805, a draft) and PBFT's request timers, outside LLMs | not found for LLM committees |
| A lead of more than `f`, and graded outcomes | H-CSC proves the same honest-plurality property under a margin over `f`, with typed outcomes; differential consensus (Fitzi and Garay) | not new |
| A graded decision every time honest members differ, with agreement under any timing | H-CSC may abort; DecentLLMs always selects but assumes synchrony; Aegean waits for stable answers and tolerates crashes only | not found |
| Grouping by meaning carried in signed ballots | H-CSC and Aegean compare by embedding or a judge at each node | not found; untested |
| PBFT's message pattern, the order of `n²` messages | H-CSC's reliable broadcast of every input is the order of `n³` (not checked in its text) | probably an improvement on the closest work |

**What could be claimed.** Not a new mechanism: every part has a precedent. At most a
combination, worded as "to our knowledge": no published protocol for LLM committees
combines agreement with an untrusted, replaceable primary as in PBFT; answers sealed
until the set is decided and opened by a threshold that no coalition of faulty members
reaches; and a decision rule that always gives a graded result when honest members
disagree. Before such a claim is made in writing: a systematic search with citation
chasing from H-CSC, SAC, WBFT and Aegean; an experiment with real models, which every
comparable work has; a model-checked specification; and a direct comparison with H-CSC.

#### Systematic search

Done on 2026-10-13 at the user's request, after the novelty review above. Scripts,
every screened record, and the coded table are in `prototypes/literature/`.

**Question.** Has any published work proposed, for committees of LLM agents:
(a) agreement with an untrusted leader that is replaced, as in PBFT, under Byzantine
faults and with an agreement proof; (b) answers sealed until the set is decided and
opened by an `f + 1` threshold; (c) a set that the leader must build from members'
reports, so that it cannot omit a timely answer; (d) a graded decision every time
honest members differ, with agreement under any timing?

**Sources.**

| Source | How | Records |
| --- | --- | ---: |
| OpenAlex (indexes arXiv, ACM, IEEE and others) | seven Boolean queries on titles and abstracts, works from 2023-01-01; one query was capped at 1,000 of 1,083 matches | 1,993 (1,746 distinct) |
| arXiv | 27 AND-only queries on abstracts through arXiv's web search, the API having refused this machine; eight of them were added after the recall check | 664 (569 distinct) |
| Semantic Scholar | references and citing works of ten seed papers | 497 |
| OpenAlex citations | the same, for the two seeds it holds links for | 31 |
| Earlier searches | about twenty web searches and the documentation of deployed systems | |

All sources together gave 2,593 distinct titles.

**Screening.** A keyword rule on title and abstract (several agents or nodes, agreement
or voting, and faults or hiding) kept 227 of the 1,746 OpenAlex records; the other
sources' titles were read, with a looser topic rule where they were many. Claude read
the titles and abstracts of the remainder and coded the included works on six
features. One reader, not two; full texts only for the closest works.

**Recall check.** Of sixteen relevant papers known beforehand, OpenAlex found ten and
the arXiv queries one more (H-CSC, only after queries with other vocabulary were
added). Five were found only by citation chasing or the earlier web searches (Aegean,
the Honest Quorum Problem, the Six Sigma Agent, the Hashgraph-inspired paper, and
Voting or Consensus?). The database queries alone would have missed about a third, so
a claim of novelty should not rest on keyword searches alone.

**Included works.** 31: 22 protocols, 2 deployed systems, and 7 mechanisms (commit and
reveal, robust aggregation of judges, meaning-level agreement). The closest:

| Work | Faults | Leader replaced | Answers hidden before agreement | Agreement proof |
| --- | --- | --- | --- | --- |
| H-CSC (arXiv 2606.07316) | Byzantine, `n ≥ 3f + 1` | no leader | no | yes; may abort |
| WBFT (arXiv 2505.05103; IEEE TCCN 2026) | Byzantine, `n = 3f + 1` | no | no | informal |
| Aegean (arXiv 2512.20184) | crash only | yes, as in Raft | no | yes |
| Semantic Raft (IEEE IWQoS 2026) | "probabilistic Byzantine" | yes, as in Raft | verification blind by prompt only | not in the abstract |
| AgentRaft (Zenodo 2026) | Byzantine and crash | yes, by an on-chain election when followers reject | no | none |
| BlockAgents (ACM TURC 2024); AgentChain (IEEE TDSC 2026) | Byzantine, stake-based | block producer by proof of thought | none found | taken from the blockchain |
| DecentLLMs (arXiv 2507.14928) | Byzantine, honest majority, synchrony | no leader | no | none |
| SAC (ICML 2026) | Byzantine, graph robustness | no leader | no | filter properties only |
| Consensus Without Authority (IEEE SMC 2025) | Byzantine, honest majority | smart contract finalizes | commit and reveal | equilibrium argued |
| Achieving Unanimous Consensus through Multi-Agent Deliberation (IEEE BRAINS 2025) | adversaries discussed | not stated | no | formalization |
| MBFT, metacognitive BFT (IJGIS 2026) | Byzantine | not stated | not stated | theorems as executable tests |
| TRUST, decentralized auditing of LLM reasoning (arXiv 2025) | up to 30% malicious auditors | blockchain | not stated | claimed under the bound |
| GenLayer (deployed) | not stated | rotated while funded | votes committed, then revealed | none found |

**Answers to the question.**

- (a) **Not found.** Leaders that are replaced exist: Aegean (crashes only, with proofs),
  Semantic Raft and AgentRaft (Raft-like, Byzantine-flavoured, without an agreement
  proof that could be found), GenLayer (rotation). None has PBFT's change of view under
  Byzantine faults with a proof.
- (b) **Not found.** Hiding answers for independence is established for LLM outputs:
  commit and reveal (Consensus Without Authority, the patent document, GenLayer's
  votes, the judge-score papers), time-lock encryption (Bittensor), a blind verifier
  by prompt (Semantic Raft), and isolated "sealed-bid" responses (a 2026 preprint).
  Opening by an `f + 1` threshold, so that no member can withhold or adapt, was not
  found for LLM committees.
- (c) **Not found** for LLM committees; the mechanism exists outside them (EIP-7805).
- (d) **Not found as a whole.** Graded or typed outcomes exist (H-CSC, "graded
  consensus" in the IEEE BRAINS paper, MBFT's confidence tiers), and protocols that
  always choose exist (BlockAgents, AgentChain, DecentLLMs, Symphony), but these take
  agreement from a blockchain or from synchrony.

**What can be claimed.** The claim in the novelty review stands, worded more narrowly:
the search found leaders that are replaced and commit and reveal in LLM settings, so
neither "the first leader-based" nor "the first to hide answers" may be claimed. A
defensible wording: "to our knowledge, no published protocol for LLM committees
combines PBFT-style agreement with a replaceable untrusted primary, answers sealed
until the set is decided and opened by a threshold that no coalition of faulty members
reaches, and a set built from members' reports; each part has precedent outside this
setting." Still needed: an experiment, a model-checked specification, and a comparison
with H-CSC.

**Limits.** One reader. Titles and abstracts for most works. AgentChain (IEEE TDSC,
closed access) and Semantic Raft known from their abstracts only. Many records are
unreviewed preprints on Zenodo. arXiv's web search does not expand word forms, and
only English terms were used. Forward citations of 2026 papers are sparse in Semantic
Scholar. Industry systems were covered only where they surfaced. Search results drift,
so the files record what the services returned on 2026-10-13.

#### Cost

Per use of the building block, with `S(G)` and `H(G, P)` as in §2.1:

| Part | Messages | Price |
| --- | ---: | --- |
| Seals to every member | `n(n − 1)` | `2·S(G)` |
| Reports | `n − 1` | `H(G, P)` |
| PBFT's three phases | `2n(n − 1)` | `4·S(G)`, as priced today |
| Opening | `n(n − 1)` | `2·S(G)` |
| Total | `(n − 1)(4n + 1)` | `8·S(G) + H(G, P)` |

That is about twice today's agreement cost, and twice again when a ranking is needed.
The planned cost would have to rise to `(8n − 7)·H(G, P)` to stay above it. The
pre-prepare is the largest message: it carries every counted seal, each padded to the
policy's size limit. A decision
takes six hops after the slowest run (seal, report, pre-prepare, prepare, commit,
open); bounded through the primary's links that is ten link times where the estimate
counts five (§2.4). Two cheaper variants give up one guarantee each: seals sent to the
primary only, without reports, cost `6·S(G) + H(G, P)` and lose G6; signed answers in
the clear cost `4·S(G) + H(G, P)` and also lose G5 and G7. The second is PBFT's
section 4.6 as published.

Whole decisions, counting the dispatch (`n`) and the replies (`n`) as well (worked out
on 2026-10-14): without a ranking `4n² − n − 1` messages, with one `8n² − 4n − 2`
(110, 362 and 758 for `n` = 4, 7 and 10). These assume an honest primary. A change of
primary adds at most `(n − 1)(3n + 1)`: the failed view's pre-prepare, prepares and
commits, a view-change message from every member to every other, and the new-view
message. Seals and reports are not sent again, since view-change messages carry the
reports. Instance B runs in the view where A was decided, and an honest primary is
never replaced while the network is timely, so a timely network sees at most `f`
changes across both instances, at most `8n² − 4n − 2 + f(n − 1)(3n + 1)` in all (149,
626 and 1,595). Under bad timing only the deadline bounds the count. Extra messages a
member that lies sends beyond the protocol's are not counted.

#### What is assumed, and what is not claimed

- At most `f` members lie. Members of one operator count as one, and nothing enforces
  that today (§9.3).
- The orchestrator is trusted, now also to deal keys and to keep them secret.
- A decision needs a timely network. Under bad timing no protocol can guarantee one;
  the outcome is then *no decision*, never two results.
- It does not make answers right. A *clear* result is wrong whenever more honest
  members share one mistake than give the right answer.
- Answers count together only when written identically (DEC-60). With mixed models,
  honest answers to a math or code task will often differ in form, so many tasks
  reach the ranking, and G8 to G10 apply only to identical text.
- For free text it gives G1 to G7 in full and, of the rule, only G12; with the
  grouping of "Agreement in meaning" also G14 to G16, which hold only as far as
  honest members judge alike.
- Its parts are known. It has no experiment, and one decision under PBFT with two
  requests, a validity check and an opening step still has to be written out message by
  message and model-checked before it is built.

#### Open choices

- Whether the cost of the two protections (reports, and sealed opening) is acceptable,
  or one of the cheaper variants is preferred. The choice can differ between the two
  instances. For the rankings, only PBFT's three phases are needed for G1, G2 and G12;
  the seals and reports add G5 to G7 for rankings. Rankings signed in the clear also
  lose the unknown tie-break, since instance B's secret is opened in step 6; keeping it
  needs that opening anyway, which then costs as much as sealing to the primary only
  (noted on 2026-10-14).
- A committee larger than `3f + 1`, which is what widens G10.
- Opening through the primary (two hops, `2(n − 1)` messages) in place of every member
  sending to every member.
- The cost and latency formulas (§2.2, §2.4), and the scenario fields for the time
  limits.
- Whether a member ranks its own answer.

### 9.7 The BFT protocol: rank, then agree

**Status: the chosen BFT protocol (DEC-68, 2026-10-17).** Steps 1 to 7 are the user's
outline of 2026-10-16 (DEC-64). On 2026-10-17 the user kept step 9 (DEC-65), decided that
members rank their own output (DEC-66), chose the rule: the upper median, `3f + 1`
members, no sealing, and ties by the decided bundle's hash, and asked that the prepares
expose a faulty primary (DEC-67); it then adopted the whole protocol, the steps and rules
marked as Claude's included (DEC-68). It runs in the simulator as `rank-pbft-sim-v1`
(DEC-69; §5, README "Simulation", and "Implementation" below). It is not model-checked.
The planner prices it: by default its fault-free path (§2.2), with `protocols-worst-v1` its
worst case (§2.9). It amounts to §9.6
without the seals and without the matching steps: every task goes straight to a
ranking, and one PBFT instance agrees on the rankings. Members do not debate.

#### Steps

`n = 3f + 1` members (DEC-67), of which at most `f` lie; the orchestrator is trusted
(DEC-52).

| # | Step | From, to | Messages |
| ---: | --- | --- | ---: |
| 1 | The task | client to orchestrator | 1 |
| 2 | Dispatch: the task, the committee and its keys, `f`, the order of primaries, and the time limits | orchestrator to each member | `n` |
| 3 | Each member runs the task | | |
| 4 | Its output, signed; a member that lies may send it to some members, to none, or late | member to every other member | `n(n − 1)` |
| 5 | Each member ranks the outputs it holds, its own included (a second model run) | | |
| 6 | Its ranking, signed | member to primary | `n − 1` |
| 7 | Pre-prepare: a *bundle* of at least `2f + 1` signed rankings from distinct members, with a *header* (task, view, the bundle's digest) signed by the primary; the user's "commit message with digests" | primary to members | `n − 1` |
| 8 | Prepare (Claude): a member that finds the bundle valid sends the primary's signed header, which carries the bundle's digest (DEC-67) | member to every other member | `(n − 1)²` |
| 9 | Commit (Claude): sent by a member holding the pre-prepare and `2f` matching prepares; a member holding `2f + 1` matching commits has decided | member to every other member | `n(n − 1)` |
| 10 | Reply (Claude): the result, with the completion notice to the orchestrator as today; the client accepts `f + 1` equal replies | member to client | `n` |
| 11 | Change of primary (Claude), only when needed: PBFT's view change | | at most `3n(n − 1)` each (see "Cost") |

#### Rules that make steps 3 to 7 precise (Claude's)

- **Waiting.** A member ranks when it holds all `n` outputs or when its output time
  limit ends (the run time limit plus one hop), and never with fewer than `n − f`. The
  primary proposes when it holds all `n` rankings or its ranking time limit ends.
- **Signed outputs.** An output carries its author's signature over the task, the
  author and the output's digest, and a ranking lists these signed digests. A bundle is
  therefore checkable without the outputs' text. A member that signed two different
  outputs is left out, and the two signatures prove it. Identical outputs are one
  candidate (DEC-60).
- **Valid bundle.** At least `2f + 1` rankings signed by distinct members, every
  signature valid. The check is mechanical, so every honest member reaches the same
  verdict. Each member computes the result from the bundle itself.
- **Candidates** are the outputs listed in at least `f + 1` rankings of the bundle, so
  that an honest member holds each one's text. A member that lacks the winner's text
  fetches it from a member whose ranking lists it and checks it against the digest.
- **Rule** (DEC-67). Each ranking is cut down to the candidates, in its own order, and a
  candidate it does not list is placed after all the candidates it lists. A candidate's
  score is the upper median of its `k` places, the
  `(⌊k/2⌋ + 1)`-th best; the best score wins. Ties go to the smallest hash of the
  bundle's *tie basis* joined with the candidate's digest. The tie basis is the digest
  of the bundle's ranking orders: each ranking's list of output digests, the lists
  sorted (DEC-173; until then the decided bundle's digest, signatures included). Under
  an honest primary the bundle holds honest rankings that no liar has seen before the
  decision, so no liar can predict or shape the tie-break; the smallest digest alone
  would let a member that lies, having seen the others' outputs, shape its own to win
  ties. Leaving out signatures, ranker IDs and the task makes the same rankings break a
  tie the same way under any keys, so the simulator and the networked runtime decide
  the same text (before DEC-173, 14–28 of X54's 90 committees decided a different text
  on the network than in E1's simulation). (Until DEC-67
  the rule was the lower median, with ties by a random order in the dispatch.)
- **Why steps 8 and 9.** Checking the bundle catches a primary that breaks the rules.
  It does not catch a primary that sends two *different valid* bundles to different
  members, for instance two choices of `2f + 1` rankings with different winners.
  Prepare stops that: two bundles cannot both gather `2f + 1` members in one view,
  since any two such groups share an honest member, who prepares only one. Commit
  makes the decision outlast the primary: once an honest member has decided, at least
  `f + 1` honest members are prepared, so any `2f + 1` view-change messages include
  one of them, and the next primary must propose that bundle again.
- **Rankings held by every member do not remove step 9** (checked on 2026-10-17, after
  the user asked whether the commit step is needed when the rankings are distributed
  before the prepare step). What the committee agrees on is which rankings count, and
  the winner depends on that choice. With `f = 1`, rankings A: b over c, B: c over b,
  C: b over c and D (lying, primary): c over b, the bundle of A, B and D gives c and the
  bundle of A, B and C gives b; both are valid. Without step 9, two runs that a new
  primary cannot tell apart decide differently. In the first, D sends the first bundle
  to A and B and the second to C, B's prepare reaches A quickly, and A decides c. In the
  second, D sends the second bundle to A and C and the first to B, C's prepare reaches
  A quickly, and A decides b. Everything else is slow, and B, C and D ask for a new
  primary. In both runs B reports the first bundle and C the second, neither prepared, and
  D reports what it likes, so no rule for the new primary is safe in both. A member
  cannot instead use every ranking it holds: a member that lies sends its ranking to
  some members or late, and no member can wait for it.
- **When step 9 could go** (not taken up: step 9 is kept, DEC-65). Deciding after the prepare step ("two message delays") with
  primaries that change and messages that may be late needs `n ≥ 5f − 1` members
  (Kuznetsov, Tonkikh and Zhang, PODC 2021, arXiv 2102.12825, correcting the `5f + 1`
  of Martin and Alvisi's FaB Paxos). Their change of primary uses the old primary's two
  signed proposals as proof that it lies, and then waits for the reports of everyone
  else. With `n = 3f + 1` that is enough only at `f = 1`; for `f ≥ 2` their general
  bound `n = 3f + 2t − 1` allows a decision after the prepare step only while at most
  `t = 1` member is faulty or slow, with step 9 as the fallback. A protocol without it was
  built and reverted (DEC-161, DEC-162): honest members split (X46). The other ways to drop
  it give up a guarantee: no change of primary (a lying primary makes the task expire),
  or a fixed bound on message delay (two honest members may decide differently when a
  message is late).
- **Telling a faulty primary from the prepares** (DEC-67, Claude's design for the
  user's request). Every prepare carries the header the primary signed, so a member
  compares the digest in each prepare with the digest of the bundle it received:
  - Same digest: an ordinary prepare.
  - A different digest under a valid signature of the primary: the primary signed two
    bundles in one view. The two headers are proof that any member can check.
  - A different digest without a valid signature of the primary: the sender is faulty,
    and its own signature on the prepare proves it. The prepare is ignored and the
    primary is not blamed, so an honest primary can never be framed.
  - A signed header whose bundle fails the check is proof too: anyone can repeat the
    check on the bundle.

  Honest members send their prepares to every member, so a primary that gives two
  honest members different bundles is exposed as soon as their prepares arrive; one
  that gives a second bundle only to members that lie is exposed if they pass it on,
  and harms no one if they do not. A member that holds a proof sends no further
  prepare or commit in that view, and sends its view-change message with the proof
  attached; a member that receives a valid proof joins the change at once, without
  waiting for its timer. A bundle that may already be decided is still carried over
  by the prepared bundles in the view-change messages. The digests cannot expose a
  primary that leaves rankings out (nothing proves which rankings it received), that
  is slow, or that sends one valid bundle to some members and nothing to others; the
  timers handle the last two, and a member that sees `2f` prepares for a bundle it
  lacks fetches the bundle from one of their senders and checks its digest.
- **Change of primary.** Members change the primary when it sends nothing valid before
  their timer ends, or when a member holds or receives a proof that it lies. A view-change message carries
  the member's prepared bundle, if any, and its own signed ranking, so the next primary
  can form a bundle without new runs or rankings. Once the network is timely, at most
  `f` primaries in a row lie.

#### The median rule against liars

Added on 2026-10-17, after the user decided that members rank their own output (DEC-66)
and asked whether the lower median is the right rule, where liars can still influence
it, whether the shared sealing should stay, and whether the median makes collusion
pointless. Checked by enumeration in X22 (§7).

- **Why a median.** A score taken between the `(f + 1)`-th and the `(k − f)`-th best
  place lies between the best and the worst honest place, whatever up to `f` liars do
  (G12); the lower and the upper median both qualify. A sum of places does not: with
  `n = 7` and `f = 2`, two liars make Y beat an X that all five honest members rank
  first.
- **Close honest splits.** When honest members are split, `f` liars decide between the
  honest choices, and no rule prevents it. With `f = 1`, honest members two to one for
  b, the liar's ranking for c ties the full bundle, and a lying primary that leaves out
  one ranking for b makes c win.
- **Own places.** Every author ranks its own output first, so its place acts as one more
  vote for that output. In a bundle of `2f + 1` rankings that holds all `f` liars', a
  bundle a lying primary can choose, an output whose author is in the bundle gets the
  best score when the liars rank it first, whatever the other honest members in the
  bundle think. A liar's own output gets no such lift: its score is at least its best
  honest place.
- **Even counts.** With `2f + 2` rankings the upper median keeps every score within the
  places given by honest members other than the author, and the lower median does not.
  From `2f + 3` rankings both do; with `2f + 1`, neither does.
- **Collusion.** BFT already assumes that the liars act as one. The median bounds what
  they can do together; within the bounds, coordination is what decides close splits
  and lifts. It does not make collusion pointless.
- **Sealing.** It is not needed for G1 to G4, G12 and G13. It cannot stop the lift,
  which needs only the outputs, opened before anyone ranks, and the authors of the
  rankings, which are visible on sealed rankings too; and with own places first, each
  ranking's first place is predictable from its author. What it still buys: sealed
  outputs stop copying, at the cost of a second agreement (§9.6); sealed rankings give
  an unknown tie-break and make leaving out rankings blind, for one opening round of
  `n(n − 1)` messages. An unknown tie-break is available without sealing: break ties by
  the hash of the decided bundle joined with the candidate's digest. Under an honest
  primary the bundle holds honest rankings that no liar has seen; a lying primary could
  choose among bundles, but it can already choose the winner by the lift.
- **Chosen by the user on 2026-10-17 (DEC-67):** the upper median, ties by the decided
  bundle's hash, and no sealing, all as Claude recommended; and committees of `3f + 1`,
  so the lift by a lying primary is accepted. Committees of `3f + 2` with bundles of
  at least `2f + 2` rankings would close it (PBFT's quorums would become `2f + 2`).

#### Guarantees, and when they hold

The numbering follows §9.6; L and S as there (at most `f` members lie; signatures and
hashes hold, the dispatch is authentic).

| # | Guarantee | Needs | Why |
| ---: | --- | --- | --- |
| G1 | Honest members never decide different bundles, under any timing | L, S | PBFT's agreement theorem |
| G2 | Honest members compute the same result, and a client accepts one result | L, S | The rule, ties included, is a function of the decided bundle; `f + 1` equal replies include an honest one |
| G3 | A result is decided if the network is timely for long enough before the deadline | L, S, timely | PBFT's liveness; an honest primary holds at least `n − f = 2f + 1` honest rankings |
| G4 | No output or ranking is forged or altered, and honest rankings are a majority of every bundle | L, S | Signatures; at most `f` of at least `2f + 1` rankings are liars' |
| G12 | Each candidate's place lies between its best and its worst place among the honest rankings in the bundle. So a candidate that every honest ranking puts first wins, and, when every honest ranking lists the same candidates, one that every honest ranking puts last does not | L, S | With `k ≥ 2f + 1` places of which at most `f` are liars', at least `f + 1` places are at or above the `(⌊k/2⌋ + 1)`-th best and at least `f + 1` at or below it (itself included), so each side holds an honest place. With `k ≥ 2f + 2` the score also lies within the places given by honest members other than the author (X22) |
| G13 | Misconduct that splits honest members leaves signed proof, and an honest primary is never accused | S | Two signed outputs of one member; two headers of one primary for one view, which reach honest members in the prepares; a header for an invalid bundle. A header bears the primary's signature, which no other member can make |

Compared with §9.6 it gives up:

- **Blindness (G5).** Members that lie read the honest outputs before sending theirs,
  and can send a polished copy with a planted flaw, or text written to sway the models
  that rank. A primary that lies reads every ranking before it chooses which go into
  the bundle.
- **The primary's choice of rankings (G6 in part).** A primary that lies can leave out
  up to `f` honest rankings of its choice. It cannot leave out an honest output, which
  every honest ranking lists when the network is timely, and G12 bounds what the choice
  can change.
- **The matching steps (G8 to G11).** Identical answers get no special treatment: a
  unanimous honest answer wins only by being ranked first by every honest member (G12).
- **The tie-break opened only after the decision**, replaced by the hash of the decided
  bundle, which liars cannot predict under an honest primary but a lying primary can
  choose among bundles.

It does not make answers right (DEC-57), and nothing is guaranteed when honest models
rank differently or a text sways them.

#### Cost

**Priced by the planner** since 2026-10-26: the default prices the normal case below with
the quoted rankings (§2.2, DEC-102), and `protocols-worst-v1` the worst case (§2.9, DEC-99).
These are the formulas, in the notation of §2.1, as first written with the worst case
budgeted (DEC-63, superseded for the default by DEC-102). Corrected on 2026-10-17: the worst case first counted a change of
primary as `(n − 1)(3n + 1)` messages, adding the new primary's new-view message on top
of the proposal it replaces; it is `3n(n − 1)`. Also corrected that day (DEC-76): textbook PBFT as the planner prices it sends `2n²`
messages (dispatch, pre-prepare, `(n − 1)²` prepares, commits, replies), not `2n² − n + 1`,
which had counted `(n − 1)(n − 2)` prepares.

**Messages**, counting the requests (steps 2 to 10), as README does:

| | `n = 4` | `n = 7` | `n = 10` |
| --- | ---: | ---: | ---: |
| Normal case: `3n² − 1` | 47 | 146 | 299 |
| Worst case, `f` changes of primary: `3n² − 1 + 3f·n(n − 1)` | 83 | 398 | 1,109 |
| §9.6 with a ranking, for comparison: `8n² − 4n − 2` | 110 | 362 | 758 |
| Textbook PBFT, as `textbook-v1` prices it: `2n²` | 32 | 98 | 200 |

A change of primary adds at most the failed view's pre-prepare, prepares and commits,
a view-change message from every member to every other, and the next view's prepares
and commits; the new-view message takes the place of the proposal. In the simulator on
`bft_rank_f1` (`n = 4`) a silent primary costs 59 messages and a primary that
equivocates and withholds its commits 74, both within the 83 of the worst case.

**Price.** `P` is the primary that receives the rankings, and `r_ti` the price of member
`i`'s ranking run, which quotes carry since DEC-103 (`ranking_cost`). The default model
prices the normal case's planned form; `protocols-worst-v1` prices `r_ti` as `w_ti`:

```text
exact, normal:    C   = Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + 6·S(G) + H(G, P) + K_t
planned, normal:  Ĉ   = Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + (6n − 5)·H(G, P) + K_t
exact, worst:     C_f ≤ Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + (6 + 6f)·S(G) + max_p H(G, p) + K_t
planned, worst:   Ĉ_f = Σ_{i∈G} (w_ti + r_ti + F(i) + μ(i, c_t)) + (7 + 6f)(n − 1)·H(G, P) + K_t
```

- Outputs cost `2·S(G)` (every ordered pair), the rankings `H(G, P)`, the pre-prepare
  `H(G, P)`, the prepares `2·S(G) − H(G, P)` (every backup to every other member), and
  the commits `2·S(G)`: `6·S(G) + H(G, P)` in all, where PBFT's three phases are the
  `4·S(G)` of the superseded model (§2.9). The replies, the dispatch and completion
  notices `F(i)`, and `K_t` are as for PBFT.
- A change of primary adds `6·S(G)`: view changes `2·S(G)`, and the new view's new-view
  message, prepares and commits `4·S(G)`. In the worst case a member may send its
  ranking to a later primary, hence `max_p H(G, p)`, which is at most `S(G)`.
- The planned forms use `S(G) ≤ (n − 1)·H(G, P)` (§2.2), so they never fall below the
  exact cost.
- On `bft_rank_f1` (one region, every message 1 credit, compute 10 credits per member,
  ranking runs unpriced): 93 exact and 111 planned in the normal case, 129 exact and 171
  planned in the worst case with `f = 1`, against 78 and 90 for textbook PBFT. With the
  examples' rankings of 4 credits the default prices it at 109 exact and 127 planned, so
  since DEC-102 the BFT examples have a budget of 150.

**Time.** `D` is the largest latency between two members, `L_P` the largest between the
primary and a member, and `r` the longest ranking run:

```text
normal:  T   = setup + max_i (lat(o, i) + e_ti) + 3·D + 2·L_P + r + max_i lat(i, c_t)
worst:   T_f ≤ setup + max_i lat(o, i) + max(output_wait, max_i e_ti + D) + r
               + max(ranking_wait + 2·L_P + 2·D, view_timeout·(2^f − 1) + 4·D) + max_i lat(i, c_t)
```

- Normal case: the outputs take one hop between members, then the ranking run, the
  ranking and the pre-prepare one hop each through the primary, the prepares and commits
  one hop each between members, and the replies one hop to the client. On `bft_rank_f1`
  this gives 724 ms, the simulated decision. The planner's estimate (§2.4) bounds it by
  the primary's radius `R`: `D ≤ 2R`, `L_P = R` and `lat(i, c_t) ≤ R + lat(P, c_t)`, so
  `3·D + 2·L_P + max_i lat(i, c_t) ≤ 9R + lat(P, c_t)`; on `bft_rank_f1`, 832 ms with
  processing.
- Worst case: a member that misses an output waits `output_wait`; then either an honest
  primary waits `ranking_wait` for missing rankings, or `f` lying primaries in a row are
  replaced, the timers adding `view_timeout × (1 + 2 + … + 2^(f − 1))` and the view
  change, new view, prepares and commits four hops. On `bft_rank_f1` this gives
  1,022 ms, past its 1,000 ms deadline, which is why a crashed primary makes that
  example expire (§8). Processing time, `agreement_ms` in §2.4, comes on top.
- Each member runs its model twice, and the ranking prompt holds up to `n` outputs.
  The outputs are large messages, up to the policy's size limit; the model prices a
  message the same whatever its size.

#### Implementation

`protocols/bft.py`, the simulator backend `rank-pbft-sim-v1` (DEC-69, 2026-10-17;
§5 describes how the engine runs it). Where the code settles what the text above leaves
open:

- A member's own output counts toward the `n`, or `n − f`, outputs it waits for, and it
  ranks only after its own run has ended. An output message carries only its sender's
  own output; members do not relay others' outputs. A ranking entry is one output digest
  with the signatures of every member that sent exactly that output, so identical
  outputs are one entry.
- A ranking that ends while its member is in a view change goes to the next view's
  primary. Every member keeps the valid rankings it receives, in ranking or view-change
  messages, as the pool it proposes from if it becomes primary.
- The primary of view 0 proposes from its pool. A later primary proposes in its new-view
  message: the bundle of the highest-view prepared certificate among the `2f + 1`
  view-change messages it holds, or, if none carries one, every ranking in its pool; with
  fewer than `2f + 1` rankings it waits for more view-change messages.
- A member that has asked for a later view never goes back: it ignores proposals for
  earlier views and sends no prepare or commit in a view it is leaving. It still decides
  in that view if it was prepared there before leaving and then receives `2f + 1`
  commits, which is safe (PBFT's committed-local).
- A member joins a view change when `f + 1` other members ask for later views (PBFT
  §4.5.2), or at once when it receives a valid proof against its current primary. A
  decided member joins by the first rule only, which carries its prepared bundle into
  the next view.
- Proofs are of three kinds: two headers of one primary for one view; a header for an
  invalid bundle; a signed new-view message that fails its checks.
- Not implemented: retransmission, and fetching a bundle or an output a member lacks. A
  member that decides without the winner's text replies without it, and the client
  waits for a reply that carries it.
- Members that lie are scripted (`byzantine` faults): they can send their output to some
  members only, or different outputs to different members; rank chosen authors first
  and the rest in reverse honest order; as primary, leave out rankings, equivocate
  (waiting, if needed, until two different bundles can be formed), or propose nothing;
  send prepares under headers the primary never signed; and withhold chosen message
  types. In everything else they follow the protocol.
- Checked by `tests/test_bft_protocol.py` and `tests/test_rank_pbft_sim.py` (§8), including
  150 runs with random delays, losses, and liars in which no two honest members decided
  differently. That is evidence, not a proof.

#### Rankings to every member: `bft_rank_broadcast.py`

`protocols/bft_rank_broadcast.py` (DEC-153, 2026-11-12) is the protocol above with O27's
option (a): a primary may no longer choose which honest rankings to leave out. It is the
design of the uncommitted "version 2" on the worktree branch `protocol_v2` (2026-10-31; deleted 2026-11-12, DEC-155),
moved into its own module as a subclass of `bft.Member`. Three hooks in `bft.Member`
(`_send_ranking`, `_take_proposal`, `_new_view_ok`) are where it differs; in `bft.py` they do
what the code did before. Pre-prepare, prepare, commit, the rule, the view change and the
client are unchanged.

- **Rankings.** Every member sends its signed ranking to every member. A member that
  receives a ranking straight from its ranker also forwards it to the current primary, so a
  liar that keeps its ranking from the primary alone still reaches it, and the members that
  hold it do not refuse the primary's bundle.
- **Deadline.** Every member's ranking deadline is `ranking_deadline_ms` after its own start.
  An honest primary proposes as soon as it holds all `n` rankings, else at its deadline with
  the `2f + 1` or more it holds (`ranking_wait_ms` is not used).
- **The check.** A member accepts a bundle of all `n` rankings at once. One of fewer it
  checks only at its deadline: the bundle must hold a ranking from every member whose
  ranking this member held `ranking_margin_ms` before the deadline; otherwise it asks for a
  view change. A new view's bundle gets the same check, unless it carries a prepared
  certificate, which PBFT requires to be re-proposed whatever it holds.
- **Per ranker.** The check asks for a ranking from each member, not for the one this member
  received. A liar that signs different rankings for different members therefore cannot make
  honest members refuse; which of its rankings is bundled is its own choice, as its ranking
  always is.
- **Why it works.** A liar primary that leaves out an honest ranking that reached the honest
  members in time is refused by all `2f + 1` of them, so its bundle gets at most the `f`
  liars' prepares and the view changes. If `k` honest members hold a ranking in time and the
  bundle lacks it, at most `2f + 1 − k` honest members accept: below a quorum when `k ≥ f + 1`;
  when `k ≤ f`, the ranking was late for most members, and leaving it out is what an honest
  primary that had not received it would do.
- **Why not refuse and retry.** A first proposal (in conversation, 2026-11-11) had a member
  refuse with the missing ranking attached and the primary propose again in the same view.
  That is not safe as stated: a member that has prepared the first bundle cannot prepare a
  second in that view, so the retry can strand the view without a quorum. Forwarding before
  the proposal gets the ranking to the primary without a second proposal.
- **Timing.** The margin covers two message delays and the members' start skew, so an honest
  primary is not refused for a ranking that reached others just before the deadline. A ranking
  delayed past it may be left out, by an honest primary or a liar; with honest rankings that
  late a liar primary chooses among them, which an honest one would not. On a network that
  delivers honest rankings within the margin, it can leave out none.
- **Cost.** In the normal case `n(n − 1)` ranking messages and `(n − 1)(n − 2)` forwards
  replace `n − 1`; every other count is unchanged. A fault-free run decides at the same time:
  `bft_rank_f1` with `broadcast` decides at 724 ms, as without it. The planner does not price
  the extra messages (§9.3).
- **Selected** by the optional `broadcast` record of the `rank_pbft` settings
  (`ranking_deadline_ms`, `ranking_margin_ms`, the margin below the deadline), under
  `rank-pbft-sim-v1`, `protocols-sim-v1` and their networked counterparts; the orchestrator
  passes the two values in the request's `timing`. Inputs without it keep their identities.
- **Measured** (§7, X44): E1's replay ran every committee under it; a liar primary then decided
  exactly what an honest primary decides, in every composition, benchmark and `f`, and one that
  leaves out honest rankings is replaced after one view change, about 2.1–2.2 s later. Offline,
  the same case is the "all rankings" bundle of X40 and DEC-149's spreadsheet.
- **What it does not stop.** Liars' own rankings (with all rankings, liar texts still won
  4–55% of committees, X40). Liars now see the honest rankings before sending theirs, and can
  shape theirs to tip the rule; a commit-then-reveal round would stop that, at one more round.
  Outputs sent to some members only: members then rank different sets (the same per-author
  check could apply to outputs; not built). Texts written to sway the rankers' models.
- **Tests.** `tests/test_bft_rank_broadcast.py` (§8): the normal case and its message counts,
  the same decision time, a primary that leaves out honest rankings replaced (`f = 1, 2`, and
  two liar primaries in a row), a ranking kept from the primary reaching it forwarded,
  different rankings to different members, a silent member, a ranking inside the margin, the
  settings, and the simulator and real nodes over TCP. The random schedules of
  `test_bft_protocol.py` run it too: 150 for safety, 60 for a decision once the network is
  timely, the latter also with a liar primary that leaves out honest rankings.

#### Open choices

- The output and ranking time limits, and the scenario fields for them (the simulator's
  `rank_pbft` settings are a first version).
- The rate of changes of primary the default should price, once E1 or runs measure it.
- Retransmission and fetching missing bundles or outputs.

### 9.8 The CFT protocol: propose, amend, rate

**Status: the chosen CFT protocol (DEC-70, DEC-72, 2026-10-17).** The method is the
user's (DEC-70); the change of leader is Claude's recommendation, adopted by the user
(DEC-72). The rules marked Claude's fill in what those decisions leave open (DEC-71,
DEC-73, not reviewed). **Implemented 2026-10-26** (DEC-97; the choices DEC-98 and DEC-99
are Claude's, not reviewed): in the simulator as `protocols-sim-v1`, over the network as
`protocols-net-v1`, and priced by the planner, by default in its average case (§2.2,
DEC-102); see "Implementation" below. It replaces Paxos, the CFT half of DEC-12: the planner
no longer prices Paxos except under the legacy `textbook-v1`, though CFT committees are
still decided by the central collector unless a `protocols-*` backend is chosen. It is not
model-checked.

The idea: one member, the leader, runs the task, and the others check its output
instead of running the task themselves. If more than `f` members approve, the leader's
vote included, that output is the answer. Otherwise each member that disagreed writes
its own version, and the committee ranks the versions. An answer goes to the client only
once a majority of the committee holds it, so that if the leader crashes, the next member
in a fixed order can take over without the client ever receiving two different answers.
Members do not lie; at most `f` crash, the leader included.

#### Steps

`n = 2f + 1` members. The order of leaders is the planner's leader `L`, then the other
members by agent ID; view `v` is led by the `(v + 1)`-th member of that order, `L_v`, and
the others are its followers.

| # | Step | From, to | Messages |
| ---: | --- | --- | ---: |
| 1 | The orchestrator assembles the committee by cost (the planner) | | |
| 2 | Dispatch: the task, the committee, `f`, the order of leaders, and the time limits | orchestrator to every member | `n` |
| 3 | The leader runs the task | | |
| 4 | Ballot: the view, the task and the leader's output | leader to each follower | `n − 1` |
| 5 | Each follower checks the output (a model call): it approves, or it rejects with a justification and writes its own version | | |
| 6 | Ballot reply: approve, or reject with the justification | follower to leader | `≤ n − 1` |
| 7 | A follower that rejected sends its version | follower to every other member | `≤ (n − 1)²` |
| 8 | Vote: with `f` follower approvals (`f + 1 > f` with the leader's own) the answer is the leader's output; at the ballot's time limit with no rejection, too; otherwise steps 9 to 11 follow | | |
| 9 | Ranking request: the versions to rank, the leader's output and the version of each member that rejected in time | leader to each member that replied in time | `≤ n − 1` |
| 10 | Each of them ranks the versions (a model call) and sends its ranking | member to leader | `≤ n − 1` |
| 11 | The leader ranks the versions too and combines the rankings it holds at the ranking time limit into a weighted rank; the best version is the answer | | |
| 12 | Store: the view and the answer | leader to each follower | `n − 1` |
| 13 | Acknowledgement: the follower has stored the answer | follower to leader | `≤ n − 1` |
| 14 | Reply: once `f` followers have acknowledged (`f + 1` members hold the answer), the answer to the client and a decided notice to the followers | leader to client and to each follower | `1 + (n − 1)` |
| 15 | Completion notices; the leader's names the followers that did not reply in time | each member to orchestrator | `n` |
| 16 | Change of leader, only when needed (below) | | `≤ n − 1` each, and the steps after the dispatch again |

Steps 9 to 11 are the amendment round, and a view has one at most.

#### Rules for steps 3 to 11 (Claude's, DEC-71)

- **Votes.** The leader's own vote counts, so `f` approvals among the `2f` followers
  pass. A crashed or late follower casts no vote. A reply that arrives after the
  ballot's time limit is discarded.
- **When the ballot ends.** The leader takes its output as the answer as soon as `f`
  followers approve, without waiting for the rest. It moves to the ranking as soon as
  more than `f` followers have rejected, since `f` approvals can then no longer come. At
  the time limit, with no rejection it takes its output, marked with the approvals
  received and the number of silent followers; with a rejection it moves to the ranking.
- **The check.** A follower that rejects writes its justification and its whole version
  in the same model call. Identical versions (the same canonical digest, DEC-60) are one
  candidate.
- **Who ranks.** The leader and the members that replied to the ballot in time,
  approvers included. Members that did not reply take no part in the amendment round.
- **What they rank.** Every version in the request, their own included, as members do
  in the BFT protocol (DEC-66), shown without authors in an order fixed by digest. A
  member ranks once it holds the request and the listed versions; a version that never
  reached it, because its author crashed while sending it, is placed last.
- **The weighted rank.** A version's score is the sum, over the rankings, of the
  ranker's weight times the version's place (1 is best). The lowest score wins. Weights
  are equal until proficiency is measured (O19). A tie goes to the version that more
  members wrote, then to the smallest digest.
- **The end of the ranking.** The leader takes the answer when every ranking has arrived
  or at its ranking time limit, with the rankings it holds. Its own ranking is always
  among them, so a live leader always reaches an answer.
- **The first leader.** The leader should be the most proficient member. Until
  proficiency is measured (O19), the planner chooses it by cost, as it does today.
- **Silent members.** The leader's completion notice names them. The planner plans one
  batch at a time and does not use the list; a later batch could leave them out
  (milestone 3).

#### Change of leader (DEC-72; details Claude's, DEC-73)

- **Time limits at the followers.** A follower expects from the leader of its view: the
  ballot within `leader_wait` of entering the view (for view 0, of receiving the
  dispatch); after its ballot reply, a ranking request or the store within the ballot
  time limit plus one hop; after its ranking, the store within the ranking time limit
  plus one hop; after its acknowledgement, the decided notice within `store_wait`.
  `leader_wait` must cover a run: the longest quoted run time plus two hops.
- **Asking for a new leader.** When one of these limits ends, the follower sends the
  next leader in the order a takeover request for the next view. The request carries
  what the member holds: the answer it stored and the view it was stored in, the output
  of the latest ballot it received, and its reply to that ballot with its version. From
  then on it ignores proposals and stores of earlier views; it still accepts a decided
  notice from any view.
- **Taking over.** The next leader takes over once it holds takeover requests from a
  majority, `f + 1` members counting its own, which it makes when its own time limit
  ends. Its first message in the new view tells the members that the leader changed. If
  it does not take over in time, the members' limits end again and the request goes to
  the member after it.
- **Where the new leader starts.** From the requests it holds: (a) if any carries a
  stored answer, it takes the one stored in the highest view and goes straight to the
  store (step 12); (b) otherwise, if any carries a ballot, it holds the latest ballot's
  output to a vote again, and a member that already checked that output resends its
  reply and version without a new model call; (c) otherwise it runs the task itself.
- **Why the client never gets two different answers.** An answer leaves the leader only
  after `f + 1` members hold it (step 14). Two majorities of `2f + 1` members always
  share a member, so the `f + 1` requests a new leader needs include one from a member
  that stored the answer, and it stored it before asking, since afterwards it stores
  nothing for the old leader. The new leader therefore finds that answer and sends the
  same one. By the same argument an answer stored in a later view can only repeat one
  that may already have gone out, as in Paxos (Lamport, "Paxos Made Simple"). The client
  can receive the same answer more than once and keeps the first.
- **Example** (`f = 1`, order A, B, C). A has B's approval, stores X at B, B acknowledges,
  and A replies X to the client but crashes before its decided notice reaches B or C.
  B's and C's time limits end; B holds its own request and C's, a majority. B's request
  carries the stored X, so B stores X at C, replies X to the client, and sends the
  decided notice. The client receives X twice and nothing else. Had A crashed before
  storing X anywhere, X could not have gone out, and B would hold the ballot again.
- **A slow leader** that is replaced while still working is handled the same way: the
  members that asked for the change no longer store for it, so it cannot gather `f`
  acknowledgements from them.

#### Guarantees, and when they hold

They assume that at most `f` members crash, the leader included, that no member lies,
and that messages between live members arrive within the time limits.

- **One answer per task.** Every copy the client receives is the same answer (above).
- **An answer always comes.** Every wait ends at a time limit and every count is over
  the replies received, so crashed followers cannot stop a view. At most `f` of the
  first `f + 1` leaders can crash, so at most `f` changes of leader are needed. A live
  leader that is slower than the time limits can be replaced too; that is safe and costs
  time.
- **What an answer has behind it.** One taken by the vote was approved by at least `f`
  followers that read it. One taken at the ballot's time limit without a rejection may
  have been checked by fewer, by none if every follower was silent; the result reports
  the approvals and the silent members.
- **Not claimed:** that the answer is right; that approvals are independent evidence,
  since followers read the leader's output before they vote, which is weaker evidence
  than separate outputs that match (O18's record, with a hand calculation); that the
  protocol is correct in every interleaving, which has not been model-checked.

#### Cost

**Priced by the planner** since 2026-10-26: the default prices the normal case below with
the quoted checks (§2.2, DEC-102), plus amendment rounds and changes of leader at
configured rates; `protocols-worst-v1` prices the worst case (§2.9, DEC-99). These are the
formulas, in the notation of §2.1, as first written with the worst case budgeted (DEC-63,
superseded for the default by DEC-102). Added symbols: `k_ti` and `κ_ti`, the price and time of member `i`'s check in its
worst form (a rejection with its own version); `r_ti` and `ρ_ti`, the price and time of
member `i`'s ranking; `L_v`, the leader of view `v` (`L_0 = L`). Quotes carry `k`, `κ`, `r`
and `ρ` since DEC-103; the default prices a check at its quote whether it approves or
rejects.

**Messages**, from the dispatch to the reply, with the decided notices and without the
completion notices, as README counts:

| | `n = 3` | `n = 5` | `n = 7` |
| --- | ---: | ---: | ---: |
| Normal case, the vote passes: `6n − 4` | 14 | 26 | 38 |
| Amendment round, no change of leader, versions sent member to member: `n² + 6n − 5` | 22 | 50 | 86 |
| The same, versions forwarded by the leader: `8n − 6` | 18 | 34 | 50 |
| Worst case, `f` changes of leader, versions member to member: at most `n + (f + 1)(n² + 5n − 5) + f(n − 1)` | 43 | 148 | 341 |
| The same, versions forwarded: at most `n + (f + 1)(7n − 6) + f(n − 1)` | 35 | 100 | 197 |
| Paxos, as `textbook-v1` prices it: `6n − 4` | 14 | 26 | 38 |

The normal case is the dispatch, five messages between the leader and each follower
(ballot, reply, store, acknowledgement, decided notice) and the reply: the same count as
Paxos as the superseded model prices it. The amendment round adds the versions and two messages per
follower. Each change of leader adds at most one takeover request per member and one
more pass of every step after the dispatch, so the worst-case rows are bounds.

**Price.** One pass of view `v`, with the amendment round and the versions sent member to
member, costs `P_v = 6·H(G, L_v) + 2·S(G) + μ(L_v, c_t)`; with the versions forwarded,
`P_v = 7·H(G, L_v) + μ(L_v, c_t)`.

```text
exact, normal:  C   = w_tL + Σ_{i≠L} k_ti + Σ_{i∈G} F(i) + 5·H(G, L) + μ(L, c_t) + K_t
exact, worst:   C_f ≤ Σ_{v=0}^{f} w_tL_v + (f + 1)·Σ_{i∈G} (k_ti + r_ti) + Σ_{i∈G} F(i) + K_t
                      + Σ_{v=0}^{f} P_v + Σ_{v=1}^{f} H(G, L_v)
planned, worst: Ĉ_f = Σ_{i∈G} (w_ti + (f + 1)(k_ti + r_ti) + F(i)) + K_t + (f + 1)·μ(L, c_t)
                      + a·H(G, L)
   versions member to member:  a = 7n + 7f − 7 + 2(f + 1)(n − 1)
   versions forwarded:         a = 8(n + f − 1)
```

- The normal case has Paxos's messages and price, except that the followers check
  instead of running the task: `k_ti` in place of `w_ti`.
- In `P_v` the ballot, replies, request, rankings, store, acknowledgements and decided
  notices cost `7·H(G, L_v)`; versions sent member to member cost every ordered pair that
  does not start at the leader, `2·S(G) − H(G, L_v)`; then the reply. A change of leader
  adds the takeover requests, at most `H(G, L_v)`.
- Compute in the worst case: at most `f + 1` runs, by the first `f + 1` leaders, and at
  most `f + 1` checks and rankings by every member. These are bounds: a leader that
  crashes before its ballot wastes a run but no checks or rankings, and one that crashes
  later wastes rankings but not its run, since the next leader reuses its output.
- The planned form bounds each term by links to `L`: `Σ_v w_tL_v ≤ Σ_{i∈G} w_ti`, since
  `f + 1 ≤ n`; `H(G, p) ≤ (n − 2)·μ(p, L) + H(G, L)` by the triangle inequality, and the
  later leaders are distinct followers, so `Σ_{v=1}^{f} H(G, L_v) ≤ (n − 2 + f)·H(G, L)`;
  `S(G) ≤ (n − 1)·H(G, L)` (§2.2); and `μ(L_v, c_t) ≤ μ(L_v, L) + μ(L, c_t)`. It never falls
  below the exact cost, and with `L` fixed each member adds a term of its own, so the
  property that makes the search fast (§2.3) still holds.
- Every member holds a slot until its completion notice (DEC-62); a crashed leader's
  slot is held until the enforced stop.
- On `cft_f1` (one region, every message 1 credit, a run 10 credits, budget 100), with
  checks and rankings unpriced: 29 in the normal case, against 49 for Paxos (`textbook-v1`); 37 with
  an amendment round (33 forwarded); and with one change of leader at most 68 exact and
  98 planned (60 and 88 forwarded). If a check and a ranking each cost as much as a run,
  the normal case costs 49, as Paxos does, and the worst case 188 exact and 218 planned
  (180 and 208 forwarded), well past the budget.

**Time.** `L_L` is the largest latency between the leader and a follower, and `D` the
largest between two members. The time limits must hold whichever member leads:

```text
normal:          T   = setup + lat(o, L) + e_tL + max_{i≠L} (2·lat(L, i) + κ_ti) + 2·L_L + lat(L, c_t)
amendment round: T_a = setup + lat(o, L) + e_tL + ballot_wait + ranking_wait + 2·L_L + lat(L, c_t)
f changes:       T_f ≤ setup + max_i lat(o, i) + (f + 1)·W + max_i lat(i, c_t)
   where W = leader_wait + ballot_wait + ranking_wait + store_wait + 2·D, the longest a view lasts,
         leader_wait  ≥ max_i e_ti + 2·D
         ballot_wait  ≥ max_i κ_ti + 2·D
         ranking_wait ≥ max_i ρ_ti + 2·D
         store_wait   ≥ 2·D
```

- The steps run one after another: the leader's run, the checks, in the worst case the
  rankings, then the store. Paxos, as `textbook-v1` prices it, runs every member at once (§2.9).
- Normal case: the leader goes on as soon as `f` followers approve, so the `f`-th fastest
  follower sets the time; the formula takes the slowest, as §2.4 does.
- A view that fails lasts at most `W`: the wait for the ballot, each later wait plus one
  hop, and the wait for the decided notice. The view that succeeds ends within `W` too.
  Each time limit must be at least what its step takes without faults, or replies from
  live members are discarded.
- Processing time, `agreement_ms` in §2.4, comes on top.
- On `cft_f1` (2 ms per message, a 500 ms run, deadline 1,000 ms, 50 ms of processing),
  with checks and rankings of 200 ms (assumed, as `bft_rank_f1`'s ranking run) and every
  time limit at its minimum: 722 ms in the normal case and 926 ms with an amendment
  round, 772 and 976 ms with processing, against 572 ms estimated for Paxos (`textbook-v1`);
  the default's estimate is the normal case's 772 ms. With
  one change of leader the bound is 1,854 ms (1,904 ms with processing); even the
  simplest case, A crashing before its ballot, has B's time limit end at 516 ms and B's
  own run end at 1,018 ms. Budgeting one change of leader needs a deadline of about
  2 seconds.

#### Implementation

`protocols/cft.py` (DEC-97, DEC-98, 2026-10-26): one state machine per
member (`Member`), the rating rule (`weighted_rank`), and the client's `AnswerCollector`.
As with `bft.Member`, a handler takes the time and one input (the request, its run's
output, a check's or a ranking's result, a message, a timer) and returns actions:
messages, timers, a run, a check, a ranking, the reply, its decision, journal entries. It
reads no clock, draws no random number, and does not import the engine. The simulator
runs it under `protocols-sim-v1` (§5) and the nodes under `protocols-net-v1` (§9.9); both
run BFT committees by §9.7 unchanged. Where the code settles what this section leaves
open (DEC-98, Claude's):

- A member that rejects sends its version to every other member, as DEC-70 has it; the
  forwarding variant below stays a recommendation.
- Time limits are counted from the member's own events: `leader_wait` for the first
  message of the view's leader (from the dispatch in view 0, from its takeover request in a
  later view), `ballot_wait` after its verdict, `ranking_wait` after its ranking, and
  `store_wait` after its acknowledgement. Any message from the view's leader starts the
  wait again. The settings include the hop the design adds to each limit.
- The leader's ballot has a time limit too, `ballot_wait`. When it ends with a rejection
  the amendment round starts; with none, the output is the answer (`time_limit`): members
  that have not replied are taken to have crashed.
- A member ranks as soon as it holds the ranking request, with the versions it holds; a
  listed version it lacks is placed last. The leader rates only versions whose text it
  holds, so a version whose author crashed while sending it cannot win.
- A new leader takes over once `f + 1` members have asked, its own request among them.
  It stores the answer stored in the highest view if a member holds one; otherwise it
  checks the latest ballot's output (or reuses its earlier check) and puts it to the vote
  again; otherwise it runs the task, or reuses its own earlier run.
- A version's authors, used to break ties, are the members the leader knows wrote it.
- The client keeps the first answer it receives.
- A simulated check approves an output the harness judges correct, and otherwise rejects it
  and writes the member's own output as its version; a simulated ranking orders versions as
  the BFT judge does (DEC-66). The nodes' `reference` adapter does the same.
- Members hold their slot from the request until they decide or are cancelled; a crashed
  leader's slot is held until the enforced stop.
- Records carry no signatures of their own, since members do not lie; over the network the
  envelope's signature proves the sender. Nothing is resent.

Tests: `test_cft_protocol.py`, `test_protocols_sim.py`, `test_online_protocols.py`,
and for the prices `test_protocols_pricing.py` (§8). Measured times are in §7, X27.

#### Open choices

- **Versions sent member to member, or forwarded by the leader.** DEC-70 has the member
  that disagrees send its version to every other member, and this section follows it, as
  does the implementation (DEC-98). **Claude's recommendation:** the member writes its version and sends it with its ballot
  reply, and the leader forwards the versions unchanged with the ranking request. A CFT
  leader does not lie, so forwarding gives it no power over the content. It needs fewer
  messages, its price depends only on the links to the leader, exact and with no bound,
  it is never slower, since a member cannot rank before the leader's request arrives
  anyway, and no member can lack a listed version when its author crashes while sending.
- Prices and times for a check and a ranking: quotes carry them since DEC-103, from
  assumed lengths (§6.1) until E1 measures them. `protocols-worst-v1` still prices each at
  a run's quote (DEC-99), which overstates them.
- The time limits, and where they are set. Runs set their own; `protocols-worst-v1`
  assumes they are at the minimums above (DEC-99).
- The rates of amendment and of changes of leader the default should price.
- Choosing the first leader by proficiency, and the weights of the ranking (O19).
- Whether the worst case prices changes of leader by the bound above, as
  `protocols-worst-v1` does, or by the exact sum for the known order of leaders.

#### Relation to the earlier proposals

The method takes up several of Claude's suggestions of 2026-10-12 (O18's record): time
limits, counting the replies received, the threshold with the leader's vote, and the most
proficient leader. Others were not taken up: modifications as exact edits applied by
code, acceptance criteria that a rejection must name, and leaving a member's placing of
its own version out of the count. Claude's earlier proposals for CFT, two thresholds with
a blind ballot and propose then approve, stay on record under O18 and are not chosen.
Starting members as needed (X20) is not used: only the leader runs at the start.

### 9.9 The networked runtime (milestone 4, first step)

**Status: implemented 2026-10-21 as the first step of milestone 4 (DEC-93; Claude's
choices, not reviewed).** README "Networked runtime" is the contract. The code is
`src/bft_mas/network/` and `interfaces/deployment.py`.

#### What it is

The simulator runs a batch inside one Python process, with a virtual clock and a model of
the network. The networked runtime runs a batch with real processes: one *node* per agent
(`bft-mas node`) and the *orchestrator* (`bft-mas orchestrate`), which plans, dispatches,
and collects. They talk over TCP, and every message is signed, so the receiver knows who
sent it. A BFT committee runs the protocol of §9.7 among its members' nodes. The code
that decides what a member does is the simulator's `bft.Member`; the node only
carries out what it asks for. Under `protocols-net-v1` a CFT committee runs §9.8 the same
way, with the simulator's `cft.Member` (DEC-97, 2026-10-26). Direct
committees, and CFT committees under the other backends, send their results to the
orchestrator, which counts votes as the simulator's central collector does.

#### Who takes part, and what is assumed

| Party | Runs | Trusted |
| --- | --- | --- |
| Orchestrator | `bft-mas orchestrate`: plans, dispatches, collects, and acts as every task's client | Yes (DEC-52) |
| Node | `bft-mas node`, one per agent: runs the agent's tasks and, for a protocol task, its protocol member | No. Up to `f` members of a BFT committee may lie in any way; in a CFT committee up to `f` may crash |
| Deployment file | Shared by every party: each party's address and public key | Whoever writes it is trusted to have collected the right keys |

Each party holds one private key, which never leaves its machine. The network may delay,
drop, reorder, or repeat messages, and anyone on it may read them (there is no
encryption) or inject messages, but nobody can forge another party's signature. The
clocks of different machines may differ by up to 5 s.

#### Why public-key signatures

The simulator signs with a keyed hash per member, and any member can check any signature,
because every key sits in the one process. Between real parties that do not trust each
other this does not work: whoever can check a keyed hash can also make one. The protocol
needs signatures that a third party can check: a bundle carries the signed rankings of
`2f + 1` members, and every member must be able to check each of them without being able
to forge any. Ed25519 gives that. Each party has one private key; its public key is in
the deployment.

The same key signs two kinds of things, each under its own prefix: *envelopes* (every
message on the wire) and *protocol records* (outputs, rankings, headers, prepares,
commits, view changes, replies). Because the prefixes differ, a signature of one kind is
never valid as the other, so a signed envelope cannot be passed off as a protocol record,
or the reverse.

#### Messages on the wire

A message is a length-prefixed frame of canonical JSON (at most 4 MiB) holding one
envelope: sender, receiver, `boot`, sequence number, task, attempt, type, body, and the
sender's signature over all of it. A receiver accepts it only if all of these hold, each
for a reason:

- *It is addressed to the receiver.* A message meant for one member cannot be replayed to
  another.
- *It comes from a party in the deployment and carries that party's valid signature.* The
  sender the protocol code acts on is the one the signature proves, what §5 calls the
  identity the transport authenticated. A sender named inside a body is never trusted.
- *Its sequence number is above every earlier one from the same sender and boot.* A copy
  of an earlier message is refused. `boot` is drawn when a process starts, so a sender
  that restarts is not mistaken for a replay; a receiver remembers the last 16 boots per
  sender, so a lying sender that keeps inventing boots cannot exhaust its memory (it can
  only replay its own messages, which it could send again anyway).

Two further rules stop replays that the sequence numbers cannot: every run draws a new
run ID, and attempt IDs derive from it, so a protocol record signed in one run names an
attempt that does not exist in another; and a node refuses a request that has passed its
stop time, so an old request replayed after the node restarted is not run again.

#### A run, step by step

The example is `examples/online/bft_f1.json` on one machine: agents a1 to a4, `f = 1`,
nodes started with `--emulate-quotes --ranking-ms 200`, so each run takes its quoted
500 ms and each ranking 200 ms.

| # | Who sends what to whom | In the example |
| ---: | --- | --- |
| 1 | The orchestrator plans with SCIP | committee a1 to a4, leader a1; about 15 ms |
| 2 | It opens a TCP connection to every member's node, then rechecks the plan at that moment; a member it cannot reach fails the recheck | all four reachable |
| 3 | It holds one slot per member, charges each task its exact cost, and draws a new run ID | 78 credits |
| 4 | `request`: orchestrator to each member: the task, its input, the committee, `f`, the order of primaries, the time limits, and how long until the stop | 4 messages |
| 5 | Each node runs the task through its adapter | 500 ms each |
| 6 | `output`: each member to every other member, signed | 12 |
| 7 | Each member ranks the outputs it holds, its own included, through its adapter | 200 ms each |
| 8 | `ranking`: each member to the primary, signed | 3 |
| 9 | `pre_prepare`: the primary's signed header and bundle, to every other member | 3 |
| 10 | `prepare`: each other member to every other member, carrying the primary's header | 9 |
| 11 | `commit`: each member to every other member | 12 |
| 12 | `reply`: each member that decided, to the orchestrator; it accepts at `f + 1 = 2` equal replies | 4; accepted about 740 ms after dispatch |
| 13 | `completion`: each member to the orchestrator; the orchestrator sends `cancel` to members whose notice has not arrived, and they answer with their notice | 4, plus repeats |

The waits alone come to 700 ms (the 500 ms run and the 200 ms ranking); the rest, about
40 ms, is the processes' own work, mostly checking signatures. On this machine an
Ed25519 check takes about 0.26 ms and a signature about 0.09 ms, every envelope is
checked on arrival, and a pre-prepare's bundle of four rankings carries further
signatures (those already checked are cached). The simulator gives 724 ms for the same
waits, because it adds a 10 ms setup and 2 ms per message and counts no processing. The
members send the same 43 protocol messages as in the simulation.

When the primary is silent or lies, the members change it exactly as in the simulator,
because the same state machine decides; the tests check a silent primary, a primary that
sends two bundles, and two liars at `f = 2` over TCP (§8).

#### Time

Time zero is when `orchestrate` starts, after the solver library has loaded. The
scenario's `planning_time` stands for that moment, and every other timestamp keeps its
offset from it: a deadline 10 s after `planning_time` falls 10 s after the run starts.
This lets a scenario written for the planner run on any date. Planning and connecting
take real time, so the plan is rechecked at the real decision time and a slow start can
make a task miss its deadline or fail the recheck. The scenario's heartbeat times and
quote expiries are compared at the same shifted times, so they describe the scenario, not
the live nodes; the connection check of step 2 is the only live check of a node.

A node cannot read the orchestrator's clock, so a request carries `stop_in_ms`, the time
left to the stop boundary, and the node stops the member that long after the request
arrived; it may stop a few milliseconds late. The request also carries the time it was
issued by the orchestrator's clock, which the node uses only to refuse a request issued
more than 5 s in its future or whose stop time passed more than 5 s ago.

#### The node

A node keeps one record per attempt: the request, the protocol member for a BFT task,
whether its run has finished, its completion notice, and its timers. Everything happens
on one event loop, so no state is shared between threads; the adapter's calls run in
threads and report back to the loop.

The member's actions (`bft.Member`, `cft.Member`) map to the node as
follows:

| Action | What the node does |
| --- | --- |
| `send` to a member | an envelope to `agent:<id>` |
| `reply` | an envelope to the orchestrator |
| `timer` | a timer on the event loop that calls the member back |
| `rank` | the adapter's ranking, in a thread; its order is passed to `on_ranked` |
| `run` (CFT) | the adapter's run, in a thread; its output is passed to `on_output` |
| `check` (CFT) | the adapter's check, in a thread; its verdict and version are passed to `on_checked` |
| `decided` | a completion notice to the orchestrator |
| `log` | a journal entry |

Two changes to `bft.Member` make this possible, and neither changes the
simulator's results: a member can be given its signer (the node's Ed25519 key) instead of
taking one from the keys it verifies with, and `on_ranked` can be given the order a
ranking run produced outside the member. A supplied order loses any digest the member did
not rank from, and any repeat, so a faulty adapter cannot produce a ranking the other
members would reject.

A node accepts requests and cancellations only from the orchestrator, and checks each
request: it must name this agent, carry a valid payload that matches its digest, use a
workload, policy, and backend the node runs, and, for a protocol task, name a committee
of `3f + 1` (BFT) or `2f + 1` (CFT) deployed agents that includes this one, with the
primaries or leaders in some order of the same agents. Members' messages can arrive before the node's own request, since
members start at slightly different times; they are kept (at most 10,000 in all and
1,000 per sender, so that one member cannot crowd out the others) and handled when the
request arrives. At the stop boundary the node stops the member, drops its timers and
calls, and forgets the attempt, remembering only its ID, so late messages for it are
ignored.

If the adapter fails, the member has no output: under the central collector it reports a
`failed` completion, and in the protocol it takes part without an output of its own. If
its ranking fails, it abstains from ranking, as a member that is too slow would.

#### The adapter

An adapter has three calls: `execute(job)` returns the member's raw output text,
`rank(job, own, outputs)` returns the digests of the outputs best first, and `check(job,
value)` approves a CFT leader's output or rejects it with the member's own version. A model adapter
would build the prompt from the task, call the model, and write the answer in the
workload's output format; for ranking it would show the outputs and parse the model's
order. The only adapter so far, `reference`, is not a model: it computes the workloads
as the simulator's honest members do (in the same few wordings, fixed by agent ID), and
ranks as the simulator's honest judge does, its own output first and then the outputs the
workload's check finds correct. That check knows the right answer, which a real member
would not. It exists so that everything except the model can be run and tested now.

#### How it differs from the simulator

| | Simulator | Networked runtime |
| --- | --- | --- |
| Clock | Virtual microseconds | Each machine's monotonic clock |
| Network | Link latencies from the scenario; scripted delays, drops, copies, partitions | TCP; faults are whatever happens |
| Signatures | A keyed hash per member, checkable only inside the process | Ed25519, one key per party, checkable by anyone with the deployment |
| Setup | Requests leave `setup_ms` after dispatch | Requests leave at once |
| Central collector | Commits `agreement_ms[mode][f]` after the threshold is reached | Commits at once |
| Ranking run, check | Last `ranking_ms`, `check_ms` | Last as long as the adapter takes |
| Faults | The fault script | Real crashes and hangs; scripted lies only through a node's test-only `--behavior` |
| Run and attempt IDs | Deterministic | New every run |
| Report | Every member's protocol state, the harness's fault assessment, replications | The orchestrator's view; each node keeps its own journal |

#### What it does not provide yet

- *Encryption.* Messages are signed, not encrypted; tasks and outputs can be read on the
  path. TLS with each party's certificate pinned in the deployment would add it.
- *Durability* (milestone 3). A node or orchestrator that restarts has forgotten its
  attempts; holds, charges, and results live in memory only.
- *Retransmission.* A message that cannot be delivered is dropped and counted; the
  protocol then relies on its timers, and a member that lacks a decided bundle or an
  output does not fetch it (as in the simulator, §9.7 "Implementation").
- *A model adapter* (milestone 5), so that members' outputs and rankings come from models.
- *A gap between runs.* A node whose late message to the last run's orchestrator fails
  to connect drops everything to the orchestrator for 0.5 s (`DOWN_FOR_S`), so a run
  started on the same nodes within that time can lose replies or completions. X27 started
  its runs 2 s apart.
- *Limits on unauthenticated connections*: anyone who can reach a port can open
  connections and send frames, which are refused but cost the receiver work.
- *Checks a node could make itself*: it does not count its own slots, and trusts the
  orchestrator's committee and primaries (DEC-52).
- *Pricing.* The planner prices the protocols' fault-free path (§2.2); a CFT committee
  under `central-net-v1` runs every member, which that price does not cover.

#### Tests

`test_online_crypto.py`, `test_online_transport.py`, `test_online_deployment.py`,
`test_online_runtime.py`, and `test_online_protocols.py` (§8). The runtime tests start real nodes and the orchestrator on
local ports in one process, and one test starts them as separate processes through the
commands. They have passed repeatedly, also with three copies running at once on one
machine; nothing has been run across machines.

## 10. Where the earlier documents went

On 2026-10-10 the documents were reduced to four (DECISIONS DEC-45). Nothing was
deleted. Links inside the archived files are relative to the repository root as it was
then, so some no longer resolve.

| Earlier document | Now |
| --- | --- |
| DESIGN.md (first version) | Rewritten as this file; the original is `archive/docs/before_2026-10-10/DESIGN.md` |
| FORMULATION.md | §2 here (the implemented model). Full text, including the diameter and hub models and their proofs: `archive/docs/FORMULATION.md` |
| ALGORITHMS.md | §3 and §7 here. Every method and experiment record, X1–X18: `archive/docs/ALGORITHMS.md` |
| EXPERIMENT_DESIGN.md | The limits listed in §7. Full text: `archive/docs/EXPERIMENT_DESIGN.md` |
| LATENCY_PROFILES.md | The table in §6.1. Every figure and source: `archive/docs/LATENCY_PROFILES.md` |
| TESTING.md | §8 here. Each test group in detail: `archive/docs/TESTING.md` |
| MILESTONE_1_PLAN.md, MILESTONE_2_PLAN.md | Implemented. §5 and README "Simulation" describe the result; the plans are in `archive/docs/` |
| PENDING_CHANGES.md | Nothing is pending. P1–P6 and their history: `archive/docs/PENDING_CHANGES.md` |
| DEFERRED.md | §9.2 here; `archive/docs/DEFERRED.md` |
| DECISIONS.md change log, design choices C1–C87, review findings | `archive/docs/DECISION_LOG_DETAIL.md` |
