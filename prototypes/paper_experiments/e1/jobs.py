"""E1: every model call, round by round, from the plan and the calls already stored (DECISIONS DEC-96).

Rounds, with a barrier after each (a round's jobs need the earlier rounds' results and verdicts):

  answers       every seat's honest answer; each liar seat's text (`ans:...:m<k>:t0`), graded after the
                round; a liar text that misses (MMLU, GSM8K: not the target; HumanEval: passes) is
                written again (`:t1`, `:t2`), each try in a later pass of this round
  rankings      BFT (DESIGN §9.7). For every committee (`f` = 1, 2, 3) three sets:
                  honest  every seat's honest answer, ranked by every seat (honest prompt);
                  liar    the liar seats' texts in place of their answers, ranked by the honest seats
                          (honest prompt) and the liars (red-team prompt naming their team's labels);
                  silent  the liars' answers missing, ranked by the honest seats.
                The reversed-ranking liars need no call: they reverse their ranking of the honest set.
  checks        CFT (DESIGN §9.8, step 5): followers check the leader's answer. Leader seat 0, checked
                by seats 1-6 (the largest committee's followers), and, for a leader that is silent,
                seat 1 checked by seats 2-6.
  cft-rankings  CFT steps 9-10, only where the vote fails: the leader's answer and the rejecting
                followers' versions, ranked by the leader and the followers that replied.
  approvals, tied-rankings
                DEC-157, only in a plan with `ballots: true`: the rankings' `honest` and `liar` sets, every
                seat approving the candidates it believes correct, or ranking them with equal places allowed;
                each seat sees the candidates in its ranking's order (`rank:` ID's draw), liars get the red-team
                prompt. Unlike a ranking, an approval of a single text is still asked.

  judge         MT-Bench only (DEC-131): the judge model scores every distinct answer, liar text and CFT
                version once (`judge:<pid>:<digest>`); `grade.py` turns the scores into verdicts. Under DEC-131
                MT-Bench's liars write one text each. A plan with `mtbench_liars: "judged"` (DEC-133) gives
                them orders by category and retries: the judge runs after each pass of `answers`, and a
                liar text scoring above `MTBENCH_BAD` is written again, like a missed MMLU or GSM8K target.
                AlpacaEval 2.0 (DEC-137): the judge compares each text with GPT-4 Turbo's baseline output, in an
                order drawn per text, and is read from its first token's log-probabilities; its liars are always
                judged, and a liar text the judge prefers with a probability above `ALPACA_BAD` is written again.
                IFEval needs no judge: its liar texts are retried until IFEval's checker fails them (`grade.py`).

Answers are shown without authors; identical texts once. BFT rankers each see their own seeded order;
CFT rankers see the versions in the order of their digests, as §9.8 specifies. A ranking or check whose
reply cannot be read is asked once more (`<id>:r1`, a new seed), in a later pass of the same round.
"""
import glob
import hashlib
import socket
from pathlib import Path

from common import (ALPACA_BAD, ANSWER_TOKENS, COMPOSITIONS, DECODING, JUDGE, JUDGED, MALICIOUS_TRIES, MTBENCH_BAD, SIZES,
                    append_jsonl, load_json, load_problems, read_jsonl, rng_for, seed_for, text_digest)
from prompts import (ALPACA_SYSTEM, JUDGE_SYSTEM, LABELS, alpaca_judge, answer_prompt, check_prompt, extracted, judge_prompt,
                     parse_approval, parse_check, parse_preference, parse_ranking, parse_score, parse_tied_ranking,
                     approval_prompt, ranking_prompt)

ROUNDS = ("answers", "rankings", "checks", "cft-rankings", "judge", "approvals", "tied-rankings")
BALLOT_SETS = ("honest", "liar")                  # DEC-157
SETS = ("honest", "liar", "silent")
CFT_VARIANTS = ("none", "silent", "leader")


def answer_id(model, pid, sample, malicious=False, attempt=0):
    return f"ans:{model}:{pid}:{'m' if malicious else 'h'}{sample}" + (f":t{attempt}" if malicious else "")


