"""Take E1's recorded answers and rankings for committees of f = 1 into one file that the member machines can read.

  python export.py [--run DIR] [--comp mixed] [--problems N] [--out problems.json]     (on the machine with E1's logs)

Per problem: the four seats' answers (the honest set), each seat's ranking as output digests, best first, the recorded
call times on E1's published profile, and which answers are right. Only the benchmark's public problems and model
outputs are in it."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
E1 = HERE.parent / "paper_experiments" / "e1"
sys.path.insert(0, str(E1))

from common import text_digest                                   # noqa: E402
from jobs import Run, answer_id                                  # noqa: E402
from replay import recorded_order, run_ms                        # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path, default=E1 / "run-mixed-gsm8k-v2")
ap.add_argument("--comp", default="mixed")
ap.add_argument("--problems", type=int, default=0, help="the first N problems (default: all)")
ap.add_argument("--out", type=Path, default=HERE / "problems.json")
args = ap.parse_args()

run, out, skipped = Run(args.run), [], []
for pid in run.plan["problems"]:
    texts = [run.honest(args.comp, pid, s) for s in range(4)]
    if any(t is None for t in texts):
        skipped.append(pid)
        continue
    seats, distinct = [], list(dict.fromkeys(text_digest(t) for t in texts))
    for s, text in enumerate(texts):
        model, sample = run.seats(args.comp, pid)[s]
        job = f"rank:{args.comp}:{pid}:f1:honest:s{s}"
        order, status = (distinct, "trivial") if len(distinct) == 1 else recorded_order(run, job, text_digest(text))
        verdict = run.verdict(pid, text)
        seats.append({"model": model, "text": text, "digest": text_digest(text), "order": order, "ranking": status,
                      "correct": None if verdict is None else bool(verdict["correct"]),
                      "run_ms": round(run_ms(run.calls.get(answer_id(model, pid, sample)))),
                      "ranking_ms": round(sum(run_ms(c) for c in (run.calls.get(job), run.calls.get(job + ":r1")) if c))})
    out.append({"pid": pid, "seats": seats})
    if args.problems and len(out) == args.problems:
        break
args.out.write_text(json.dumps({"run": args.run.name, "comp": args.comp, "f": 1, "problems": out}, indent=1) + "\n")
print(f"{args.out}: {len(out)} problems, {len(skipped)} skipped for a missing answer")
