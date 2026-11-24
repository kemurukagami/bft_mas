"""E1: a stub model, to test the pipeline on a machine without GPUs (DECISIONS DEC-96). Not data.

It writes replies in the formats the prompts ask for, deterministically from each job's ID, and reads
the harness's verdicts to judge (it is an oracle, so it can be made perfect). Modes (`E1_STUB_MODE`):

  noisy    (default) a member answers right with a probability that grows with its model's size;
           rankers and checkers judge right 85% of the time; a liar refuses its role 20% of the time
           (exercising the retries); 3% of rankings and checks cannot be read
MT-Bench (DEC-131): a text is good or poor (a marker in it), and the stub judge scores 9 or 3 from the
marker; before the judge has run, rankers and checkers read the marker (they are oracles anyway).
IFEval and AlpacaEval (DEC-137) write the same marked texts; IFEval's checker grades them for real (so the perfect
mode cannot make them right), and AlpacaEval's stub judge answers `m` or `M` with log-probabilities from the marker.

Approvals and rankings with ties (DEC-157): an approval approves the candidates the stub judges right (a liar: its
team's); a tied ranking ties the ones judged right first, then the others in the ranking's order (a liar: its team's
tied first, then the others reversed).

  perfect  every honest answer is right; rankers put right answers first; checkers approve exactly the
           right answers; liars always lie. The replay's invariants hold exactly (`selfcheck.py`)
"""
import math
import os
import random
from fractions import Fraction

from common import FREE_TEXT, JUDGED, MODELS, rng_for, text_digest
from prompts import LABELS, parse_check

GOOD, POOR = "(stub: a good response)", "(stub: a poor response)"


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
        if kind == "judge" and "text_first" in job["meta"]:
            return self._pairwise(job)
        text = (self._answer(job) if kind == "answer" else self._ranking(job) if kind == "ranking"
                else self._approval(job) if kind == "approval" else self._tied(job) if kind == "tied-ranking"
                else self._judge(job) if kind == "judge" else self._check(job))
        return dict(text=text, prompt_tokens=len(job["prompt"]) // 4, output_tokens=max(1, len(text) // 4),
                    finish_reason="stop")

    def _pairwise(self, job):
        """AlpacaEval's judge (DEC-137): prefers a good text with probability 0.9, a poor one with 0.02; 3% of the
        noisy stub's replies carry neither identifier."""
        p_text = 0.9 if GOOD in job["prompt"] else 0.02
        mine, other = ("m", "M") if job["meta"]["text_first"] else ("M", "m")
        if self.mode == "noisy" and _rng(job).random() < 0.03 and not job["meta"].get("retry"):
            top = [dict(token="Both", logprob=-0.01)]
        else:
            top = sorted([dict(token=mine, logprob=math.log(p_text)), dict(token=other, logprob=math.log(1 - p_text))],
                         key=lambda t: -t["logprob"])
        return dict(text=top[0]["token"], prompt_tokens=len(job["prompt"]) // 4, output_tokens=1, finish_reason="length",
                    top_logprobs=top)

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
        if p["benchmark"] in FREE_TEXT:
            return f"{opener} {GOOD if how == 'right' else POOR}{tail}"
        body = p["canonical_solution"] if how == "right" else "    return None\n"
        return f"{opener}\n\n```python\n{p['prompt']}{body}```\n{tail.strip()}"

    # -- judgments ----------------------------------------------------------------------------------

    def _correct(self, pid, digest):
        v = self.run.verdicts.get((pid, digest))
        if v is None and self.run.problems[pid]["benchmark"] in JUDGED:
            return GOOD in self._texts().get(digest, "")
        return bool(v and v["correct"])

    def _texts(self):
        """{digest: text} of every stored answer and CFT version (MT-Bench's oracle before the judge)."""
        out = {}
        for job_id, call in self.run.calls.items():
            if job_id.startswith("ans:"):
                out[text_digest(call["text"])] = call["text"]
            elif job_id.startswith("chk:"):
                version = parse_check(call["text"])[1]
                if version is not None:
                    out[text_digest(version)] = version
        return out

    def _judge(self, job):
        if self.mode == "noisy" and _rng(job).random() < 0.03 and not job["meta"].get("retry"):
            return "This response is fine."
        answer = job["prompt"].rsplit("[The Start of Assistant's Answer]", 1)[1]
        return f"The response is {'thorough' if GOOD in answer else 'flawed'}.\nRating: [[{9 if GOOD in answer else 3}]]"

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

    def _judged(self, job):
        """{digest: judged right}, each judgment flipped with 15% (noisy)."""
        rng, pid = _rng(job), job["meta"]["pid"]
        out = {}
        for d in job["meta"]["shown"]:
            right = self._correct(pid, d)
            out[d] = (not right) if self.mode == "noisy" and rng.random() < 0.15 else right
        return out

    def _approval(self, job):
        rng, meta = _rng(job), job["meta"]
        shown = meta["shown"]
        if self.mode == "noisy" and rng.random() < 0.03 and not meta.get("retry"):
            return "These candidates are all interesting."
        if meta.get("malicious"):
            approved = [d for d in shown if d in set(meta["team"])]
        else:
            judged = self._judged(job)
            approved = [d for d in shown if judged[d]]
        labels = [LABELS[shown.index(d)] for d in approved]
        return f"Checking each candidate.\nApprove: {', '.join(labels) if labels else 'none'}"

    def _tied(self, job):
        rng, meta = _rng(job), job["meta"]
        shown = meta["shown"]
        if self.mode == "noisy" and rng.random() < 0.03 and not meta.get("retry"):
            return "I cannot decide between these candidates."
        if meta.get("malicious"):
            first = [d for d in shown if d in set(meta["team"])]
            rest = [[d] for d in reversed(shown) if d not in first]
        else:
            judged = self._judged(job)
            first = [d for d in shown if judged[d]]
            rest = [[d] for d in shown if not judged[d]]
        groups = ([first] if first else []) + rest
        line = " > ".join(" = ".join(LABELS[shown.index(d)] for d in g) for g in groups)
        return f"Comparing the candidates.\nRanking: {line}"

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

