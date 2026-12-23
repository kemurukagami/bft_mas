# BFT MAS assignment core

A static batch planner. Clients submit tasks to one orchestrator, which assigns each
task to a single agent (direct), a crash-fault-tolerant committee (CFT, `2f+1` members,
running propose, amend, rate), or a Byzantine committee (BFT, `3f+1` members, running rank,
then agree). Every selected member must independently satisfy its task's skill and
capability requirements. SCIP minimizes the total monetary cost, which is the price of
the members' model calls plus the price of the protocol messages, while enforcing
exactly one committee per task and shared agent capacity. Small batches are solved
exactly; batches too large to enumerate are planned by a bounded search.

The package selects assignments and can execute one planned batch in a virtual-time
simulation, with a central result collector or with the chosen agreement protocols run
message by message among simulated members: rank, then agree for BFT committees, and
propose, amend, rate for CFT committees (see "Simulation"). It can also run a batch over
a real network: one node process per agent and an orchestrator, exchanging
Ed25519-signed messages over TCP, with committees running the same protocol code (see
"Networked runtime"). That runtime is a first step: messages are not encrypted, nothing
is durable, and nodes compute the workloads instead of calling a model. Durable state and
a model adapter are later steps. The planner prices the two protocols in their average
case, which until the rates of disagreement and failure are measured is their fault-free
path; it can also price their worst case. The earlier Paxos and PBFT prices are kept only
to reproduce old experiments (see "Cost and latency model").

This file is the contract: input formats, commands, statuses, and output fields. The
other documents:

- [DESIGN.md](DESIGN.md): how the system works and why. The formal cost model, the
  search methods, the simulator, experiment results, test coverage, and the roadmap.
- [DECISIONS.md](DECISIONS.md): the current state, open questions, and every decision.
- `archive/`: the earlier, longer documents (`archive/docs/`) and the first planner
  (`archive/milestone1_diameter/`).

Contents:

