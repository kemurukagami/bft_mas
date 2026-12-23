"""Rank, then agree: the BFT protocol of DESIGN.md section 9.7 (DECISIONS DEC-64 to DEC-69), run by the
simulator under `rank-pbft-sim-v1` and `protocols-sim-v1` and by the networked runtime's nodes. Until DEC-152
this module was `simulation/rank_pbft.py`. `bft_rank_broadcast.py` is the same protocol with every ranking sent
to every member (DEC-153).

Every member runs the task, sends its signed output to every other member, ranks the outputs it
holds (its own included), and sends its signed ranking to the primary. The primary proposes a
bundle of at least 2f+1 signed rankings under a header it signs. PBFT's prepare and commit agree
on the bundle, and every member computes the result from it by a fixed rule: the upper median of
each candidate's places, ties by the hash of the bundle's ranking orders and the candidate's. A member that
decides replies to the client, which accepts f+1 equal replies. Prepares carry the primary's
signed header, so two headers for one view prove that the primary lied; a primary that is silent,
lies, or is too slow is replaced by PBFT's view change.

A `Member` is a state machine independent of the engine: each handler takes the time and one
input and returns actions for the engine to carry out. Nothing here reads a clock or draws a
random number. A member that lies is the same machine with a scripted `Byzantine` behavior.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import hmac

from bft_mas.workloads import _Policy, canonical_bytes, digest

BACKEND = "rank-pbft-sim-v1"


# -- simulated signatures ------------------------------------------------------------------------

def _payload(obj) -> bytes | None:
    try:
        return canonical_bytes(obj)
    except (TypeError, ValueError):
        return None


class Keys:
    """Simulated signatures: a keyed hash per member. A member's own `Signer` is the only code that
    signs as that member; `verify` checks anyone's signature."""

    def __init__(self, secret: str, members):
        self._keys = {m: sha256(f"{secret}|{m}".encode()).digest() for m in members}

    def signer(self, member: str) -> "Signer":
        return Signer(member, self._keys[member])

    def verify(self, member, obj, sig) -> bool:
        key = self._keys.get(member) if isinstance(member, str) else None
        raw = _payload(obj)
        return (key is not None and raw is not None and isinstance(sig, str)
                and hmac.compare_digest(hmac.new(key, raw, sha256).hexdigest(), sig))


class Signer:
    def __init__(self, member: str, key: bytes):
        self.member, self._key = member, key

    def sign(self, obj) -> dict:
        """`obj` with its signature added under "sig"."""
        return {**obj, "sig": hmac.new(self._key, canonical_bytes(obj), sha256).hexdigest()}


def _signed_by(keys: Keys, obj, field: str):
    """The member named in `obj[field]` if `obj` carries that member's valid signature, else None."""
    if not isinstance(obj, dict) or "sig" not in obj:
        return None
    body = {k: v for k, v in obj.items() if k != "sig"}
    member = obj.get(field)
    return member if keys.verify(member, body, obj["sig"]) else None


# -- the committee's view of one task --------------------------------------------------------------

@dataclass(frozen=True)
class Context:
    task_id: str
    attempt_id: str
    members: tuple[str, ...]        # sorted
    primaries: tuple[str, ...]      # the order of primaries: the planner's leader, then the others by ID
    f: int
    policy: _Policy

    @property
    def n(self) -> int:
        return len(self.members)

    @property
    def quorum(self) -> int:
        return 2 * self.f + 1

    def primary(self, view: int) -> str:
        return self.primaries[view % len(self.primaries)]

    def stamp(self, kind: str, **fields) -> dict:
        return {"type": kind, "task": self.task_id, "attempt": self.attempt_id, **fields}

    def ours(self, obj, kind: str) -> bool:
        return (isinstance(obj, dict) and obj.get("type") == kind and obj.get("task") == self.task_id
                and obj.get("attempt") == self.attempt_id)


def primaries(members, leader: str) -> tuple[str, ...]:
    return (leader,) + tuple(sorted(m for m in members if m != leader))


