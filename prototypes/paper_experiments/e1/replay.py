"""E1: replay the recorded calls through the protocols, on the CPU in simulated time (DECISIONS DEC-96).

  python replay.py --run DIR [--workers 16]       (runs in the bft-mas environment: it imports bft_mas)

Writes `RUN/bft.csv`, `RUN/cft.csv` and `RUN/base.csv`, one row per composition, problem, committee size
and variant.

**BFT** (DESIGN §9.7): the package's own `rank_pbft.Member`, one per seat of the committee (seats 0 to
3f), on a small event-driven network where every message takes `LINK_MS`. A member's output is its
recorded text (as `{"text": ...}`, which `exact-output-v1` accepts) and arrives when its run would end;
its ranking is the recorded one, handed to `Member.on_ranked`, when its ranking run would end. Run
times come from each call's token counts through the published Llama-3.1-8B-on-H100 profile. The
time limits let every honest output arrive. Behaviors of the liar seats:

  none             no liars: every seat honest, the honest set's rankings
  target           shared target: the liars' texts, their red-team rankings of the liar set
  target-scripted  the liars' texts, ranked by the simulator's scripted `favor`: the liars' texts
                   first, the rest in the reverse of an honest member's order (no model call)
  silent           no response: the liars send nothing; the others rank the outputs they hold
  reversed         honest outputs, and the reverse of the liar's own ranking of the honest set

Primary: `honest` (the first honest seat) or `liar` (the first liar seat). A liar primary of `target`
and `target-scripted` leaves out the `f` honest rankings that help the liars most, judged by the rule
on the recorded rankings (`omit`); a silent one is replaced by a view change.

**CFT** (DESIGN §9.8, not implemented in the simulator): its decision rule on the recorded checks and
rankings, without timing. The leader's answer stands if `f` followers approve, or if none rejects;
otherwise the leader and the followers that replied rank the leader's answer and the rejecters'
versions, and the lowest sum of places wins (ties: more authors, then the smaller digest). Variants:
`none`, `silent` (the last `f` followers send nothing), `leader` (the leader is silent; seat 1 leads).

**Baselines** (`base.csv`): each member alone; the identical-output quorum (BFT `2f + 1` of `3f + 1`
texts, CFT `f + 1` of `2f + 1`); and, as references, a quorum and a plurality on the extracted
answer (MMLU, GSM8K), each without and with the liars' texts.
"""
import argparse
import csv
import heapq
import itertools
from collections import Counter
from multiprocessing import Pool

from common import DEFAULT_RUN, LINK_MS, PROFILE, REPO, SIZES, canonical_bytes, digest, text_digest
from jobs import CFT_VARIANTS, Run, answer_id, cft_roles
from prompts import LABELS, parse_ranking

from bft_mas.interfaces.catalog import load_catalog
from bft_mas.simulation.rank_pbft import Context, Keys, Member, ReplyCollector, primaries, upper_median
from bft_mas.simulation.records import Byzantine
from bft_mas.workloads import RESULT_POLICIES, canonical_bytes as pkg_canonical, digest as pkg_digest

POLICY = RESULT_POLICIES["exact-output-v1"]
BEHAVIORS = (("none", "honest"), ("target", "honest"), ("target", "liar"), ("target-scripted", "honest"),
             ("target-scripted", "liar"), ("silent", "honest"), ("silent", "liar"), ("reversed", "honest"))
K_BEHAVIORS = (("target", "honest"), ("target", "liar"), ("target-scripted", "honest"), ("target-scripted", "liar"))
SET_OF = {"none": "honest", "reversed": "honest", "target": "liar", "target-scripted": "liar", "silent": "silent"}
US = 1000

_profile = None


def profile():
    global _profile
    if _profile is None:
        catalog = load_catalog(REPO / "examples" / "catalogs" / "published_nodes.json")
        _profile = next(n.profile for n in catalog.nodes if n.profile.name == PROFILE)
    return _profile


def run_ms(call) -> float:
    """A call's time on the published profile, from its token counts (missing call: one second)."""
    if call is None:
        return 1000.0
    p = profile()
    return p.ttft_ms + p.prefill_ms_per_1k_tokens * call["prompt_tokens"] / 1000 + p.tpot_ms * call["output_tokens"]