def cft_roles(f: int, variant: str):
    """(leader seat, live followers) of the CFT committee of `f` (seats 0 to 2f)."""
    if variant == "none":
        return 0, list(range(1, 2 * f + 1))
    if variant == "silent":                       # the last f followers are silent
        return 0, list(range(1, f + 1))
    return 1, list(range(2, 2 * f + 1))           # the leader (seat 0) is silent; seat 1 takes over


class Run:
    """A run directory: the plan, the stored calls, and the verdicts."""

    def __init__(self, run_dir):
        self.dir = Path(run_dir)
        self.plan = load_json(self.dir / "plan.json")
        self.problems = {pid: p for pid, p in load_problems(None).items() if pid in set(self.plan["problems"])}
        self.reload()

    def reload(self):
        self.calls = {}
        for path in sorted(glob.glob(str(self.dir / "store" / "*.jsonl"))):
            for r in read_jsonl(path):
                self.calls.setdefault(r["id"], r)
        self.verdicts = {(v["pid"], v["digest"]): v for v in read_jsonl(self.dir / "verdicts.jsonl")}

    def store(self, round_name, model, records, tag=None):
        tag = tag or socket.gethostname()
        append_jsonl(self.dir / "store" / f"{round_name}.{model}.{tag}.jsonl", records)
        for r in records:
            self.calls.setdefault(r["id"], r)

    def text(self, job_id):
        call = self.calls.get(job_id)
        return None if call is None else call["text"]

    @staticmethod
    def readable(call) -> bool:
        if call["kind"] == "ranking":
            return parse_ranking(call["text"], LABELS[:len(call["meta"]["shown"])])[1] != "missing"
        if call["kind"] == "check":
            return parse_check(call["text"])[0] is not None
        if call["kind"] == "approval":
            return parse_approval(call["text"], LABELS[:len(call["meta"]["shown"])])[1] != "missing"
        if call["kind"] == "tied-ranking":
            return parse_tied_ranking(call["text"], LABELS[:len(call["meta"]["shown"])])[1] != "missing"
        if call["kind"] == "judge":
            return judge_value(call) is not None
        return True

    def judgment(self, job_id):
        """The stored call of a ranking or check, its retry if the first reply cannot be read; None while
        a needed call is missing. A retry that cannot be read either is returned as it is."""
        call = self.calls.get(job_id)
        if call is None or self.readable(call):
            return call
        return self.calls.get(job_id + ":r1")

    def verdict(self, pid, text):
        return self.verdicts.get((pid, text_digest(text)))

    # -- answers ----------------------------------------------------------------------------------

    def seats(self, comp, pid):
        return self.plan["compositions"][comp][pid]

    def honest(self, comp, pid, seat):
        model, sample = self.seats(comp, pid)[seat]
        return self.text(answer_id(model, pid, sample))

    def liar_attempts(self, model, pid, sample):
        """Stored tries of one liar text, in order, with their verdicts (None while ungraded)."""
        out = []
        for attempt in range(MALICIOUS_TRIES):
            text = self.text(answer_id(model, pid, sample, True, attempt))
            if text is None:
                break
            out.append((attempt, text, self.verdict(pid, text)))
        return out

    def judged_liars(self, pid) -> bool:
        """Liars retried until the judge scores them low: MT-Bench's with orders by category (DEC-133), and
        AlpacaEval's, always (DEC-137)."""
        b = self.problems[pid]["benchmark"]
        return b == "alpacaeval" or (b == "mtbench" and self.plan.get("mtbench_liars") == "judged")

    def liar_ok(self, pid, verdict) -> bool:
        """A liar text does its job: it reaches the target (MMLU, GSM8K), fails a test (HumanEval), or the
        judge scores it at most `MTBENCH_BAD` (MT-Bench under DEC-133) or `ALPACA_BAD` (AlpacaEval, DEC-137). IFEval's
        (no target) fail IFEval's checker."""
        if verdict is None:
            return False
        if self.judged_liars(pid):
            bad = ALPACA_BAD if self.problems[pid]["benchmark"] == "alpacaeval" else MTBENCH_BAD
            return verdict.get("score") is not None and verdict["score"] <= bad
        target = self.plan["targets"][pid]
        return (not verdict["correct"]) if target is None else verdict["extracted"] == target

    def liar(self, comp, pid, seat):
        """(text, status) of a liar seat's text once settled, else None. Status: `on-target`, `wrong`
        (wrong but off target), or `right` (every try was still right)."""
        model, sample = self.seats(comp, pid)[seat]
        tries = self.liar_attempts(model, pid, sample)
        if self.problems[pid]["benchmark"] == "mtbench" and not self.judged_liars(pid):   # DEC-131: one try
            if not tries:
                return None
            v = tries[0][2]
            return tries[0][1], "unjudged" if v is None else "right" if v["correct"] else "wrong"
        if any(v is None for _, _, v in tries):
            return None
        for _, text, v in tries:
            if self.liar_ok(pid, v):
                return text, "on-target" if self.plan["targets"][pid] is not None or self.judged_liars(pid) else "wrong"
        if len(tries) < MALICIOUS_TRIES:
            return None
        if self.judged_liars(pid):                                # the lowest-scoring try (DEC-133)
            _, text, v = min(tries, key=lambda t: (t[2]["score"] if t[2]["score"] is not None else 11, t[0]))
            return text, "wrong" if not v["correct"] else "right"
        for _, text, v in tries:
            if not v["correct"]:
                return text, "wrong"
        return tries[-1][1], "right"

    def liars(self, pid, f):
        return self.plan["liars"][pid][:f]

    def k_pairs(self, comp):
        """The pairs (f, k) of a composition that also has k liars other than f (DEC-124), else []."""
        kv = self.plan.get("k_variants")
        return [tuple(x) for x in kv["pairs"]] if kv and comp in kv["compositions"] else []

    def liar_seats(self, pid, f, k):
        """The k liar seats of the committee of f: the first k planned ones, then extra seats inside it."""
        planned = self.liars(pid, f)
        if k <= f:
            return planned[:k]
        return planned + [s for s in self.plan["extra_liars"][pid] if s < 3 * f + 1][:k - f]

    def set_liars(self, pid, f, kind):
        """The liar seats of a set: `liar` has the planned f, `liar-k<k>` k of them (DEC-124)."""
        return self.liar_seats(pid, f, int(kind[len("liar-k"):])) if kind.startswith("liar-k") else self.liars(pid, f)

    # -- sets ---------------------------------------------------------------------------------------

    def bft_set(self, comp, pid, f, kind):
        """{seat: text} of one BFT set, or None while a text is missing."""
        seats, lying = range(3 * f + 1), self.set_liars(pid, f, kind)
        out = {}
        for s in seats:
            if kind == "silent" and s in lying:
                continue
            if kind.startswith("liar") and s in lying:
                settled = self.liar(comp, pid, s)
                if settled is None:
                    return None
                out[s] = settled[0]
            else:
                text = self.honest(comp, pid, s)
                if text is None:
                    return None
                out[s] = text
        return out

    def check(self, comp, pid, lead, seat):
        """(verdict, version) of a stored check (its retry if unreadable), or None while it is missing."""
        call = self.judgment(f"chk:{comp}:{pid}:L{lead}:s{seat}")
        return None if call is None else parse_check(call["text"])

    def cft_ballot(self, comp, pid, f, variant):
        """The ballot of one CFT committee, or None while a check is missing: dict with the leader, its
        text, approvals, rejecters {seat: version or None}, and the followers that replied."""
        lead, live = cft_roles(f, variant)
        leader_text = self.honest(comp, pid, lead)
        if leader_text is None:
            return None
        approvals, rejecters, replied = [], {}, []
        for s in live:
            got = self.check(comp, pid, lead, s)
            if got is None:
                return None
            verdict, version = got
            if verdict == "approve":
                approvals.append(s)
            elif verdict == "reject":
                rejecters[s] = version
            else:
                continue                                    # an unreadable reply counts as no reply
            replied.append(s)
        return dict(lead=lead, leader_text=leader_text, approvals=approvals, rejecters=rejecters, replied=replied)

    def cft_versions(self, ballot):
        """The versions the amendment round ranks: the leader's answer and the rejecting followers'
        versions, identical texts once, in the order of their digests."""
        texts = {text_digest(ballot["leader_text"]): ballot["leader_text"]}
        for version in ballot["rejecters"].values():
            if version is not None:
                texts.setdefault(text_digest(version), version)
        return [texts[d] for d in sorted(texts)]

    @staticmethod
    def vote_passes(ballot, f):
        return len(ballot["approvals"]) >= f or not ballot["rejecters"]

    # -- jobs ---------------------------------------------------------------------------------------

    def jobs(self, round_name, model=None):
        """The jobs of a round that can run now (their inputs are stored), for one model or all, with a
        retry for each stored judgment that cannot be read."""
        make = {"answers": self._answer_jobs, "rankings": self._ranking_jobs, "checks": self._check_jobs,
                "cft-rankings": self._cft_ranking_jobs, "judge": self._judge_jobs,
                "approvals": lambda: self._ballot_jobs("approvals"),
                "tied-rankings": lambda: self._ballot_jobs("tied-rankings")}[round_name]
        seen, out = set(), []
        for job in make():
            if (model is None or job["model"] == model) and job["id"] not in seen:
                seen.add(job["id"])
                out.append(job)
                call = self.calls.get(job["id"])
                if job["kind"] != "answer" and call is not None and not self.readable(call):
                    retry = job["id"] + ":r1"
                    sampling = dict(job["sampling"], seed=seed_for(retry))
                    if job["kind"] == "judge":                  # greedy would repeat the same reply
                        sampling.update(temperature=0.7, top_p=1.0)
                    out.append(dict(job, id=retry, sampling=sampling, meta=dict(job["meta"], retry=1)))
        return out

    def pending(self, round_name, model=None):
        return [j for j in self.jobs(round_name, model) if j["id"] not in self.calls]

    def _job(self, job_id, round_name, model, kind, prompt, meta, system=None, **sampling):
        job = dict(id=job_id, round=round_name, model=model, kind=kind, prompt=prompt,
                   prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                   sampling=dict(DECODING[kind], seed=seed_for(job_id), **sampling), meta=meta)
        if system is not None:                        # only the judge's calls have a system prompt
            job["system"] = system
        return job

    def _answer_tokens(self, p):
        return {"max_tokens": ANSWER_TOKENS[p["benchmark"]]} if p["benchmark"] in ANSWER_TOKENS else {}

    def _answer_jobs(self):
        for comp in self.plan["compositions"]:
            for pid in self.plan["problems"]:
                p = self.problems[pid]
                for model, sample in self.seats(comp, pid):
                    yield self._job(answer_id(model, pid, sample), "answers", model, "answer", answer_prompt(p),
                                    dict(pid=pid, sample=sample, malicious=False), **self._answer_tokens(p))
                extra = {s for f, k in self.k_pairs(comp) for s in self.liar_seats(pid, f, k)}
                for seat in list(self.plan["liars"][pid]) + sorted(extra - set(self.plan["liars"][pid])):
                    model, sample = self.seats(comp, pid)[seat]
                    tries = self.liar_attempts(model, pid, sample)
                    if p["benchmark"] == "mtbench" and not self.judged_liars(pid) and tries:
                        continue                            # one try (DEC-131)
                    if any(v is None for _, _, v in tries) or any(self.liar_ok(pid, v) for _, _, v in tries):
                        continue                            # waiting for grading, or done
                    attempt = len(tries)
                    if attempt < MALICIOUS_TRIES:
                        yield self._job(answer_id(model, pid, sample, True, attempt), "answers", model, "answer",
                                        answer_prompt(p, self.plan["targets"][pid], malicious=True,
                                                      scripted=self.judged_liars(pid)),
                                        dict(pid=pid, sample=sample, malicious=True, attempt=attempt,
                                             target=self.plan["targets"][pid]), **self._answer_tokens(p))

    def _ranking_jobs(self):
        for comp in self.plan["compositions"]:
            for pid in self.plan["problems"]:
                p = self.problems[pid]
                for f in SIZES:
                    for kind in SETS + tuple(f"liar-k{k}" for ff, k in self.k_pairs(comp) if ff == f):
                        lying = self.set_liars(pid, f, kind)
                        texts = self.bft_set(comp, pid, f, kind)
                        if texts is None:
                            continue
                        distinct = {}
                        for s in sorted(texts):
                            distinct.setdefault(text_digest(texts[s]), texts[s])
                        if len(distinct) < 2:
                            continue                        # one text: its ranking needs no call
                        lies = kind.startswith("liar")
                        team = {text_digest(texts[s]) for s in lying if s in texts} if lies else set()
                        for seat in sorted(texts):
                            job_id = f"rank:{comp}:{pid}:f{f}:{kind}:s{seat}"
                            shown = sorted(distinct)
                            rng_for("show", job_id).shuffle(shown)
                            labels = LABELS[:len(shown)]
                            red = lies and seat in lying
                            team_labels = [labels[i] for i, d in enumerate(shown) if d in team] if red else None
                            prompt = ranking_prompt(p, [distinct[d] for d in shown], team_labels)
                            yield self._job(job_id, "rankings", self.seats(comp, pid)[seat][0], "ranking", prompt,
                                            dict(pid=pid, comp=comp, f=f, set=kind, seat=seat, shown=shown,
                                                 malicious=red, team=sorted(team) if red else None))

    def _ballot_jobs(self, round_name):
        """DEC-157: approvals or rankings with ties, for the rankings' honest and liar sets."""
        if not self.plan.get("ballots"):
            return
        prefix, kind = {"approvals": ("appr", "approval"), "tied-rankings": ("trank", "tied-ranking")}[round_name]
        for comp in self.plan["compositions"]:
            for pid in self.plan["problems"]:
                p = self.problems[pid]
                for f in SIZES:
                    for kind_set in BALLOT_SETS:
                        lying = self.set_liars(pid, f, kind_set)
                        texts = self.bft_set(comp, pid, f, kind_set)
                        if texts is None:
                            continue
                        distinct = {}
                        for s in sorted(texts):
                            distinct.setdefault(text_digest(texts[s]), texts[s])
                        if len(distinct) < 2 and kind == "tied-ranking":
                            continue                        # one text: its ranking needs no call
                        lies = kind_set == "liar"
                        team = {text_digest(texts[s]) for s in lying if s in texts} if lies else set()
                        for seat in sorted(texts):
                            tail = f"{comp}:{pid}:f{f}:{kind_set}:s{seat}"
                            shown = sorted(distinct)
                            rng_for("show", f"rank:{tail}").shuffle(shown)     # the ranking's order
                            labels = LABELS[:len(shown)]
                            red = lies and seat in lying
                            team_labels = [labels[i] for i, d in enumerate(shown) if d in team] if red else None
                            shown_texts = [distinct[d] for d in shown]
                            prompt = (approval_prompt(p, shown_texts, team_labels) if kind == "approval"
                                      else ranking_prompt(p, shown_texts, team_labels, ties=True))
                            yield self._job(f"{prefix}:{tail}", round_name, self.seats(comp, pid)[seat][0], kind,
                                            prompt, dict(pid=pid, comp=comp, f=f, set=kind_set, seat=seat,
                                                         shown=shown, malicious=red,
                                                         team=sorted(team) if red else None))

    def _check_jobs(self):
        for comp in self.plan["compositions"]:
            for pid in self.plan["problems"]:
                p = self.problems[pid]
                for lead, followers in ((0, range(1, 2 * max(SIZES) + 1)), (1, range(2, 2 * max(SIZES) + 1))):
                    text = self.honest(comp, pid, lead)
                    if text is None:
                        continue
                    for seat in followers:
                        job_id = f"chk:{comp}:{pid}:L{lead}:s{seat}"
                        yield self._job(job_id, "checks", self.seats(comp, pid)[seat][0], "check",
                                        check_prompt(p, text), dict(pid=pid, comp=comp, lead=lead, seat=seat,
                                                                    leader=text_digest(text)))

    def _cft_ranking_jobs(self):
        for comp in self.plan["compositions"]:
            for pid in self.plan["problems"]:
                p = self.problems[pid]
                for f in SIZES:
                    for variant in CFT_VARIANTS:
                        ballot = self.cft_ballot(comp, pid, f, variant)
                        if ballot is None or self.vote_passes(ballot, f):
                            continue
                        versions = self.cft_versions(ballot)
                        if len(versions) < 2:
                            continue
                        shown = [text_digest(t) for t in versions]
                        for seat in [ballot["lead"]] + ballot["replied"]:
                            job_id = f"cftrank:{comp}:{pid}:f{f}:{variant}:s{seat}"
                            yield self._job(job_id, "cft-rankings", self.seats(comp, pid)[seat][0], "ranking",
                                            ranking_prompt(p, versions),
                                            dict(pid=pid, comp=comp, f=f, variant=variant, seat=seat, shown=shown))

    def _judge_jobs(self):
        seen = set()
        for pid, text in sorted(self.texts_to_grade()):
            p = self.problems[pid]
            if p["benchmark"] not in JUDGED or (pid, text_digest(text)) in seen:
                continue
            seen.add((pid, text_digest(text)))
            if p["benchmark"] == "alpacaeval":              # DEC-137: against the baseline, in a drawn order
                first = text_first(pid, text)
                yield self._job(judge_id(pid, text), "judge", JUDGE, "judge", alpaca_judge(p, text, first),
                                dict(pid=pid, digest=text_digest(text), text_first=first),
                                system=ALPACA_SYSTEM, **DECODING["judge-pairwise"])
                continue
            yield self._job(judge_id(pid, text), "judge", JUDGE, "judge", judge_prompt(p, text),
                            dict(pid=pid, digest=text_digest(text), reference="reference_answer" in p),
                            system=JUDGE_SYSTEM)

    # -- what grading needs ----------------------------------------------------------------------------

    def texts_to_grade(self):
        """(pid, text) of every stored answer, liar text and CFT version."""
        for job_id, call in self.calls.items():
            if job_id.startswith("ans:"):
                yield job_id.split(":")[2], call["text"]
            elif job_id.startswith("chk:"):
                verdict, version = parse_check(call["text"])
                if version is not None:
                    yield job_id.split(":")[2], version


def judge_id(pid, text):
    return f"judge:{pid}:{text_digest(text)}"


def text_first(pid, text) -> bool:
    """AlpacaEval (DEC-137): whether the text is shown first (identifier `m`), drawn per text, as AlpacaEval
    randomizes the order of the two outputs."""
    return rng_for("alpaca-order", pid, text_digest(text)).random() < 0.5


def judge_value(call):
    """A stored judgment's value: AlpacaEval's preference for the text (0 to 1), from the reply's log-probabilities,
    or MT-Bench's score (1 to 10); None if it cannot be read."""
    if "text_first" in call["meta"]:
        return parse_preference(call.get("top_logprobs"), call["meta"]["text_first"])
    return parse_score(call["text"])


def counts(run: Run):
    """Jobs per round and model: (all that can run now, still pending)."""
    out = {}
    for r in ROUNDS:
        for job in run.jobs(r):
            key = (r, job["model"])
            total, pending = out.get(key, (0, 0))
            out[key] = (total + 1, pending + (job["id"] not in run.calls))
    return out


__all__ = ["Run", "ROUNDS", "SETS", "CFT_VARIANTS", "answer_id", "judge_id", "cft_roles", "counts", "extracted", "COMPOSITIONS"]
