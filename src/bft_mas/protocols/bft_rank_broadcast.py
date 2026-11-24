"""The BFT protocol of `bft.py` with every ranking sent to every member (DESIGN.md section 9.7, DECISIONS
DEC-153; O27's option (a)).

In `bft.py` each member sends its ranking to the primary only, and the primary may bundle any 2f+1 of them, so a
liar primary chooses which f honest rankings to leave out. Here:

- every member sends its signed ranking to every member, and forwards each ranking it receives straight from its
  ranker to the current primary, so a liar that keeps its ranking from the primary alone cannot make the others
  refuse an honest primary's bundle;
- every member has the same ranking deadline, `timing["ranking_deadline"]` after its own start; an honest primary
  proposes as soon as it holds all n rankings, else at the deadline with the 2f+1 or more it holds;
- a member accepts a bundle of all n rankings at once, and one of fewer only at its deadline, and only if the bundle
  holds a ranking from every member whose ranking it held `timing["ranking_margin"]` before the deadline (or before
  now, if earlier); otherwise it asks for a view change. The margin covers two message delays and the members'
  start skew, so an honest primary is not refused for a ranking that reached others just before the deadline;
- the same check for a new view's bundle that carries no prepared certificate (one that does is re-proposed as PBFT
  requires, whatever it holds).

The check is per ranker, not per ranking: a liar that signs different rankings for different members cannot make
honest members refuse, since any of its rankings counts. Pre-prepare, prepare, commit, the rule, the view change and
the client are those of `bft.py`. A primary that leaves out an honest ranking that reached the honest members in
time is refused by all 2f+1 of them, so its bundle gets at most the f liars' prepares and is replaced. On a network
that delays honest rankings past the margin, a liar primary can still leave those out (DESIGN.md section 9.7).
"""

from bft_mas.protocols.bft import Context, Keys, ReplyCollector, best_certificate, primaries, valid_ranking
from bft_mas.protocols import bft

__all__ = ["Context", "Keys", "Member", "ReplyCollector", "primaries"]

TIMING_FIELDS = ("ranking_deadline", "ranking_margin")     # µs, beside bft's output_wait, ranking_wait, view_timeout


class Member(bft.Member):
    """`bft.Member` with rankings to every member and the bundle check. `timing` also needs `ranking_deadline`
    and `ranking_margin` (µs); `ranking_wait` is not used."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        missing = [k for k in TIMING_FIELDS if k not in self.timing]
        if missing:
            raise ValueError(f"bft_rank_broadcast timing needs {', '.join(missing)}")
        self.started = None                        # when this member's run started: its ranking deadline counts from it
        self.ranking_at = {}                       # ranker -> when this member first held its ranking
        self.pending = {}                          # view -> (header, bundle) held until the ranking deadline

    def on_start(self, now: int) -> list:
        """The output time limit, and the ranking deadline, the same for every member."""
        actions = super().on_start(now)
        if self.stopped:
            return actions
        self.started = now
        return actions + [("timer", "rankings", now + self.timing["ranking_deadline"])]

    def _send_ranking(self, now: int):
        self.ranking_at.setdefault(self.me, now)
        self._broadcast("ranking", {"ranking": self.ranking})      # the deadline timer was set at the start

    def on_timer(self, now: int, name: str) -> list:
        actions = super().on_timer(now, name)      # "rankings": the primary proposes if it has not yet
        if name == "rankings" and not self.stopped:
            held = self.pending.pop(self.view, None)
            if held is not None and self.changing is None and self.view not in self.accepted:
                self._consider(now, *held)
            actions += self._take()
        return actions

    def _on_ranking(self, now, sender, body):
        # A ranking another member forwards is taken too: its ranker's signature proves it.
        ranking = body.get("ranking")
        if not valid_ranking(self.ctx, self.keys, ranking):
            self._log("ranking_rejected", sender=sender)
            return
        ranker = ranking["ranker"]
        if ranker not in self.ranking_at:
            self.ranking_at[ranker] = now
            primary = self.ctx.primary(self.changing if self.changing is not None else self.view)
            if ranker == sender and primary not in (self.me, sender):
                self._send(primary, "ranking", {"ranking": ranking})     # in case the ranker skipped the primary
        self.rankings.setdefault(ranker, ranking)
        self._maybe_propose(now)
        if self.changing is not None:
            self._maybe_new_view(now, self.changing)

    def _missing(self, now: int, bundle: list) -> list:
        """The rankers whose rankings this member held a margin before its deadline (or before now, if earlier)
        and the bundle leaves out."""
        if self.started is None:
            return []
        cutoff = min(now, self.started + self.timing["ranking_deadline"]) - self.timing["ranking_margin"]
        held = {r for r, at in self.ranking_at.items() if at <= cutoff}
        return sorted(held - {x["ranker"] for x in bundle})

    def _take_proposal(self, now: int, header: dict, bundle: list):
        self._consider(now, header, bundle)

    def _consider(self, now: int, header: dict, bundle: list):
        """Accept a bundle of all n rankings at once; one of fewer only at the deadline, and only if it holds every
        ranking this member held in time; otherwise ask for a new primary."""
        v = header["view"]
        if len(bundle) < self.ctx.n and not self.rankings_due:
            self.pending[v] = (header, bundle)
            return
        missing = self._missing(now, bundle)
        if missing:
            self._log("bundle_incomplete", view=v, missing=missing)
            if self.decided is None:
                self._change_view(now, v + 1)
            return
        self._accept(now, header, bundle)

    def _new_view_ok(self, now: int, w: int, nv: dict) -> bool:
        if best_certificate(nv["view_changes"]) is not None:
            return True                            # a prepared bundle is carried as PBFT requires
        missing = self._missing(now, nv["bundle"])
        if missing:
            self._log("bundle_incomplete", view=w, missing=missing)
            if self.decided is None:
                self._change_view(now, w + 1)
            return False
        return True
