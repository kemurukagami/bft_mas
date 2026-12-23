# Prototypes

Throwaway experiment code, kept so that experiment results stay reproducible
(DECISIONS.md DEC-22). DESIGN.md §7 summarizes the experiments; the full records
(X1–X18) are in `archive/docs/ALGORITHMS.md`. Record a new experiment in DESIGN.md §7. Nothing here is imported by the package or collected by the
test suite. Prototypes for the earlier diameter objective are in
`archive/milestone1_diameter/prototypes/`.

## `protocol_model/`

Standalone scripts for the protocol cost model (DESIGN.md §2). They need only
`numpy` and `pyscipopt`, and do not import `bft_mas`.

| Script | What | Experiment |
| --- | --- | --- |
| `proto.py` | The model: instance generator, brute-force oracle from message lists, exact single-task search, greedy batch planner, column generation with a lower bound | X11, X12 |
| `proto_x11.py` | `proto.py` as it was for X11, with the exhaustive deadline-cap enumeration. Kept for comparison. | X11 |
| `check_small.py N` | Correctness against the brute force on `N` small instances (300 in X11) | X11, X12 |
| `scale2.py N,T,R,shared,bound_seconds[,tight] ...` | Greedy time and, optionally, the lower bound. `shared` = 1 for shared agent prices; `tight` = 1 for binding deadlines. | X11, X12 |
| `compare_old_new.py` | The X12 search against the X11 search on large instances | X12 |
| `client.py`, `client_knn.py` | Client-distance model with nearest-K restriction | X10 |

```bash
cd prototypes/protocol_model
timeout 300 conda run --no-capture-output -n bft-mas python check_small.py 300
timeout 300 conda run --no-capture-output -n bft-mas python scale2.py 1000,50,8,1,40 10000,200,20,1,0,1
```

Keep every run under five minutes (CLAUDE.md): pass small instance lists and wrap each
command in `timeout 300`.

The production planner implements this model in `src/bft_mas/`. Its bounded search
(`candidates/bounded.py`) is the port of `proto.py`'s single-task search and greedy;
column generation was not ported.

## `planner_benchmarks/`

Scripts that exercise the production package (they import `bft_mas`), for experiments
X13, X18, and X19. Run them from the repository root.

| Script | What |
| --- | --- |
| `check_bounded.py` | The bounded search against the test oracle on 400 random small scenarios (about 20 s) |
| `bench_bounded.py AGENTS,TASKS,REGIONS,F[,tight] ...` | Parse, generate, solve, and validate timings |
| `pool_parts.py` | X18: the same 400 scenarios planned with the full pool, the per-region committees alone, and the greedy plan's committees alone (about 10 s). It patches `Search` in memory only. |
| `solver_limit.py AGENTS,TASKS,REGIONS,F[,tight[,seed]] ...` | X19: `bench_bounded.py`'s batches for a chosen seed, planned with the defaults; prints the solver's status, time, and how far the plan is above the pool's lower bound. At most four cases per run. |

```bash
timeout 300 conda run --no-capture-output -n bft-mas python prototypes/planner_benchmarks/check_bounded.py
timeout 300 conda run --no-capture-output -n bft-mas python prototypes/planner_benchmarks/bench_bounded.py 1000,50,8,3 2000,100,10,2
timeout 300 conda run --no-capture-output -n bft-mas python prototypes/planner_benchmarks/pool_parts.py
timeout 300 conda run --no-capture-output -n bft-mas python prototypes/planner_benchmarks/solver_limit.py 2000,100,12,2,0,1 2000,100,12,2,0,2 2000,100,12,2,0,3
```

## `agreement/`

Calculations for the agreement protocols under design (DECISIONS.md O18, O20, O21). Standard
library only.

