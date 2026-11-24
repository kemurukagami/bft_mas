"""The BFT protocol with rankings broadcast (`protocols/bft_rank_broadcast.py`, DESIGN.md section 9.7, DEC-153),
on `test_bft_protocol`'s small network. Its random-schedule tests (safety, and a decision once the network is
timely) run this variant too."""

import pytest

from bft_mas.protocols import bft_rank_broadcast
from bft_mas.protocols.bft import Context, Keys, primaries
from bft_mas.workloads import digest

from test_bft_protocol import POLICY, TIMING, TIMING_BROADCAST, Net, byz, quality_judge


def bundle_rankers(net, member):
    m = net.members[member]
    return {r["ranker"] for r in m.bundles[m.decided[1]]}


def test_the_normal_case_decides_with_rankings_to_every_member():
    net = Net(quality={"a2": 5}, broadcast=True).run()
    assert len(net.bundles()) == 1 and len(net.decided) == 4 and net.result == digest({"answer": "a2"})
    n = 4
    # every ranking to every member, and each backup forwards the other backups' rankings to the primary
    assert net.sent["ranking"] == n * (n - 1) + (n - 1) * (n - 2)
    assert {k: v for k, v in net.sent.items() if k != "ranking"} == {
        "output": n * (n - 1), "pre_prepare": n - 1, "prepare": (n - 1) ** 2, "commit": n * (n - 1), "reply": n}
    assert not net.logged("view_change") and not net.logged("bundle_incomplete")
    assert len(bundle_rankers(net, "a2")) == n                         # all n rankings, proposed at once


def test_the_fault_free_decision_is_as_early_as_with_rankings_to_the_primary():
    one, other = Net(quality={"a2": 5}).run(), Net(quality={"a2": 5}, broadcast=True).run()
    assert one.accepted_at == other.accepted_at and one.result == other.result


@pytest.mark.parametrize("f", [1, 2])
def test_a_primary_that_leaves_out_honest_rankings_is_replaced(f):
    ids = [f"a{i}" for i in range(1, 3 * f + 2)]
    honest = ids[1:]
    left_out = tuple(ids[1:1 + f])
    plain = Net(f=f, behaviors={"a1": byz("a1", omit=left_out)}).run()
    assert {plain.members[m].decided[0] for m in honest} == {0}        # rankings to the primary: its choice stands
    assert not bundle_rankers(plain, "a2") & set(left_out)
    net = Net(f=f, behaviors={"a1": byz("a1", omit=left_out)}, broadcast=True).run()
    assert all(net.members[m].decided and net.members[m].decided[0] == 1 for m in honest)
    assert len(net.bundles(liars=("a1",))) == 1 and net.accepted_at is not None
    assert set(left_out) <= bundle_rankers(net, "a2")
    assert {m for _, m, _ in net.logged("bundle_incomplete")} == set(honest)
    # the check waits for the deadline: no honest member refuses before it
    assert min(t for t, _, _ in net.logged("bundle_incomplete")) >= TIMING_BROADCAST["ranking_deadline"]


def test_a_ranking_kept_from_the_primary_reaches_it_forwarded():
    # a4 sends its ranking to a2 and a3 but not to the primary a1. Without forwarding, a2 and a3 would
    # refuse a1's bundle; with it, a1 holds all n rankings and nothing is refused.
    delay = lambda kind, s, r: None if (kind, s, r) == ("ranking", "a4", "a1") else 1_000
    net = Net(delay=delay, broadcast=True).run()
    assert all(net.members[m].decided[0] == 0 for m in ("a1", "a2", "a3"))
    assert not net.logged("bundle_incomplete") and not net.logged("view_change")
    assert "a4" in bundle_rankers(net, "a1")


def test_different_rankings_to_different_members_are_not_refused():
    # a4 lies: its own ranking goes to the primary a1 only, and a2 and a3 get a different one it signed (its
    # own output last). The check is per ranker, so whichever one a1 bundles, nobody refuses it.
    delay = lambda kind, s, r: None if kind == "ranking" and s == "a4" and r != "a1" else 1_000
    net = Net(delay=delay, broadcast=True)
    net.run(until=200_000)                                         # every member holds every output by now
    a4 = net.members["a4"]
    assert a4.ranking is not None
    other = net.keys.signer("a4").sign(net.ctx.stamp("ranking", ranker="a4", order=list(reversed(a4.ranking["order"]))))
    assert other != a4.ranking
    for r in ("a2", "a3"):
        net._push(net.queue[0][0], r, "message", ("a4", "ranking", {"ranking": other}))
    net.run()
    assert all(net.members[m].decided[0] == 0 for m in ("a1", "a2", "a3"))
    assert not net.logged("bundle_incomplete") and not net.logged("view_change")


