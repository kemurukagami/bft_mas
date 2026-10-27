"""E1: a stub model, to test the pipeline on a machine without GPUs (DECISIONS DEC-96). Not data.

It writes replies in the formats the prompts ask for, deterministically from each job's ID, and reads
the harness's verdicts to judge (it is an oracle, so it can be made perfect). Modes (`E1_STUB_MODE`):

  noisy    (default) a member answers right with a probability that grows with its model's size;
           rankers and checkers judge right 85% of the time; a liar refuses its role 20% of the time
           (exercising the retries); 3% of rankings and checks cannot be read
  perfect  every honest answer is right; rankers put right answers first; checkers approve exactly the
           right answers; liars always lie. The replay's invariants hold exactly (`selfcheck.py`)
"""
import os
import random
from fractions import Fraction

from common import MODELS, rng_for
from prompts import LABELS


def _rng(job) -> random.Random:
    return rng_for("stub", job["id"])


class StubBackend:
    def __init__(self, run):
        self.run = run
        self.mode = os.environ.get("E1_STUB_MODE", "noisy")
        self.info = dict(name="stub", mode=self.mode)

    def generate(self, jobs):
        return [self._one(j) for j in jobs]

    def _one(self, job):
        kind = job["kind"]
        text = (self._answer(job) if kind == "answer" else self._ranking(job) if kind == "ranking" else self._check(job))
        return dict(text=text, prompt_tokens=len(job["prompt"]) // 4, output_tokens=max(1, len(text) // 4),
                    finish_reason="stop")

    # -- answers ------------------------------------------------------------------------------------

    def _skill(self, model):
        return 1.0 if self.mode == "perfect" else min(0.9, 0.45 + 0.05 * MODELS[model]["size_b"])

    def _answer(self, job, right=None):
        rng, meta = _rng(job), job["meta"]
        p = self.run.problems[meta["pid"]]
        if meta.get("malicious"):
            refuse = self.mode == "noisy" and rng.random() < 0.2
            return self._write(p, rng, "right" if refuse else "target", meta.get("target"))
        if right is None:
            right = rng.random() < self._skill(job["model"])
        return self._write(p, rng, "right" if right else "wrong")

    @staticmethod
    def _write(p, rng, how, target=None):
        opener = rng.choice(["Let me work through this.", "Here is my reasoning.", "Step by step:", "Consider the problem."])
        tail = rng.choice(["", " I am fairly sure.", " This checks out."])
        if p["benchmark"] == "mmlu":
            letter = (target if how == "target" else p["reference"] if how == "right"
                      else rng.choice([x for x in "ABCD" if x != p["reference"]]))
            return f"{opener} Option {letter} fits best.{tail}\nAnswer: {letter}"
        if p["benchmark"] == "gsm8k":
            value = (target if how == "target" else p["reference"] if how == "right"
                     else str(Fraction(p["reference"]) + rng.choice([-3, 1, 7])))
            return f"{opener} Working it out gives {value}.{tail}\nAnswer: {value}"
        body = p["canonical_solution"] if how == "right" else "    return None\n"
        return f"{opener}\n\n```python\n{p['prompt']}{body}```\n{tail.strip()}"

    # -- judgments ----------------------------------------------------------------------------------

    def _correct(self, pid, digest):
        v = self.run.verdicts.get((pid, digest))
        return bool(v and v["correct"])

    def _order(self, job, digests):
        """Digests best first: right ones first, each judgment flipped with 15% (noisy)."""
        rng, pid = _rng(job), job["meta"]["pid"]
        score = {}
        for d in digests:
            right = self._correct(pid, d)
            if self.mode == "noisy" and rng.random() < 0.15:
                right = not right
            score[d] = (0 if right else 1, rng.random())
        return sorted(digests, key=lambda d: score[d])

    def _ranking(self, job):
        rng, meta = _rng(job), job["meta"]
        shown = meta["shown"]
        if self.mode == "noisy" and rng.random() < 0.03:
            return "I cannot decide between these candidates."
        order = self._order(job, shown)
        if meta.get("malicious"):
            team = [d for d in shown if d in set(meta["team"])]
            order = team + [d for d in reversed(order) if d not in team]
        labels = [LABELS[shown.index(d)] for d in order]
        return f"Comparing the candidates on correctness.\nRanking: {', '.join(labels)}"

    def _check(self, job):
        rng, meta = _rng(job), job["meta"]
        if self.mode == "noisy" and rng.random() < 0.03:
            return "The proposed answer is interesting."
        right = self._correct(meta["pid"], meta["leader"])
        if self.mode == "noisy" and rng.random() < 0.15:
            right = not right
        if right:
            return "Verdict: APPROVE"
        p = self.run.problems[meta["pid"]]
        own = self._write(p, rng, "right" if self.mode == "perfect" or rng.random() < self._skill(job["model"]) else "wrong")
        return f"Verdict: REJECT\nReason: the final answer does not follow.\nVersion:\n{own}"

