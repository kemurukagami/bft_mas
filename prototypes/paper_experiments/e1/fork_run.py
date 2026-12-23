"""E1: a new run directory from an MT-Bench run's stored calls, for DEC-133's judged liars.

  python fork_run.py --from run-mtbench-qwen --to run-mtbench-qwen-liars      (in the bft-mas environment)

Copies the plan with `mtbench_liars: "judged"` and every stored call except the liar texts (`ans:...:m<k>...`),
the rankings of the liar sets (`rank:...:liar...`), and the judgments of texts no longer stored. The honest
answers, checks, CFT rankings, the honest and silent sets' rankings and their judgments are reused as they
are; `grade.py` rebuilds the verdicts. The source directory is not changed.
"""
import argparse
import glob
import os

from common import append_jsonl, load_json, read_jsonl, save_json
from jobs import Run, judge_id


def dropped(job_id: str) -> bool:
    parts = job_id.split(":")
    if parts[0] == "ans":
        return parts[3].startswith("m")
    if parts[0] == "rank":
        return parts[4].startswith("liar")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--to", dest="dst", required=True)
    args = ap.parse_args()
    assert not os.path.exists(args.dst), f"{args.dst} exists"
    plan = load_json(os.path.join(args.src, "plan.json"))
    assert set(plan["benchmark"].values()) == {"mtbench"}, "an MT-Bench run only"
    plan["mtbench_liars"] = "judged"
    save_json(os.path.join(args.dst, "plan.json"), plan)
    kept, judges = {}, {}
    for path in sorted(glob.glob(os.path.join(args.src, "store", "*.jsonl"))):
        name = os.path.basename(path)
        for r in read_jsonl(path):
            if r["id"].startswith("judge:"):
                judges.setdefault(name, []).append(r)
            elif not dropped(r["id"]):
                kept.setdefault(name, []).append(r)
    for name, records in kept.items():
        append_jsonl(os.path.join(args.dst, "store", name), records)
    run = Run(args.dst)
    needed = {judge_id(pid, text) for pid, text in run.texts_to_grade()}
    n_judge = 0
    for name, records in judges.items():
        keep = [r for r in records if r["id"].split(":r1")[0] in needed]
        n_judge += len(keep)
        if keep:
            append_jsonl(os.path.join(args.dst, "store", name), keep)
    n = sum(len(v) for v in kept.values())
    print(f"{args.dst}: {n} calls and {n_judge} judgments kept; "
          f"{sum(len(v) for v in judges.values()) - n_judge} judgments of dropped texts left out")


if __name__ == "__main__":
    main()