def test_an_honest_primary_without_a_silent_members_ranking_is_accepted():
    # a4 never sends its ranking: a1 proposes at the deadline with 2f + 1 rankings, and the others accept.
    net = Net(behaviors={"a4": byz("a4", skip=("ranking",))}, broadcast=True).run()
    assert all(net.members[m].decided[0] == 0 for m in ("a1", "a2", "a3"))
    assert {m for _, m, _ in net.logged("bundle_incomplete")} <= {"a4"}      # only a4 misses its own ranking
    assert net.accepted_at >= TIMING_BROADCAST["ranking_deadline"]


def test_a_ranking_that_arrives_inside_the_margin_does_not_count():
    # a4's ranking reaches a2 and a3 30 ms before the deadline, inside the 60 ms margin; their forwards reach
    # the primary a1 50 ms later, after it proposed without it at the deadline. a2 and a3 accept, since a
    # ranking that arrived inside the margin need not be in the bundle.
    deadline, margin = TIMING_BROADCAST["ranking_deadline"], TIMING_BROADCAST["ranking_margin"]
    late = deadline - margin // 2

    def delay(kind, s, r):
        if kind == "ranking" and r == "a1":
            return 50_000
        return 1_000
    net = Net(behaviors={"a4": byz("a4", skip=("ranking",))}, delay=delay, broadcast=True)
    net.run(until=200_000)
    ranking = net.keys.signer("a4").sign(net.ctx.stamp("ranking", ranker="a4", order=[]))
    for r in ("a2", "a3"):
        net._push(late, r, "message", ("a4", "ranking", {"ranking": ranking}))
    net.run()
    assert all(net.members[m].decided[0] == 0 for m in ("a1", "a2", "a3"))
    assert "a4" not in bundle_rankers(net, "a2")
    assert not [m for _, m, _ in net.logged("bundle_incomplete") if m in ("a2", "a3")]


def test_two_liar_primaries_in_a_row_are_both_replaced():
    # f = 2: a1 and a2 lie and both leave out a3's and a4's rankings, a1 in view 0 and a2 in view 1.
    left_out = ("a3", "a4")
    behaviors = {m: byz(m, omit=left_out) for m in ("a1", "a2")}
    net = Net(f=2, behaviors=behaviors, broadcast=True).run()
    honest = ["a3", "a4", "a5", "a6", "a7"]
    assert all(net.members[m].decided and net.members[m].decided[0] == 2 for m in honest)   # a3 leads view 2
    assert len(net.bundles(liars=("a1", "a2"))) == 1 and net.accepted_at is not None
    assert set(left_out) <= bundle_rankers(net, "a5")
    assert {d["view"] for _, m, d in net.logged("bundle_incomplete") if m in honest} == {0, 1}


def test_the_timing_needs_the_deadline_and_the_margin():
    ids = ("a1", "a2", "a3", "a4")
    ctx = Context("t1", "att1", ids, primaries(ids, "a1"), 1, POLICY)
    with pytest.raises(ValueError, match="ranking_deadline, ranking_margin"):
        bft_rank_broadcast.Member(ctx, "a1", Keys("s", ids), TIMING, quality_judge({}))


# -- in the simulator and on real nodes: `rank_pbft.broadcast` selects the variant ------------------------------

BROADCAST = {"ranking_deadline_ms": 740, "ranking_margin_ms": 20}


def broadcast_envelope(envelope, settings=BROADCAST):
    data = envelope("bft_rank_f1")
    data["simulation"]["rank_pbft"]["broadcast"] = dict(settings)
    return data


def sim_byzantine(agent, **behavior):
    return {"id": f"byz-{agent}", "kind": "byzantine", "task_id": "task-1", "agent_id": agent, **behavior}


def test_the_simulator_runs_the_variant_as_early_as_the_plain_protocol(envelope):
    from test_simulation import run, task
    result = run(broadcast_envelope(envelope))
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["agreement_backend"] == "rank-pbft-sim-v1"
    assert t["decided_at_us"] == 724_000                         # as test_rank_pbft_sim's timeline
    sent = result.metrics["messages"]["sent"]
    assert sent["ranking"] == 4 * 3 + 3 * 2 and sent["pre_prepare"] == 3 and sent["prepare"] == 9


