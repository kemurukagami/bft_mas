# BFT MAS assignment core

Milestone 1 implements static batch planning for direct agents, CFT committees, and
BFT committees. Every selected member must independently satisfy its task's skill
and capability requirements. SCIP minimizes execution/communication cost plus a
distance penalty while enforcing exactly one candidate per task and shared agent
capacity.

See [the design](DESIGN.md) and [the milestone 1 implementation plan](MILESTONE_1_PLAN.md).
This package selects assignments; worker execution and distributed consensus are
later milestones.

[Milestone 2's implementation plan](MILESTONE_2_PLAN.md) records the next deliverable:
one-batch virtual-time simulation with an integer-sum workload, in-memory slot
holds, central vote collection, fault scripts, and JSON reports. It is **planned,
not implemented**: `simulate` is not currently a command. Its separate input
envelope will embed the existing planning scenario; the examples and CLI contracts
below remain planning-only. Durable recovery is milestone 3 and distributed
committee protocols are milestone 4.

The [implementation slides](slides/README.md) show actual dataclass attributes,
eligibility checks, candidate loops, and SCIP constraints corresponding to the
original presentation. The current deliverable is the source-only LaTeX deck in
[slides/milestone_1.tex](slides/milestone_1.tex).

## Install and run

Python 3.11 or newer is required. Create a dedicated `bft-mas` Conda environment
and install from this repository's requirements files:

```bash
conda create --name bft-mas python=3.13 pip -y
conda run -n bft-mas python -m pip install -r requirements-dev.txt -e .
conda run -n bft-mas bft-mas validate examples/bft_f1.json
conda run -n bft-mas bft-mas plan examples/bft_f1.json
conda run -n bft-mas python -m pytest -q
```

`requirements.txt` pins the runtime solver and geographic distance library;
`requirements-dev.txt` includes both and
pins pytest. For runtime-only installation, use `-r requirements.txt -e .` instead.
These pin direct dependencies, not every transitive dependency. No environment
activation is required when using `conda run -n bft-mas` above. Both
`bft-mas` and `python -m bft_mas` invoke the CLI.

The chosen ILP solver is **SCIP**, accessed through **PySCIPOpt 6.1.0**. It supports
our binary model, limits, bounds/gaps, and model export. SCIP uses the
[Apache 2.0 license](https://www.scipopt.org/scip/doc/html/LICENSE.php), and
[PySCIPOpt wheels](https://pyscipopt.readthedocs.io/en/stable/install.html) include
SCIP on supported platforms. The tested Linux wheel provides SCIP 10.0.1.
Gurobi is another suitable solver, but its
[bundled restricted license](https://support.gurobi.com/hc/en-us/articles/29682074018833-What-does-Restricted-license-for-non-production-use-only-mean)
limits linear models to 2,000 variables and 2,000 constraints; our candidate pool
can exceed that. No Gurobi adapter or license is required by this project.

Save an inspectable JSON artifact and export the optimization model:

```bash
mkdir -p artifacts
conda run -n bft-mas bft-mas plan examples/feasible_capacity.json \
  --output artifacts/plan.json --export-model artifacts/model.lp
```

The JSON output contains the normalized snapshot, candidates, eligibility/filter
diagnostics, estimated enumeration counts, solver metadata, selected plan, exact
objective breakdown, and independent validation. Solver logs do not go to stdout.
Model export occurs only when a solver model is constructed; earlier generation
limits or empty candidate pools produce JSON diagnostics without a model file.

## Examples

| Scenario | Expected result |
| --- | --- |
| `direct.json` | One of two eligible agents; 10 credits |
| `cft_f1.json` | Three members; 36 credits |
| `bft_f1.json` | Four members; 52 credits |
| `infeasible_capacity.json` | BFT needs all four free slots, leaving none for the simultaneous direct task |
| `feasible_capacity.json` | A fifth agent permits both tasks; 62 credits total |

The scenarios use an explicit fixed planning time. They remain reproducible even
when run on a different calendar date. The planner does not read the wall clock
to enforce task deadlines, reserve capacity, or dispatch work.

## Scenario conventions

A scenario is the complete configuration of one planning problem: agents, tasks,
quotes, planning time, and planner settings. The nested `config` object contains
only planner settings. Scenarios do not execute workers or simulate failures.
Use the examples as complete JSON templates. Unknown fields, duplicate JSON keys,
duplicate IDs/pairs, invalid references, and malformed values are errors.

- `schema_version` is `2`. `skills` declares the skill vocabulary. Empty skill
  sets are allowed; each task's full required set must be contained in every member.
- Agents carry static availability, heartbeat, capacity, free slots, supported
  modes/executors/result policies, location, public identity, and version. Identity
  strings must be distinct. This is manual static admission, not authentication.
  Location is a coordinate object, for example
  `"location": {"latitude": 40.7128, "longitude": -74.0060}` in decimal degrees.
  Latitude must be within [-90, 90] and longitude within [-180, 180]; values must
  be finite JSON numbers, not strings or booleans. Altitude is not modeled.
- Tasks carry a version, input reference and lowercase SHA-256 digest, integer
  budget, absolute deadline, allowed modes, nonnegative integer `fault_tolerance`,
  executor, and result-policy identifier. Executor/policy identifiers are opaque
  strings matched against each agent's declared support; versioned names such as
  `exact-v1` are a naming convention, not an enforced format or loaded policy.
  The input digest is checked for SHA-256 hex syntax, not against fetched content:
  milestone 1 does not fetch inputs, load executors/policies, or validate outputs.
- Supported mode names are `direct`, `cft`, and `bft`. Positive fault tolerance
  forbids allowing direct mode. If a task requires Byzantine protection, allow
  only BFT; allowing CFT explicitly authorizes the optimizer to choose it.
- Quotes are unique per task/agent pair and contain integer compute credits,
  per-mode communication credits, execution milliseconds, expiry, and version.
  Missing or expired quotes exclude that pair. Committee communication prices
  must be present; direct communication defaults to zero if omitted. A supplied
  direct communication price is honored. Expiry means `expires_at <= planning_time`.
- Pairwise distances are computed from coordinates using GeographicLib 2.1's
  WGS84 shortest surface geodesic, then rounded to the nearest whole meter
  (`floor(meters + 0.5)`). `config.distance_unit` must be `"meter"`.
  Committee diameter is the maximum of these rounded distances; singleton
  diameter is zero. Distinct agents may share a location, and distances below
  half a meter round to zero. This is geographic distance, not road distance or
  network latency. See the [GeographicLib API](https://geographiclib.sourceforge.io/html/python/code.html).
  The loader derives every unordered pair once (quadratic time/storage) and
  stores the resulting `distances` and `distance_estimator_version` in the
  snapshot for inspection and hashing. Plan validation recomputes selected pairs
  from coordinates and checks the cached values. Do not supply `distances` in
  scenario input.
  **Planned change (not implemented):** the diameter and `lambda` will be removed.
  Communication will instead be priced per protocol message (PBFT for BFT, Paxos
  for CFT), between the orchestrator, the committee, and the task's client, with a
  new schema version. See [PENDING_CHANGES.md](PENDING_CHANGES.md) P4–P5.
  Everything in this README describes the current diameter behavior.
- Timestamps require a timezone and are normalized to UTC. Deadlines must follow
  planning time; heartbeat timestamps cannot be in the future. Stale/unavailable
  agents cannot receive new assignments. Zero free slots are handled by the solver.
- Durations are integer milliseconds. Latency is setup plus the maximum member
  execution bound plus the configured mode agreement bound. These are scenario
  inputs, with `assumed`, `measured`, or `guaranteed` provenance; provenance records
  the supplier's assertion and does not independently establish a timing guarantee.
  Agreement bounds must include all three modes and are fixed per mode, with no
  automatic adjustment for committee size or `f`.

The task batch must be nonempty; the agent list may be empty. Record versions are
positive integers. Capacity is capped at `10^9`, free slots must be between zero
and capacity, and the seed must be between zero and `2147483647`. Boolean values
are not accepted as integers. All time-based eligibility checks use the explicit
`planning_time`, including deadline and quote-expiry checks.

To migrate a version 1 scenario, set `schema_version` to `2`, replace each
location string with a latitude/longitude object, remove the top-level
`distances` array, and set `config.distance_unit` to `"meter"`. Reconsider lambda
if the old distance unit was different: it now means credits per meter. Version 1
inputs are rejected rather than interpreted with changed distance semantics.
The example agents use synthetic equatorial coordinates spaced 0.001 degrees
apart; the four-agent BFT example has diameter 334 meters.

Required configuration:

```json
{
  "credit_unit": "credit",
  "distance_unit": "meter",
  "lambda": {"numerator": 1, "denominator": 1000},
  "setup_ms": 10,
  "agreement_ms": {"direct": 0, "cft": 100, "bft": 200},
  "bound_provenance": "assumed"
}
```

Optional configuration defaults:

| Field | Default | Meaning |
| --- | --- | --- |
| `heartbeat_max_age_ms` | 60000 | Maximum admitted heartbeat age, inclusive |
| `generation_limit` | 100000 | Maximum groups examined across the whole batch |
| `solver_time_limit_ms` | 30000 | SCIP solve limit; zero permits testing unresolved outcomes |
| `seed` | 0 | SCIP randomization seed |
| `accept_feasible` | false | Whether to accept a validated, limited incumbent |

The rational weight is reduced before use. If lambda is `p/q`, the solver minimizes
`q * monetary_cost + p * diameter`, summed over assignments. Monetary cost alone
is compared with budgets. Artifacts report `scaled_total`, `scale`, monetary cost,
sum of diameters, and the exact distance-penalty numerator/denominator. Coefficients
and application checks use integer arithmetic. SCIP is a numerical solver: the
adapter conservatively rejects batches whose sum of per-task maximum objective
coefficients exceeds `10^12`. This is not a formal exact-arithmetic certificate.

## Limits, statuses, and diagnostics

Generation computes every task/mode combination count before constructing any
candidates. Counts include groups later rejected by topology, budget, or deadline.
An excessive batch returns `GENERATION_LIMIT` without enumerating or invoking
SCIP. Explicitly change the cap with `--generation-limit 200000`; bounded or
sampled search is not implemented.

Agent rejection counts use the first exclusion reason for each agent/task/mode.
Group rejection counts can include both cost and deadline failures for one group.
`INSUFFICIENT_QUALIFIED_AGENTS` counts affected modes, not examined groups.
On `GENERATION_LIMIT`, only preflight counts and agent exclusions are available;
group rejections are empty because no groups have been examined.

Planning status is separate from solver status:

| Planning status | Meaning | Exit code |
| --- | --- | --- |
| `VALID` / `PLANNED` | Valid input / accepted independently validated plan | 0 |
| `INVALID_INPUT` | Field-level input error | 2 |
| `INFEASIBLE` | Complete search found an empty pool, or SCIP proved capacity conflict | 3 |
| `GENERATION_LIMIT` | Enumeration did not begin | 4 |
| `UNRESOLVED` | Solver limit without an accepted plan | 4 |
| `ERROR` | Solver, independent validation, numeric-range, or I/O failure | 5 |

`validate` checks input structure and invariants; it does not prove feasibility or
run candidate generation. Solver status is `OPTIMAL`, `FEASIBLE_LIMIT`,
`INFEASIBLE`, `NO_SOLUTION_LIMIT`, or `ERROR`. `solver` is null when planning stops
before the solver adapter (generation limit or an empty candidate pool). The
adapter can return a non-null `ERROR` before SCIP starts, for example on excessive
objective coefficients; `native_status` and `solver_version` can then be null.
A limited incumbent remains visible for inspection, but is accepted only
with `accept_feasible: true` or `--accept-feasible`. Bounds use the scaled objective.
Every accepted plan has passed independent membership, quote, topology, budget,
deadline, capacity, and objective checks. Equal-cost optimal memberships need not
be identical across solver versions.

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
| `generation` | Batch status, preflight counts, limit, completeness, timing |
| `generation.reports` | Per-task candidates, per-mode counts, agent/group exclusions |
| `solver` | Adapter status, native status, bound/gap, version, timing, optional error |
| `solver.plan` | Snapshot ID, selected candidates, exact objective breakdown |
| `validation` | Assignment validation result, or null when no plan is returned |

Internal tuples serialize as arrays: for example, rejection counts are arrays of
`[reason, count]` pairs. Snapshot configuration stores `lambda_numerator` and
`lambda_denominator`, while scenario input uses a `lambda` object. Candidate IDs
bind the complete snapshot, task, members, mode, and `f`; CLI configuration
overrides therefore change both snapshot and candidate IDs. Generation/solver
timings are diagnostic and do not enter those identities. Exported files are not
a persistent run database or reservation system.

## Python API

```python
from bft_mas.interfaces.scenario import load_scenario
from bft_mas.bootstrap import plan_snapshot

snapshot = load_scenario("examples/bft_f1.json")
result = plan_snapshot(snapshot)
assert result.accepted
print(result.solver.plan.objective.monetary_cost)
```

Use `load_scenario` or `parse_scenario` to validate untrusted inputs. Domain records
are immutable internal contracts. `application.plan` accepts an injected solver;
the domain and candidate generator have no SCIP dependency. Static registry/task
records are loaded into one snapshot, so no mutable service abstractions are
needed yet.

The tests cover boundary filters, capacity conflicts, precision/locality tradeoffs,
generation limits, solver status handling, independent rejection of corrupted
plans, CLI artifacts, and 40 seeded tiny-instance comparisons against a separately
implemented exhaustive assignment oracle. [TESTING.md](TESTING.md) explains each
test group, concrete assertions, and what the suite does not establish.
# bft_mas