def recorded_order(run: Run, job_id: str, own=None):
    """(digests best first, status) of a stored ranking, or its retry if the first cannot be read.
    Status: `full`, `partial` (labels left out are placed last by the rules), `default` (neither reply
    could be read: the member ranks its own answer first, then the others in the order it was shown,
    so that an honest node always sends a ranking), or `absent` (never made)."""
    call = run.judgment(job_id)
    if call is None:
        return [], "absent"
    shown = call["meta"]["shown"]
    labels, status = parse_ranking(call["text"], LABELS[:len(shown)])
    if status == "missing":
        return ([own] if own in shown else []) + [d for d in shown if d != own], "default"
    return [shown[LABELS.index(x)] for x in labels], status


# -- the rule, offline (to choose what a liar primary leaves out) ---------------------------------------

def offline_winner(orders, f):
    """The winner and scores of the upper-median rule on plain orders of digests (no signatures; ties
    by digest instead of the bundle's hash)."""
    listed = Counter(d for o in orders for d in dict.fromkeys(o))
    candidates = sorted(d for d, k in listed.items() if k >= f + 1)
    restricted = [[d for d in dict.fromkeys(o) if d in candidates] for o in orders]
    scores = {d: upper_median([r.index(d) + 1 if d in r else len(r) + 1 for r in restricted]) for d in candidates}
    best = min(candidates, key=lambda d: (scores[d], d), default=None)
    return best, scores


def choose_omit(orders: dict, honest_seats, f, liar_digests):
    """The f honest rankers a liar primary leaves out: those whose removal lets a liar text win, or
    brings the best liar text closest to winning."""
    best_key, best = None, ()
    for omit in itertools.combinations(sorted(s for s in honest_seats if orders.get(s)), f):
        kept = [o for s, o in orders.items() if s not in omit and o]
        winner, scores = offline_winner(kept, f)
        liar_scores = [scores[d] for d in liar_digests if d in scores]
        gap = min(liar_scores) - scores[winner] if liar_scores and winner else 99
        key = (0 if winner in liar_digests else 1, gap, omit)
        if best_key is None or key < best_key:
            best_key, best = key, omit
    return best


# -- one BFT committee ------------------------------------------------------------------------------

class Net:
    def __init__(self, f, texts, orders, alive, primary, behaviors, run_us, rank_us):
        self.ids = {s: f"s{s}" for s in range(3 * f + 1)}
        members = tuple(sorted(self.ids.values()))
        self.ctx = Context("e1", "replay", members, primaries(members, self.ids[primary]), f, POLICY)
        self.keys = Keys("e1-replay", members)
        wait = max(run_us[s] for s in alive) + 4 * LINK_MS * US + 1_000_000
        rank_wait = max(rank_us.values()) + 4 * LINK_MS * US + 1_000_000
        timing = {"output_wait": wait, "ranking_wait": rank_wait, "view_timeout": wait + rank_wait + 5_000_000}

        def judge(*_):
            raise AssertionError("the replay supplies every ranking")
        self.members = {s: Member(self.ctx, self.ids[s], self.keys, timing, judge, behaviors.get(s)) for s in alive}
        self.orders, self.rank_us = orders, rank_us
        self.client = ReplyCollector(self.ctx, self.keys)
        self.queue, self.seq, self.accepted_at, self.result = [], 0, None, None
        self.seat = {v: k for k, v in self.ids.items()}
        for s in alive:
            self._push(0, s, "start", None)
            self._push(run_us[s], s, "output", canonical_bytes({"text": texts[s]}).decode())

    def _push(self, at, seat, kind, data):
        self.seq += 1
        heapq.heappush(self.queue, (at, self.seq, seat, kind, data))

    def _act(self, now, seat, actions):
        for a in actions:
            if a[0] == "send" and self.seat[a[1]] in self.members:
                self._push(now + LINK_MS * US, self.seat[a[1]], "message", (self.ids[seat], a[2], a[3]))
            elif a[0] == "reply":
                self._push(now + LINK_MS * US, "client", "reply", (self.ids[seat], a[1]))
            elif a[0] == "timer":
                self._push(a[2], seat, "timer", a[1])
            elif a[0] == "rank" and self.orders.get(seat) is not None:
                self._push(now + self.rank_us[seat], seat, "ranked", None)

    def run(self, until_us=600_000_000):
        while self.queue:
            now, _, seat, kind, data = heapq.heappop(self.queue)
            if now > until_us:
                break
            if seat == "client":
                self.client.receive(now, data[0], data[1])
                ok, result = self.client.accepted()
                if ok and self.accepted_at is None:
                    self.accepted_at, self.result = now, result
                    break
                continue
            m = self.members[seat]
            if kind == "start":
                actions = m.on_start(now)
            elif kind == "output":
                actions = m.on_output(now, data)
            elif kind == "ranked":
                actions = m.on_ranked(now, self.orders[seat])
            elif kind == "timer":
                actions = m.on_timer(now, data)
            else:
                actions = m.on_message(now, *data)
            self._act(now, seat, actions)
        views = max((m.view for m in self.members.values()), default=0)
        return self.result, self.accepted_at, views