| Script | What | Experiment |
| --- | --- | --- |
| `staged_start.py` | Members started when a CFT committee starts `f+1` and adds one at a time, against starting all `2f+1`; and how often a match forms with one commit threshold or two when members have crashed. Enumerates every outcome for independent members. | X20 |
| `byzantine_match.py` | How often a committee with one or two malicious members finds a match, by committee size, with and without a trusted collector; and the worst case for a wrong answer. | X21 |
| `median_rule.py` | Where a candidate's median place can fall when up to `f` rankings are liars' and members rank their own output first; a sum of places for comparison; the lift and close-split examples of DESIGN §9.7. | X22 |
| `proof_checks.py` | The PVLDB draft's Theorem 2 by enumeration up to `f = 3`, the bound over non-author places, and the Borda examples run through `bft.rule` (it imports `bft_mas`). | X58 |

```bash
timeout 300 conda run -n bft-mas python prototypes/agreement/staged_start.py
timeout 300 conda run -n bft-mas python prototypes/agreement/byzantine_match.py
timeout 300 conda run -n bft-mas python prototypes/agreement/median_rule.py
timeout 300 conda run -n bft-mas python prototypes/agreement/proof_checks.py
```

## `simulation_experiments/`

Experiments that run the milestone 2 simulator (they import `bft_mas`). Run them from
the repository root.

| Script | What | Experiment |
| --- | --- | --- |
| `latency_tails.py [REPLICATIONS]` | Deadline-miss rates under the stochastic latency model, by mode, quote percentile, and node mix, against the binomial prediction | X15 |

```bash
timeout 300 conda run -n bft-mas python prototypes/simulation_experiments/latency_tails.py 2000
```

Since 2026-10-16 (DECISIONS DEC-60) members agree only on identical outputs, and honest
members of the math workload write the answer in different ways. X15 was run under the
removed `final-answer-v1` policy, with which every honest answer agreed. The script now
makes every honest member write the answer the same way, which keeps the agreement X15
assumed without changing any response time; rerun on 2026-10-16, it reproduced every
number in DESIGN.md §7 for X15.

## `paper_experiments/`

Experiments for the short paper (DECISIONS.md DEC-88). The first E2 (X23) and the first E3 (X24)
use X13's batch generator; E3 and E2 as redesigned on 2026-10-23 (DEC-94, X25; DEC-95, X26) use
`gen_hubs.py`. They import
`bft_mas`; `plot.py` also needs matplotlib (the `experiments` extra). Run them from the
repository root. `results/` holds the CSV files the recorded runs wrote, and `figures/` the
figures drawn from them (PDF for the paper, PNG to look at). `EXPERIMENTS.md` explains the
design of the three experiments, E1 to E3: what each measures, why, how it is set up, and why
that setup is enough (DEC-90). It gives no results.