def _is_digest(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _view(value) -> bool:
    return type(value) is int and value >= 0


# -- validity of signed records (pure functions of the record and the keys) --------------------------

def valid_entry(ctx: Context, keys: Keys, entry) -> bool:
    """A ranking entry: one output digest and the signatures of the members that sent that output."""
    if not isinstance(entry, dict) or set(entry) != {"digest", "signed_by"} or not _is_digest(entry["digest"]):
        return False
    pairs = entry["signed_by"]
    if not isinstance(pairs, list) or not pairs:
        return False
    authors = []
    for pair in pairs:
        if not (isinstance(pair, list) and len(pair) == 2 and pair[0] in ctx.members):
            return False
        header = ctx.stamp("output", author=pair[0], digest=entry["digest"])
        if not keys.verify(pair[0], header, pair[1]):
            return False
        authors.append(pair[0])
    return authors == sorted(set(authors))


def valid_ranking(ctx: Context, keys: Keys, ranking) -> bool:
    if not ctx.ours(ranking, "ranking") or set(ranking) != {"type", "task", "attempt", "ranker", "order", "sig"}:
        return False
    if _signed_by(keys, ranking, "ranker") not in ctx.members or not isinstance(ranking["order"], list):
        return False
    digests, authors = set(), []
    for entry in ranking["order"]:
        if not valid_entry(ctx, keys, entry) or entry["digest"] in digests:
            return False
        digests.add(entry["digest"])
        authors += [a for a, _ in entry["signed_by"]]
    return len(authors) == len(set(authors))          # an author is listed once in one ranking


def valid_bundle(ctx: Context, keys: Keys, bundle) -> bool:
    """At least 2f+1 valid rankings from distinct members, in ranker order."""
    if not isinstance(bundle, list) or len(bundle) < ctx.quorum:
        return False
    if not all(valid_ranking(ctx, keys, r) for r in bundle):
        return False
    rankers = [r["ranker"] for r in bundle]
    return rankers == sorted(set(rankers))


def valid_header(ctx: Context, keys: Keys, header, view: int | None = None) -> bool:
    if not ctx.ours(header, "header") or set(header) != {"type", "task", "attempt", "view", "primary",
                                                        "bundle_digest", "sig"}:
        return False
    if not _view(header["view"]) or (view is not None and header["view"] != view):
        return False
    return (header["primary"] == ctx.primary(header["view"]) and _is_digest(header["bundle_digest"])
            and _signed_by(keys, header, "primary") == header["primary"])


def valid_prepare(ctx: Context, keys: Keys, prepare) -> bool:
    """Signed by its sender; whether the header inside is the primary's is checked separately."""
    return (ctx.ours(prepare, "prepare") and set(prepare) == {"type", "task", "attempt", "view", "sender", "header", "sig"}
            and _view(prepare["view"]) and _signed_by(keys, prepare, "sender") in ctx.members)


def valid_commit(ctx: Context, keys: Keys, commit) -> bool:
    return (ctx.ours(commit, "commit") and set(commit) == {"type", "task", "attempt", "view", "bundle_digest", "sender", "sig"}
            and _view(commit["view"]) and _is_digest(commit["bundle_digest"])
            and _signed_by(keys, commit, "sender") in ctx.members)


def valid_certificate(ctx: Context, keys: Keys, cert) -> bool:
    """A prepared certificate: the primary's header and bundle, and 2f prepares for it from other members."""
    if not isinstance(cert, dict) or set(cert) != {"header", "bundle", "prepares"}:
        return False
    header, bundle, prepares = cert["header"], cert["bundle"], cert["prepares"]
    if not valid_header(ctx, keys, header) or digest(bundle) != header["bundle_digest"]:
        return False
    if not valid_bundle(ctx, keys, bundle) or not isinstance(prepares, list):
        return False
    senders = set()
    for p in prepares:
        if not valid_prepare(ctx, keys, p) or p["header"] != header or p["view"] != header["view"]:
            return False
        if p["sender"] == header["primary"]:
            return False
        senders.add(p["sender"])
    return len(senders) == len(prepares) >= 2 * ctx.f


def proof_view(ctx: Context, keys: Keys, proof) -> int | None:
    """The view whose primary a proof shows to lie, or None if the proof does not hold."""
    if not isinstance(proof, dict):
        return None
    kind = proof.get("kind")
    if kind == "two_headers" and set(proof) == {"kind", "headers"}:
        h = proof["headers"]
        if (isinstance(h, list) and len(h) == 2 and all(valid_header(ctx, keys, x) for x in h)
                and h[0]["view"] == h[1]["view"] and h[0]["bundle_digest"] != h[1]["bundle_digest"]):
            return h[0]["view"]
    elif kind == "invalid_bundle" and set(proof) == {"kind", "header", "bundle"}:
        header, bundle = proof["header"], proof["bundle"]
        if (valid_header(ctx, keys, header) and digest(bundle) == header["bundle_digest"]
                and not valid_bundle(ctx, keys, bundle)):
            return header["view"]
    elif kind == "invalid_new_view" and set(proof) == {"kind", "new_view"}:
        nv = proof["new_view"]
        if new_view_problem(ctx, keys, nv, signed_only=True) is None and new_view_problem(ctx, keys, nv) is not None:
            return nv["view"]
    return None


def valid_view_change(ctx: Context, keys: Keys, vc) -> bool:
    if not ctx.ours(vc, "view_change") or set(vc) != {"type", "task", "attempt", "view", "sender", "ranking",
                                                     "prepared", "proof", "sig"}:
        return False
    if type(vc["view"]) is not int or vc["view"] < 1 or _signed_by(keys, vc, "sender") not in ctx.members:
        return False
    if vc["ranking"] is not None and not (valid_ranking(ctx, keys, vc["ranking"])
                                         and vc["ranking"]["ranker"] == vc["sender"]):
        return False
    if vc["prepared"] is not None and not (valid_certificate(ctx, keys, vc["prepared"])
                                          and vc["prepared"]["header"]["view"] < vc["view"]):
        return False
    return vc["proof"] is None or proof_view(ctx, keys, vc["proof"]) is not None


def best_certificate(view_changes):
    """The prepared certificate of the highest view among view-change messages, or None."""
    certs = [vc["prepared"] for vc in view_changes if vc["prepared"] is not None]
    return max(certs, key=lambda c: (c["header"]["view"], c["header"]["bundle_digest"]), default=None)


def new_view_problem(ctx: Context, keys: Keys, nv, signed_only: bool = False) -> str | None:
    """Why a new-view message is not valid, or None. With `signed_only`, only whether it is a
    well-formed message signed by the new view's primary (and so usable as proof against it)."""
    if not ctx.ours(nv, "new_view") or set(nv) != {"type", "task", "attempt", "view", "sender", "view_changes",
                                                  "header", "bundle", "sig"}:
        return "MALFORMED"
    if type(nv["view"]) is not int or nv["view"] < 1 or nv["sender"] != ctx.primary(nv["view"]):
        return "NOT_THE_PRIMARY"
    if _signed_by(keys, nv, "sender") != nv["sender"]:
        return "BAD_SIGNATURE"
    if signed_only:
        return None
    w, vcs = nv["view"], nv["view_changes"]
    if not isinstance(vcs, list) or not all(valid_view_change(ctx, keys, vc) and vc["view"] == w for vc in vcs):
        return "BAD_VIEW_CHANGES"
    senders = [vc["sender"] for vc in vcs]
    if len(set(senders)) != len(senders) or len(senders) < ctx.quorum:
        return "TOO_FEW_VIEW_CHANGES"
    if not valid_header(ctx, keys, nv["header"], w) or digest(nv["bundle"]) != nv["header"]["bundle_digest"]:
        return "BAD_HEADER"
    best = best_certificate(vcs)
    if best is not None:
        if digest(best["bundle"]) != nv["header"]["bundle_digest"]:
            return "NOT_THE_PREPARED_BUNDLE"
    elif not valid_bundle(ctx, keys, nv["bundle"]):
        return "INVALID_BUNDLE"
    return None


# -- the decision rule ---------------------------------------------------------------------------

def upper_median(places: list[int]) -> int:
    return sorted(places)[len(places) // 2]


def tie_basis(bundle: list) -> str:
    """What the rule's ties are broken by (DEC-173): the digest of the bundle's ranking orders, each
    ranking's list of output digests, the lists sorted. It leaves out signatures, ranker IDs and the
    task, so the same rankings break a tie the same way under any keys, in the simulator and on the
    network. Under an honest primary it still holds honest rankings that no liar sees before the
    decision, which is why it is not the candidates' digests alone (DEC-67)."""
    return digest(sorted([entry["digest"] for entry in ranking["order"]] for ranking in bundle))


def rule(ctx: Context, bundle: list) -> dict:
    """The result of a valid bundle (DESIGN.md section 9.7, DEC-67).

    Authors that signed two different outputs are left out. Candidates are the outputs listed in at
    least f+1 rankings. Each ranking is restricted to the candidates; a candidate it does not list
    takes the place after its last. A candidate's score is the upper median of its places, the
    lowest score wins, and ties go to the smallest hash of the bundle's tie basis (`tie_basis`) joined
    with the candidate's digest. `result` is None when there is no candidate.
    """
    signed = defaultdict(set)                  # author -> digests it signed in the bundle
    for ranking in bundle:
        for entry in ranking["order"]:
            for author, _ in entry["signed_by"]:
                signed[author].add(entry["digest"])
    excluded = sorted(a for a, ds in signed.items() if len(ds) > 1)
    orders, authors = [], defaultdict(set)
    for ranking in bundle:
        order = []
        for entry in ranking["order"]:
            kept = [a for a, _ in entry["signed_by"] if a not in excluded]
            if kept:
                order.append(entry["digest"])
                authors[entry["digest"]].update(kept)
        orders.append(order)
    listed = Counter(d for order in orders for d in order)
    candidates = sorted(d for d, count in listed.items() if count >= ctx.f + 1)
    restricted = [[x for x in order if x in candidates] for order in orders]
    bundle_digest, basis = digest(bundle), tie_basis(bundle)
    table = {}
    for d in candidates:
        places = [kept.index(d) + 1 if d in kept else len(kept) + 1 for kept in restricted]
        table[d] = {"places": places, "score": upper_median(places),
                    "tie_key": sha256((basis + d).encode()).hexdigest(), "authors": sorted(authors[d])}
    result = min(candidates, key=lambda d: (table[d]["score"], table[d]["tie_key"]), default=None)
    return {"bundle_digest": bundle_digest, "tie_basis": basis, "result": result, "excluded_authors": excluded, "candidates": table,
            "authors": table[result]["authors"] if result else []}


# -- one member ----------------------------------------------------------------------------------

class Member:
    """One committee member's protocol state. Handlers return a list of actions:

    ("send", member, type, body)   a message to another member
    ("reply", body)                the reply to the client
    ("timer", name, at_us)         call `on_timer(name)` at that time
    ("rank",)                      run the ranking model, then call `on_ranked`
    ("decided", outcome)           the member has decided and replied
    ("log", event, detail)         a journal entry
    """

    def __init__(self, ctx: Context, me: str, keys: Keys, timing_us: dict, judge, behavior=None, signer=None):
        # `keys` verifies anyone's signature. `signer` signs as `me` only; by default the simulator's keyed
        # hash, and on a networked node its Ed25519 key (`network/crypto.py`), whose `keys` cannot sign.
        self.ctx, self.me, self.keys = ctx, me, keys
        self.signer = keys.signer(me) if signer is None else signer
        self.timing = timing_us        # output_wait, ranking_wait, view_timeout (µs)
        self.judge = judge             # (member, own digest, {digest: value}) -> digests, best first
        self.b = behavior
        self.actions = []
        self.stopped = False
        # outputs
        self.texts = {}                            # digest -> (raw text, validated value)
        self.signers = defaultdict(dict)           # digest -> {author: signature}
        self.by_author = {}                        # author -> digest of its first valid output
        self.equivocators = set()                  # authors that signed two different outputs
        self.own = None
        self.outputs_due = False
        self.ranking_inputs = None                 # outputs the ranking run started with
        self.ranking = None
        # rankings and proposals
        self.rankings = {}                         # ranker -> valid ranking: the pool a primary proposes from
        self.rankings_due = False
        self.proposed = set()
        # agreement
        self.view = 0
        self.changing = None                       # target view of a view change in progress
        self.accepted = {}                         # view -> the header this member accepted
        self.bundles = {}                          # bundle digest -> bundle
        self.headers = defaultdict(dict)           # view -> {bundle digest: header signed by the view's primary}
        self.prepares = defaultdict(dict)          # (view, digest) -> {sender: prepare}
        self.commits = defaultdict(dict)           # (view, digest) -> {sender: commit}
        self.prepared_at = set()                   # (view, digest) this member prepared and committed
        self.certificate = None                    # its prepared certificate of the highest view
        self.decided = None                        # (view, bundle digest, outcome)
        self.view_changes = defaultdict(dict)      # view -> {sender: view change}
        self.new_views_sent = set()
        self.proofs = []                           # (view, kind): proofs this member holds against primaries
        self.forgers = set()                       # members whose prepares carried a header the primary never signed

    # -- helpers ---------------------------------------------------------------------------------

    def _take(self) -> list:
        actions, self.actions = self.actions, []
        return actions

    def _skips(self, kind: str) -> bool:
        return self.b is not None and kind in self.b.skip

    def _send(self, member: str, kind: str, body: dict):
        if not self._skips(kind):
            self.actions.append(("send", member, kind, body))

    def _broadcast(self, kind: str, body: dict, to=None):
        for member in self.ctx.members:
            if member != self.me and (to is None or member in to):
                self._send(member, kind, body)

    def _log(self, event: str, **detail):
        self.actions.append(("log", event, detail))

    def _timeout(self, view: int) -> int:
        return self.timing["view_timeout"] * 2 ** view

    # -- outputs ---------------------------------------------------------------------------------

    def on_start(self, now: int) -> list:
        """The member's run has started: the output time limit runs from now."""
        self.actions.append(("timer", "outputs", now + self.timing["output_wait"]))
        return self._take()

    def on_output(self, now: int, text: str) -> list:
        """The member's own run has finished with this raw output."""
        if self.stopped:
            return []
        plan = [(None, text)]
        if self.b is not None and self.b.outputs:
            plan = list(self.b.outputs)
        elif self.b is not None and self.b.output_to is not None:
            plan = [(self.b.output_to, text)]
        for recipients, raw in plan:
            entry = self.signer.sign(self.ctx.stamp("output", author=self.me,
                                                    digest=self.ctx.policy.claim_digest(raw.encode())))
            self._broadcast("output", {"entry": entry, "output": raw}, to=recipients)
            if self.own is None:
                self._store_output(self.me, entry, raw)
                self.own = self.by_author.get(self.me)
        self._log("output_sent", digest=self.own)
        self._maybe_rank(now)
        return self._take()

    def _store_output(self, author: str, entry, raw) -> bool:
        if (not isinstance(entry, dict) or set(entry) != {"type", "task", "attempt", "author", "digest", "sig"}
                or not self.ctx.ours(entry, "output") or entry["author"] != author
                or _signed_by(self.keys, entry, "author") != author or not isinstance(raw, str)):
            return False
        value, reason = self.ctx.policy.validate(raw.encode(), entry["digest"])
        if reason is not None:
            self._log("output_rejected", author=author, reason=reason)
            return False
        d = value.digest
        first = self.by_author.get(author)
        if first is not None and first != d:
            if author not in self.equivocators:
                self.equivocators.add(author)
                self._log("output_equivocation", author=author)
            return False
        self.by_author[author] = d
        self.texts.setdefault(d, (raw, value.value))
        self.signers[d][author] = entry["sig"]
        return True

    def _held_authors(self) -> int:
        return sum(1 for a in self.by_author if a not in self.equivocators)

    def _maybe_rank(self, now: int):
        if self.stopped or self.ranking_inputs is not None or self.own is None or self.me in self.equivocators:
            return
        held = self._held_authors()
        if held >= self.ctx.n or (self.outputs_due and held >= self.ctx.n - self.ctx.f):
            self.ranking_inputs = {d: self.texts[d][1] for d, s in self.signers.items()
                                   if any(a not in self.equivocators for a in s)}
            self._log("ranking_started", outputs=len(self.ranking_inputs))
            self.actions.append(("rank",))

    def on_ranked(self, now: int, order=None) -> list:
        """The ranking run has finished. `order` is its result (digests, best first) when the run was made
        outside, as on a networked node; otherwise the judge ranks now. Digests the member did not rank
        from, and repeats, are dropped; an output left out is placed last by the rule."""
        if self.stopped or self.ranking is not None:
            return []
        values = self.ranking_inputs
        order = self.judge(self.me, self.own, values) if order is None else order
        order = [d for d in dict.fromkeys(order) if isinstance(d, str) and d in values]
        if self.b is not None and self.b.favor:
            first = [self.by_author[a] for a in self.b.favor if self.by_author.get(a) in values]
            first = list(dict.fromkeys(first))
            order = first + [d for d in reversed(order) if d not in first]
        entries = []
        for d in order:
            pairs = sorted([a, sig] for a, sig in self.signers[d].items() if a not in self.equivocators)
            if pairs:
                entries.append({"digest": d, "signed_by": pairs})
        self.ranking = self.signer.sign(self.ctx.stamp("ranking", ranker=self.me, order=entries))
        self.rankings[self.me] = self.ranking
        self._log("ranked", order=[e["digest"] for e in entries])
        self._send_ranking(now)
        if self.decided is None:
            self.actions.append(("timer", f"view:{self.view}", now + self._timeout(self.view)))
        self._maybe_propose(now)
        return self._take()

    def _send_ranking(self, now: int):
        """Send this member's ranking: to the primary, or, as the primary, start waiting for the others'.
        `bft_rank_broadcast.Member` sends it to every member instead."""
        primary = self.ctx.primary(self.changing if self.changing is not None else self.view)
        if primary != self.me:
            self._send(primary, "ranking", {"ranking": self.ranking})
        else:
            self.actions.append(("timer", "rankings", now + self.timing["ranking_wait"]))

    # -- messages --------------------------------------------------------------------------------

    def on_message(self, now: int, sender: str, kind: str, body) -> list:
        """A protocol message; `sender` is the identity the transport authenticated."""
        if self.stopped or sender not in self.ctx.members or not isinstance(body, dict):
            return []
        handler = getattr(self, "_on_" + kind, None)
        if handler is not None:
            handler(now, sender, body)
        return self._take()

    def on_timer(self, now: int, name: str) -> list:
        if self.stopped:
            return []
        if name == "outputs":
            self.outputs_due = True
            self._maybe_rank(now)
        elif name == "rankings":
            self.rankings_due = True
            self._maybe_propose(now)
        elif name.startswith("view:"):
            view = int(name[5:])
            if self.decided is None and (view == self.view and self.changing is None or view == self.changing):
                self._log("view_timer", view=view)
                self._change_view(now, view + 1)
        return self._take()

    def _on_output(self, now, sender, body):
        if self._store_output(sender, body.get("entry"), body.get("output")):
            self._maybe_rank(now)

    def _on_ranking(self, now, sender, body):
        ranking = body.get("ranking")
        if not (valid_ranking(self.ctx, self.keys, ranking) and ranking["ranker"] == sender):
            self._log("ranking_rejected", sender=sender)
            return
        self.rankings.setdefault(sender, ranking)
        self._maybe_propose(now)
        if self.changing is not None:
            self._maybe_new_view(now, self.changing)

    # -- proposal ----------------------------------------------------------------------------

    def _bundle(self, rankings: dict, omit=()) -> list:
        kept = {r: x for r, x in rankings.items() if r not in omit}
        if len(kept) < self.ctx.quorum:
            kept = rankings
        return [kept[r] for r in sorted(kept)]

    def _header(self, view: int, bundle: list) -> dict:
        return self.signer.sign(self.ctx.stamp("header", view=view, primary=self.me, bundle_digest=digest(bundle)))

    def _maybe_propose(self, now: int):
        v = self.view
        if (self.stopped or self.changing is not None or v != 0 or v in self.proposed
                or self.ctx.primary(v) != self.me or (self.b is not None and self.b.silent_primary)):
            return
        if not (len(self.rankings) == self.ctx.n or (self.rankings_due and len(self.rankings) >= self.ctx.quorum)):
            return
        bundle = self._bundle(self.rankings, self.b.omit if self.b else ())
        if self.b is not None and self.b.equivocate_to:
            other = self._bundle(self.rankings, self.b.equivocate_omit)
            if digest(other) == digest(bundle) and len(self.rankings) < self.ctx.n:
                return                       # a primary set on equivocating waits until it can form two bundles
        self.proposed.add(v)
        header = self._header(v, bundle)
        self._log("proposed", view=v, bundle_digest=header["bundle_digest"], rankers=[r["ranker"] for r in bundle])
        if self.b is not None and self.b.equivocate_to:
            other_header = self._header(v, other)
            self._broadcast("pre_prepare", {"header": other_header, "bundle": other}, to=self.b.equivocate_to)
            self._broadcast("pre_prepare", {"header": header, "bundle": bundle},
                            to=[m for m in self.ctx.members if m not in self.b.equivocate_to])
            self._log("equivocated", view=v, bundle_digests=sorted({header["bundle_digest"], other_header["bundle_digest"]}))
        else:
            self._broadcast("pre_prepare", {"header": header, "bundle": bundle})
        self._accept(now, header, bundle)

    def _accept(self, now: int, header: dict, bundle: list):
        """Take the view's proposal: as primary, or as a backup that found it valid (it then prepares)."""
        v, d = header["view"], header["bundle_digest"]
        self.accepted[v] = header
        self.bundles[d] = bundle
        self.headers[v].setdefault(d, header)
        if self.ctx.primary(v) != self.me:
            prepare = self.signer.sign(self.ctx.stamp("prepare", view=v, sender=self.me, header=header))
            if self.b is not None and self.b.forge_prepare:
                fake = {**header, "bundle_digest": digest(["forged", self.me, v]), "sig": "0" * 64}
                self._broadcast("prepare", {"prepare": self.signer.sign(
                    self.ctx.stamp("prepare", view=v, sender=self.me, header=fake))})
            else:
                self._broadcast("prepare", {"prepare": prepare})
            self.prepares[v, d][self.me] = prepare
        self._check_prepared(now, v, d)

    def _note_header(self, now: int, header: dict) -> bool:
        """Record a header signed by its view's primary; False when it proves the primary lied."""
        v, d = header["view"], header["bundle_digest"]
        seen = self.headers[v]
        if d not in seen:
            seen[d] = header
            if len(seen) == 2:
                first, second = sorted(seen.values(), key=lambda h: h["bundle_digest"])
                self._prove(now, v, {"kind": "two_headers", "headers": [first, second]})
                return False
        return len(seen) < 2

    def _prove(self, now: int, view: int, proof: dict):
        self.proofs.append((view, proof["kind"]))
        self._log("proof", view=view, kind=proof["kind"], primary=self.ctx.primary(view))
        if view == self.view and self.changing is None and self.decided is None:
            self._change_view(now, view + 1, proof)

    def _on_pre_prepare(self, now, sender, body):
        header, bundle = body.get("header"), body.get("bundle")
        if not valid_header(self.ctx, self.keys, header) or header["primary"] != sender:
            self._log("pre_prepare_rejected", sender=sender)
            return
        v = header["view"]
        if digest(bundle) != header["bundle_digest"]:
            self._log("pre_prepare_rejected", sender=sender, reason="BUNDLE_DIGEST")
            return
        if not self._note_header(now, header):
            return
        if v != self.view or self.changing is not None or v in self.accepted:
            return
        if not valid_bundle(self.ctx, self.keys, bundle):
            self._prove(now, v, {"kind": "invalid_bundle", "header": header, "bundle": bundle})
            return
        self._take_proposal(now, header, bundle)

    def _take_proposal(self, now: int, header: dict, bundle: list):
        """A valid proposal for the current view: accept it. `bft_rank_broadcast.Member` checks it first."""
        self._accept(now, header, bundle)

    def _on_prepare(self, now, sender, body):
        p = body.get("prepare")
        if not valid_prepare(self.ctx, self.keys, p) or p["sender"] != sender:
            self._log("prepare_rejected", sender=sender)
            return
        v, header = p["view"], p["header"]
        if not valid_header(self.ctx, self.keys, header, v):
            if sender not in self.forgers:
                self.forgers.add(sender)
                self._log("forged_prepare", sender=sender, view=v)       # the sender is faulty, not the primary
            return
        if not self._note_header(now, header) or sender == self.ctx.primary(v):
            return
        d = header["bundle_digest"]
        self.prepares[v, d].setdefault(sender, p)
        self._check_prepared(now, v, d)

    def _check_prepared(self, now: int, v: int, d: str):
        header = self.accepted.get(v)
        if (v, d) in self.prepared_at or header is None or header["bundle_digest"] != d:
            return
        if v != self.view or self.changing is not None:
            return                                   # no new commitments in a view this member is leaving
        prepares = self.prepares[v, d]
        if len(prepares) < 2 * self.ctx.f:
            return
        self.prepared_at.add((v, d))
        if self.certificate is None or v > self.certificate["header"]["view"]:
            self.certificate = {"header": header, "bundle": self.bundles[d],
                                "prepares": [prepares[s] for s in sorted(prepares)]}
        commit = self.signer.sign(self.ctx.stamp("commit", view=v, bundle_digest=d, sender=self.me))
        self.commits[v, d][self.me] = commit
        self._log("prepared", view=v, bundle_digest=d)
        self._broadcast("commit", {"commit": commit})
        self._check_decided(now, v, d)

    def _on_commit(self, now, sender, body):
        c = body.get("commit")
        if not valid_commit(self.ctx, self.keys, c) or c["sender"] != sender:
            self._log("commit_rejected", sender=sender)
            return
        self.commits[c["view"], c["bundle_digest"]].setdefault(sender, c)
        self._check_decided(now, c["view"], c["bundle_digest"])

    def _check_decided(self, now: int, v: int, d: str):
        if self.decided is not None or (v, d) not in self.prepared_at or len(self.commits[v, d]) < self.ctx.quorum:
            return
        outcome = rule(self.ctx, self.bundles[d])
        self.decided = (v, d, outcome)
        result = outcome["result"]
        self._log("decided", view=v, bundle_digest=d, result=result)
        reply = self.signer.sign(self.ctx.stamp("reply", sender=self.me, result=result, authors=outcome["authors"]))
        text = self.texts[result][0] if result in self.texts else None
        if not self._skips("reply"):
            self.actions.append(("reply", {"reply": reply, "output": text}))
        self.actions.append(("decided", outcome))

    # -- change of primary -------------------------------------------------------------------

    def _change_view(self, now: int, w: int, proof: dict | None = None):
        if w <= self.view or (self.changing is not None and self.changing >= w):
            return
        self.changing = w
        vc = self.signer.sign(self.ctx.stamp("view_change", view=w, sender=self.me, ranking=self.ranking,
                                             prepared=self.certificate, proof=proof))
        self.view_changes[w][self.me] = vc
        self._log("view_change", view=w, prepared=self.certificate is not None, proof=proof and proof["kind"])
        self._broadcast("view_change", {"view_change": vc})
        self.actions.append(("timer", f"view:{w}", now + self._timeout(w)))
        self._maybe_new_view(now, w)

    def _on_view_change(self, now, sender, body):
        vc = body.get("view_change")
        if not valid_view_change(self.ctx, self.keys, vc) or vc["sender"] != sender:
            self._log("view_change_rejected", sender=sender)
            return
        w = vc["view"]
        self.view_changes[w].setdefault(sender, vc)
        if vc["ranking"] is not None:
            self.rankings.setdefault(sender, vc["ranking"])
        if vc["proof"] is not None:
            u = proof_view(self.ctx, self.keys, vc["proof"])
            if u == self.view and self.changing is None and self.decided is None:
                self._prove(now, u, vc["proof"])
        # Join: f+1 members asking for later views include an honest one (PBFT section 4.5.2).
        floor = self.changing if self.changing is not None else self.view
        later = {}
        for view, msgs in self.view_changes.items():
            if view > floor:
                for s in msgs:
                    if s != self.me:
                        later[s] = min(later.get(s, view), view)
        if len(later) >= self.ctx.f + 1:
            self._change_view(now, min(later.values()))
        self._maybe_new_view(now, w)

    def _maybe_new_view(self, now: int, w: int):
        if (self.stopped or w in self.new_views_sent or self.ctx.primary(w) != self.me or self.changing != w
                or (self.b is not None and self.b.silent_primary)):
            return
        vcs = self.view_changes[w]
        if len(vcs) < self.ctx.quorum:
            return
        best = best_certificate(list(vcs.values()))
        if best is not None:
            bundle = best["bundle"]
        else:
            if len(self.rankings) < self.ctx.quorum:
                return                                # wait for more rankings in later view changes
            bundle = self._bundle(self.rankings, self.b.omit if self.b else ())
        header = self._header(w, bundle)
        nv = self.signer.sign(self.ctx.stamp("new_view", view=w, sender=self.me,
                                             view_changes=[vcs[s] for s in sorted(vcs)], header=header, bundle=bundle))
        self.new_views_sent.add(w)
        self._log("new_view", view=w, bundle_digest=header["bundle_digest"], carried=best is not None)
        self._broadcast("new_view", {"new_view": nv})
        self._enter(now, w, header, bundle)

    def _on_new_view(self, now, sender, body):
        nv = body.get("new_view")
        if new_view_problem(self.ctx, self.keys, nv, signed_only=True) is not None or nv["sender"] != sender:
            self._log("new_view_rejected", sender=sender)
            return
        w = nv["view"]
        if w <= self.view or (self.changing is not None and w < self.changing):
            return                                    # a member that asked for a later view never goes back
        problem = new_view_problem(self.ctx, self.keys, nv)
        if problem is not None:
            self._log("new_view_rejected", sender=sender, reason=problem)
            if self.decided is None:
                self.proofs.append((w, "invalid_new_view"))
                self._change_view(now, w + 1, {"kind": "invalid_new_view", "new_view": nv})
            return
        if not self._new_view_ok(now, w, nv):
            return
        for vc in nv["view_changes"]:
            self.view_changes[w].setdefault(vc["sender"], vc)
        self._enter(now, w, nv["header"], nv["bundle"])

    def _new_view_ok(self, now: int, w: int, nv: dict) -> bool:
        """Whether to enter view `w` with this valid new view. `bft_rank_broadcast.Member` checks its bundle."""
        return True

    def _enter(self, now: int, w: int, header: dict, bundle: list):
        if self.changing != w:
            self.actions.append(("timer", f"view:{w}", now + self._timeout(w)))
        self.view, self.changing = w, None
        self._log("entered_view", view=w, bundle_digest=header["bundle_digest"])
        if self._note_header(now, header):
            self._accept(now, header, bundle)
        for (v, d) in list(self.commits):
            if v == w:
                self._check_decided(now, v, d)

    # -- the engine's controls -----------------------------------------------------------------

    def stop(self):
        self.stopped = True

    def evidence(self) -> dict:
        decided = None if self.decided is None else {
            "view": self.decided[0], "bundle_digest": self.decided[1], "result": self.decided[2]["result"]}
        return {"view": self.view, "changing_to": self.changing, "decided": decided,
                "proofs": [{"view": v, "kind": k} for v, k in self.proofs],
                "forged_prepares_from": sorted(self.forgers), "equivocating_authors": sorted(self.equivocators),
                "ranked": self.ranking is not None}


# -- the client ----------------------------------------------------------------------------------

class ReplyCollector:
    """The client's side: it accepts a result once f+1 distinct members reply with it, since at most
    f members lie. It holds the output text once a reply carries text that matches the digest.
    `outputs`, `quorum`, `first_vote_at`, and `evidence()` match the central collector's, for the report."""

    def __init__(self, ctx: Context, keys: Keys):
        self.ctx, self.keys = ctx, keys
        self.replies = {}                          # member -> result digest (or None)
        self.outputs = {}                          # digest -> (first author, value)
        self.first_vote_at = None
        self.quorum = None                         # (result, time) once accepted
        self.rejected = []
        self.duplicates = 0
        self.equivocations = []
        self.heard_from = set()

    @property
    def threshold(self) -> int:
        return self.ctx.f + 1

    def receive(self, now: int, sender: str, body) -> str:
        self.heard_from.add(sender)
        reply = body.get("reply") if isinstance(body, dict) else None
        if sender not in self.ctx.members:
            reason = "UNKNOWN_SENDER"
        elif (not self.ctx.ours(reply, "reply") or set(reply) != {"type", "task", "attempt", "sender", "result",
                                                                  "authors", "sig"}
              or _signed_by(self.keys, reply, "sender") != sender):
            reason = "MALFORMED_REPLY"
        elif reply["result"] is not None and not _is_digest(reply["result"]):
            reason = "MALFORMED_REPLY"
        else:
            reason = None
        if reason is not None:
            self.rejected.append((now, sender, reason))
            return reason
        result, text = reply["result"], body.get("output")
        if result is not None and isinstance(text, str) and result not in self.outputs:
            value, problem = self.ctx.policy.validate(text.encode(), result)
            if problem is None:
                authors = reply["authors"] if isinstance(reply["authors"], list) and reply["authors"] else [sender]
                self.outputs[result] = (authors[0], value.value)
        if sender in self.replies:
            if self.replies[sender] == result:
                self.duplicates += 1
                return "DUPLICATE"
            self.equivocations.append((now, sender, result))
            return "EQUIVOCATION"
        self.replies[sender] = result
        if self.first_vote_at is None:
            self.first_vote_at = now
        return "REPLY"

    def accepted(self):
        """(True, result) once f+1 equal replies are in and, for a result, its text is known."""
        for result, count in sorted(Counter(self.replies.values()).items(), key=lambda x: (x[0] is None, x[0] or "")):
            if count >= self.threshold and (result is None or result in self.outputs):
                return True, result
        return False, None

    def evidence(self) -> dict:
        return {
            "threshold": self.threshold,
            "replies": dict(sorted(self.replies.items())),
            "reply_counts": {str(k): v for k, v in sorted(Counter(self.replies.values()).items(),
                                                         key=lambda x: (x[0] is None, x[0] or ""))},
            "silent_members": sorted(set(self.ctx.members) - self.heard_from),
            "rejected": [{"at_us": t, "sender": s, "reason": r} for t, s, r in self.rejected],
            "duplicates": self.duplicates,
            "equivocations": [{"at_us": t, "member": m, "result": d} for t, m, d in self.equivocations],
            "quorum": None if self.quorum is None else {"result": self.quorum[0], "at_us": self.quorum[1]},
        }