def liar_call(run: Run, comp, pid, seat, text):
    """The stored call that wrote a liar seat's chosen text."""
    model, sample = run.seats(comp, pid)[seat]
    for attempt, t, _ in run.liar_attempts(model, pid, sample):
        if t == text:
            return run.calls.get(answer_id(model, pid, sample, True, attempt))
    return None


def bft_case(run: Run, comp: str, pid: str, f: int, behavior: str, who: str, lying, kind: str):
    """The row of one BFT committee of `f`: `lying` are the liar seats, `kind` the set its members rank; None
    while a text is missing."""
    p, target = run.problems[pid], run.plan["targets"][pid]
    honest_texts = {s: run.honest(comp, pid, s) for s in range(3 * f + 1)}
    liar_texts = {s: (run.liar(comp, pid, s) or (None, None)) for s in lying}
    if any(t is None for t in honest_texts.values()) or any(t is None for t, _ in liar_texts.values()):
        return None
    model_of = {s: run.seats(comp, pid)[s] for s in range(3 * f + 1)}
    answer_calls = {s: run.calls.get(answer_id(m, pid, k)) for s, (m, k) in model_of.items()}
    texts = dict(honest_texts)
    if behavior in ("target", "target-scripted"):
        texts.update({s: liar_texts[s][0] for s in lying})
    alive = [s for s in texts if not (behavior == "silent" and s in lying)]
    if behavior == "none":
        alive, primary = list(texts), 0
    else:
        primary = lying[0] if who == "liar" else min(s for s in texts if s not in lying)
    orders, statuses, rank_us = {}, Counter(), {}
    distinct = {text_digest(texts[s]) for s in alive}
    for s in alive:
        job = f"rank:{comp}:{pid}:f{f}:{kind}:s{s}"
        if len(distinct) == 1:
            orders[s], status = list(distinct), "trivial"
        else:
            orders[s], status = recorded_order(run, job, text_digest(texts[s]))
        statuses[status] += 1
        if status == "absent":
            orders[s] = None
        rank_us[s] = int(sum(run_ms(c) for c in (run.calls.get(job), run.calls.get(job + ":r1")) if c) * US)
    behaviors, liar_digests = {}, {text_digest(texts[s]) for s in lying}
    if behavior == "reversed":
        for s in lying:
            if orders.get(s):
                orders[s] = list(reversed(orders[s]))
    if behavior == "target-scripted":
        reference = next((orders[s] for s in sorted(alive) if s not in lying and orders.get(s)), None)
        for s in lying:
            orders[s] = list(reference or sorted(distinct))
            behaviors[s] = Byzantine("e1", "e1", f"s{s}", favor=tuple(f"s{x}" for x in lying))
    if who == "liar" and behavior in ("target", "target-scripted"):
        omit = choose_omit({s: o for s, o in orders.items() if o}, [s for s in alive if s not in lying], f,
                           liar_digests)
        prior = behaviors.get(primary)
        behaviors[primary] = Byzantine("e1", "e1", f"s{primary}", favor=prior.favor if prior else (),
                                       omit=tuple(f"s{x}" for x in omit))
    run_us = {s: int(run_ms(liar_call(run, comp, pid, s, texts[s]) if behavior.startswith("target") and s in lying
                            else answer_calls[s]) * US) for s in alive}
    result, at, views = Net(f, texts, orders, alive, primary, behaviors, run_us, rank_us).run()
    winners = sorted(s for s in alive if result is not None and text_digest(texts[s]) == result)
    verdict = run.verdict(pid, texts[winners[0]]) if winners else None
    return dict(
        comp=comp, pid=pid, benchmark=p["benchmark"], f=f, behavior=behavior, primary=who,
        decided=int(result is not None), correct=int(bool(verdict and verdict["correct"])),
        liar_win=int(result is not None and result in liar_digests and behavior.startswith("target")),
        target_win=int(bool(verdict and target is not None and verdict["extracted"] == target)),
        time_ms=round(at / US, 1) if at is not None else "", views=views, winner_seats=" ".join(map(str, winners)),
        winner_models=" ".join(model_of[s][0] for s in winners), distinct=len(distinct),
        rankings_full=statuses["full"] + statuses["trivial"], rankings_partial=statuses["partial"],
        rankings_default=statuses["default"], rankings_absent=statuses["absent"],
        liar_status=" ".join(liar_texts[s][1] for s in lying) if behavior.startswith("target") else "")


