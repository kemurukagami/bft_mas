# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A static batch planner. Clients submit tasks to one orchestrator, which assigns each task
to an agent (direct), a crash-fault-tolerant committee (CFT, `2f+1` members), or a
Byzantine committee (BFT, `3f+1` members), solving a binary ILP with SCIP. The cost of a
committee is the price of its members' model calls (runs, checks, rankings) plus the price
of its protocol messages, taken from region tables. Milestone 1 (planning) and milestone 2 (the `simulate` command: one
batch executed in virtual time by simulated workers and a central result collector)
are implemented. With the `rank-pbft-sim-v1` backend the simulator also runs the chosen
BFT protocol (DESIGN.md §9.7) message by message for BFT committees (DEC-68, DEC-69), and
with `protocols-sim-v1` also the chosen CFT protocol, propose, amend, rate (DESIGN.md §9.8),
for CFT committees (DEC-97, DEC-98). The planner prices both protocols as built, by default
in their average case, which until E1 measures disagreement and failures is their
fault-free path (`protocols-average-v1`, DESIGN.md §2, DEC-102, DEC-103);
`protocols-worst-v1` prices their worst case (§2.9, DEC-99), and `textbook-v1`, the Paxos and
PBFT prices used until 2026-10-26, is a superseded option kept only to reproduce the earlier
experiment records. A first step of
milestone 4, the networked runtime (DESIGN.md §9.9, DEC-93), runs a batch with real
processes: `bft-mas node` per agent and `bft-mas orchestrate`, exchanging Ed25519-signed
messages over TCP; BFT committees run the same `bft.Member` code (or `bft_rank_broadcast.Member`) and, under
`protocols-net-v1`, CFT committees the same `cft.Member`; direct committees,
and CFT committees under the other backends, report to a central collector at the
orchestrator. It has no encryption, no durable state, no retransmission, and no model
adapter (nodes compute the workloads). The rest of milestones 3–5 (durable recovery, real
inference) is further out. Two offline commands prepare a scenario: `quote` (quotes
from node profiles and prices) and `regions` (region centers and the link table from
the agents' locations). `DESIGN.md` describes how the system works; its §9 holds the
roadmap and the requirements for the later milestones, which are not implemented, except
§9.9, the networked runtime that is their first step.

## Resuming work

Read `DECISIONS.md` first: §1 is the current state and §2 the questions awaiting the
user. Add a row to its §3 *before* acting on any new decision, and never delete a row:
mark it superseded instead. Then read `DESIGN.md` for how the system works.

## Commands

All commands run in the dedicated `bft-mas` Conda environment (Python 3.13; 3.11+ required)
via `conda run`, no activation needed.

```bash
conda run -n bft-mas python -m pip install -r requirements-dev.txt -e .   # setup
conda run -n bft-mas python -m pytest -q                                   # full suite
conda run -n bft-mas python -m pytest -v tests/test_optimization.py        # one module
conda run -n bft-mas python -m pytest -q tests/test_candidates.py -k budget  # one test by name
conda run -n bft-mas bft-mas validate examples/bft_f1.json
conda run -n bft-mas bft-mas plan examples/bft_f1.json --output artifacts/plan.json --export-model artifacts/model.lp
conda run -n bft-mas bft-mas simulate examples/simulation/bft_f1.json --output artifacts/run.json
conda run -n bft-mas bft-mas simulate examples/simulation/cft_par_f1.json --output artifacts/run.json   # both protocols
conda run -n bft-mas bft-mas quote examples/simulation/priced_batch.json examples/catalogs/published_nodes.json
conda run -n bft-mas bft-mas regions examples/feasible_capacity.json --max-width-km 150 --output artifacts/regioned.json
conda run -n bft-mas bft-mas local-deployment examples/online/bft_f1.json --dir artifacts/deploy   # keys + deployment.json
conda run --no-capture-output -n bft-mas bft-mas node --deployment artifacts/deploy/deployment.json --agent a1 --key artifacts/deploy/keys/agent-a1.key &
conda run -n bft-mas bft-mas orchestrate examples/online/bft_f1.json --deployment artifacts/deploy/deployment.json --key artifacts/deploy/keys/orchestrator.key
```

A node runs until SIGINT/SIGTERM; `conda run` does not forward signals, so signal the
Python process (`pkill -INT -f "bin/bft-mas node"`). Never run that `pkill` from a shell
whose own command line contains the pattern (it kills that shell). Start the nodes before
`orchestrate`, or the dispatch is rejected as `UNREACHABLE`.

`conda run` without `--no-capture-output` does not pass a heredoc on stdin to Python;
write throwaway scripts to a file and run the file.

`python -m bft_mas` is equivalent to `bft-mas`. There is no linter or formatter configured.
pytest is configured in `pyproject.toml` (`testpaths = tests`, `pythonpath = src`).
`artifacts/` is gitignored and must exist before `--output` writes into it. The exception is
`artifacts/flowreport/`, the flow-versus-planner results report, tracked on the branch
`protocols` (DEC-104) without its `lib/` folder: reinstall that with
`conda run -n bft-mas python -m pip install --target artifacts/flowreport/lib ortools==9.15.6755`
before running its scripts. DESIGN.md, DECISIONS.md, this file and `prototypes/` are
tracked there too, although `.gitignore` names them. `Multi_Agent_Framework/` is not tracked
(untracked on 2026-12-23, DEC-207; earlier commits still hold it).

Dependencies are exact-pinned (`pyscipopt==6.1.0`, `numpy==2.5.3`, `geographiclib==2.1`,
`cryptography==50.0.2`, `pytest==9.0.2`)
in both `pyproject.toml` and `requirements*.txt`; keep them aligned when changing either.
`matplotlib==3.11.2` (the `experiments` extra; in `requirements.txt`) draws the figures of the
experiment scripts in `prototypes/`; the package never imports it.

## Experiment and prototype runs

During the current testing stage, **no single program run may exceed 5 minutes** of
wall time. This applies to experiments, benchmarks, prototypes, and solver runs.

- Wrap every such command in `timeout 300` or less, and give solvers their own shorter
  time limits.
- Size instances so a run finishes within the limit. Split larger sweeps into separate
  short runs instead of one long one.
- If a run hits the limit, stop and report the partial results. Do not relaunch a longer
  run without asking.
- Write throwaway prototypes in the session scratchpad. Copy the ones whose results are
  recorded into `prototypes/`, so the results stay reproducible. Record results in
  `DESIGN.md` §7, with the next `Xn`.
- E1 (`prototypes/paper_experiments/e1/`, DEC-96) runs real models only on the V100 machines, in an
  environment of its own (`v100.sh setup`, vLLM 0.19.1); never install an inference engine into
  `bft-mas` (DEC-88). This machine has no GPU: test the E1 pipeline with `selfcheck.py` (a stub model).
  Model-written code runs only in `grade.py`'s sandbox.

The full test suite (`pytest -q`, about 30 seconds) is unaffected.

## Architecture

Pipeline: `scenario JSON → interfaces/scenario.py (strict parse → immutable PlanningSnapshot)
→ candidates.generate → Solver.solve → optimization/validator.validate_plan → PlanningResult → JSON`.

- **`domain/`** — frozen dataclasses for every record (`AgentSpec`, `TaskSpec`,
  `ExecutionQuote`, `Config`, `PlanningSnapshot`, `Candidate`, `SolveResult`, …),
  `committee_size`, `objective`, `to_data` (JSON serialization) and `stable_id`
  (SHA-256 over canonical JSON). Must not import solver, storage, or transport code.
- **`interfaces/scenario.py`** — with `interfaces/simulation.py` and `interfaces/deployment.py`, the only
  place untrusted input files are validated (messages from the network are checked by the
  transport, the node, the protocol's validity checks, and the collectors). Rejects
  unknown/missing fields, duplicate JSON keys, booleans-as-integers, NaN, etc., raising
  `InputError(path, message)`. Normalizes timestamps to UTC. Validates the region
  `network`: region centers, one link per unordered region pair (including
  same-region), and the triangle inequality for both message prices and latencies.
  *Derives* each agent's, client's, and the orchestrator's region from its coordinates
  (scenarios must not supply regions).
- **`policies/`** — `eligibility_reason` (per agent/task/mode; returns a reason code or
  `None`) and `remaining_microseconds`. Shared by candidate generation, the validator,
  and the simulator's dispatch recheck (which passes an explicit `now`; the default is
  the planning time), so a rule change here affects all three.
- **`estimators/`** — `ProtocolEstimators.estimate` computes one committee's cost phases
  (orchestration, agreement, result), exact BFT agreement cost, and latency for a given
  leader, from closed-form sums over the link tables. `choose` picks the cheapest leader
  that meets the deadline within budget (ties: lowest agent ID). README "Cost and
  latency model" is the specification; DESIGN.md §2 is the formal version. `estimate`
  branches on `config.cost_model` (constants in `domain/`): `_average` for
  `PROTOCOLS_AVERAGE`, the default (the fault-free path, checks and rankings from the
  quotes, the rates' expected extra rounded per member in the planned cost and once in the
  exact cost); `_protocol` for `PROTOCOLS_WORST` (the planned worst case of DESIGN.md §2.9, the
  exact normal case as `actual_*`, a check and a ranking priced as a run, and the time bound
  with every run's time limits at their minimums); otherwise `TEXTBOOK`, Paxos and PBFT.
  Direct committees are priced the same under every model.
  `geography.py` assigns a location to its nearest region center (WGS84, whole meters,
  ties to the smallest name); a spherical prefilter (`haversine_meters`) only decides
  which centers need the exact computation.
- **`candidates/`** — batch-wide preflight counts every `C(eligible, size)` combination
  *before* building anything. `config.search` then decides: within `generation_limit`
  it enumerates exactly (one candidate per (task, members, mode) with its chosen leader,
  filtered by budget and deadline, with rejection counts per `"mode:REASON"`); above it,
  `auto` uses the bounded search and `exact` returns `GENERATION_LIMIT` without building
  candidates.
- **`candidates/bounded.py`** — with `clustering.py` and `interfaces/regions.py`, the only modules importing numpy. `Search.best_committees`
  finds each task's cheapest committee per leader region exactly, including under a
  binding deadline; `Search.greedy` builds one batch plan with a retry. The pool is
  those committees; every pooled candidate is rebuilt through `estimators.choose`, so
  a search bug can cost optimality but cannot emit an invalid candidate. Under the
  default (`_average_committees`) CFT takes the leader (its run) apart from the followers
  (their checks): leader and follower skybands over price and time, caps on the follower
  radius (`_average_cft`); BFT keeps one price tag per member and caps pairs of a radius and
  a ranking time, with the regions' tops and skybands shared across leader regions
  (`_average_bft`). Under `protocols-worst-v1` the price tags count the model calls the
  worst case budgets, and the deadline caps are the leader's radius values, each with the
  longest run that fits (`protocol_network_ms`, `protocol_longest_run`).
- **`optimization/scip.py`** — the only module importing PySCIPOpt (imported lazily).
  One binary variable per candidate, exactly-one constraint per task, `available_slots`
  capacity constraint per agent; objective is the integer `total_cost` (compute plus
  planned communication). After a proven optimum, `_break_ties` returns the
  lexicographically first optimal plan (tasks in ID order, candidates in report order),
  using LP reduced costs to discard candidates that are in no optimal plan. Maps native SCIP status to
  `OPTIMAL / FEASIBLE_LIMIT / INFEASIBLE / NO_SOLUTION_LIMIT / ERROR`.
- **`optimization/validator.py`** — independently rebuilds each selected candidate from
  the snapshot and checks it field-for-field, plus exact-one coverage, capacity, and
  objective. It prices explicit message lists rather than calling the estimators,
  repeats the leader choice, and recomputes regions from coordinates. A plan is never
  accepted without passing this.
- **`application.plan`** — orchestration with an *injected* `Solver` protocol and the
  acceptance policy (maps solver status to planning status; a bounded pool gives
  `PLANNED`/`BOUNDED_SEARCH` or `UNRESOLVED`/`BOUNDED_SEARCH_NO_PLAN`). `bootstrap.plan_snapshot`
  wires in `ScipSolver`. Tests use fake solvers against `application.plan` directly.
- **`interfaces/cli.py`** — `validate`, `plan`, `simulate`, `quote`, `regions`, and the
  networked runtime's `keygen`, `local-deployment`, `node`, `orchestrate`; always prints JSON to
  stdout; exit codes 0 VALID/PLANNED, 2 INVALID_INPUT, 3 INFEASIBLE,
  4 GENERATION_LIMIT/UNRESOLVED, 5 ERROR. CLI overrides (`--generation-limit`,
  `--accept-feasible`, `--search`) are applied to the snapshot config, so they change
  snapshot and candidate IDs. `simulate` reports `run_status` (exit 0 COMPLETED,
  2 INVALID_INPUT, 3/4/5 NOT_DISPATCHED by planning status, 5 ERROR,
  6 DISPATCH_REJECTED, 7 COMPLETED_WITH_FAILURES). `quote` and `regions` report
  `quote_status` / `regions_status` (exit 0 QUOTED / DERIVED, 2 INVALID_INPUT, 5 ERROR)
  and never overwrite their input. `orchestrate` uses `simulate`'s `run_status` values and
  exit codes; `node` prints a `LISTENING` line, then a `STOPPED` summary (exit 0, 2
  INVALID_INPUT, 5 ERROR); `keygen` and `local-deployment` never overwrite a key or a
  deployment.

Milestone 2 simulator (`simulate`; README "Simulation" is the contract):

- **`interfaces/simulation.py`** — strict parser for the envelope
  (`simulation_schema_version` 1, a schema-4 `planning` scenario parsed unchanged,
  `inputs`, `simulation` settings and fault script). Resolves every task's executor
  and result policy and checks each payload against its `input_digest` before
  planning. With `agreement_backend` `rank-pbft-sim-v1` it requires the `rank_pbft`
  time limits (with an optional `broadcast` record), and with `protocols-sim-v1` also the `propose_amend_rate` settings (check
  and ranking durations, four time limits); it also parses `byzantine` faults, protocol message selectors (with an
  optional receiving member `to`), and partition links between members or to
  `client:<task_id>`. Records are in `simulation/records.py`.
- **`workloads/`** — workloads (`sum-int-v1`, `math-answer-v1`, `code-function-v1`)
  and result policies (`exact-int-v1`, `exact-output-v1`). A policy only validates raw
  output (size, strict JSON, schema, claimed digest); it does not normalize it. Members
  vote for outputs, and outputs agree only when identical (same canonical digest), so
  honest math and code outputs written differently do not agree (DEC-60; there are no
  agreement keys). `expressions.py` evaluates the math and program languages from a
  whitelisted `ast`; nothing is run as Python. Each workload's
  `correct()` is the harness's check and is never used by the collector.
- **`runtime/`** — task states and the transition table, `plan_id` / `run_id` /
  `attempt_id`, the dispatch `recheck` (eligibility rules at an explicit `now`),
  `SlotLedger` (all-or-none holds within `available_slots`), and `charge`
  (`fixed-dispatch-v1`: exact cost at dispatch, never refunded).
- **`protocols/bft.py`** — `rank-pbft-sim-v1`, the BFT protocol of DESIGN.md §9.7:
  one state machine per member (`Member`: outputs to every member, a ranking run, ranking
  to the primary, a bundle under the primary's signed header, PBFT prepare/commit, the
  rule, replies, view change with proofs), the validity checks of every signed record,
  and the client's `ReplyCollector` (`f+1` equal replies). Handlers take the time and one
  input and return actions; it reads no clock, draws nothing random, and does not import
  the engine. Signatures are keyed hashes per member (`Keys`/`Signer`): only a member's
  own signer signs as it. Members that lie are the same machine with a `Byzantine`
  behavior. `tests/test_bft_protocol.py` drives it on its own small network. The protocols live in
  `protocols/` (DEC-152): the simulator and the networked runtime both run them.
- **`protocols/bft_rank_broadcast.py`** — the same BFT protocol with every ranking sent to every
  member (DEC-153; DESIGN.md §9.7): a subclass of `bft.Member` through three hooks (`_send_ranking`,
  `_take_proposal`, `_new_view_ok`). Members forward rankings straight from their ranker to the
  primary; one ranking deadline from each member's start; a bundle of fewer than `n` rankings is
  checked only at the deadline and must hold every ranker held a margin before it, else a view
  change. Selected by the optional `rank_pbft.broadcast` record (`ranking_deadline_ms`,
  `ranking_margin_ms`) under either BFT backend, in the simulator and on nodes; the planner does
  not price its extra messages (a known gap). `tests/test_bft_rank_broadcast.py`.
- **`protocols/cft.py`** — the CFT protocol of DESIGN.md §9.8 for
  `protocols-sim-v1` and `protocols-net-v1`: one state machine per member (`Member`: the
  leader's run and ballot, followers' checks and verdicts, versions to every member, the
  amendment round's rankings and `weighted_rank`, the store with `f + 1` acknowledgements,
  the reply and the decided notice, time limits and takeover by the next leader), and the
  client's `AnswerCollector` (the first answer). Its model calls (`run`, `check`, `rank`)
  are actions the engine or the node carries out. Same rules as `bft.py`: no clock, no
  randomness, no engine import. Members do not lie, so records carry no signatures.
  `tests/test_cft_protocol.py` drives it on its own small network.
- **`simulation/collector.py`** — `central-sim-v1`: counts votes for identical outputs
  (by digest) from distinct members (direct 1, CFT `f+1`, BFT `2f+1`); fails as soon as
  no output can reach the threshold; commits the output that reaches it, attributed to
  the first member that sent it. Independent of the engine.
- **`simulation/latency.py`** — the optional seeded latency model: response time from a
  node profile (TTFT, prefill, output tokens by workload category, TPOT, lognormal
  jitter) and link jitter. Every draw hashes the seed with a label naming what is
  drawn, so results do not depend on event order or Python's `random`.
- **`simulation/engine.py`** — the event queue (fixed equal-time priorities, ties by
  task, agent, then creation order), link-latency transport with scripted faults,
  workers, the orchestrator's cancellation and hold release, deadlines, and the
  enforced stop. Under `rank-pbft-sim-v1` it builds the protocol members of each BFT
  committee, carries out their actions (member-to-member messages, timers, ranking runs,
  replies to the `client:<task_id>` endpoint), and supplies the simulated honest judge
  (own output first, then outputs the harness judges correct); direct and CFT tasks keep
  the central collector. Under `protocols-sim-v1` it also builds CFT committees' members
  (`TaskRun.kind` `cft`), runs a member's task only when its state machine asks, and makes
  the simulated check: approve an output the harness judges correct, else reject with the
  member's own output (or its scripted `result`) as its version.
- **`quoting.py`** and **`interfaces/catalog.py`** — `bft-mas quote`: a node catalog
  (latency profile plus GPU-time or per-token billing per node, agent-to-node map,
  task categories and prompt lengths) regenerates quotes: `execution_ms` at a percentile
  of the sampled time, `compute_cost` at the mean price in integer credits
  (`credit_usd`). For an envelope it also sets the simulator's latency model to the same
  profiles. Output is re-validated; regenerating is idempotent (versions bump only when
  values change). `examples/catalogs/published_nodes.json` is built from
  `archive/docs/LATENCY_PROFILES.md`.
- **`clustering.py`** and **`interfaces/regions.py`** — `bft-mas regions` (README
  "Regions from locations"; DEC-41, DEC-42): complete-linkage clustering of the distinct
  **agent** locations with haversine distances, stopped at a width limit
  (nearest-neighbor chain on a full distance matrix, numpy imported lazily, at most
  8,000 locations). Each cluster's most central location becomes a region center, named
  `r01`… from west to east. The tool then assigns every party with the planner's own
  `nearest_region`, prices each link by the two farthest-apart agents it serves (latency
  rounded up, price in whole steps), replaces `network.regions` and `network.links`, and
  re-parses the result. Clients and the orchestrator are only mapped to their nearest
  center; the report gives their distances and the largest latency understatement on
  their legs. The link rates are assumptions. The result shares its unchanged sections
  with the input instead of copying them.
- **`simulation/__init__.py`** — `simulate(sim, solver)` plans then runs;
  `run_plan(sim, plan)` replays a fixed plan, which must pass the validator. With a
  latency model it runs `replications` seeds, reports the first in full, and adds a
  `replications` summary (miss, success, and correctness rates; commit percentiles).
  `bootstrap.simulate_input` wires in SCIP.

Networked runtime (`network/`; README "Networked runtime" is the contract, DESIGN.md §9.9 the design):

- **`interfaces/deployment.py`** — strict parsers for the deployment (every party's host,
  port, Ed25519 public key; distinct IDs, addresses, keys), key files (owner-only
  permissions, matching party and public key), batches (`batch_schema_version` 1: a schema-4
  scenario, inputs checked by `interfaces/simulation.check_inputs`, `runtime` with
  `agreement_backend` `central-net-v1`, `rank-pbft-net-v1` or `protocols-net-v1`,
  `stop_grace_ms`, `rank_pbft` without `ranking_ms`, and with `protocols-net-v1` the four
  `propose_amend_rate` time limits), and a node's test-only `--behavior` (byzantine fields). Also writes
  key files (`O_EXCL`, mode 600) and a one-host deployment.
- **`network/crypto.py`** — the only module importing `cryptography`. One Ed25519 key per
  party signs envelopes and protocol records under different prefixes. `PublicKeys` (verify
  only, cached) and `Ed25519Signer` have the interfaces of `rank_pbft.Keys` / `Signer`.
- **`network/transport.py`** — length-prefixed canonical-JSON frames (≤ 4 MiB) over asyncio
  TCP; envelope `{v, from, to, boot, seq, task, attempt, type, body, sig}`. Accepts only
  envelopes addressed to it, from a deployed party, validly signed, with `seq` above the last
  from that sender and boot (16 boots kept per sender). One ordered outbound link per peer;
  undeliverable messages are dropped and counted, never resent.
- **`network/adapters.py`** — `execute(job)` / `rank(job, own, values)` / `check(job, value)`;
  `reference` computes the workloads like the simulator and checks and ranks as its honest
  judge (optional quoted wait, ranking wait, check wait: `--emulate-quotes`, `--ranking-ms`,
  `--check-ms`). Where a model adapter goes.
- **`network/node.py`** — one agent: requests and cancels only from the orchestrator, checks
  each request (member, payload digest, workload, backend, committee, issue/stop window with
  5 s skew), hosts a `bft.Member` per BFT attempt with its Ed25519 signer and a
  `cft.Member` per CFT attempt under `protocols-net-v1`, runs the adapter off
  the loop, maps the member's actions to sends, timers, runs, checks, rankings, completions.
  Keeps early member messages (≤ 10,000, ≤ 1,000 per sender); forgets an attempt at its stop.
- **`network/orchestrator.py`** — plans (SCIP via `bootstrap.orchestrate_batch`, loaded before
  time zero), connects to every member, `runtime.recheck` at the real decision time plus
  `NOT_DEPLOYED` / `UNREACHABLE`, holds and charges, draws a fresh run ID (random nonce),
  sends requests (CFT ones with `leaders` and the four limits), collects with `Collector`
  (commits at once), `ReplyCollector` or `AnswerCollector`, cancels,
  expires, releases holds, reports. Time zero is the run's start; `planning_time` maps to it.

Key invariants to preserve:

- Every committee member must *individually* satisfy all required skills, mode,
  executor, and result policy; combined coverage does not count.
- Direct mode with `fault_tolerance > 0` is invalid; at `f=0` direct/CFT/BFT remain
  distinct candidates.
- All arithmetic for costs/objectives is integer; time checks use the snapshot's explicit
  `planning_time`, never the wall clock. Durations are integer ms, compared in µs.
- Snapshot identity must be invariant to input list ordering (including regions, links,
  and the two regions within a link) and equivalent timezones, and must change when any
  record version, link value, location, or region center changes. `config.cost_model` is
  left out of the identity only when it is `textbook-v1`, so scenarios that name the legacy
  model keep their earlier IDs; the rates and a quote's check and ranking fields are left
  out when absent or zero.
- Scenario `schema_version` is `4`; versions 1 to 3 are rejected, not migrated.
- Regions are derived from coordinates, never supplied. The speedup in
  `nearest_region` must not change the assignment that exact WGS84 distances give.
- Among equal-cost optimal plans the planner returns the one fixed by rule
  (`tie_break: LEXICOGRAPHIC`); the speedups in `_break_ties` must not change which
  plan that is. `tests/oracle.lexicographic_optimum` defines it independently.
- The default cost model prices the protocols' fault-free path; changes of leader and
  amendment rounds enter only through `leader_change_permille` and `amendment_permille`
  (0 by default, so by default the leader is not faulty, DEC-32), and they change the cost,
  never the deadline check. A fault-free simulated run with checks and rankings no longer
  than quoted must never decide later than the estimate (`test_average_pricing.py`). The
  protocols replace a faulty leader (BFT: a faulty primary; CFT: a crashed leader, DEC-72).
  `protocols-worst-v1` budgets `f` faulty leaders in a row (DEC-63, DEC-99); its time bound
  assumes a run's time limits are no longer than the minimums of DESIGN.md §2.9, and a
  simulated run with those limits must never decide later than the bound (X27).
- Under the default model a quote for a task that allows CFT with `f ≥ 1` must carry
  `check_ms`/`check_cost`, and one for a task that allows BFT (or CFT with an amendment
  rate) `ranking_ms`/`ranking_cost`; each pair is all or none.
- Budgets and the objective use the **planned** cost. For BFT that is the
  primary-centric upper bound; the exact cost is reported as `actual_*`. Never let the
  planned cost fall below the exact cost.
- The three implementations of the cost model must agree, under every cost model:
  `estimators/` (closed forms), the validator (message lists), and `tests/oracle.py`
  (message lists and exhaustive search). Keep them independent of each other.
- A bounded-search result must never claim more than it knows: its plan is not a
  proven optimum, and a pool with no plan is `UNRESOLVED`, never `INFEASIBLE`.
- `bft-mas regions` writes region centers and links only; it never decides a party's
  region. The planner's nearest-center rule does, and the tool raises if its own
  assignment differs from the parsed result. Only agent locations are clustered: a
  client's or the orchestrator's location must not change any center or link value. No
  link latency it writes may be below the distance-based latency of any two agents the
  link serves (clients and the orchestrator have no such guarantee; the report states
  the shortfall), both tables must satisfy the triangle inequality, and the result must
  not depend on the order of agents or tasks. Its clusters are at most the width limit
  wide; after reassignment only the radius is bounded by the limit.
- The earlier model (schema 2, coordinates, `λ ×` committee diameter) is preserved in
  `archive/milestone1_diameter/` and is not used.
- Simulator: virtual time is integer microseconds after `planning_time`; nothing
  reads the wall clock. Randomness exists only in the latency model's seeded draws.
  With `central-sim-v1`, and without overrides, faults, or a latency model, every direct
  and BFT commit must be no later than the candidate's `latency_ms` (CFT commits too under
  `textbook-v1`; under the default the collector waits for `f + 1` runs where the estimate
  counts one run and the checks). Inputs without a latency model, the
  `rank_pbft` or `propose_amend_rate` settings, or a selector's `to` keep their identities.
  The collector trusts only the sender identity the transport supplies, never claimed
  fields. Votes match only when outputs are identical (same canonical digest); a result
  policy validates and never normalizes an output (DEC-60). A terminal task
  result is never overwritten. A slot hold is released only by the member's
  completion notice (generated by the worker runtime, not by fault payloads) or at
  the enforced stop. The charge is the candidate's `actual_total_cost` and satisfies
  `charged <= planned <= budget`. The planner's semantics must not depend on the
  simulator.
- Networked runtime: no party signs as another (a node holds only its own key; `PublicKeys`
  cannot sign); the sender acted on is the one the envelope signature proves; envelope and
  protocol signatures use different prefixes; run and attempt IDs are new every run; the
  planner and simulator never import `network/`, and the simulator's results do not depend
  on `Member`'s `signer` or `on_ranked(order)` additions. Wrap any manual run of nodes in
  `timeout` and stop the nodes afterwards.
- BFT protocol (`bft.py`): no code path signs as another member; honest members
  never decide different bundles (checked on random schedules in `test_bft_protocol.py`);
  a member that asked for a later view sends no prepare or commit in an earlier one;
  prepares carry the primary's signed header, and two such headers for one view are
  proof against the primary, never against a sender. The same holds for
  `bft_rank_broadcast.py` (its random schedules run in `test_bft_protocol.py` too); its hooks in
  `bft.Member` must leave `bft.py`'s behavior unchanged, and inputs without `rank_pbft.broadcast`
  keep their identities.
- CFT protocol (`cft.py`): members do not lie, and at most `f` crash. The
  client never receives two different answers and members never decide differently
  (checked on random schedules in `test_cft_protocol.py`); an answer goes to the
  client only once `f + 1` members hold it; a new leader takes over only when `f + 1`
  members have asked, itself among them, and stores an answer already stored if any member
  holds one; the leader stores only a version whose text it holds.

## Tests and examples

`tests/conftest.py` provides a `scenario(name)` fixture returning a deep-copied dict of
`examples/<name>.json`; tests mutate it and call `parse_scenario`. `tests/oracle.py` is an
independent reference (message lists, exhaustive search) that deliberately does not call
the production estimators, candidate generator, or validator — keep it independent.
`test_optimization.py` runs real SCIP and checks 40 seeded cases against it;
`test_network.py` checks the estimators against it for every leader and the region
assignment against direct geodesic calls; `test_bounded.py` checks the bounded search
against it per task; `test_tiebreak.py` checks the returned plan against its first
optimal plan. `tests/scenarios.py` builds the shared
random and large scenarios, `scattered_scenario` places agents around unevenly sized
sites with no regions yet, and `as_simulation` wraps one in a simulation envelope.
`test_regions.py` checks the clustering against a naive merge-the-closest-pair method,
the link table's guarantees, and the tool's assignment against the parser's.
The `envelope(name)` fixture loads `examples/simulation/<name>.json`.
`test_simulation.py` runs real SCIP once per planning snapshot and replays the plan
with `run_plan`; its module docstring gives the bft_f1 timeline (commit at 614 ms)
that many assertions use. `test_latency.py` checks the sampler's shapes and the
replication summary against binomial order-statistic predictions; its draws are
seeded, so these statistical checks are deterministic. Example scenarios
have documented expected results that tests assert on: planned cost 15 (direct), 37
(CFT, 772 ms), 127 (BFT; 109 actual, 832 ms), `infeasible_capacity` infeasible, and 151
(`feasible_capacity`; 133 actual). Committee quotes give a check and a ranking of 200 ms and
4 credits; BFT budgets are 150. Each example has a single best plan. The simulation
examples `math_bft` and `priced_batch` end `COMPLETED_WITH_FAILURES` (exit 7) on purpose:
their committee members write the same result differently, so they cannot agree (DEC-60).
`bft_rank_f1` and `math_bft_rank` run the BFT protocol backend: the first commits at
724 ms (estimate 832 ms), the second succeeds in 494 of 500 replications.
`test_rank_pbft_sim.py` documents bft_rank_f1's timeline in its docstring. `cft_par_f1`
runs `protocols-sim-v1`: 722 ms (estimate 772 ms), 926 ms through the amendment round, and
1,228 ms after a leader crash with a 2 s deadline; `test_protocols_sim.py` documents its
timeline. `test_average_pricing.py` checks the default model against the oracle (with
rates), the bounded search per task, and fault-free protocol runs against their estimates;
`tests/scenarios.judged()` adds checks and rankings to random scenarios with its own random
generator, so their other draws are unchanged. Tests specific to the legacy model set
`cost_model` to `textbook-v1`. `test_protocols_pricing.py` checks `protocols-worst-v1`
against the oracle; under it `cft_f1` is planned at 218 (49 exact) and is infeasible with
its 1 s deadline.
`tests/online.py` builds deployments on free local ports, in-process `Cluster`s of nodes,
the `examples/online/` batches with test deadlines (`batch(...)`), and wider BFT batches
(`wide_batch(f)`). The `test_online_*` modules cover crypto, transport, inputs, runs
(one test starts the commands as processes), and the CFT protocol (`test_online_protocols.py`).
`examples/online/` holds `bft_f1`, `cft_f1`, `cft_par_f1` (`protocols-net-v1`), and
`math_bft` batches; their deadlines are longer than the simulation examples' because real
planning and connecting count.

## Documentation conventions

There are four documents, kept precise and in sync with the code (DECISIONS DEC-45).
Do not add another top-level document; extend one of these.

| Document | Holds | Update it when |
| --- | --- | --- |
| `README.md` | The contract: input formats, commands, the cost and latency model as specified, statuses, exit codes, output fields | behavior, an input or output field, a status, or a command changes |
| `DESIGN.md` | How it works and why: the formal model (§2), search methods (§3), code structure (§4), simulator (§5), tools (§6), experiments (§7), tests (§8), roadmap, deferred ideas, known gaps, open questions (§9) | a method, the structure, a test count, a known gap, or the roadmap changes; and for every new experiment (§7) |
| `DECISIONS.md` | Current state (§1), open questions (§2), decisions (§3) | a decision is made (before acting on it), an open question arises or is answered, or the state changes |
| `CLAUDE.md` | These instructions | commands, architecture, invariants, or conventions change |

- Don't describe planned features as implemented. Milestones 3–5 are described only in
  DESIGN.md §9.
- State the test count and the date it was verified in DESIGN.md §8 and DECISIONS.md §1.
- `archive/docs/` holds the earlier documents (ALGORITHMS, FORMULATION, TESTING, the
  milestone plans, PENDING_CHANGES, DEFERRED, EXPERIMENT_DESIGN, LATENCY_PROFILES, and
  the decision log's change log and design choices). They are frozen: read them for
  detail, never edit them, and do not treat them as current. DESIGN.md §10 is the map.
- `archive/milestone1_diameter/` is the first planner. `prototypes/` holds experiment
  scripts. Each has a README; neither is part of the package or the test suite.
- `Multi_Agent_Framework/` is the user's paper draft (LaTeX, `acmart`), rewritten on
  2026-10-17 to present the framework as research (DEC-75): problem, assignment
  algorithms, protocols, evaluation. It follows DESIGN.md and is not one of the four
  documents; keep its numbers in line with DESIGN §7 when results change. `old.tex` is the
  user's older version and is not built. `_framework.bib` holds every work the paper cites
  that its first version did not (DEC-79): add new citations there, and never put a cited key
  in two `.bib` files (BibTeX reports it as an error). The other `.bib` files are the user's.
  `vldb/` holds the first draft in the PVLDB Vol. 20 template (DEC-159): its own `main.tex` and
  `sec_*.tex`, the template's `acmart.cls` v2.19, `pvldb.sty` and `.bst` (never edit those), the
  `.bib` files read from the parent folder, and its own flow panels (`flow_*.tex`, generated by
  `python3 gen_flows.py . vldb --tight` in the paper folder, DEC-160); body at most 12 pages.
  `slides/` holds a Beamer deck that presents the paper (DEC-82): `progress.tex`, and
  `progress_notes.tex` for the same deck with speaker notes; its flow panels are generated by
  `python3 gen_flows.py . slides` in the paper folder. Keep its numbers in line with the paper.
  `experiments.tex` (with `experiments_notes.tex`) presents the results of the first E2 and the first
  E3 (DEC-89), before both were redesigned (DEC-94, DEC-95; X25, X26); its numbers come from DESIGN §7
  (X23, X24), and it reads the figures from
  `prototypes/paper_experiments/figures/`, so it builds only inside the repository.
  `overview.tex` goes with the mentor report `Multi_Agent_Framework/PAPER_OVERVIEW.md` (DEC-189), and its
  script is the separate `overview_script.md`, one section per slide (DEC-190); its numbers come from the PVLDB
  draft in `vldb/` with the proposed rewrites (`sec_*_proposed.tex`) and the debate runs, its proof slides
  from `prototypes/agreement/proof_checks.py`, and it shares the flow panels.
- `PAPER_CHANGES.md` at the root is the user's requested record of every edit to the paper
  since its first version, as of 2026-10-18 (DEC-78). It is a generated record, not a fifth
  document: do not maintain it or extend it.
