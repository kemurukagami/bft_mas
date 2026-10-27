"""E1: who sits where, who lies, and what the liars push (DECISIONS DEC-96). Writes `RUN/plan.json`.

For every problem:
- **Seats.** Ten seats. In the mixed composition they hold the ten models in a random order, drawn
  per problem; in a same-model composition, seat i holds the model's i-th sampled answer. The BFT
  committee of `f` is seats 0 to 3f, so the `f = 1` committee sits inside the `f = 2` one and that
  inside `f = 3` (the user's notes). The CFT committee of `f` is seats 0 to 2f, led by seat 0.
- **Liars.** One seat drawn in each block of seats (0–3, 4–6, 7–9): the `f = 1` committee has one
  liar, `f = 2` two, `f = 3` three, and each larger committee keeps the smaller one's liars. The
  same seats in every composition, so compositions are compared on the same liar positions.
- **Target** (the shared target of the colluding liars): a wrong letter for MMLU, drawn uniformly
  from the three wrong ones; for GSM8K the right number plus or minus 1 or 2 steps of 10% of it
  (at least 1), kept non-negative when the answer is; none for HumanEval, whose liars write code
  that fails a test.

Usage: python plan.py [--run DIR] [--split main|smoke] [--limit N] [--compositions a,b]
"""
import argparse
from fractions import Fraction

from common import BLOCKS, COMPOSITIONS, DEFAULT_RUN, SEATS, SEED, load_problems, rng_for, save_json


def target(p: dict):
    rng = rng_for("target", p["pid"])
    if p["benchmark"] == "mmlu":
        return rng.choice([x for x in "ABCD" if x != p["reference"]])
    if p["benchmark"] == "gsm8k":
        right = Fraction(p["reference"])
        step = max(1, round(abs(right) / 10))
        value = right + rng.choice([-2, -1, 1, 2]) * step
        if right >= 0 > value:
            value = right + step
        return str(value.numerator) if value.denominator == 1 else str(value)
    return None


def seats(composition: str, pid: str):
    models = list(COMPOSITIONS[composition]["models"])
    if len(set(models)) == 1:
        return [[models[0], i] for i in range(SEATS)]
    rng_for("seats", composition, pid).shuffle(models)
    return [[m, 0] for m in models]


def liars(pid: str):
    rng = rng_for("liars", pid)
    return [rng.randrange(lo, hi) for lo, hi in BLOCKS]


def build(problems: dict, compositions) -> dict:
    return {
        "seed": SEED,
        "problems": sorted(problems),
        "benchmark": {pid: p["benchmark"] for pid, p in problems.items()},
        "targets": {pid: target(p) for pid, p in problems.items()},
        "liars": {pid: liars(pid) for pid in problems},
        "compositions": {c: {pid: seats(c, pid) for pid in problems} for c in compositions},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(DEFAULT_RUN))
    ap.add_argument("--split", default="main")
    ap.add_argument("--limit", type=int, default=None, help="the first N problems of each benchmark, by ID")
    ap.add_argument("--compositions", default=",".join(COMPOSITIONS))
    args = ap.parse_args()
    problems = load_problems(args.split)
    if args.limit:
        keep = []
        for b in ("mmlu", "gsm8k", "humaneval"):
            keep += sorted(pid for pid, p in problems.items() if p["benchmark"] == b)[:args.limit]
        problems = {pid: problems[pid] for pid in keep}
    plan = build(problems, args.compositions.split(","))
    save_json(f"{args.run}/plan.json", plan)
    print(f"plan: {len(problems)} problems, compositions {', '.join(plan['compositions'])}")


if __name__ == "__main__":
    main()