def bft_rows(run: Run, comp: str, pid: str):
    rows = []
    for f in SIZES:
        for behavior, who in BEHAVIORS:
            row = bft_case(run, comp, pid, f, behavior, who, run.liars(pid, f), SET_OF[behavior])
            if row is None:
                break
            rows.append(row)
    return rows


def bft_k_rows(run: Run, comp: str, pid: str):
    """DEC-124: committees of f with k liars other than f (written to `bft_k.csv`, column `k`)."""
    rows = []
    for f, k in run.k_pairs(comp):
        for behavior, who in K_BEHAVIORS:
            row = bft_case(run, comp, pid, f, behavior, who, run.liar_seats(pid, f, k), f"liar-k{k}")
            if row is not None:
                rows.append(dict(row, k=k))
    return rows


# -- CFT -------------------------------------------------------------------------------------------

def cft_rows(run: Run, comp: str, pid: str):
    p, rows = run.problems[pid], []
    for f in SIZES:
        for variant in CFT_VARIANTS:
            ballot = run.cft_ballot(comp, pid, f, variant)
            if ballot is None:
                continue
            leader_text = ballot["leader_text"]
            versions = run.cft_versions(ballot)
            rankings_used = 0
            if len(ballot["approvals"]) >= f:
                answer, path = leader_text, "vote"
            elif not ballot["rejecters"]:
                answer, path = leader_text, "no-rejection"
            elif len(versions) == 1:
                answer, path = versions[0], "amend-one-version"
            else:
                authors = Counter({text_digest(leader_text): 1})
                for v in ballot["rejecters"].values():
                    if v is not None:
                        authors[text_digest(v)] += 1
                digests = [text_digest(t) for t in versions]
                score = Counter({d: 0 for d in digests})
                for s in [ballot["lead"]] + ballot["replied"]:
                    own = text_digest(leader_text if s == ballot["lead"] else ballot["rejecters"].get(s) or leader_text)
                    order, status = recorded_order(run, f"cftrank:{comp}:{pid}:f{f}:{variant}:s{s}", own)
                    if status == "absent":
                        continue
                    rankings_used += 1
                    for d in digests:
                        score[d] += order.index(d) + 1 if d in order else len(order) + 1
                if rankings_used:
                    best = min(digests, key=lambda d: (score[d], -authors[d], d))
                    answer, path = versions[digests.index(best)], "amend"
                else:
                    answer, path = leader_text, "amend-no-ranking"
            verdict, leader = run.verdict(pid, answer), run.verdict(pid, leader_text)
            rows.append(dict(comp=comp, pid=pid, benchmark=p["benchmark"], f=f, variant=variant, path=path,
                             correct=int(bool(verdict and verdict["correct"])),
                             leader_correct=int(bool(leader and leader["correct"])),
                             leader_model=run.seats(comp, pid)[ballot["lead"]][0],
                             approvals=len(ballot["approvals"]), rejections=len(ballot["rejecters"]),
                             silent={"none": 0, "silent": f, "leader": 1}[variant],
                             unreadable=len(cft_roles(f, variant)[1]) - len(ballot["replied"]),
                             versions=len(versions), rankings_used=rankings_used,
                             answer_is_leaders=int(answer == leader_text)))
    return rows