| Script | What | Experiment |
| --- | --- | --- |
| `gen.py` | `bench_bounded.py`'s generator, plus factors that scale message and compute prices and a heterogeneous scenario (uneven regions with their own price levels) | X23, X24 |
| `check_gen.py DIR` | `gen.build` with factors 1 against `bench_bounded.build`, byte for byte | X23, X24 |
| `e2_baselines.py OUT.csv AGENTS,TASKS,REGIONS,F,SEED[,HETEROGENEOUS] ...` | The planner against two simpler rules for choosing members, at five ratios of message to compute price (about 15 s per batch at 1,000 agents) | X23 |
| `e2_pool_check.py AGENTS,TASKS,REGIONS,F,SEED,HETEROGENEOUS,MF,CF ...` | Per task, whether a rule's committee is ever cheaper than the pool's cheapest; pool sizes; members at capacity | X23 |
| `e3_timing.py OUT.csv AGENTS,TASKS,REGIONS,F,TIGHT,SEED ...` | Planning time, split into parsing, building the pool, solving, and validating, with the planning and solver status. Up to about 45 s per batch: give each run at most six batches | X24 |
| `gen_hubs.py` | E3's and E2's generator (since DEC-103 with check and ranking quotes and deadlines on each mode's fault-free path; `legacy=True` for the X25 and X26 batches): agents within 50 km of 20 real cities (even or uneven), running E1's ten models on H100s (the catalog's 8B profile scaled by size, a per-node price factor, quotes from the package's `quoting` code), a third each direct, CFT and BFT tasks, a choice of free slots; `derive_network` derives regions with the package's `bft-mas regions` code, and `scale_messages` multiplies every link's message price | X25, X26 |
| `e2_plans.py OUT.csv AGENTS,TASKS,SEED ...` | E2: each uneven batch at message prices × 1, 10 and 100; the planner, its greedy plan and two simple rules, each timed from the parsed batch, with tasks served, cost, and a re-plan of the tasks a method served. About 2.5 minutes per batch at 1,000 agents and 500 tasks: run those one per program run | X26 |
| `e2_summary.py RESULTS` | Prints the numbers recorded in DESIGN.md §7, X26 (and X29 on `results/avg`) | X26, X29 |
| `e3_scaling.py OUT.csv AGENTS,TASK_PERCENT,DISTRIBUTION,WIDTH_KM,SEED ...` | Planning time split into clustering, parsing, building the pool, solving and validating, with statuses, region counts, and two naive rules (time, tasks served, cost). Up to about 50 s per batch at 1,000 agents and a 50 km width | X25 |
| `e3_brute.py OUT.csv AGENTS,TASK_PERCENT,DISTRIBUTION,WIDTH_KM,SEED ...` | The bounded search against the exact mode (every committee; the true optimum), limited to 500,000 committees, and the naive rules against the optimum. Up to about 2 minutes per batch at 24 to 28 agents: run those one per program run | X25 |
| `e3_summary.py RESULTS` | Prints the numbers recorded in DESIGN.md §7, X25 (and X28 on `results/avg`) | X25, X28 |
| `e3_growth.py RESULTS.csv` | X25's extended run: the slope of log time on log agents per task share, with 95% intervals, for 100–2,000, 100–500 and 500–2,000 agents; medians by size; stages by size; times by width. Standard library only | X25 |
| `plot.py RESULTS FIGURES [e2] [e3] [x23] [x24]` | Draws `fig_e2_plans` (E2), `fig_e3_scaling` and `fig_e3_baselines` (E3), and the first versions' `fig_e2_cost` (X23) and `fig_e3_time` (X24), from the CSV files | X26, X25, X23, X24 |
| `e1/` | E1 (DEC-96): the harness for agreement on real models' outputs. `data.py` draws the problems (`e1/data/`); `plan.py` the seats, liars and targets; `jobs.py` every call of the rounds (answers, BFT rankings, CFT checks, CFT rankings; MT-Bench's judge) from the plan and the stored calls; `infer.py` runs one model's pending calls of a round with vLLM (V100 machines) or the stub (`stub.py`), resumably, within a time budget; `grade.py` grades in a sandbox; `replay.py` runs the BFT protocol (`bft.Member`; with `--protocol bft_rank_broadcast` the variant with rankings to every member, into `bft_broadcast*.csv`, which `compare_broadcast.py` compares, DEC-154, X44) and the CFT rule on the recorded calls; `summary.py` prints the measures; `selfcheck.py` runs it all with the stub; `v100.sh` sets up and runs the V100 machines. Offline analyses of the recorded calls: `why_primary.py` (why a liar primary hurts) `behavior_vote.py` (vote baselines for HumanEval, programs grouped by behavior in `grade.py`'s sandbox) and `rule_compare.py` (12 decision rules for the rankings, under every bundle a liar primary can choose). `ballot_rules.py` (DEC-157): approval voting and the median with ties, on the ballots of the `approvals` and `tied-rankings` rounds, which `jobs.py` makes only for a plan with `ballots: true` (`plan.py --ballots`). `run_ballots.sh RUN` runs both rounds for the ten models of a mixed run and then `ballot_rules.py` (DEC-158; `queue_ballots.sh` starts the MMLU/HumanEval one after the GSM8K one); `mixed_rules_xlsx.py` adds the results as '(ballot)' rows of the Mixed sheets (X45). MT-Bench (DEC-131): `data.py --mtbench` adds its 80 questions, a fifth round `judge` scores the free-text answers with an outside judge model, `judge_model.py` makes the judge a text-only model (DEC-132), `mtbench_summary.py` prints the scores, `run_mtbench.sh` runs it all. For judged MT-Bench liars (DEC-133), `fork_run.py` copies an MT-Bench run without its liar texts, `plan.py --mtbench-liars judged` turns them on, and `run_mtbench_liars.sh` writes them (judged after each pass, up to three tries) and ranks the liar sets. IFEval and AlpacaEval 2.0 (DEC-137): `data.py --ifeval-alpaca` adds 120 problems of each; `ifeval_check.py` grades IFEval with Google's checker (copied into `e1/ifeval/`, its packages in `e1/ifeval/lib/`); the judge compares AlpacaEval texts with GPT-4 Turbo's baseline outputs from its log-probabilities; `mtbench_summary.py` prints the scores of all three free-text benchmarks; `run_ifeval_alpaca.sh` runs it all; `alpaca_why.py` and `ranker_agreement.py` analyze why AlpacaEval scores low (DEC-138). `liar_example.py` writes out one committee where a liar primary wins by what it leaves out of the bundle (DEC-142; `e1/examples/`). Multi-agent debate under attack as a baseline (DEC-178 to DEC-181): `debate.py` with `run_debate.sh` and `run_debate_all.sh`; `debate_compare.py` (DEC-198) sets the mixed committee's debate runs beside the protocol on the same committees, a workbook and three figures in `e1/debate_compare/`. `trust_compare.py` (DEC-205) gives the same committees' methods with and without a trusted party: plurality, debate and one LLM judge, trusted or a member drawn at random, one member alone, the identical-output quorum, and the protocol (the paper's Table 2). `export_xlsx.py` writes the spreadsheet. Results: DESIGN X30–X39 | E1, X30–X35, X39 |
| `analysis.py e2 SEED F ...` / `analysis.py e3 AGENTS,F,TIGHT,SEED ...` | Why: each method's cost split into compute and messages, the planner's greedy plan against SCIP's, a worked example task; how much tasks' cheapest committees collide, ties, and the solver's time split between proving the optimum and the tie-break (it wraps `_break_ties` in memory only) | X23, X24 |

```bash
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/check_gen.py prototypes/paper_experiments
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e2_baselines.py /tmp/e2.csv 1000,50,12,1,1 1000,50,12,1,1,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e2_pool_check.py 1000,50,12,2,2,0,4,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_timing.py /tmp/e3.csv 5000,100,12,2,0,1 5000,100,12,2,1,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_scaling.py /tmp/e3_hubs.csv 1000,30,uneven,150,1 1000,30,uneven,50,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_brute.py /tmp/e3_brute.csv 20,20,even,150,1 24,20,even,150,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_summary.py prototypes/paper_experiments/results
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e2_plans.py /tmp/e2_plans.csv 200,100,1 100,50,1
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e2_summary.py prototypes/paper_experiments/results
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/plot.py prototypes/paper_experiments/results /tmp/figures
cd prototypes/paper_experiments/e1
timeout 300 conda run -n bft-mas python selfcheck.py /tmp/e1-selfcheck          # the whole E1 pipeline with the stub, about 30 s
timeout 300 conda run -n bft-mas python plan.py --run /tmp/e1 --split smoke --limit 3
timeout 300 conda run -n bft-mas python infer.py --run /tmp/e1 --round answers --model qwen2.5-7b --backend stub
timeout 300 conda run -n bft-mas python grade.py --run /tmp/e1
```

E1's problems (`e1/data/problems.jsonl`) were drawn by `data.py` on 2026-10-23. Its V100 runs follow
EXPERIMENTS.md, E1, "How to run it": `infer.py` there needs only vLLM (an environment of its own,
`v100.sh setup`), and `replay.py` and `summary.py` run in the `bft-mas` environment.

The recorded E2 runs were four commands of five seeds each (`F` = 1, 2; `HETEROGENEOUS` = 0, 1;
seeds 1 to 5), run side by side since only costs were measured. The E3 runs were made one at a
time, in chunks of three to six batches: `results/e3.csv` holds the first 24 (1,000 and 2,000
agents), written before the `solver_status`, `tie_break` and `gap` columns existed, and
`results/e3_part2.csv` the rest. A first chunk of 24 batches reached the five-minute limit
after 17 of them; its rows were kept and the rest rerun in smaller chunks.

The redesigned E3 (X25) was run on 2026-10-23 by one shell loop, one program run at a time, each
under `timeout 300`, stopping at the first failure (none occurred): for each seed and distribution,
`e3_scaling.py` on the 24 batches of 100 and 200 agents, the 12 of 500, the 9 of 1,000 at 150 to
3,000 km, and the 3 of 1,000 at 50 km in two runs; then `e3_brute.py` on 10 to 22 agents in one run
and on 24, 26 and 28 agents in a run each. The rows are in `results/e3_hubs.csv` (288) and
`results/e3_brute.csv` (60).

X25's extended run, on 2026-10-26, called `e3_scaling.py` once per batch, two at a time, each
under `timeout 300`: for seeds 1 to 5, the 14 sizes from 100 to 2,000 agents at 150 km, three
task shares and two kinds of city; then, for seeds 1 to 3, 1,000 agents at 50, 100, 300, 1,000
and 3,000 km. All 510 batches planned; their rows, merged in a fixed order, are in
`results/e3_hubs_more.csv`.

The redesigned E2 (X26) was run on 2026-10-23 the same way: 13 program runs of `e2_plans.py`, one
at a time, each under `timeout 300` (62 to 188 s): each batch of 1,000 agents and 500 tasks alone,
then the smaller batches grouped two to twelve per run. The rows are in `results/e2_plans.csv`:
600, one per batch, message factor and method.

**Under the default cost model** (X28, X29; DECISIONS DEC-102, DEC-103). X25 to X26 priced CFT
and BFT committees as Paxos and PBFT, a model that is now superseded (`textbook-v1`). On
2026-10-26 the same grids were run again under the default, the protocols' fault-free path.
`gen_hubs.build` now gives every committee member's quote a check (CFT, `f ≥ 1`) and a
ranking (BFT), quoted from the example catalog's judgment lengths, and sets each deadline from
the mode's fault-free path: the run, then the check or the ranking. `build(..., legacy=True)`
rebuilds the X25 and X26 batches exactly, with `cost_model: textbook-v1`. The scripts are
otherwise unchanged; `e3_summary.py` skips sizes and widths the extended grid does not cross.
The runs: `e3_scaling.py` once per batch on X25's extended grid (510 batches), `e3_brute.py`
once per batch (60), and `e2_plans.py` once per batch (50; the five of 1,000 agents and 500 tasks
alone), two at a time, each under `timeout 300`, driven by `jobs_avg.sh` in the results report's
folder (`artifacts/flowreport/`, not part of this folder). None failed. The merged rows are in
`results/avg_e3_more.csv` (510), `results/avg_e3_brute.csv` (60) and `results/avg_e2_plans.csv`
(600); `results/avg/` holds copies under the names the summary and plotting scripts read, and
`figures/avg/` the figures drawn from them.

```bash
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_summary.py prototypes/paper_experiments/results/avg
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e3_growth.py prototypes/paper_experiments/results/avg_e3_more.csv
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/e2_summary.py prototypes/paper_experiments/results/avg
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/plot.py prototypes/paper_experiments/results/avg prototypes/paper_experiments/figures/avg e2 e3
```

More task shares (DEC-140, X41): `jobs_shares.sh` runs E3 at 40% and E2 at 40% and 60% into
`results/shares_*.csv`; `results/avg_shares/` holds X28's and X29's rows with them, and
`figures/avg_shares/` the figures. `jobs_slots.sh` (DEC-141) runs E3's size sweep again with 2–3 free
slots at 10% to 60% (`e3_scaling.py`'s sixth case field) into `results/slots23_e3_hubs.csv`; `plot_slots23.py` draws
`figures/slots23/fig_e3_slots23` from it (X42).

```bash
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/plot.py prototypes/paper_experiments/results/avg_shares prototypes/paper_experiments/figures/avg_shares e2 e3
timeout 300 conda run -n bft-mas python prototypes/paper_experiments/plot_slots23.py prototypes/paper_experiments/results/slots23_e3_hubs.csv prototypes/paper_experiments/figures/slots23
```

## `region_clustering/`

Experiments on deriving regions by clustering, the method behind `bft-mas regions`
(experiments X16, X17). Run them from the repository root.

| Script | What |
| --- | --- |
| `compare_dbscan.py` | Seven cities grouped by DBSCAN and by complete linkage at 150 km. Standalone. |
| `cluster_cost.py N WIDTH_KM` | Time and peak memory of clustering `N` uniformly scattered locations (one size per run) |
| `cluster_bench.py AGENTS,TASKS,SITES,WIDTH_KM[,plan] ...` | Regions for agents scattered around unevenly sized sites; with `plan`, also plans the batch on them |
| `derive_breakdown.py` | Where the time of deriving regions goes at 5,000 agents and 100 tasks |
| `far_client.py` | A client moved far from every agent: same regions, links, and plan; the understatement the report shows |
| `rerun_examples.py` | The examples planned and simulated with hand-written and with derived regions (X17 part A). Since DEC-60 (2026-10-16) `math_bft` and two tasks of `priced_batch` fail in both versions, because their members write their outputs differently; the script prints no median commit for them. Statuses still agree between the two versions |
| `check_bounded_derived.py WIDTH_KM [N]` | X13's check of the bounded search against the oracle, on small scenarios with derived regions (X17 part B; about 30 s for 400) |
| `check_auto_derived.py WIDTH_KM [N]` | The same small scenarios with `search: auto`, the default: exact enumeration, checked against the oracle's optimum and first optimal plan (X17 part D; about 10 s for 400) |
| `bench_derived.py [--width KM] [--only LAYOUT] AGENTS,TASKS,SITES,F[,tight] ...` | X13's timings planned three ways: hand-made, even, and uneven layouts, with `search: auto`; prints the search mode and the committee count (X17 parts C and D) |
| `profile_deadline_step.py` | Profile of candidate generation with 34 derived regions and binding deadlines (X17 part C) |

```bash
timeout 300 conda run -n bft-mas python prototypes/region_clustering/compare_dbscan.py
timeout 300 conda run -n bft-mas python prototypes/region_clustering/cluster_cost.py 5101 150
timeout 300 conda run -n bft-mas python prototypes/region_clustering/cluster_bench.py 1000,50,12,150,plan
timeout 300 conda run -n bft-mas python prototypes/region_clustering/cluster_bench.py 5000,100,12,150,plan
timeout 300 conda run -n bft-mas python prototypes/region_clustering/check_bounded_derived.py 150 400
timeout 300 conda run -n bft-mas python prototypes/region_clustering/check_auto_derived.py 150 400
timeout 300 conda run -n bft-mas python prototypes/region_clustering/bench_derived.py 1000,50,8,3 1000,50,8,3,1
timeout 300 conda run -n bft-mas python prototypes/region_clustering/bench_derived.py 5000,100,12,2
```

Run the 5,000-agent cases one per command to stay within the time limit. With binding
deadlines the uneven 5,000-agent case (`5000,100,12,2,1`) does not finish within it at
150 km; `--width 3000 --only uneven` does.

## `protocol_timing/`

X27 (DECISIONS.md DEC-97 to DEC-99): how long the two protocols as built take to reach a decision,
in the simulator (`protocols-sim-v1`) and in the networked runtime (`protocols-net-v1`) on one
machine. The scripts import `bft_mas` (and `tests/online.py`); run them from the repository root.
`results/` holds the CSV files of the recorded runs.

| Script | What |
| --- | --- |
| `sim_sweep.py OUT.csv [F,...] [LINK_MS,...]` | One task per run on a committee of exactly `n` agents in one region, `f` = 1 to 3 and links of 2, 20 and 50 ms by default. Calls take 500 ms and time limits are the planner's minimums. Six fault cases; the planner's bound and textbook estimate for each committee (about 4 s) |
| `worst_scan.py MODE,F,LINK_MS,K,STEP[,wrong] ...` | The first `K` leaders crash at every time on a grid of `STEP` ms, optionally after writing wrong outputs; prints the latest decision against the bound. Two crashed leaders on a 40 ms grid take about 75–110 s per setting: run one or two per program run |
| `net_timing.py OUT.csv MODE,F,RUN_MS,REPEATS ...` | Starts one `bft-mas node` process per agent and runs `bft-mas orchestrate` `REPEATS` times, 2 s apart; appends one row per run. About 2.5 s per run (3.5 s with 500 ms calls) |
| `summary.py SIM.csv NET.csv` | Prints the numbers recorded in DESIGN.md §7, X27 |

```bash
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/sim_sweep.py /tmp/sim.csv
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/worst_scan.py cft,1,2,1,2 cft,1,2,1,2,wrong bft,1,2,1,2
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/worst_scan.py cft,2,2,2,40 cft,2,2,2,40,wrong
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/worst_scan.py bft,2,2,2,80
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/worst_scan.py cft,1,50,1,5 cft,1,50,1,5,wrong bft,1,50,1,5
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/net_timing.py /tmp/net.csv cft,1,0,10 cft,2,0,10 cft,3,0,10
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/net_timing.py /tmp/net.csv bft,1,0,10 bft,2,0,10 bft,3,0,10
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/net_timing.py /tmp/net.csv cft,1,500,8 cft,2,500,8 cft,3,500,8
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/net_timing.py /tmp/net.csv bft,1,500,8 bft,2,500,8 bft,3,500,8
timeout 300 conda run -n bft-mas python prototypes/protocol_timing/summary.py prototypes/protocol_timing/results/sim.csv prototypes/protocol_timing/results/net.csv
```

The recorded runs, on 2026-10-26, were exactly these commands, one at a time; each finished well within
five minutes. The networked times vary from run to run.

## `literature/`

The systematic literature search of 2026-10-13 for the BFT proposal (DESIGN.md §9.6,
"Systematic search"). These scripts query outside services, so their results drift
over time; the files below are what they returned on that date.

| File | What |
| --- | --- |
| `lit_search.py OUT` | Seven Boolean queries against OpenAlex (titles and abstracts, from 2023) |
| `lit_search_arxiv_web.py OUT N,N,...` | The queries split into AND-only queries on arXiv's web search; run a few at a time, each request takes about 30 seconds |
| `lit_search_arxiv.py PYLIB OUT` | The same against the arXiv API, which refused this machine (HTTP 429); needs `defusedxml` on `PYLIB` |
| `lit_screen.py RECORDS OUT` | Duplicate removal and the keyword rule on the OpenAlex records |
| `lit_chase.py RECORDS OUT` | Citation chasing in OpenAlex (it has no citation links for arXiv preprints) |
| `lit_chase_s2.py OUT` | Citation chasing in Semantic Scholar from ten seed papers |
| `openalex_summary.json` | The OpenAlex queries and their counts |
| `screening_log.csv` | Every record from every source, and how it was screened |
| `included_works.csv` | The 31 included works, coded on fault model, leader, hiding of answers, handling of differing answers, proofs, and evaluation |

```bash
cd prototypes/literature
timeout 300 conda run --no-capture-output -n bft-mas python -I lit_search.py /tmp/lit
timeout 300 conda run --no-capture-output -n bft-mas python -I lit_search_arxiv_web.py /tmp/lit 1,2,4,5
```

**Second search, R2 (2026-10-17, DECISIONS DEC-76),** for the related work of the paper in
`Multi_Agent_Framework/`. Six questions: cost-aware LLM routing (A), fault-tolerant task
allocation and quorum or leader placement (B), LLM agreement since the first search (C),
agreement on differing values and N-version voting (D), accountability (E), and choosing
among LLM outputs (F). It sends no contact address to OpenAlex.

| File | What |
| --- | --- |
| `lit_review_r2.py OUT` | Seventeen Boolean OpenAlex queries; per query the 100 most relevant records, plus the 50 most cited where there is no date limit |
| `r2_summary.json` | The R2 queries, their date limits, and their match counts |
| `screening_log.csv` | R2 rows appended: 1,503 unique records with titles read, plus 9 from web searches |
| `included_works_r2.csv` | The 31 works included by R2, with the question each answers and what the paper uses it for |

```bash
timeout 300 conda run -n bft-mas python prototypes/literature/lit_review_r2.py /tmp/r2
```

## `two_phase_bft/`

X46 (DESIGN.md §7; DECISIONS DEC-161, DEC-162): the two-phase BFT protocol that was built and
reverted, and the attacks on it. `two_phase.patch` applies to `321e826` (`src/` and `tests/`).
The scripts take the root of a source tree, so that the same attack runs on both protocols.

| Script | What |
| --- | --- |
| `scripted.py TWO` | One lying primary, `n = 4`, 200 seeds, three rules for the view change (two-phase trees only) |
| `random_schedules.py TREE RUNS F` | Randomized liars, votes and delays |
| `broadcast.py TREE` | The attacks on the variant with rankings to every member |
| `view_change_rules.py` | Whether any rule of the first view change can be safe (no tree) |
| `local_decisions.py TREE` | Members that decide from the rankings they hold, without agreement (three-phase tree) |

```bash
mkdir /tmp/two /tmp/three
git archive 321e826 src tests examples pyproject.toml | tee >(tar -x -C /tmp/two) | tar -x -C /tmp/three
(cd /tmp/two && git init -q . && git apply "$OLDPWD/prototypes/two_phase_bft/two_phase.patch")
timeout 290 conda run -n bft-mas python -I prototypes/two_phase_bft/random_schedules.py /tmp/two 3000 1
timeout 290 conda run -n bft-mas python -I prototypes/two_phase_bft/random_schedules.py /tmp/three 3000 1
```

## `distributed_bft/`

DECISIONS DEC-163: one BFT task at `f = 1` with each member on its own machine. The members' answers and rankings are
E1's recorded ones (seats 0–3, honest set); the messages, signatures, digests, checks and the aggregation rule are the
package's `Node`, `Orchestrator` and `bft.Member`, unchanged. Run on five machines on one
subnet (2026-11-29; X47); the parties' records and the workbook are in `results/`.

| Script | What |
| --- | --- |
| `export.py` | `problems.json` from an E1 run (on the machine with its logs) |
| `pack.sh` | One archive for the other machines |
| `register.py NAME HOST PORT` | A party's key (kept on its machine) and its registration line |
| `make_deployment.py parties.csv` | `deployment.json` from the five lines; agents in ID order are the seats, the first is the primary |
| `node.py AGENT` | A member, until SIGINT; writes `out/AGENT.json` |
| `orchestrate.py --runs N` | The client: N single-task runs, each checked against the rule on the recorded rankings |
| `export_xlsx.py OUT` | The records in `results/` as one workbook (needs `xlsxwriter`) |
| `report.py DIR` | Puts the five records together: decisions, messages and bytes, clock offsets, phases, processing by operation |

Member machines need `cryptography` and `geographiclib`; the orchestrator also needs `pyscipopt`. With faults, a bundle
of three rankings may rightly decide otherwise than the four recorded ones, so `matches_rule` is a check of fault-free
runs. The timing hooks add about 2 ms to a 23 ms loopback run. Broadcast's ranking checks are partly unhooked
(`bft_rank_broadcast` imports them by name) and appear under "protocol logic".