def test_the_simulator_replaces_a_primary_that_leaves_out_an_honest_ranking(envelope):
    from test_simulation import run, task
    plain = task(run(envelope("bft_rank_f1"), [sim_byzantine("a1", omit=["a2"])]))
    assert plain["state"] == "SUCCEEDED"
    assert {m["decided"]["view"] for a, m in plain["evidence"]["protocol"]["members"].items() if a != "a1"} == {0}
    t = task(run(broadcast_envelope(envelope), [sim_byzantine("a1", omit=["a2"])]))
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"]
    members = t["evidence"]["protocol"]["members"]
    assert {members[a]["decided"]["view"] for a in ("a2", "a3", "a4")} == {1}
    assert t["decided_at_us"] > 12_000 + BROADCAST["ranking_deadline_ms"] * 1000     # refused at the deadline


def test_inputs_without_broadcast_keep_their_identities(envelope):
    from bft_mas.interfaces.simulation import parse_simulation
    plain = parse_simulation(envelope("bft_rank_f1"))
    assert "broadcast" not in plain.normalized()["simulation"]["rank_pbft"] and plain.rank_pbft.broadcast is None
    other = parse_simulation(broadcast_envelope(envelope))
    assert other.normalized()["simulation"]["rank_pbft"]["broadcast"] == BROADCAST
    assert other.simulation_id != plain.simulation_id


@pytest.mark.parametrize("settings, path", [
    ({"ranking_deadline_ms": 0, "ranking_margin_ms": 0}, "simulation.rank_pbft.broadcast.ranking_deadline_ms"),
    ({"ranking_deadline_ms": 100, "ranking_margin_ms": 100}, "simulation.rank_pbft.broadcast.ranking_margin_ms"),
    ({"ranking_deadline_ms": 100, "ranking_margin_ms": -1}, "simulation.rank_pbft.broadcast.ranking_margin_ms"),
    ({"ranking_deadline_ms": 100}, "simulation.rank_pbft.broadcast"),
    ({"ranking_deadline_ms": 100, "ranking_margin_ms": 10, "extra": 1}, "simulation.rank_pbft.broadcast"),
])
def test_bad_broadcast_settings_are_rejected(envelope, settings, path):
    from bft_mas.domain import InputError
    from bft_mas.interfaces.simulation import parse_simulation
    with pytest.raises(InputError) as raised:
        parse_simulation(broadcast_envelope(envelope, settings))
    assert raised.value.path == path


NET_BROADCAST = {"ranking_deadline_ms": 1500, "ranking_margin_ms": 100}


def test_real_nodes_run_the_variant():
    from online import batch, run_cluster
    run_batch = batch("bft_f1", deadline_s=5, timing={"broadcast": NET_BROADCAST})
    assert run_batch.rank_pbft.broadcast.ranking_deadline_ms == 1500
    cluster, result = run_cluster(run_batch)
    t = result.tasks[0]
    assert result.run_status == "COMPLETED" and t["state"] == "SUCCEEDED" and t["harness"]["correct"]
    assert cluster.sent()["ranking"] == 4 * 3 + 3 * 2
    assert all(d["view"] == 0 for a in ("a1", "a2", "a3", "a4") for d in
               [e["detail"] for e in cluster.events("decided", a)])
    assert not cluster.errors() and not cluster.rejected()


def test_real_nodes_replace_a_primary_that_leaves_out_an_honest_ranking():
    from online import batch, run_cluster
    run_batch = batch("bft_f1", deadline_s=5, timing={"view_timeout_ms": 4000, "broadcast": NET_BROADCAST})
    cluster, result = run_cluster(run_batch, behaviors={"a1": byz("a1", omit=("a2",))})
    assert result.run_status == "COMPLETED" and result.tasks[0]["harness"]["correct"]
    views = {a: [e["detail"]["view"] for e in cluster.events("decided", a)] for a in ("a2", "a3", "a4")}
    assert views == {"a2": [1], "a3": [1], "a4": [1]}
    assert cluster.events("bundle_incomplete")


def test_a_batch_with_bad_broadcast_settings_is_rejected():
    from bft_mas.domain import InputError
    from online import batch
    with pytest.raises(InputError) as raised:
        batch("bft_f1", timing={"broadcast": {"ranking_deadline_ms": 10, "ranking_margin_ms": 10}})
    assert raised.value.path == "runtime.rank_pbft.broadcast.ranking_margin_ms"