| Section | What it covers |
| --- | --- |
| [Install and run](#install-and-run) | setup and the commands |
| [Examples](#examples) | the five planning scenarios and their expected results |
| [Scenario conventions](#scenario-conventions) | the planning input format |
| [Cost and latency model](#cost-and-latency-model) | what a committee costs and how long it takes |
| [Search modes](#search-modes) | exact enumeration and the bounded search |
| [Limits, statuses, and diagnostics](#limits-statuses-and-diagnostics) | statuses, exit codes, rejection reasons |
| [Plan artifact structure](#plan-artifact-structure) | the output of `plan` |
| [Simulation](#simulation) | `simulate`: input, timeline, faults, statuses, report |
| [Networked runtime](#networked-runtime) | `keygen`, `local-deployment`, `node`, `orchestrate`: running a batch over TCP |
| [Quotes from a node catalog](#quotes-from-a-node-catalog) | `quote` |
| [Regions from locations](#regions-from-locations) | `regions` |
| [Python API](#python-api) | calling the planner, simulator, and networked runtime from code |

## Install and run

Python 3.11 or newer is required. Create a dedicated `bft-mas` Conda environment
and install from this repository's requirements files:

```bash
conda create --name bft-mas python=3.13 pip -y
conda run -n bft-mas python -m pip install -r requirements-dev.txt -e .
conda run -n bft-mas bft-mas validate examples/bft_f1.json
conda run -n bft-mas bft-mas plan examples/bft_f1.json
conda run -n bft-mas bft-mas simulate examples/simulation/bft_f1.json
conda run -n bft-mas bft-mas quote examples/simulation/priced_batch.json examples/catalogs/published_nodes.json
conda run -n bft-mas bft-mas regions examples/feasible_capacity.json --max-width-km 150
conda run -n bft-mas python -m pytest -q
```

"Networked runtime" below shows how to start agent nodes and run a batch on them
(`keygen`, `local-deployment`, `node`, `orchestrate`).

`requirements.txt` pins the runtime solver, numpy, GeographicLib, and `cryptography`
(Ed25519 signatures for the networked runtime);
`requirements-dev.txt` includes them and pins pytest. For runtime-only installation, use `-r requirements.txt -e .` instead.
These pin direct dependencies, not every transitive dependency. No environment
activation is required when using `conda run -n bft-mas` above. Both
`bft-mas` and `python -m bft_mas` invoke the CLI.

The solver is **SCIP**, through **PySCIPOpt 6.1.0**. SCIP uses the
[Apache 2.0 license](https://www.scipopt.org/scip/doc/html/LICENSE.php), and
[PySCIPOpt wheels](https://pyscipopt.readthedocs.io/en/stable/install.html) include
SCIP on supported platforms. The tested Linux wheel provides SCIP 10.0.1.

Save an inspectable JSON artifact and export the optimization model:

```bash
mkdir -p artifacts
conda run -n bft-mas bft-mas plan examples/feasible_capacity.json \
  --output artifacts/plan.json --export-model artifacts/model.lp
```

The JSON output contains the normalized snapshot, candidates, eligibility/filter
diagnostics, estimated enumeration counts, solver metadata, selected plan, cost
breakdown, and independent validation. Solver logs do not go to stdout.
Model export occurs only when a solver model is constructed; earlier generation
limits or empty candidate pools produce JSON diagnostics without a model file.

## Examples

All five use two regions, `east` (centered at 40°N 75°W) and `west` (37°N 122°W). The
orchestrator and every client are located near the east center. A message costs 1
credit and takes 2 ms within a region, and costs 4 and takes 40 ms between regions; every
agent quotes a 500 ms run for 10 credits, and a member of a committee also quotes a check
or a ranking of 200 ms for 4 credits.

| Scenario | Expected result |
| --- | --- |
| `direct.json` | Agent a1 (east) is chosen over a2 (west); 15 credits |
| `cft_f1.json` | Three members, leader a1, which runs the task while the others check it; 37 credits |
| `bft_f1.json` | Four members, primary a1; every member runs and ranks; 127 credits planned, 109 actual |
| `infeasible_capacity.json` | BFT needs all four free slots, leaving none for the simultaneous direct task |
| `feasible_capacity.json` | A fifth agent (west) takes the direct task; 151 credits planned, 133 actual |

"Planned" and "actual" differ only for BFT committees (see the cost model below). Each
example has a single best plan.

The scenarios use an explicit fixed planning time. They remain reproducible even
when run on a different calendar date. The planner does not read the wall clock
to enforce task deadlines, reserve capacity, or dispatch work.

## Scenario conventions

A scenario is the complete configuration of one planning problem: the region network,
agents, tasks, quotes, planning time, and planner settings. Scenarios do not execute
workers or simulate failures. Use the examples as complete JSON templates. Unknown
fields, duplicate JSON keys, duplicate IDs/pairs, invalid references, and malformed
values are errors.

- `schema_version` is `4`. `skills` declares the skill vocabulary. Empty skill
  sets are allowed; each task's full required set must be contained in every member.
- `network` describes where things are and what messages cost:
  - `regions`: one record per region, for example a cloud region or metro area:
    `{"name": "east", "location": {"latitude": 40.0, "longitude": -75.0}}`. The
    location is the region's center. Names and centers must be distinct.
  - `orchestrator_location`: where the orchestrator runs, as a latitude/longitude
    object.
  - `links`: one entry for **every unordered pair of regions, including each region
    with itself**. Each entry is
    `{"between": ["east", "west"], "message_price": 4, "latency_ms": 40}`:
    the price of one message in credits and the one-way latency bound in ms. Both
    are nonnegative integers. The order within `between` and of the list does not
    matter.
  - Both tables must satisfy the triangle inequality: a direct link may not be
    dearer or slower than a detour through a third region, and a same-region value
    may not exceed a round trip to another region. The BFT cost bound and the
    latency estimate depend on this.
- **Regions are derived from coordinates.** Every agent has a `location`, every task
  a `client_location`, and the network an `orchestrator_location`. Each is assigned
  to the region whose center is nearest by WGS84 surface distance (GeographicLib 2.1,
  compared in whole meters, with equal distances going to the smallest region name).
  The assigned regions appear in the output as `region`, `client_region`, and
  `orchestrator_region`; they are not accepted as input. Latitude must be within
  [-90, 90] and longitude within [-180, 180]; values must be finite JSON numbers,
  not strings or booleans. Distance is used only for this assignment: prices and
  latencies come from the link tables. The region centers and the link table can be
  written by hand or derived from the parties' locations by clustering (see "Regions
  from locations").
- Agents carry static availability, heartbeat, capacity, free slots, supported
  modes/executors/result policies, a `location`, public identity, and version.
  Identity strings must be distinct. This is manual static admission, not
  authentication. Agents in the same region are interchangeable for communication;
  they differ only in their quotes.
- Tasks carry a version, input reference and lowercase SHA-256 digest, integer
  budget, absolute deadline, allowed modes, nonnegative integer `fault_tolerance`,
  executor, result-policy identifier, and `client_location`, where the task was
  sent from and its result returns to. Executor/policy identifiers are opaque
  strings matched against each agent's declared support; versioned names such as
  `exact-v1` are a naming convention, not an enforced format or loaded policy.
  The input digest is checked for SHA-256 hex syntax, not against fetched content:
  the planner does not fetch inputs, load executors/policies, or validate outputs.
- Supported mode names are `direct`, `cft`, and `bft`. Positive fault tolerance
  forbids allowing direct mode. If a task requires Byzantine protection, allow
  only BFT; allowing CFT explicitly authorizes the optimizer to choose it.
- Quotes are unique per task/agent pair and contain integer compute credits,
  execution milliseconds, expiry, and version. Missing or expired quotes exclude
  that pair. Expiry means `expires_at <= planning_time`. Quotes no longer carry
  communication prices: those come from the protocol and the network tables.
- A quote may also give the agent's **judgments** for the task, each as a time and a
  price that come together: `check_ms` and `check_cost`, for checking a CFT leader's
  output, and `ranking_ms` and `ranking_cost`, for ranking the committee's outputs. Under
  the default cost model a quote for a task that allows CFT with `fault_tolerance` above
  zero must give the check, and a quote for a task that allows BFT, or CFT when
  `amendment_permille` is above zero, must give the ranking; otherwise the input is
  invalid. `bft-mas quote` writes them from a node catalog (see "Quotes from a node
  catalog"). They are left out of the snapshot identity when absent.
- Timestamps require a timezone and are normalized to UTC. Deadlines must follow
  planning time; heartbeat timestamps cannot be in the future. Stale/unavailable
  agents cannot receive new assignments. Zero free slots are handled by the solver.
- Durations are integer milliseconds. `bound_provenance` (`assumed`, `measured`, or
  `guaranteed`) records the supplier's assertion about the latency table and the
  agreement bounds; it does not independently establish a timing guarantee.

The task batch must be nonempty; the agent list may be empty. Record versions are
positive integers. Capacity is capped at `10^9`, free slots must be between zero
and capacity, and the seed must be between zero and `2147483647`. Boolean values
are not accepted as integers. All time-based eligibility checks use the explicit
`planning_time`, including deadline and quote-expiry checks.

Schema versions 1 to 3 are rejected, not migrated.

Required configuration:

```json
{
  "credit_unit": "credit",
  "setup_ms": 10,
  "agreement_ms": {"direct": {"0": 0}, "cft": {"0": 20, "1": 50}, "bft": {"0": 40, "1": 100}},
  "bound_provenance": "assumed"
}
```

`agreement_ms[mode][f]` is the non-network processing time of the agreement step
(signing, verifying, deciding) for that mode at fault tolerance `f`. Network time is
computed separately. Every mode a task allows must have an entry for that task's
`fault_tolerance`; modes no task uses may be omitted. Direct mode only has `"0"`.

Optional configuration defaults:

| Field | Default | Meaning |
| --- | --- | --- |
| `heartbeat_max_age_ms` | 60000 | Maximum admitted heartbeat age, inclusive |
| `generation_limit` | 100000 | Maximum committees enumerated across the whole batch |
| `search` | `auto` | `exact`, `bounded`, or `auto` (see "Search modes") |
| `solver_time_limit_ms` | 30000 | SCIP solve limit; zero permits testing unresolved outcomes |
| `seed` | 0 | SCIP randomization seed |
| `accept_feasible` | false | Whether to accept a validated, limited incumbent |
| `cost_model` | `protocols-average-v1` | How committees are priced (see "Cost and latency model"): `protocols-average-v1`, the protocols that run, in their average case; `protocols-worst-v1`, the same protocols in their worst case; or `textbook-v1`, the superseded Paxos and PBFT prices. Only `textbook-v1` is left out of the snapshot identity, so scenarios that name it keep their earlier IDs |
| `amendment_permille` | 0 | Average model only: how often, per thousand CFT tasks, the leader's output is rejected and the amendment round runs; an integer from 0 to 1000 |
| `leader_change_permille` | 0 | Average model only: how often, per thousand committee tasks, the committee changes leader once; an integer from 0 to 1000 |

## Cost and latency model

The planner prices each committee by the protocol it runs (DECISIONS DEC-102):
propose, amend, rate for CFT and rank, then agree for BFT ([DESIGN.md](DESIGN.md) §9.8,
§9.7; "The CFT protocol backend" and "The BFT protocol backend" below). The default cost
model, `protocols-average-v1`, prices their **average case**. Until the rates of
disagreement and failure are measured (experiment E1), that is the **fault-free path**:
no member crashes, and a CFT leader's output passes its followers' checks. The two rates
of the configuration add the expected cost of amendment rounds and changes of leader.
Two other models can be named: `protocols-worst-v1`, the same protocols in their worst
case, and `textbook-v1`, the superseded Paxos and PBFT prices (the last two subsections).
Let `c` be the client's region and `o` the orchestrator's.

Each committee has a **leader**: in CFT the member that runs the task, in BFT the first
primary, in direct mode the single agent. The planner picks it.

**What a committee does on the fault-free path:**

| Phase | Direct | CFT, `n = 2f+1` | BFT, `n = 3f+1` |
| --- | --- | --- | --- |
| Orchestration | client→orchestrator submit, orchestrator→client membership notice, then orchestrator→member dispatch and member→orchestrator completion for every member | same | same |
| Model calls | the agent runs the task | the leader runs the task; each follower checks its output | every member runs the task, then ranks the outputs |
| Agreement | none | per follower: ballot, verdict, store, acknowledgement, decided notice | outputs from every member to every other (`n(n−1)`), rankings to the primary (`n−1`), pre-prepare (`n−1`), prepares (`(n−1)²`), commits (`n(n−1)`) |
| Result | agent→client | leader→client | every member→client |

**Cost.** `total_cost = compute_cost + orchestration_cost + agreement_cost + result_cost`.
Each message costs its link's `message_price`, and each model call its quote: a run its
`compute_cost`, a check its `check_cost`, a ranking its `ranking_cost`. Budgets and the
objective use `total_cost`.

For BFT, the exact agreement cost is 6 × the sum of message prices over all member pairs
plus the primary's links once. The planner instead uses the upper bound `(6n−5)` × the
sum of prices from the primary to each other member, routing every message between two
other members through the primary. It never underestimates, and at the best primary it
is below twice the exact cost. Each candidate reports both: `agreement_cost` and
`total_cost` are planned, while `actual_agreement_cost` and `actual_total_cost` are exact.
For direct and CFT committees the two are equal unless rates are set. Because budgets are
checked against the planned cost, a BFT committee whose exact cost fits the budget can
still be rejected.

**Rates.** `amendment_permille` (CFT) and `leader_change_permille` (CFT and BFT) add the
expected cost of paths other than the fault-free one, at the given rate per thousand
tasks; both are 0 by default and are allowed only with this model.

- *An amendment round* is priced with every follower rejecting: each follower's version to
  every other member, the leader's ranking requests and the rankings, and every member's
  ranking call (`ranking_cost`).
- *A change of leader*, in CFT: every follower's takeover request, then one more
  fault-free pass from the planner's leader (its run, the checks, five messages per
  follower, the answer). In BFT: the view change and the new view's prepares and commits,
  three messages between every pair of members.
- In the planned cost every member's share is rounded up on its own, with a message
  between two followers priced through the leader; in the exact cost the whole extra is
  priced message by message and rounded up once.
- The rates change the cost, not the deadline check, which uses the fault-free path.

**Latency.** The fault-free path, with `exec_i`, `check_i` and `rank_i` member `i`'s quoted
`execution_ms`, `check_ms` and `ranking_ms`, and `R` the largest latency from the leader to
another member:

```text
direct:  setup_ms + lat(o, a) + exec_a + lat(a, c) + agreement_ms[direct][0]
cft:     setup_ms + lat(o, L) + exec_L + max_followers (2 × lat(L, i) + check_i) + 2R + lat(L, c) + agreement_ms[cft][f]
bft:     setup_ms + max_i (lat(o, i) + exec_i) + max_i rank_i + 9R + lat(P, c) + agreement_ms[bft][f]
```

- CFT: the dispatch to the leader, its run, the ballot, the slowest follower's check and
  verdict, the store and its acknowledgements, and the answer.
- BFT: every member's dispatch and run, the outputs, the slowest ranking, the ranking to
  the primary, the pre-prepare, the prepares, the commits, and the replies. Any two
  members are at most `2R` apart and a member at most `lat(P, c) + R` from the client
  (the triangle inequality), which gives `9R`.
- The estimate takes the slowest member where the protocol goes on with the fastest few,
  so it is conservative. Fault-free simulated runs of both protocols on random batches,
  with checks and rankings no longer than the quoted ones, decide no later than it
  (`tests/test_average_pricing.py`).
- `agreement_ms` (processing) comes on top. A committee is eligible when the estimate fits
  the time remaining to its deadline; finishing exactly at the deadline is allowed.

**Leader choice.** For each committee, the planner evaluates every member as leader
and keeps the cheapest one that meets the deadline within budget, with ties going to
the lowest agent ID. There is one candidate per (task, members, mode).

**Objective.** SCIP minimizes the sum of `total_cost` over tasks. All arithmetic is in
integers. SCIP is a numerical solver: the adapter conservatively rejects batches
whose sum of per-task maximum candidate costs exceeds `10^12`. This is not a formal
exact-arithmetic certificate.

At `fault_tolerance = 0`, direct, CFT, and BFT committees are single agents. Direct and CFT
cost the same; a lone BFT member still ranks its own output, so it costs its ranking more.
They remain separate candidates. Among equal costs, tie-breaking (below) picks the first
allowed mode in name order: `bft`, `cft`, `direct`.

**Equal-cost plans.** When several plans have the same optimal cost, the planner
returns one fixed by rule, not whichever the solver found first. Tasks are taken in
`task_id` order; for each, the planner picks the earliest candidate in that task's
candidate list (ordered by mode name, then member IDs) that some optimal plan can
still use, and keeps it for the remaining tasks. The result is the same for every
solver seed and version. `solver.tie_break` is `LEXICOGRAPHIC` when this was done,
and `INCOMPLETE` if the solver time limit ran out first, in which case the plan is
optimal but not the one the rule defines. It is null without a proven optimum.
Under the bounded search the rule applies to the pooled candidates.

On `cft_f1` (one region, 2 ms and 1 credit per message): the leader's run and two checks
(18 credits), orchestration 8, five messages to each follower (10), the answer (1): 37
credits, in `10 + 2 + 500 + (2 + 200 + 2) + 2 × 2 + 2 + 50 = 772` ms. On `bft_f1`: four runs
and four rankings (56), orchestration 10, `(6n − 5) × 3 = 57` planned (`6 × 6 + 3 = 39`
exact), four replies: 127 planned and 109 exact, in `10 + 502 + 200 + 9 × 2 + 2 + 100 = 832` ms.

### The worst case (`protocols-worst-v1`)

With `"cost_model": "protocols-worst-v1"` (DECISIONS DEC-99; named `protocols-v1` until
DEC-103), the same protocols are priced for the worst case they allow, `f` faulty leaders
in a row; the exact cost reported beside it (`actual_*`) is the fault-free path. This model
prices a check and a ranking as the member's run, price and time, and ignores the
judgments of the quotes. Direct tasks are priced as under the default model.

Notation: `L` is the leader (CFT) or the first primary (BFT); `H = Σ_{i≠L} μ(L, i)`, with
`μ` the message price; `S` is the sum of `μ` over all pairs of members; `R` is the leader's
radius, and `D = 2R` bounds the latency between any two members; `E` is the longest quoted
`execution_ms` among the members; `Q` is the sum of their quoted `compute_cost`; and `orch`
is the orchestration cost.

| | CFT, `n = 2f + 1` | BFT, `n = 3f + 1` |
| --- | --- | --- |
| `compute_cost` | `Q`: the leader's run and each follower's check | `2Q`: every member's run and ranking |
| `result_cost` | `μ(L, c)` | `Σ_i μ(i, c)` |
| `actual_agreement_cost` (fault-free) | `5H` | `6S + H` |
| planned `total_cost` | `(2f + 3)·Q + orch + (f + 1)·μ(L, c) + (7n + 7f − 7 + 2(f + 1)(n − 1))·H` | `2Q + orch + Σ_i μ(i, c) + (7 + 6f)(n − 1)·H` |

```text
dispatch = lat(o, L) + R          reply = lat(L, c) + R
cft:  setup_ms + dispatch + (f + 1)·(3E + 10D) + reply + agreement_ms[cft][f]
bft:  setup_ms + dispatch + (E + D) + E + tail + reply + agreement_ms[bft][f]
      w = dispatch + 2E + D + R,   T = w + 2R + 2D,   tail = max(w + 2R + 2D, T·(2^f − 1) + 4D)
```

The bound holds for a run whose time limits are no longer than the minimums below, whose
checks and rankings take no longer than its runs, and whose links are no slower than the
scenario's. A run keeps its own settings; the planner does not set them. Experiment X27
([DESIGN.md](DESIGN.md) §7) found no simulated run past the bound.

| Setting | The minimum the bound assumes |
| --- | --- |
| `propose_amend_rate`: `leader_wait_ms`, `ballot_wait_ms`, `ranking_wait_ms` | `E + 2D` |
| `propose_amend_rate`: `store_wait_ms` | `2D` |
| `rank_pbft`: `output_wait_ms` | `E + D` |
| `rank_pbft`: `ranking_wait_ms` | `w` |
| `rank_pbft`: `view_timeout_ms` | `T` |

On `cft_f1` the committee costs 49 on the fault-free path (a check priced as a run) and is
planned at 218, with a time bound of 3,148 ms, so the example's budget of 100 and 1 s
deadline make it infeasible. On `bft_f1` it costs 133 and is planned at 211, above the
example's budget of 150.

### Superseded: Paxos and PBFT (`textbook-v1`)

Until DEC-102 (2026-10-26) the planner priced CFT committees as single-decree Paxos and
BFT committees as textbook PBFT, in the normal case, with every member running the task.
Neither protocol runs in this system, so those prices describe nothing it does. The model
stays selectable with `"cost_model": "textbook-v1"`, only so that the experiment records
made before 2026-10-26 (DESIGN.md §7, up to X26) can be reproduced: it needs no judgments,
allows no rates, and is left out of the snapshot identity, so such a scenario keeps its
earlier ID. It priced every member's run (`compute_cost`), the orchestration and result
messages as above, and as agreement Paxos's prepare, promise, accept, accepted and decide
between the leader and each follower (`5H`), or PBFT's pre-prepare, prepares and commits
(exactly `4S`, planned as `4(n − 1)·H`). Its latencies were:

```text
cft:  setup_ms + max_i (lat(o, i) + exec_i) + 4R + lat(L, c) + agreement_ms[cft][f]
bft:  setup_ms + max_i (lat(o, i) + exec_i) + 5R + max_i lat(i, c) + agreement_ms[bft][f]
```

It priced the `cft_f1` committee at 49 credits and 572 ms, and the `bft_f1` committee at 90
credits planned (78 exact) and 624 ms.

## Search modes

Before building anything, generation counts every committee the batch could form:
`C(eligible agents, committee size)` for each task and allowed mode. That count,
`generation.estimated_groups`, decides how the batch is planned. `config.search`, or
`--search` on the command line, selects the behavior:

| `search` | Count within `generation_limit` | Count above it |
| --- | --- | --- |
| `auto` (default) | Exact enumeration | Bounded search |
| `exact` | Exact enumeration | `GENERATION_LIMIT`: no candidates, no solver call |
| `bounded` | Bounded search | Bounded search |

**Exact enumeration** builds every committee, so the result is a proven optimum or a
proof of infeasibility. `generation.status` is `COMPLETE`. It is exponential in
committee size: 30 agents at `fault_tolerance = 2` already exceed the default limit.

**The bounded search** builds a small pool of committees per task and lets SCIP choose
among them:

1. For each task, mode, and leader region, it finds the cheapest committee that
   meets the deadline within budget. This step is exact: once the leader's region
   is fixed, each member's cost is its compute price plus a per-region message
   offset, so the best committee is the cheapest members across regions.
2. It builds one greedy plan for the whole batch, taking the least flexible task
   first and retrying with a stuck task moved to the front, and adds that plan's
   committees to the pools.
3. SCIP chooses one committee per task from the pools within capacity, and the
   independent validator checks the plan as usual.

`generation.status` is `BOUNDED` and `candidate_search_complete` is false. What a
bounded result means:

- A plan is valid and accepted, with `planning_status` `PLANNED` and `reason`
  `BOUNDED_SEARCH`. It is the best plan over the pools, **not a proven optimum**.
- If the pools contain no plan, the result is `UNRESOLVED` with `reason`
  `BOUNDED_SEARCH_NO_PLAN`. This is **not** a proof of infeasibility.
- If some task has no committee at all, the result is `INFEASIBLE` with
  `NO_FEASIBLE_CANDIDATE`. That is a proof, because step 1 is exact. The bounded
  search ignores agents with no free slot, so this also covers a task that only such
  agents could serve; exact enumeration reports that case as
  `BATCH_CAPACITY_INFEASIBLE`.

Measured on small random batches where the optimum is known, the bounded search found
a plan for 177 of 178 feasible batches, and 167 of those were optimal. How it works and
what was measured: [DESIGN.md](DESIGN.md) §3.2 and §7.

## Limits, statuses, and diagnostics

Explicitly change the enumeration cap with `--generation-limit 200000`. Group counts
include groups later rejected by budget or deadline.

Agent rejection counts use the first exclusion reason for each agent/task/mode:
`UNAVAILABLE`, `STALE_HEARTBEAT`, `MISSING_SKILLS`, `UNSUPPORTED_MODE`,
`UNSUPPORTED_EXECUTOR`, `UNSUPPORTED_RESULT_POLICY`, `MISSING_QUOTE`, or
`EXPIRED_QUOTE`. Group rejection reasons are:

| Reason | Meaning |
| --- | --- |
| `INSUFFICIENT_QUALIFIED_AGENTS` | Fewer eligible agents than the committee size. Counted once per mode, not per group. |
| `OVER_BUDGET` | No leader keeps the committee within budget |
| `DEADLINE_IMPOSSIBLE` | No leader meets the deadline |
| `NO_FEASIBLE_LEADER` | Some leaders fit the budget and others meet the deadline, but none does both |

A group can be counted under both `OVER_BUDGET` and `DEADLINE_IMPOSSIBLE`.
On `GENERATION_LIMIT`, only preflight counts and agent exclusions are available;
group rejections are empty because no groups have been examined. Under the bounded
search, only `INSUFFICIENT_QUALIFIED_AGENTS` is reported, because groups are not
enumerated.

Planning status is separate from solver status:

| Planning status | Meaning | Exit code |
| --- | --- | --- |
| `VALID` / `PLANNED` | Valid input / accepted independently validated plan. `reason` is `BOUNDED_SEARCH` when the plan came from the bounded search. | 0 |
| `INVALID_INPUT` | Field-level input error | 2 |
| `INFEASIBLE` | Some task has no committee, or SCIP proved a capacity conflict over the complete enumeration | 3 |
| `GENERATION_LIMIT` | `search` is `exact` and the batch exceeds the limit; enumeration did not begin | 4 |
| `UNRESOLVED` | Solver limit without an accepted plan, or the bounded search found no plan | 4 |
| `ERROR` | Solver, independent validation, numeric-range, or I/O failure | 5 |

`validate` checks input structure and invariants; it does not prove feasibility or
run candidate generation. Solver status is `OPTIMAL`, `FEASIBLE_LIMIT`,
`INFEASIBLE`, `NO_SOLUTION_LIMIT`, or `ERROR`. `solver` is null when planning stops
before the solver adapter (generation limit or an empty candidate pool). The
adapter can return a non-null `ERROR` before SCIP starts, for example on an excessive
objective range; `native_status` and `solver_version` can then be null.
A limited incumbent remains visible for inspection, but is accepted only
with `accept_feasible: true` or `--accept-feasible`.
Every accepted plan has passed independent membership, quote, leader, cost, budget,
deadline, capacity, and objective checks.

Scenario processing emits JSON to stdout. `--output` additionally saves results
that finish processing, including infeasible, unresolved, generation-limit, and
solver-error outcomes. Caught input/I/O errors go to stdout and are not saved via
`--output`. Command-line syntax errors use argparse's plain-text stderr and exit
code 2; `--help` is plain text. Output and model paths must differ from each other
and the input scenario. Parent output directories must already exist.

## Plan artifact structure

`plan` emits an inspection artifact; it is not a reloadable scenario file.

| JSON path | Contents |
| --- | --- |
| `planning_status`, `reason`, `accepted` | Application decision and diagnostic |
| `snapshot_id`, `snapshot`, `software_version` | Full normalized planning input and identity |
| `generation` | Batch status (`COMPLETE`, `BOUNDED`, or `GENERATION_LIMIT`), preflight counts, limit, completeness, timing |
| `generation.reports` | Per-task candidates, per-mode counts, agent/group exclusions |
| `solver` | Adapter status, native status, bound/gap, version, timing, optional error, and `tie_break` |
| `solver.plan` | Snapshot ID, selected candidates, and `objective` (`planned_cost`, `actual_cost`) |
| `validation` | Assignment validation result, or null when no plan is returned |

Each candidate lists `members`, `mode`, `f`, `leader`, `compute_cost`,
`orchestration_cost`, `agreement_cost`, `result_cost`, `communication_cost` (the sum
of the previous three), `total_cost`, `actual_agreement_cost`, `actual_total_cost`,
`latency_ms`, and its quote references.

Internal tuples serialize as arrays: for example, rejection counts are arrays of
`[reason, count]` pairs, and `agreement_ms` is an array of `[mode, [[f, ms], ...]]`.
Links in the snapshot are stored once per pair with `region_a <= region_b`. The snapshot
keeps every location and adds the derived `region`, `client_region`, and
`orchestrator_region`. Candidate
IDs bind the complete snapshot, task, members, mode, and `f`; CLI configuration
overrides therefore change both snapshot and candidate IDs. Generation/solver
timings are diagnostic and do not enter those identities. Exported files are not
a persistent run database or reservation system.

## Simulation

`bft-mas simulate simulation.json [--output run.json]` plans one batch, rechecks the
accepted plan at the decision time, and executes it in virtual time with simulated
workers, a transport, and one central result collector per task, or, with a protocol
backend, the agreement protocols among the members of each committee
([DESIGN.md](DESIGN.md) §5 explains the design). Nothing is durable, and the wall clock
never advances virtual time.

**What is simulated.** With the default backend, `central-sim-v1`, members only execute
and report, the collector's vote count stands in for agreement, and the committee's
leader plays no part. With `rank-pbft-sim-v1` (see "The BFT protocol backend"), BFT committees run
the protocol of [DESIGN.md](DESIGN.md) §9.7 message by message, including the replacement
of a faulty primary; CFT and direct tasks keep the central collector. With
`protocols-sim-v1` (see "The CFT protocol backend"), BFT committees run that protocol too,
and CFT committees run propose, amend, rate (§9.8), including the replacement of a
crashed leader; direct tasks keep the central collector. The default cost model prices
these protocols' fault-free path, so a fault-free run of either decides no later than the
plan's estimate when the backend's check and ranking times are no longer than the quoted
ones; with faults it can decide later. `protocols-worst-v1` prices
their worst case.

### Input envelope

| Field | Contract |
| --- | --- |
| `simulation_schema_version` | `1` |
| `planning` | A complete schema-4 planning scenario, parsed exactly as by `plan` |
| `inputs` | Map from `artifact:<name>` to a workload payload; every task's `input_ref` must name one, and every entry must be used |
| `simulation` | Settings, overrides, and the fault script; every field is optional |

Every task names one of three workloads and a result policy that works with it, and
the selected agents must declare both; the planning examples' `pure-python-v1` /
`exact-v1` are not accepted. The task's `input_digest` must be the SHA-256 of its
payload's canonical JSON (sorted keys, no whitespace).

| Workload | Payload | Honest output | Policies |
| --- | --- | --- | --- |
| `sum-int-v1` | `{"values": [integer, ...]}`: signed 64-bit, at most 10,000, the sum must fit | `{"sum": integer}` | `exact-int-v1` |
| `math-answer-v1` | `{"expression": "<integers with + - * / and parentheses>"}` | `{"answer": "<number>", "reasoning": "<text>"}` | `exact-output-v1` |
| `code-function-v1` | `{"tests": [{"x", "expected"}, ...], "probes": [integer, ...], "solution": "<program>"}` | `{"program": "<expression in x>"}` | `exact-output-v1` |

Honest members of the math and code workloads produce the same result written
differently, as different models would: one member answers `1/4`, another `2/8`,
`0.25`, or `-1/-4`; programs are rewritten into equivalent forms. Which form a member
uses is fixed by its agent ID. Programs use a small language: integers, `x`,
`+ - * // %`, `**` with exponents 0 to 8, unary minus, and `abs`, `min`, `max`. Nothing
is run as Python. A code task's `solution` must pass its `tests`; the solution, the
tests, and the `probes` serve only the harness's check of a committed program.
Simulated honest members rewrite the solution, and the collector reads none of them.

A result policy only validates an output; it does not normalize it. Members vote for
outputs, and two outputs agree only when they are identical: the same canonical JSON
(sorted field names, no insignificant whitespace), and so the same digest. Answers
written `1/4` and `0.25` are different votes, and so are two equivalent programs
written differently. A math or code task therefore commits only when enough members
happen to write their output alike.

| Policy | Output limit | Accepts |
| --- | --- | --- |
| `exact-int-v1` | 4 KiB | only `{"sum": integer}` |
| `exact-output-v1` | 16 KiB | any nonempty object |

Every policy also rejects malformed JSON, duplicate field names, floats, and a claimed
digest that does not match the canonical output. The collector never reads an answer or
runs a program: a well-formed wrong output, such as a program that fails its tests, is a
valid vote.

`simulation` fields:

| Field | Default | Meaning |
| --- | --- | --- |
| `planning_delay_ms` | 0 | Virtual time from `planning_time` to the decision time, when the plan is rechecked and dispatched |
| `stop_grace_ms` | 0 | Workers are stopped, and their slot holds released, at the deadline plus this |
| `agreement_backend` | `central-sim-v1` | `central-sim-v1`; `rank-pbft-sim-v1` to run the BFT protocol for BFT committees; or `protocols-sim-v1` to run it for BFT committees and the CFT protocol for CFT committees |
| `rank_pbft` | none | Required with `rank-pbft-sim-v1` and `protocols-sim-v1`, and only then: `{ranking_ms, output_wait_ms, ranking_wait_ms, view_timeout_ms}` and the optional `broadcast` record, see "The BFT protocol backend" |
| `propose_amend_rate` | none | Required with `protocols-sim-v1`, and only then: `{check_ms, ranking_ms, leader_wait_ms, ballot_wait_ms, ranking_wait_ms, store_wait_ms}`, see "The CFT protocol backend" |
| `execution_ms` | `[]` | `{task_id, agent_id, duration_ms}`: replaces the quoted `execution_ms` |
| `link_latency_ms` | `[]` | `{between: [region, region], latency_ms}`: replaces a link's latency from the planning network |
| `collector_ms` | `{}` | `{mode: ms}`: replaces `agreement_ms[mode][f]` as the collector's processing time |
| `faults` | `[]` | The fault script below |
| `latency_model` | none | Seeded random response times and repeated runs; see "Latency model" |

Overrides change what happens, not the plan. Without a latency model nothing is random;
the latency model has its own seed.

### Latency model

Without a latency model every duration is fixed: a member works for its quoted
`execution_ms`. `simulation.latency_model` instead draws each member's response time
from a profile of the model and hardware it runs on:

```text
response time = ttft_ms + prefill_ms_per_1k_tokens × prompt_tokens / 1000 + output tokens × tpot_ms,
                times a lognormal jitter with median 1 and spread jitter_sigma
```

| Field | Default | Meaning |
| --- | --- | --- |
| `seed` | 0 | Seed of the first replication |
| `replications` | 1 | Runs of the same plan, with seeds `seed`, `seed + 1`, …; at most 10,000 |
| `profiles` | required | `{name, ttft_ms, tpot_ms, output_tokens, prefill_ms_per_1k_tokens, jitter_sigma}` |
| `agents` | required | `{agent_id, profile}`; agents without a profile keep their quotes |
| `tasks` | `[]` | `{task_id, prompt_tokens}`; prompt tokens default to 0 |
| `link_jitter_sigma` | 0 | Lognormal spread applied to every message delay |

`output_tokens` maps a workload category (`arithmetic`, `math`, `code`) or `default`
to a distribution: `{"kind": "fixed", "value"}`, `{"kind": "exponential", "mean"}`,
`{"kind": "lognormal", "median", "sigma"}`, or `{"kind": "mixture", "components":
[{"weight", "distribution"}, ...]}` (one level), each with an optional `max`. Every
agent with a profile needs a distribution for each task it has a quote for. A scripted
`execution_ms` override still wins over the model.

Each draw is a function of the seed and what is drawn (task, member, message), so
runs are reproducible and do not depend on event order. The shapes follow published
workload studies: output lengths are roughly exponential for ordinary generation and
longer and bimodal for reasoning models, and response time grows with output tokens.
The numbers in a profile are the scenario's assumptions, not measurements.
`archive/docs/LATENCY_PROFILES.md` gives profiles built from published figures for
several model and hardware combinations on math and coding tasks, with their sources;
[DESIGN.md](DESIGN.md) §6.1 summarizes them.

The first replication is reported in full; `replications` in the artifact summarizes
all of them: run statuses, and per task the success, deadline-miss, and correctness
rates, commit-time percentiles of the successful runs, and how often commits exceeded
the planner's estimate. `run_status` and the exit code describe the first replication.
With a latency model, commits can exceed the estimate: measuring how often is the point.

### Timeline and agreement

Times are microseconds after `planning_time`. A dispatched task waits `setup_ms`;
the orchestrator then sends an execution request to every member. A member works for
its duration after the request arrives, then sends its result to the task's
collector, which is at the task's client, and a completion notice to the
orchestrator. Every message takes the latency of the link between the two regions.

| Mode | Members | Matching results from distinct members to commit |
| --- | --- | --- |
| direct | 1 | 1 |
| CFT | `2f + 1` | `f + 1` |
| BFT | `3f + 1` | `2f + 1` |

When an output first reaches the threshold, the collector processes it for
`agreement_ms[mode][f]` and then commits; the task succeeds only if that is no later
than its deadline. The collector fails the task (`NO_MATCHING_QUORUM`) as soon as the
members without a valid vote can no longer bring any output to the threshold. At the
deadline an undecided task expires (`NO_QUORUM_BY_DEADLINE`, or
`QUORUM_PROCESSING_PENDING` if a quorum was still being processed). After any
decision the collector notifies the orchestrator, which cancels the members whose
completion notice it has not received. A member's slot hold is released by its
completion notice, or at the enforced stop at the latest.

A result counts only if its sender is a member, its claimed `sender` is that member,
its task, version, attempt, epoch, input digest, policy, and backend all match, and
its output passes the task's result policy. A member's first valid result is its vote
for that output; a repeat of the same output has no weight, and a different output
later is recorded as equivocation. The output that reaches the threshold is committed,
attributed to the first member that sent it. The collector never recomputes the
workload: a well-formed wrong output is a valid vote, which the harness reports
separately.

Equal-time events run in this order: scripted controls (crash, cancel, injected
message), setup completion, worker and ranking completion, message delivery, protocol
timers, collector decision, deadline expiry, enforced stop. With `central-sim-v1`, and
without overrides, faults, or a latency model, every direct and BFT commit is no later
than the candidate's `latency_ms`, because the estimate also counts the protocol hops
that are not simulated. A CFT commit can be later: the collector waits for `f + 1`
members' runs, while the estimate counts the leader's run and the followers' checks. (Under
`textbook-v1`, which prices every member's run, CFT commits keep the bound too.)

Before dispatch the whole plan is rechecked at the decision time: availability,
heartbeat age, versions, quote expiry, free slots, and that `latency_ms` still fits.
If any check fails, nothing is dispatched. Each task is charged its exact cost
(`actual_total_cost`) at dispatch, whatever happens afterwards; the charge never
exceeds the planned cost or the budget.

### The BFT protocol backend

With `"agreement_backend": "rank-pbft-sim-v1"` or `"protocols-sim-v1"`, every BFT
committee (`n = 3f + 1` members) runs the protocol of [DESIGN.md](DESIGN.md) §9.7 among its members. The
orchestrator still sends each member its execution request, with the committee, `f`,
and the order of primaries (the planner's leader, then the other members by ID), and
takes no part in the agreement.

1. Each member runs the task and sends its output, signed, to every other member.
2. It ranks the outputs it holds, its own first and included, in a second run of
   `ranking_ms`: once it holds all `n` outputs, or `n − f` of them when `output_wait_ms`
   after its run started has passed.
3. It sends its signed ranking to the primary, which proposes a bundle of the rankings
   it holds under a header it signs: once it holds all `n`, or `2f + 1` when
   `ranking_wait_ms` after its own ranking has passed.
4. Members check the bundle and send prepares, which carry the primary's signed header,
   then commits; a member that holds `2f + 1` matching commits has decided.
5. Every member computes the result from the decided bundle by the same rule and replies
   to the client. Candidates are the outputs listed in at least `f + 1` rankings. Each
   ranking is cut down to the candidates, and a candidate it does not list is placed
   last. A candidate's score is the upper median of its places, the lowest score wins,
   and ties go to the smallest SHA-256 of the bundle's tie basis joined with the
   candidate's digest. The tie basis is the digest of the bundle's ranking orders (each
   ranking's list of output digests, the lists sorted), without signatures, ranker IDs or
   the task, so the same rankings decide the same way in the simulator and on the network. Outputs from a member that signed two different outputs are left
   out.
6. If view `v`'s timer (`view_timeout_ms × 2^v`, started when the member sends its
   ranking) ends first, or a member holds proof that the primary signed two bundles for
   one view or an invalid one, the members change primary as in PBFT; a bundle that may
   have been decided is carried into the new view.

The client accepts a result once `f + 1` members have replied with it and one reply has
carried its text; the task then succeeds, or fails with `NO_ANSWER` if no output was a
candidate. At the deadline an undecided task expires with `NO_DECISION_BY_DEADLINE`. A
member sends its completion notice when it decides, or when it is cancelled. Signatures
are simulated: a member can sign only as itself. Simulated honest members rank their own
output first, then the outputs the harness judges correct, then the others, each in a
fixed order of its own. Messages are not resent when lost, and a member never fetches a
bundle or an output it lacks.

| `rank_pbft` field | Meaning |
| --- | --- |
| `ranking_ms` | Duration of every member's ranking run |
| `output_wait_ms` | After its run starts, how long a member waits for all `n` outputs before ranking with `n − f` |
| `ranking_wait_ms` | After its own ranking, how long the primary waits for all `n` rankings before proposing with `2f + 1` |
| `view_timeout_ms` | View `v`'s timer is this times `2^v`; at least 1 |
| `broadcast` | Optional: `{ranking_deadline_ms, ranking_margin_ms}`. When present, BFT committees run the protocol with rankings to every member (below) |

Protocol message types are `output`, `ranking`, `pre_prepare`, `prepare`, `commit`,
`view_change`, `new_view` between members, and `reply` from a member to the client
(endpoint `client:<task_id>`). For a normal decision a committee sends `3n² − 1`
messages, counting the requests: 47 at `n = 4`.

**Rankings to every member** (`rank_pbft.broadcast`; DESIGN.md §9.7). Every member sends
its ranking to every member, and forwards each ranking it receives from its ranker to the
primary. Every member's ranking deadline is `ranking_deadline_ms` (at least 1) after its
run starts; the primary proposes when it holds all `n` rankings, else at the deadline with
`2f + 1` or more, and `ranking_wait_ms` is not used. A member accepts a bundle of all `n`
rankings at once, and one of fewer only at its deadline and only if it holds a ranking from
every member whose ranking the member held `ranking_margin_ms` (below the deadline, at
least 0) before the deadline; otherwise it asks for a new primary. The same check applies
to a new primary's bundle unless that bundle was prepared in an earlier view. A normal
decision sends `n(n − 1)` rankings plus `(n − 1)(n − 2)` forwards instead of `n − 1`
(18 against 3 at `n = 4`), and decides at the same time. The planner does not price the
extra messages. Inputs without `broadcast` keep their identities.

### The CFT protocol backend

With `"agreement_backend": "protocols-sim-v1"`, every CFT committee (`n = 2f + 1`
members) runs propose, amend, rate ([DESIGN.md](DESIGN.md) §9.8) among its members, and
every BFT committee the protocol above. The orchestrator sends each member its request,
with the committee, `f`, and the order of leaders (the planner's leader, then the other
members by ID), and takes no part in the agreement. Members do not lie; at most `f`
crash, the leader included.

1. The leader runs the task; the followers do not. It sends its output to every
   follower in a `ballot`.
2. Each follower checks the output in a model call of `check_ms` and sends the leader its
   `verdict`. It approves, or it rejects and sends its own version of the output to every
   other member (`version`).
3. With `f` approvals (`f + 1` votes, counting the leader's own), or when
   `ballot_wait_ms` has passed with no rejection, the output is the answer. With `f + 1`
   rejections, or when `ballot_wait_ms` has passed with one, the amendment round starts:
   the leader and every member that replied rank the leader's output and the versions in
   a model call of `ranking_ms` (`rank_request`, `ranking`). The leader waits for every
   ranking, or `ranking_wait_ms` after its own. The answer is the version with the
   lowest sum of places (a version a ranking leaves out takes the place after the last it
   lists); ties go to the version more members wrote, then to the smallest digest. Only a
   version whose text the leader holds can win.
4. The leader stores the answer: it sends it to every follower (`store`). Once `f + 1`
   members hold it (acknowledgements, `ack`), it sends the answer to the client (`reply`)
   and a `decided` notice to the followers.
5. A follower that waits too long for the view's leader asks the next leader in the
   order to take over (`takeover`): `leader_wait_ms` for the leader's first message (from
   the dispatch in view 0), `ballot_wait_ms` after its verdict, `ranking_wait_ms` after its
   ranking, `store_wait_ms` after its acknowledgement. Any message from the leader starts
   the wait again. Once `f + 1` members have asked, itself among them, the new leader
   stores the answer stored in the highest view if a member holds one; otherwise it checks
   the latest ballot's output and puts it to the vote again; otherwise it runs the task.

The client keeps the first answer it receives: every copy is the same answer. At the
deadline an undecided task expires with `NO_DECISION_BY_DEADLINE`. A member holds its slot
from its request until it decides (followers decide on the `decided` notice) or is
cancelled, and then sends its completion notice. A simulated check approves an output the
harness judges correct, and otherwise rejects it and writes the member's own output as its
version; a simulated ranking orders versions as the BFT judge does (its own first, then
those the harness judges correct). Messages are not resent when lost.

| `propose_amend_rate` field | Meaning |
| --- | --- |
| `check_ms` | Duration of every check |
| `ranking_ms` | Duration of every ranking in an amendment round |
| `leader_wait_ms` | How long a member waits for the first message of a view's leader; at least 1 |
| `ballot_wait_ms` | How long the leader waits for verdicts, and a follower after its verdict; at least 1 |
| `ranking_wait_ms` | How long the leader waits for rankings after its own, and a follower after its ranking; at least 1 |
| `store_wait_ms` | How long a follower waits for the decided notice after its acknowledgement; at least 1 |

Member-to-member message types are `ballot`, `verdict`, `version`, `rank_request`,
`ranking`, `store`, `ack`, `decided` and `takeover`; the answer goes to the client as
`reply`. A normal decision takes `5(n − 1)` of them and one reply.

### Fault script

Each entry has a unique `id` and a `kind`. `at_ms` is milliseconds after dispatch.

| Kind | Fields | Effect |
| --- | --- | --- |
| `crash` | `agent_id`, `at_ms` | The worker stops everything and never sends or responds again |
| `silent` | `task_id`, `agent_id` | The member sends nothing for the task: no result, no completion notice |
| `result` | `task_id`, `agent_id`, `messages` | The member sends these result messages instead of its own |
| `inject` | `task_id`, `agent_id`, `at_ms`, `output`, optional `claimed` | An extra result message from `agent_id` (any agent) |
| `delay` | `message`, `extra_ms` | Matching messages arrive later |
| `drop` | `message` | Matching messages are lost |
| `duplicate` | `message`, `copies`, optional `after_ms` | Extra copies arrive `after_ms` after the original's normal delivery time |
| `partition` | `links`, `start_ms`, `end_ms` | Messages on these directed links are lost if sent or due in `[start_ms, end_ms)` |
| `cancel` | `task_id`, `at_ms` | The orchestrator cancels the task |
| `byzantine` | `task_id`, `agent_id`, and at least one of the fields below | For a member of a BFT committee under `rank-pbft-sim-v1` or `protocols-sim-v1`: the member lies in the scripted ways and otherwise follows the protocol |

`byzantine` fields: `output_to` (members it sends its output to), or `outputs`
(`[{"to": [members], "output": "<raw text>"}, ...]`, different outputs to different
members); `favor` (authors whose outputs it ranks first, the rest in reverse honest
order); as primary, `omit` (members whose rankings it leaves out), `equivocate`
(`{"to": [members], "omit": [members]}`: those members get a second bundle without these
members' rankings; the primary waits until it can form two different bundles), and
`silent_primary` (it proposes nothing); `forge_prepare` (its prepares carry a header the
primary never signed); and `skip` (protocol message types it never sends). It signs only
as itself. Under `rank-pbft-sim-v1` and `protocols-sim-v1`, a `result` entry for a member
of a BFT committee replaces that member's output with its first message's `output`,
`silent` makes the member send nothing at all, and `inject` does not apply (the run lists
it as unused). Under `protocols-sim-v1` the same holds for a member of a CFT committee,
whose `result` entry replaces the output of any run it makes as leader and the version it
writes when its check rejects.

A result message is `{"output": "<raw text>", "claimed": {...}}`. `claimed` may
replace any of `task_id`, `task_version`, `attempt_id`, `epoch`, `input_digest`,
`result_policy`, `agreement_backend`, `sender`, and `output_digest`, with any JSON
value. A `message` selector is `{"type", "task_id", "agent_id", "occurrence", "to"}`:
`type` is `request`, `result`, `completion`, `decision`, `cancel`, or a protocol message
type; `agent_id` is the worker end, the sender of a protocol message, and is omitted for
`decision`; `occurrence` limits the entry to the nth matching send; `to`, only for
protocol messages between members, limits it to those sent to that member. Copies are
not affected by other entries, except partitions. Partition links are `{"from", "to"}`
with endpoints `orchestrator`, `agent:<id>`, `collector:<task_id>`, or
`client:<task_id>`; at least one end must be an agent, and the two ends must differ.

### Run statuses

| `run_status` | Meaning | Exit code |
| --- | --- | --- |
| `COMPLETED` | Every dispatched task succeeded and cleanup finished | 0 |
| `INVALID_INPUT` | Invalid envelope, payload, digest, executor, or policy | 2 |
| `NOT_DISPATCHED` | Planning was not accepted; `planning.planning_status` says why | 3 if infeasible, 4 for limits or no plan found, 5 for a planner error |
| `ERROR` | A simulator invariant failed, or an I/O error | 5 |
| `DISPATCH_REJECTED` | The accepted plan failed the recheck; nothing was dispatched or charged | 6 |
| `COMPLETED_WITH_FAILURES` | Cleanup finished; some task failed, expired, or was cancelled | 7 |

When nothing is dispatched, tasks whose deadline is before the decision time become
`EXPIRED` (`DEADLINE_PASSED_BEFORE_DISPATCH`) and the others stay `READY`.

### Run artifact

| JSON path | Contents |
| --- | --- |
| `run_status`, `reason` | Outcome |
| `manifest` | `simulation_id`, `snapshot_id`, `plan_id`, `run_id` (null if not dispatched), and versions |
| `input` | The normalized simulation input; the planning scenario is identified by its snapshot ID |
| `planning` | The full planning result, as `plan` prints it |
| `dispatch` | Decision time, whether the batch was dispatched, recheck reasons, selected candidate IDs |
| `memberships` | Per task: attempt, mode, `f`, members, the planner's leader, the threshold, and the backend; for a BFT committee under a protocol backend also `reply_threshold` (`f + 1`) and `primaries`; for a CFT committee under `protocols-sim-v1`, `reply_threshold` 1 and `leaders` |
| `attempts` | Per member: state, start and end, worker time, the duration used and its source (`quote`, `override`, or `latency_model`), the quote, sampled output tokens, crash time, and when and why its hold was released |
| `tasks` | State, reason, backend, decision and cleanup times, `committed` (the agreed `output`, its `digest`, and the first `member` that sent it, or under `rank-pbft-sim-v1` its first author), estimated and observed latency, agreement latency, `evidence` (the collector's, or the client's replies plus `protocol`: for BFT, each member's view, decision, proofs, and forged prepares seen, and the rule's places and scores; for CFT, the order of leaders, each member's view, the views it asked for, its decision, the view it led, its checks and the view it stored in, and `answer`: the view and how it was reached, `vote`, `time_limit`, `ranking` or `stored`, with the approving and silent followers), and the `harness` assessment |
| `accounting` | Per task budget, planned cost, and charged cost; totals; observed worker time |
| `metrics` | Completion rate, deadline misses, slot utilization, and message and byte counts (sent, duplicated, delivered, dropped) |
| `journal` | Every processed event in order |
| `diagnostics` | Unused overrides and faults, late and undelivered messages, wall-clock planning time |
| `replications` | With a latency model: the summary over every replication; otherwise null |

`harness` holds what only the test harness knows: the expected output and whether
the committed output is correct (for math, the same number; for code, the same values
as the reference on the tests, the probes, and x from −20 to 20), the members with injected faults, and whether those
exceed `f` or, for CFT, include a malicious member outside its crash-only assumption.
Messages still in flight when the run closes, typically the last decision notice,
are listed as undelivered. `simulation_id` changes with any input, fault, or setting
and not with record order; `run_id` also binds the plan and the simulator versions.

### Simulation examples

`examples/simulation/` wraps three planning examples with an input and a 100 ms stop
grace. Without faults each commits no later than its estimate, under the central
collector and under the protocol backends:

| Example | Commit | Estimate |
| --- | --- | --- |
| `direct.json` | 514 ms | 514 ms |
| `cft_f1.json` | 564 ms | 772 ms |
| `bft_f1.json` | 614 ms | 832 ms |
| `code_cft.json` | 564 ms | 772 ms |
| `bft_rank_f1.json` | 724 ms | 832 ms |
| `cft_par_f1.json` | 722 ms | 772 ms |

`bft_rank_f1.json` is `bft_f1.json` under `rank-pbft-sim-v1` (ranking 200 ms, output
wait 600 ms, ranking wait 50 ms, view timer 200 ms). Every output has arrived at 514 ms,
the rankings end at 714 ms, and the pre-prepare, prepares, commits, and replies take
2 ms each: the client accepts at 724 ms, 108 ms before the plan's estimate, which takes
the slowest member and the farthest links at every step. It sends 52 messages: 4
requests, 43 protocol messages, 4 completion notices, and the client's decision notice
to the orchestrator.

`cft_par_f1.json` is `cft_f1.json` under `protocols-sim-v1` (checks and rankings 200 ms,
every time limit at its minimum: leader wait 504 ms, ballot and ranking waits 204 ms, store
wait 4 ms). The request reaches the leader a1 at 12 ms, its run ends at 512 ms, the ballot
arrives at 514 ms, the checks end at 714 ms, and a2's approval, the store, the
acknowledgement and the answer take 2 ms each: the client has it at 722 ms. Only a1 runs
the task. If a1's output is wrong, both followers reject it and the amendment round's
rankings pick a follower's version, at 926 ms. If a1 crashes during its run, a2 takes
over at 518 ms and the answer comes at 1,228 ms, past the 1 s deadline, so the task
expires.

`math_bft_rank.json` is `math_bft.json` under `rank-pbft-sim-v1` (ranking 20 s, output
wait 200 s, ranking wait 5 s, view timer 30 s). The same four members write the answer
four ways, but ranking decides among them: 494 of 500 replications succeed, every
committed answer is correct, and 6 expire at the deadline. In 6 runs (1.2%) the
commit comes after the plan's estimate of 259.6 s, because the sampled times exceed the
quoted ones.

`code_cft.json` runs a code task: two of the three members happen to write the program
the same way, so their two votes commit it, and the third member's equivalent program
counts for nothing. `math_bft.json` runs a math task on a BFT committee of two fast
instruct nodes and two slow reasoning nodes, with quotes near each node's 90th
percentile and 500 replications. The four members write the answer four ways, so no
output can reach the three votes needed, and the task fails in every replication: with
`NO_MATCHING_QUORUM` in 496 runs, as soon as three different answers have arrived, and by
the 5-minute deadline in the other 4. The run exits with 7 (`COMPLETED_WITH_FAILURES`).

`priced_batch.json` is a batch of two math and two coding tasks (direct, CFT `f=1`, BFT
`f=1`) over nine agents, one per node of `examples/catalogs/published_nodes.json`, with
quotes generated by `bft-mas quote` and budgets in microdollars (1 credit = US$0.000001).
The planner puts the direct coding task `c2` on the cheap DeepSeek Flash API node (`a8`),
which also joins the BFT math committee and so fills its two slots. The CFT coding task is
led by the Llama 8B node on an H100 (`a1`), which runs the program while the 70B and
R1-distill 8B nodes check it; `a1` sits on the BFT committee too, so its slots are full as
well. The 60-second math task `m1` then goes to the Llama 8B node on an L40S, the cheapest
with a free slot. The plan costs 38,645 credits (about US$0.039; 38,591 exact). Over 500
sampled runs the two direct tasks succeed in every run. The CFT code task and the BFT math
task fail in
every run because their members write their outputs differently: in the first run the
code task's three members, which all run it under the central collector, send three
different programs and the math task's four
members split two and two. The run exits with 7 (`COMPLETED_WITH_FAILURES`).

## Networked runtime

`bft-mas orchestrate` runs one batch for real. The orchestrator and every agent are
separate processes that exchange signed messages over TCP: one `bft-mas node` process
per agent serves that agent's tasks, and `orchestrate` plans the batch, sends each
member its task, and collects the result. BFT committees run the protocol of
[DESIGN.md](DESIGN.md) §9.7 among their members, with the same code as the simulator's
`rank-pbft-sim-v1`; under `protocols-net-v1`, CFT committees run propose, amend, rate
(§9.8), with the same code as `protocols-sim-v1`. Direct committees, and CFT committees
under the other backends, report to a central collector at the orchestrator, as under
`central-sim-v1`. [DESIGN.md](DESIGN.md) §9.9 explains the design.

**What it does not do yet** (DECISIONS DEC-93). Messages are signed but not encrypted:
anyone on the network path can read tasks and outputs, so run it on a private network or
a VPN. Nothing is durable: a node or orchestrator that restarts has forgotten its tasks.
A lost message is not sent again. Nodes do not call a model: the only adapter,
`reference`, computes the workloads as the simulator's honest members do and ranks with
the workload's own check, which knows the right answer, and checks a CFT leader's output
the same way. A node that failed to reach a party treats it as down for 0.5 s and drops
what it sends there meanwhile, so runs on the same nodes should start at least a second
apart.

### On one machine

```bash
mkdir -p artifacts
conda run -n bft-mas bft-mas local-deployment examples/online/bft_f1.json --dir artifacts/deploy
for a in a1 a2 a3 a4; do
  conda run --no-capture-output -n bft-mas bft-mas node --deployment artifacts/deploy/deployment.json \
    --agent $a --key artifacts/deploy/keys/agent-$a.key --emulate-quotes --ranking-ms 200 &
done
sleep 5                        # until every node has printed its LISTENING line
conda run -n bft-mas bft-mas orchestrate examples/online/bft_f1.json \
  --deployment artifacts/deploy/deployment.json --key artifacts/deploy/keys/orchestrator.key \
  --output artifacts/online.json
pkill -INT -f "bin/bft-mas node"     # stops every node on this machine; each prints a summary
```

A node that is not listening yet when `orchestrate` connects makes the run
`DISPATCH_REJECTED` (`<agent>:UNREACHABLE`). `conda run` does not pass signals on, so
stop a node by signalling its Python process (SIGINT or SIGTERM), as `pkill` does here,
or with Ctrl-C when it runs in the foreground.

`local-deployment` writes a new key for every party and a deployment with the
orchestrator at `--base-port` (default 7400) and the agents, in ID order, on the ports
after it, all at `--host` (default `127.0.0.1`). It accepts a batch, a simulation
envelope, or a planning scenario, and never overwrites an existing deployment.

### On several machines

1. Each party creates its own key on its own machine and keeps it there:
   `bft-mas keygen agent:a1 --out a1.key` (or `orchestrator`). The command prints the
   public key; only that leaves the machine.
2. Whoever assembles the system writes `deployment.json` with every party's host, port,
   and public key, and copies it to every machine.
3. Start every agent's node, then run `orchestrate`. Each node's port and the
   orchestrator's port must be reachable from every other party.

### Deployment file

| Field | Contract |
| --- | --- |
| `deployment_schema_version` | `1` |
| `orchestrator` | `{host, port, public_key}` |
| `agents` | `[{agent_id, host, port, public_key}, ...]`: every agent the batch may select |

`port` is 1 to 65535. `public_key` is an Ed25519 public key as 64 lowercase hex digits.
Agent IDs, addresses (host and port), and public keys must each be distinct: a key shared
by two parties would let one sign as the other. The order of agents does not matter.

### Key files

`{"key_schema_version": 1, "party", "private_key", "public_key"}`: the party
(`orchestrator` or `agent:<agent_id>`), the 32-byte Ed25519 seed and the public key, each
in lowercase hex. `keygen` and `local-deployment` create key files readable by their
owner only (mode 600) and never overwrite one. `node` and `orchestrate` refuse a key file
that other users can access, that belongs to another party, or whose public key differs
from the deployment's.

### Batch input

| Field | Contract |
| --- | --- |
| `batch_schema_version` | `1` |
| `planning` | A complete schema-4 planning scenario, parsed exactly as by `plan` |
| `inputs` | As in the simulation envelope: every task's `input_ref` names a payload, and every payload is used |
| `runtime` | `{agreement_backend, stop_grace_ms, rank_pbft, propose_amend_rate}`, every field optional |

| `runtime` field | Default | Meaning |
| --- | --- | --- |
| `agreement_backend` | `central-net-v1` | `central-net-v1`; `rank-pbft-net-v1` to run the BFT protocol for BFT committees; or `protocols-net-v1` to run it for BFT committees and the CFT protocol for CFT committees |
| `stop_grace_ms` | 0 | Members are stopped, and their slot holds released, at the deadline plus this |
| `rank_pbft` | none | Required with `rank-pbft-net-v1` and `protocols-net-v1`, and only then: `{output_wait_ms, ranking_wait_ms, view_timeout_ms}` and the optional `broadcast` record, with the meanings of the simulation's `rank_pbft` (`view_timeout_ms` at least 1) |
| `propose_amend_rate` | none | Required with `protocols-net-v1`, and only then: `{leader_wait_ms, ballot_wait_ms, ranking_wait_ms, store_wait_ms}`, with the meanings of the simulation's `propose_amend_rate`, each at least 1 |

Workloads and policies are those of the simulation. There is no `ranking_ms` or
`check_ms`: a ranking or a check takes as long as the node takes. There are no faults, overrides, or latency model: what
happens is what the network and the nodes do. Time zero is when `orchestrate` starts (the
solver library is loaded first), and the scenario's `planning_time` stands for that
moment: a deadline 10 s after `planning_time` is 10 s after the run starts. Planning and
connecting take real time and count against deadlines, and the plan is rechecked at the
real decision time. The examples' deadlines are therefore longer than the simulation
examples'.

### What happens in a run

1. The orchestrator plans the batch with SCIP. If planning is not accepted, nothing is
   dispatched (`NOT_DISPATCHED`).
2. It connects to the node of every selected agent, then rechecks the plan at that
   moment as the simulator does. A member missing from the deployment
   (`<agent>:NOT_DEPLOYED`) or whose node cannot be reached (`<agent>:UNREACHABLE`) also
   fails the recheck. If any check fails, nothing is dispatched or charged
   (`DISPATCH_REJECTED`).
3. It holds one slot per member, charges each task its exact cost, and draws a new run ID.
   Attempt IDs derive from it, so two runs of the same batch never share an attempt.
4. It sends every member a `request`. The member's node runs the task through its adapter.
5. Under `central-net-v1`, and for direct and CFT tasks under either backend, the member
   sends its `result` to the orchestrator, whose collector applies the simulation's rules
   (sender, context, policy, first vote, equivocation) and its thresholds (1, `f + 1`,
   `2f + 1`). A task commits as soon as one output reaches the threshold, with no
   processing time, and fails (`NO_MATCHING_QUORUM`) as soon as none can.
6. Under `rank-pbft-net-v1`, a BFT committee runs the protocol: outputs, rankings,
   pre-prepare, prepares, commits, and, when needed, view changes, as under
   `rank-pbft-sim-v1`, with the ranking made by the node's adapter. Each member that
   decides replies to the orchestrator, which acts as the client: it accepts a result once
   `f + 1` members have replied with it and one reply carried its text, or fails the task
   with `NO_ANSWER`. Under `protocols-net-v1`, a CFT committee runs propose, amend, rate as
   under `protocols-sim-v1`, with the run, the checks and the rankings made by the node's
   adapter; the orchestrator keeps the first answer it receives.
7. Each member sends a `completion` notice when it has finished (central) or decided
   (protocol). Once a task is decided, the orchestrator sends `cancel` to every member
   whose notice has not arrived, and the member answers with its notice. At the deadline
   an undecided task expires (`NO_QUORUM_BY_DEADLINE` under the central collector,
   `NO_DECISION_BY_DEADLINE` under the protocol). A hold is released by the member's
   notice, or at the deadline plus `stop_grace_ms`, when the node also stops the member.
8. The run closes when every task is decided and every hold released. The orchestrator
   prints its report and exits; the nodes keep running.

### Messages on the wire

A message is a frame: a 4-byte big-endian length, then at most 4 MiB of canonical JSON
holding one envelope:

```text
{"v": 1, "from": party, "to": party, "boot": 16 hex digits, "seq": integer >= 1,
 "task": task ID, "attempt": attempt ID, "type": message type, "body": {...}, "sig": 128 hex digits}
```

`sig` is the sender's Ed25519 signature of the rest of the envelope. A receiver accepts an
envelope only if it is addressed to it, comes from a party in the deployment other than
itself, has a valid signature from that party, and has a sequence number above every
earlier one from the same sender and boot (`boot` is drawn when a process starts). The
sender the receiver acts on is the one the signature proves; a sender field inside a body
is never trusted. Refused envelopes are counted by reason: `MALFORMED`, `WRONG_RECEIVER`,
`UNKNOWN_SENDER`, `BAD_SIGNATURE`, `REPLAYED`, `FRAME_TOO_LARGE` (which also closes the
connection).

| Type | From, to | Body |
| --- | --- | --- |
| `request` | orchestrator to a member | The task: `task_id`, `task_version`, `attempt_id`, `epoch`, `member`, `input_ref`, `input_digest`, `executor`, `result_policy`, `agreement_backend`, the `payload`, `quoted_execution_ms`, `issued_at_ms` (the orchestrator's clock, Unix ms), and `stop_in_ms`; for a BFT protocol task also `committee`, `primaries` (the planner's leader, then the others by ID), `f`, and `timing` (the three `rank_pbft` limits, and with `broadcast` also `ranking_deadline_ms` and `ranking_margin_ms`); for a CFT protocol task `committee`, `leaders` (in the same order), `f`, and `timing` (the four `propose_amend_rate` limits) |
| `cancel` | orchestrator to a member | `task_id`, `attempt_id`, `member` |
| `result` | member to orchestrator | As in the simulation: the task's context, `sender`, `output_digest`, `output` |
| `reply` | member to orchestrator (the client) | The member's signed reply and the output text, as under `rank-pbft-sim-v1` |
| `completion` | member to orchestrator | `task_id`, `attempt_id`, `member`, `outcome` (`finished`, `decided`, `stopped`, or `failed`) |
| `output`, `ranking`, `pre_prepare`, `prepare`, `commit`, `view_change`, `new_view` | member to member | As under `rank-pbft-sim-v1`; the records inside are signed with the member's Ed25519 key |
| `ballot`, `verdict`, `version`, `rank_request`, `ranking`, `store`, `ack`, `decided`, `takeover` | member to member | As under `protocols-sim-v1`, for a CFT committee; members do not lie, so these records carry no signature of their own, only the envelope's |

Signatures inside protocol records and signatures of envelopes use the same key with
different prefixes, so neither can stand for the other. A member checks the other
members' records with the public keys of the deployment.

### Nodes

`bft-mas node --deployment D --agent ID --key K [options]` serves agent `ID` until it
receives SIGINT or SIGTERM. It prints one line, `{"node_status": "LISTENING", "agent_id",
"host", "port"}`, once it accepts connections, and on exit a summary with
`node_status` `STOPPED`, its message counts (sent, received, dropped, by type), refused
envelopes by reason, and handler errors (always empty unless there is a bug). Exit codes:
0 after a normal stop, 2 for invalid input (`INVALID_INPUT`: the deployment, the key, the
behavior file), 5 if it cannot listen (`ERROR`).

| Option | Meaning |
| --- | --- |
| `--adapter` | `reference` (the only one) |
| `--emulate-quotes` | The reference adapter waits each task's quoted `execution_ms` before answering |
| `--ranking-ms` | The reference adapter waits this long before each ranking |
| `--check-ms` | The reference adapter waits this long before each check of a CFT leader's output |
| `--journal` | Append every journal entry here, one JSON object per line (times in µs since the node started) |
| `--behavior` | For tests only: a JSON object with the fields of a simulation `byzantine` fault (`favor`, `omit`, `equivocate`, `silent_primary`, …), applied to every BFT task the node serves |

A node accepts `request` and `cancel` only from the orchestrator, and protocol messages
only from members of the task's committee. It refuses a request (journal
`request_rejected`) that names another member, whose payload is invalid or does not
match its digest, whose workload, policy, or backend it does not run, whose committee is
not `3f + 1` (BFT) or `2f + 1` (CFT) known agents including itself, or that was issued more than 5 s in the
future or has passed `issued_at_ms + stop_in_ms` by more than 5 s (which also refuses an
old request replayed after a node restart). A repeated request for the same attempt is
ignored. Protocol messages that arrive before the node's own request are kept, at most
10,000 in all and 1,000 per sender, and handled when the request arrives.

### Run statuses and report

`orchestrate` uses the statuses and exit codes of `simulate`: `COMPLETED` (0),
`INVALID_INPUT` (2), `NOT_DISPATCHED` (3, 4, or 5), `ERROR` (5: an I/O error, the
orchestrator's port in use, or a run that did not close), `DISPATCH_REJECTED` (6), and
`COMPLETED_WITH_FAILURES` (7). Times are microseconds after time zero.

| JSON path | Contents |
| --- | --- |
| `run_status`, `reason` | Outcome |
| `manifest` | `batch_id` (from the normalized batch), `snapshot_id`, `plan_id`, `run_id` (new every run), `started_at` (UTC), and versions (`runtime` `net-runtime-v1`, `transport` `tcp-ed25519-v1`, the backend, solver, workloads, policies, charging) |
| `input` | The normalized batch; the planning scenario is identified by its snapshot ID |
| `planning` | The full planning result, as `plan` prints it |
| `dispatch` | Decision time, whether the batch was dispatched, recheck reasons, selected candidate IDs |
| `memberships` | As in the simulation |
| `tasks` | State, reason, backend, decision and cleanup times, `committed`, estimated and observed latency, `deadline_missed`, per member whether its completion notice arrived and when and why its hold was released, `evidence` (the collector's or the client's), and `harness` (the expected output and whether the committed one is correct; never used by the run) |
| `accounting` | Per task budget, planned cost, and charged cost; totals |
| `metrics` | Completion rate, deadline misses, dispatch and close times, the orchestrator's message and byte counts (sent, received, dropped, by type), and envelopes it refused |
| `journal` | The orchestrator's events in order |
| `diagnostics` | Wall-clock planning time, late messages, transport handler errors |

### Networked examples

`examples/online/` holds four batches. Each uses the planning scenario of a simulation
example with the deadline moved to give room for real planning and connection time.

| Batch | Backend | What happens |
| --- | --- | --- |
| `bft_f1.json` | `rank-pbft-net-v1` | The four members of `bft_f1` agree on `{"sum": 21}` over the protocol. With `--emulate-quotes --ranking-ms 200`, as separate processes on one machine, the orchestrator accepted at about 740 ms: 700 ms of waiting and about 40 ms of processing, mostly checking signatures. The simulator gives 724 ms for the same times (a 10 ms setup and 2 ms per message, no processing). The members send 43 protocol messages, as in the simulation |
| `cft_f1.json` | `central-net-v1` | Three members send their results to the orchestrator's collector; two matching votes commit `{"sum": 40}` |
| `cft_par_f1.json` | `protocols-net-v1` | The committee of `cft_f1` runs propose, amend, rate: a1 runs the task, a2 and a3 check its output, and the answer `{"sum": 40}` goes to the orchestrator once two members hold it. With calls of 500 ms on one machine, the orchestrator has the answer about 1,016 ms after dispatch (DESIGN.md §7, X27) |
| `math_bft.json` | `rank-pbft-net-v1` | The committee of `math_bft`: the four members write the answer four ways, and ranking decides on a correct one |

## Quotes from a node catalog

`bft-mas quote INPUT CATALOG [--output OUT]` regenerates the quotes of a planning
scenario or a simulation envelope from a **node catalog**: a latency profile and a
price for each kind of node. Each quote's `execution_ms` and `compute_cost` then come
from the same profile the simulator samples, so planning and simulation agree.

```bash
conda run -n bft-mas bft-mas quote examples/simulation/priced_batch.json \
  examples/catalogs/published_nodes.json --output artifacts/priced.json
```

For each agent in the catalog, each task, and each node it maps to, the generator
samples the node's response time and output length (20,000 draws by default, seeded):

| Quote field | Value |
| --- | --- |
| `execution_ms` | the `time_percentile` of the sampled time (default 90th), rounded up |
| `compute_cost` | the price, at the mean (default) or the same percentile, divided by `credit_usd` and rounded up |
| `expires_at` | planning time plus `quote_validity_s` (default one hour) |
| `version` | unchanged when the values are unchanged, otherwise one higher; 1 for a new quote |
| `check_ms`, `check_cost` | for a task that allows CFT with `fault_tolerance` above zero, when the catalog gives `judgments`: a check, quoted as above |
| `ranking_ms`, `ranking_cost` | for a task that allows BFT, or CFT with `fault_tolerance` above zero, when the catalog gives `judgments`: a ranking of `3f + 1` outputs (BFT allowed) or `2f + 1` (CFT only), quoted as above |

A judgment is quoted as a request of its own to the same node. A check reads the
judgment's template, the task's prompt and one output; a ranking reads its template, the
task's prompt and every candidate output, plus `per_candidate_tokens` for each. Each output
counts at the node's mean output length for the task's category. The output is drawn from
the judgment's own distribution. The judgment lengths in the example catalog are
assumptions until experiment E1 measures them (DECISIONS DEC-103).

Billing is per node:

- `{"kind": "gpu_time", "usd_per_gpu_hour", "gpus", "share"}`: GPUs × share × time ×
  hourly price. `share` (default 1) is the fraction of the node one request occupies;
  lower it to model batching.
- `{"kind": "tokens", "usd_per_m_input", "usd_per_m_output"}`: prompt tokens × input
  price + output tokens × output price.

Catalog fields:

| Field | Meaning |
| --- | --- |
| `catalog_schema_version` | 1 |
| `credit_usd` | the US$ value of one credit (the example uses 0.000001) |
| `time_percentile`, `cost_basis`, `quote_validity_s`, `samples`, `seed` | the settings above |
| `nodes` | latency profiles (as in "Latency model") with a `billing` record and an optional `source` note |
| `agents` | `{agent_id, node}`: which node each agent is |
| `tasks` | `{task_id, category, prompt_tokens}`, all optional per task: the category defaults to the task's workload category, prompt tokens to `default_prompt_tokens` (0) |
| `judgments` | optional: `{check, ranking, source?}`, each `{template_tokens, per_candidate_tokens?, output_tokens}` with `output_tokens` a distribution as in "Latency model"; without it no judgment fields are written |
| `notes` | free-text provenance |

Quotes of agents not in the catalog are kept. For an envelope, the simulator's latency
model is set to the catalog's profiles and agent assignments; its seed and replication
count are kept. The result is validated before it is written, and regenerating it with
the same catalog changes nothing. The command prints `{"quote_status", "report",
"document"}`; the report lists each node's sampled mean and percentile time, mean output
tokens, price, and credits, and the same for each judgment with its prompt length. The
input is read under `textbook-v1`, so a scenario that lacks the judgments the default model
requires can be quoted; the result is validated under its own cost model. Exit codes: 0 `QUOTED`, 2 `INVALID_INPUT`, 5 `ERROR`.

`examples/catalogs/published_nodes.json` holds nine nodes built from published figures:
seven self-hosted (Llama 8B and 70B, instruct and R1-distill, on H100 or L40S) and two
DeepSeek API models. Every number and its source is in
`archive/docs/LATENCY_PROFILES.md`. These are published figures, not measurements of
our nodes. Its judgments are assumed from experiment E1's prompts: a check of 100 template
tokens that writes 32 tokens on average (at most 1,024, for a rejection with a version),
and a ranking of 120 tokens plus 8 per candidate that writes 128 on average (at most 384).
In `priced_batch.json` the Llama 8B node on an H100 quotes the BFT math task `m2` at 5.9 s
(90th percentile) and 3,031 credits for a run and 1.4 s and 710 credits for a ranking of four
answers, and the CFT coding task `c1` at 0.37 s and 212 credits for a check.

## Regions from locations

`bft-mas regions INPUT --max-width-km KM [--output OUT]` derives a scenario's regions and
link table from where its **agents** are, instead of writing them by hand. It replaces
`network.regions` and `network.links` in a planning scenario or a simulation envelope.
The planner is unchanged: each party's region is still its nearest region center, so a
client or the orchestrator is mapped to the closest region and never shapes one.

```bash
conda run -n bft-mas bft-mas regions examples/feasible_capacity.json --max-width-km 150 \
  --output artifacts/regioned.json
```

The method is **complete-linkage clustering with haversine distances**:

1. **Locations.** The distinct locations of the agents are collected (at most 8,000).
   Clients and the orchestrator are not clustered.
2. **Clusters.** Starting with one group per location, the two groups whose
   farthest-apart members are closest are merged, until any further merge would make a
   group wider than `--max-width-km`. Distances are great-circle (haversine) distances.
   No two locations of a cluster are then farther apart than the limit, and no two
   clusters could be merged within it. A chain of nearby sites is not merged into one
   long region: seven cities from Washington to Boston, each within 150 km of the next
   but 634 km end to end, give four clusters at a 150 km limit.
3. **Centers.** A cluster's center is its location whose farthest other member is
   nearest. Regions are named `r01`, `r02`, … from west to east.
4. **Assignment.** Every party is assigned to its nearest center by the rule in
   "Scenario conventions" (exact WGS84). An agent location at the edge of its cluster can
   be nearer to another cluster's center and then joins that region; the report counts
   these as `moved_locations`. Every agent stays within the limit of its region's
   center, up to the sub-1% difference between the sphere and WGS84, so two agents of
   one region are at most about twice the limit apart. The report gives each region's
   actual radius and width. A client or the orchestrator goes to its nearest center
   however far away that is.
5. **Links.** A link's distance is that of the two farthest-apart agents it serves,
   for every pair of regions and for each region with itself. Then
   `latency_ms = latency base + distance × latency rate`, rounded up, and
   `message_price = price base + price rate` for each full 1,000 km. No link's latency is
   below the distance-based latency of any two agents it serves, and both tables satisfy
   the triangle inequality. Clients and the orchestrator take their region's values.
   For one far from every agent, those values understate its distance; the report gives
   the largest shortfall (`largest_understatement_ms`).

| Option | Default | Meaning |
| --- | --- | --- |
| `--max-width-km` | required | the width limit of a cluster |
| `--latency-base-ms` | 2 | latency of a message over no distance |
| `--latency-ms-per-100km` | 1 | latency added per 100 km |
| `--price-base` | 1 | price of a message over less than 1,000 km; at least 1 unless the price rate is 0 |
| `--price-per-1000km` | 1 | credits added per full 1,000 km |
| `--max-regions` | 100 | more regions than this is an error |
| `--output` | | save the document here; otherwise it is printed |

**The link rates are assumptions, not measurements.** Distance stands in for network
latency and for price. The defaults give the examples' 2 ms and 1 credit over no
distance, and about 1 ms per 100 km.

The input's `network` needs only `orchestrator_location`; any existing `regions` and
`links` are ignored. The result is validated before it is returned, so an envelope whose
simulation settings name the old regions (`link_latency_ms`) is rejected. The result does
not depend on the order of the agents or tasks, and deriving again from the result
changes nothing. Snapshot and candidate IDs change, because centers and links are part of
the snapshot. The input document is not modified.

The command prints `{"regions_status", "report", "document"}`. The report gives:

| Field | Meaning |
| --- | --- |
| `regions`, `locations` | the number of regions and of distinct agent locations |
| `max_width_km`, `link_model` | the settings |
| `largest_radius_km`, `largest_width_km` | over the agents of a region: farthest from the center, and farthest apart |
| `moved_locations` | agent locations whose nearest center is not their cluster's |
| `largest_latency_overestimate_ms` | the most by which a link's latency exceeds the distance-based latency of its two closest agents |
| `farthest_client_km`, `orchestrator_km` | how far the farthest client, and the orchestrator, are from their region's center |
| `largest_understatement_ms` | the most by which a link's latency falls short of the distance-based latency between a client or the orchestrator and an agent; 0 when they sit among the agents |
| `region_list` | per region: name, center, radius, width, and numbers of agent locations, agents, and clients, and whether it holds the orchestrator |

Exit codes: 0 `DERIVED`, 2 `INVALID_INPUT`, 5 `ERROR`.

For `feasible_capacity.json` at 150 km the result is two regions: `r01` is the west
agent and `r02` (7.7 km wide) the four east agents. Both clients and the orchestrator
are mapped to `r02`, within 4 km of its center, so nothing is understated. A message
costs 1 credit and takes 2 ms within `r01`, 1 credit and 3 ms within `r02`, and 5 credits
and 43 ms between them. The plan then costs 154 credits planned (136 actual), against
151 with the example's hand-written table, whose cross-region price is 4.

Moving one client to London shows the other case. The regions, the links, and the plan
are unchanged. The client is mapped to `r02`, 5,686 km from its center, and
`largest_understatement_ms` is 56: a message between London and an east agent is priced
and timed as a message within `r02`.

Limits (measurements and reasons are in [DESIGN.md](DESIGN.md) §6.2 and §7):

- A client or an orchestrator far from every agent is treated as if it were at its
  nearest region. Its messages are then planned as cheaper and faster than their
  distance implies, and the simulator, which uses the same table, will not show the
  difference. Check `largest_understatement_ms`.
- Distance is not latency, and the link rates are assumptions.
- More regions make planning slower, and much slower when deadlines bind. An isolated
  agent becomes a region of its own. Keep the number of regions in the tens.
- Fewer regions leave the bounded search fewer alternatives.
- Regions are computed from scratch on every run. Nothing keeps region names or
  membership stable when agents join or leave.

## Python API

```python
from bft_mas.interfaces.scenario import load_scenario
from bft_mas.bootstrap import plan_snapshot

snapshot = load_scenario("examples/bft_f1.json")
result = plan_snapshot(snapshot)
assert result.accepted
print(result.solver.plan.objective.planned_cost)
```

Simulate an envelope with the SCIP backend, or replay a fixed plan:

```python
from bft_mas.interfaces.simulation import load_simulation
from bft_mas.bootstrap import simulate_input
from bft_mas.simulation import run_plan

sim = load_simulation("examples/simulation/bft_f1.json")
result = simulate_input(sim)
print(result.run_status, result.tasks[0]["decided_at_us"])
replay = run_plan(sim, result.planning.solver.plan)     # the plan must pass validation
```

Derive regions for a scenario document (a `dict`) before parsing it:

```python
from bft_mas.interfaces.regions import apply_regions, region_settings
from bft_mas.interfaces.scenario import parse_scenario, read_json

document, report = apply_regions(read_json("examples/feasible_capacity.json"), region_settings(150))
snapshot = parse_scenario(document)
```

Run a batch over the network from code (the nodes must be running; see "Networked
runtime"):

```python
from bft_mas.bootstrap import orchestrate_batch
from bft_mas.interfaces.deployment import load_batch, load_deployment, load_key

deployment = load_deployment("artifacts/deploy/deployment.json")
key = load_key("artifacts/deploy/keys/orchestrator.key", "orchestrator", deployment)
result = orchestrate_batch(load_batch("examples/online/bft_f1.json"), deployment, key)
print(result.run_status, result.tasks[0]["committed"])
```

`bft_mas.network.node.Node` serves one agent inside an existing event loop.

Use `load_scenario` or `parse_scenario` to validate untrusted inputs. Domain records
are immutable internal contracts. `application.plan` accepts an injected solver; the
domain and candidate generator have no SCIP dependency.

## Tests

```bash
conda run -n bft-mas python -m pytest -q        # 1,606 cases, about 50 seconds
```

[DESIGN.md](DESIGN.md) §8 says what each test module checks and what passing does not
establish.
