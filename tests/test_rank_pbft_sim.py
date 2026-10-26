"""The `rank-pbft-sim-v1` backend in the simulator (DESIGN.md section 9.7; DECISIONS DEC-68, DEC-69).

Timeline of the unmodified bft_rank_f1 example (bft_f1's committee a1-a4, all in `east`, 2 ms per
message; ranking 200 ms, output wait 600 ms, ranking wait 50 ms, view timer 200 ms): requests
arrive at 12 ms, runs end at 512 ms, every output has arrived at 514 ms, rankings end at 714 ms
and reach the primary a1 at 716 ms, the pre-prepare arrives at 718 ms, prepares at 720 ms, commits
at 722 ms (every member decides), and the replies reach the client at 724 ms.
"""

import pytest

from bft_mas.workloads import digest

from test_simulation import crash, events, member, planned, run, task

SUM = {"sum": 21}


def byzantine(agent, **behavior):
    return {"id": f"byz-{agent}", "kind": "byzantine", "task_id": "task-1", "agent_id": agent, **behavior}


def protocol(result):
    return task(result)["evidence"]["protocol"]


def decisions(result, members=("a1", "a2", "a3", "a4")):
    return {m: protocol(result)["members"][m]["decided"] for m in members}


def test_normal_case_timeline_and_messages(envelope):
    result = run(envelope("bft_rank_f1"))
    t = task(result)
    assert result.run_status == "COMPLETED" and t["state"] == "SUCCEEDED" and t["agreement_backend"] == "rank-pbft-sim-v1"
    # The planner's estimate prices the protocol's fault-free path: 10 + 502 + 200 + 9 x 2 + 2 + 100 ms of processing,
    # which the simulator does not spend.
    assert t["decided_at_us"] == 724_000 and t["estimated_latency_ms"] == 832
    assert t["committed"]["output"] == SUM and t["harness"]["correct"]
    assert result.metrics["messages"]["sent"] == {"request": 4, "output": 12, "ranking": 3, "pre_prepare": 3,
                                                  "prepare": 9, "commit": 12, "reply": 4, "completion": 4, "decision": 1}
    assert {d["view"] for d in decisions(result).values()} == {0}
    assert len({d["bundle_digest"] for d in decisions(result).values()}) == 1
    rule = protocol(result)["rule"]
    assert rule["result"] == digest(SUM) and rule["candidates"][digest(SUM)]["places"] == [1, 1, 1, 1]
    m = result.memberships[0]
    assert (m["threshold"], m["reply_threshold"], m["primaries"]) == (3, 2, ["a1", "a2", "a3", "a4"])
    assert t["evidence"]["threshold"] == 2 and t["evidence"]["quorum"]["at_us"] == 724_000
    # Every member reports completion after deciding; every hold is released by its notice.
    assert all(member(result, a)["release_reason"] == "COMPLETION_NOTICE" for a in ("a1", "a2", "a3", "a4"))
    assert [e["detail"]["outcome"] for e in events(result, "completion_received")] == ["decided"] * 4


def test_runs_are_deterministic(envelope):
    first, second = run(envelope("bft_rank_f1")), run(envelope("bft_rank_f1"))
    assert first.journal == second.journal and first.tasks == second.tasks


def test_a_silent_primary_is_replaced_in_time(envelope):
    result = run(envelope("bft_rank_f1"), [byzantine("a1", silent_primary=True)])
    t = task(result)
    # View timers end at 914 ms; a2 forms view 1 at 916 ms; replies reach the client at 924 ms.
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 924_000 and t["harness"]["correct"]
    assert {d["view"] for d in decisions(result, ("a2", "a3", "a4")).values()} == {1}
    assert t["harness"]["malicious_members"] == ["a1"] and t["harness"]["within_assumptions"]


def test_a_crashed_primary_with_these_limits_misses_the_deadline(envelope):
    # Without a1's output the others rank only when the output wait ends (612 ms); their view timers
    # end at 1,012 ms, after the 1,000 ms deadline: the worst case does not fit (DEC-63).
    result = run(envelope("bft_rank_f1"), [crash("a1")])
    assert (task(result)["state"], task(result)["reason"]) == ("EXPIRED", "NO_DECISION_BY_DEADLINE")


def test_a_crashed_primary_with_shorter_limits(envelope):
    data = envelope("bft_rank_f1")
    data["simulation"]["rank_pbft"].update(output_wait_ms=505, view_timeout_ms=100)
    result = run(data, [crash("a1")])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"] and t["harness"]["faulty_members"] == ["a1"]
    assert {d["view"] for d in decisions(result, ("a2", "a3", "a4")).values()} == {1}


def test_an_equivocating_primary_is_exposed(envelope):
    data = envelope("bft_rank_f1")
    data["simulation"]["rank_pbft"]["ranking_wait_ms"] = 0
    result = run(data, [byzantine("a1", equivocate={"to": ["a2"], "omit": ["a3"]})])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"]
    proofs = {m: protocol(result)["members"][m]["proofs"] for m in ("a2", "a3", "a4")}
    assert all(p and p[0] == {"view": 0, "kind": "two_headers"} for p in proofs.values())
    assert events(result, "equivocated", agent_id="a1")