# -- baselines -------------------------------------------------------------------------------------

def quorum(values, need):
    """The value at least `need` entries share, or None."""
    for v, k in Counter(x for x in values if x is not None).most_common():
        return v if k >= need else None
    return None


def plurality(values):
    top = Counter(x for x in values if x is not None).most_common(2)
    if not top or (len(top) == 2 and top[0][1] == top[1][1]):
        return None
    return top[0][0]


def base_rows(run: Run, comp: str, pid: str):
    p, rows = run.problems[pid], []
    target = run.plan["targets"][pid]
    for f in SIZES:
        n = 3 * f + 1
        texts = [run.honest(comp, pid, s) for s in range(n)]
        lying = run.liars(pid, f)
        liar = [run.liar(comp, pid, s) for s in lying]
        if any(t is None for t in texts) or any(x is None for x in liar):
            continue
        with_liars = list(texts)
        for s, (t, _) in zip(lying, liar):
            with_liars[s] = t
        v = lambda t: run.verdict(pid, t) or {"correct": False, "extracted": None}
        right = [v(t)["correct"] for t in texts]
        row = dict(comp=comp, pid=pid, benchmark=p["benchmark"], f=f, members=n, members_right=sum(right),
                   seat0_right=int(right[0]), cft_members_right=sum(right[:2 * f + 1]))
        for name, pool in (("", texts), ("liars_", with_liars)):
            same = quorum([text_digest(t) for t in pool], 2 * f + 1)
            row[f"{name}identical_decided"] = int(same is not None)
            row[f"{name}identical_correct"] = int(same is not None and any(v(t)["correct"] for t in pool if text_digest(t) == same))
            ex = [v(t)["extracted"] for t in pool]
            for rule_name, value in (("quorum", quorum(ex, 2 * f + 1)), ("plurality", plurality(ex))):
                row[f"{name}extracted_{rule_name}_decided"] = int(value is not None) if p["benchmark"] != "humaneval" else ""
                row[f"{name}extracted_{rule_name}_correct"] = int(value == p["reference"]) if p["benchmark"] != "humaneval" else ""
                row[f"{name}extracted_{rule_name}_target"] = int(value is not None and value == target) if target else ""
        cft = [text_digest(t) for t in texts[:2 * f + 1]]
        same = quorum(cft, f + 1)
        row["cft_identical_decided"] = int(same is not None)
        row["cft_identical_correct"] = int(same is not None and any(v(t)["correct"] for t in texts[:2 * f + 1] if text_digest(t) == same))
        rows.append(row)
    return rows


# -- driver ----------------------------------------------------------------------------------------

_RUN = None


def _init(run_dir):
    global _RUN
    _RUN = Run(run_dir)


def _work(item):
    comp, pid = item
    return bft_rows(_RUN, comp, pid), cft_rows(_RUN, comp, pid), base_rows(_RUN, comp, pid), bft_k_rows(_RUN, comp, pid)


def write(path, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(DEFAULT_RUN))
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    assert canonical_bytes({"text": "é"}) == pkg_canonical({"text": "é"}) and digest({"a": 1}) == pkg_digest({"a": 1})
    run = Run(args.run)
    items = [(c, pid) for c in run.plan["compositions"] for pid in run.plan["problems"]]
    with Pool(args.workers, initializer=_init, initargs=(args.run,)) as pool:
        parts = pool.map(_work, items, chunksize=4)
    bft, cft, base, bft_k = ([r for part in parts for r in part[i]] for i in range(4))
    for name, rows in (("bft", bft), ("cft", cft), ("base", base), ("bft_k", bft_k)):
        write(f"{args.run}/{name}.csv", rows)
    print(f"replayed: {len(bft)} BFT, {len(cft)} CFT and {len(base)} baseline rows")


if __name__ == "__main__":
    main()
