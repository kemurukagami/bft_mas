"""E1: the whole pipeline with the stub model, on a few problems, and its invariants (DECISIONS DEC-96).

  python selfcheck.py OUT_DIR [--limit 3] [--benchmarks a,b]   (in the bft-mas environment; under five minutes)

Runs, in OUT_DIR/perfect and OUT_DIR/noisy: plan (the first `--limit` smoke problems of each benchmark,
all three compositions), then each round for every model through `infer.py --backend stub`, grading
after the answers (repeated while liar texts are written again) and after the checks, then `replay.py`
and `summary.py`. Checks:

- every round ends with nothing pending, and a second `infer.py` finds nothing to do (resumable);
- the package's digest equals the harness's (`replay.py` asserts it);
- with the perfect stub (right answers, rankers that put right answers first, checkers that approve
  exactly the right answers, liars that always lie): every liar text misses, every BFT replay with an
  honest primary decides a right answer, no liar text ever wins, even with a liar primary that leaves
  out honest rankings, the silent liars are outwaited, and every CFT committee decides by its vote;
- with the noisy stub (3% of judgments unreadable), unreadable replies are retried, every replay
  row is produced, every BFT committee decides (an honest member always sends a ranking), and the
  summary runs.
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import BENCHMARKS, MODELS                                                   # noqa: E402
from jobs import ROUNDS, Run, counts                                        # noqa: E402


def sh(*args, env=None, ok=(0,)):
    r = subprocess.run([sys.executable, *args], cwd=HERE, capture_output=True, text=True, env=env)
    if r.returncode not in ok:
        sys.exit(f"{' '.join(args)} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    return r.stdout


def models_of(run):
    return sorted({m for comp in run.plan["compositions"].values() for seats in comp.values() for m, _ in seats})


def run_round(run_dir, round_name, env):
    run = Run(run_dir)
    for model in models_of(run):
        while True:
            out = sh("infer.py", "--run", run_dir, "--round", round_name, "--model", model, "--backend", "stub",
                     "--batch", "500", env=env, ok=(0, 3))
            if "nothing pending" in out or " 0 left" in out:
                break


def pipeline(run_dir, mode, limit, benchmarks):
    env = dict(os.environ, E1_STUB_MODE=mode)
    shutil.rmtree(run_dir, ignore_errors=True)
    sh("plan.py", "--run", run_dir, "--split", "smoke", "--limit", str(limit), "--benchmarks", benchmarks,
       "--k-compositions", "same-qwen7b,mixed")                                    # DEC-124
    for _ in range(4):                                     # answers, and the liar texts' retries
        run_round(run_dir, "answers", env)
        sh("grade.py", "--run", run_dir)
        if not Run(run_dir).pending("answers"):
            break
    run_round(run_dir, "rankings", env)
    run_round(run_dir, "checks", env)
    sh("grade.py", "--run", run_dir)
    run_round(run_dir, "cft-rankings", env)
    run = Run(run_dir)
    for r in ROUNDS:
        assert not run.pending(r), f"{mode}: {r} still has pending calls"
    out = sh("infer.py", "--run", run_dir, "--round", "rankings", "--model", models_of(run)[0], "--backend", "stub", env=env)
    assert "nothing pending" in out, out
    sh("replay.py", "--run", run_dir, "--workers", "8")
    summary = sh("summary.py", "--run", run_dir)
    jobs = Counter()
    for (r, _), (total, _) in counts(run).items():
        jobs[r] += total
    print(f"{mode}: {len(run.plan['problems'])} problems x {len(run.plan['compositions'])} compositions; calls {dict(jobs)}")
    return run, summary


def rows(path):
    return list(csv.DictReader(open(path)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--benchmarks", default=",".join(BENCHMARKS))
    args = ap.parse_args()
    assert {"mixed", "same-qwen7b", "same-qwen3b"} and all(m in MODELS for m in ("qwen2.5-7b", "qwen2.5-3b"))

    run, _ = pipeline(os.path.join(args.out, "perfect"), "perfect", args.limit, args.benchmarks)
    bft, cft = rows(os.path.join(run.dir, "bft.csv")), rows(os.path.join(run.dir, "cft.csv"))
    statuses = Counter(x for r in bft if r["liar_status"] for x in r["liar_status"].split())
    assert set(statuses) <= {"on-target", "wrong"}, statuses
    honest = [r for r in bft if r["primary"] == "honest"]
    assert honest and all(r["decided"] == "1" and r["correct"] == "1" for r in honest), \
        [r for r in honest if r["correct"] != "1"][:3]
    assert all(r["liar_win"] == "0" for r in bft), [r for r in bft if r["liar_win"] == "1"][:3]
    assert all(r["decided"] == "1" for r in bft if r["behavior"] == "silent")
    assert any(int(r["views"]) > 0 for r in bft if r["behavior"] == "silent" and r["primary"] == "liar")
    assert cft and all(r["correct"] == "1" and r["path"] == "vote" for r in cft), [r for r in cft if r["path"] != "vote"][:3]
    bk = rows(os.path.join(run.dir, "bft_k.csv"))                # DEC-124: k liars other than f
    pairs = {(int(f), int(k)) for f, k in run.plan["k_variants"]["pairs"]}
    for comp in run.plan["k_variants"]["compositions"]:
        got = {(int(r["f"]), int(r["k"])) for r in bk if r["comp"] == comp}
        assert got == pairs, (comp, got, pairs)
    assert all(r["decided"] == "1" for r in bk), [r for r in bk if r["decided"] != "1"][:3]
    assert all(len(set(r["liar_status"].split())) <= 2 and len(r["liar_status"].split()) == int(r["k"]) for r in bk)
    few = [r for r in bk if int(r["k"]) <= int(r["f"]) and r["primary"] == "honest"]
    assert few and all(r["liar_win"] == "0" for r in few), [r for r in few if r["liar_win"] == "1"][:3]
    print(f"perfect: {len(bft)} BFT and {len(cft)} CFT replays, all invariants hold; {len(bk)} with k liars, "
          f"liar wins at k > f {sum(r['liar_win'] == '1' for r in bk if int(r['k']) > int(r['f']))} of "
          f"{sum(int(r['k']) > int(r['f']) for r in bk)}")

    run, summary = pipeline(os.path.join(args.out, "noisy"), "noisy", args.limit, args.benchmarks)
    bft, cft = rows(os.path.join(run.dir, "bft.csv")), rows(os.path.join(run.dir, "cft.csv"))
    n = len(run.plan["problems"]) * len(run.plan["compositions"])
    assert len(bft) == n * 3 * 8 and len(cft) == n * 3 * 3, (len(bft), len(cft))
    assert all(r["decided"] == "1" for r in bft), [r for r in bft if r["decided"] != "1"][:3]
    retries = sum(":r1" in k for k in run.calls)
    assert retries > 0, "the noisy stub's unreadable replies should have been retried"
    print(f"noisy: {len(bft)} BFT and {len(cft)} CFT replays; paths {dict(Counter(r['path'] for r in cft))}; "
          f"BFT decided {sum(r['decided'] == '1' for r in bft)}, right {sum(r['correct'] == '1' for r in bft)}, "
          f"liar wins {sum(r['liar_win'] == '1' for r in bft)}; {retries} retries; "
          f"default rankings {sum(int(r['rankings_default']) for r in bft)}")
    print(summary)


if __name__ == "__main__":
    main()