def test_a_forged_prepare_frames_no_one(envelope):
    result = run(envelope("bft_rank_f1"), [byzantine("a4", forge_prepare=True)])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 724_000
    members = protocol(result)["members"]
    assert all(members[m]["forged_prepares_from"] == ["a4"] and not members[m]["proofs"] for m in ("a1", "a2", "a3"))


def test_a_wrong_output_ranked_first_by_its_author_does_not_win(envelope):
    wrong = {"id": "w", "kind": "result", "task_id": "task-1", "agent_id": "a4", "messages": [{"output": '{"sum":99}'}]}
    result = run(envelope("bft_rank_f1"), [wrong, byzantine("a4", favor=["a4"])])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == SUM
    rule = protocol(result)["rule"]
    assert rule["candidates"][digest({"sum": 99})]["places"] == [2, 2, 2, 1]


def test_an_author_that_sends_two_outputs_is_left_out(envelope):
    outputs = [{"to": ["a1", "a2"], "output": '{"sum":98}'}, {"to": ["a3"], "output": '{"sum":99}'}]
    result = run(envelope("bft_rank_f1"), [byzantine("a4", outputs=outputs)])
    assert task(result)["state"] == "SUCCEEDED" and task(result)["committed"]["output"] == SUM
    assert protocol(result)["rule"]["excluded_authors"] == ["a4"]


def test_a_dropped_output_and_a_partition_between_members(envelope):
    # a4's output to a1 is lost, so a1 ranks when its output wait ends (612 ms) and proposes at 812 ms.
    drop = {"id": "d", "kind": "drop", "message": {"type": "output", "task_id": "task-1", "agent_id": "a4", "to": "a1"}}
    result = run(envelope("bft_rank_f1"), [drop])
    assert task(result)["decided_at_us"] == 820_000 and result.diagnostics["unused_faults"] == []
    cut = {"id": "p", "kind": "partition", "links": [{"from": "agent:a2", "to": "agent:a3"},
                                                    {"from": "agent:a3", "to": "agent:a2"}],
           "start_ms": 0, "end_ms": 5000}
    result = run(envelope("bft_rank_f1"), [cut])
    assert task(result)["state"] == "SUCCEEDED" and task(result)["harness"]["network_faults"] == ["p"]


def test_other_modes_keep_the_central_collector(envelope):
    data = envelope("cft_f1")
    data["simulation"].update(agreement_backend="rank-pbft-sim-v1", rank_pbft={
        "ranking_ms": 1, "output_wait_ms": 1, "ranking_wait_ms": 1, "view_timeout_ms": 1})
    faults = [byzantine("a1", silent_primary=True),
              {"id": "i", "kind": "inject", "task_id": "task-1", "agent_id": "a1", "at_ms": 0, "output": "{}"}]
    result = run(data, faults)
    t = task(result)
    assert t["agreement_backend"] == "central-sim-v1" and t["decided_at_us"] == 564_000 and "protocol" not in t["evidence"]
    assert result.diagnostics["unused_faults"] == ["byz-a1"]


def test_an_injected_result_does_not_apply_to_a_protocol_task(envelope):
    inject = {"id": "i", "kind": "inject", "task_id": "task-1", "agent_id": "a1", "at_ms": 0, "output": "{}"}
    result = run(envelope("bft_rank_f1"), [inject])
    assert events(result, "inject_not_applicable") and result.diagnostics["unused_faults"] == ["i"]
    assert task(result)["decided_at_us"] == 724_000


def test_cancel_stops_the_members(envelope):
    result = run(envelope("bft_rank_f1"), [{"id": "c", "kind": "cancel", "task_id": "task-1", "at_ms": 600}])
    assert (task(result)["state"], task(result)["reason"]) == ("CANCELLED", "SCRIPTED_CANCELLATION")
    assert not any(d for d in decisions(result).values())
    assert result.metrics["messages"]["sent"].get("pre_prepare", 0) == 0


@pytest.mark.parametrize("skip", [["reply"], ["commit"], ["prepare", "commit", "reply", "view_change"]])
def test_one_member_that_withholds_messages(envelope, skip):
    result = run(envelope("bft_rank_f1"), [byzantine("a3", skip=skip)])
    assert task(result)["state"] == "SUCCEEDED" and task(result)["committed"]["output"] == SUM


def test_two_liars_exceed_the_bound(envelope):
    # f = 1, but a1 and a2 both lie: they withhold their commits from the honest a3 and a4, which never
    # decide, and the client accepts the f+1 = 2 replies of the two liars. Here they happen to reply
    # with the right sum; with more than f liars nothing guarantees that.
    faults = [byzantine("a1", silent_primary=True, skip=["commit", "view_change"]),
              byzantine("a2", skip=["commit", "view_change", "prepare"])]
    result = run(envelope("bft_rank_f1"), faults)
    t = task(result)
    assert t["harness"]["exceeds_fault_bound"] and not t["harness"]["within_assumptions"]
    assert decisions(result, ("a3", "a4")) == {"a3": None, "a4": None}
    assert sorted(t["evidence"]["replies"]) == ["a1", "a2"] and t["state"] == "SUCCEEDED"
