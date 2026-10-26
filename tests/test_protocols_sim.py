"""The `protocols-sim-v1` backend in the simulator (DECISIONS DEC-97, DEC-98): CFT committees run propose, amend,
rate (DESIGN.md section 9.8); BFT committees run rank, then agree (section 9.7) as under `rank-pbft-sim-v1`.

Timeline of the unmodified cft_par_f1 example (cft_f1's committee a1-a3, all in one region, 2 ms per message; a run
500 ms, a check and a ranking 200 ms, every time limit at its minimum): requests arrive at 12 ms, the leader a1's run
ends at 512 ms, the ballots arrive at 514 ms, the checks end at 714 ms, the first approval reaches a1 at 716 ms (with
a1's own vote, f + 1 = 2), the store arrives at 718 ms, the acknowledgement at 720 ms, and the answer reaches the
client at 722 ms: DESIGN 9.8's normal case. Only a1 runs the task.
"""

import pytest

from bft_mas.domain import InputError
from bft_mas.interfaces.simulation import parse_simulation
from bft_mas.workloads import digest

from test_simulation import crash, events, member, run, task, wrong

SUM = {"sum": 40}


def protocol(result):
    return task(result)["evidence"]["protocol"]


def test_normal_case_timeline_and_messages(envelope):
    result = run(envelope("cft_par_f1"))
    t = task(result)
    assert result.run_status == "COMPLETED" and t["state"] == "SUCCEEDED" and t["agreement_backend"] == "protocols-sim-v1"
    assert t["decided_at_us"] == 722_000
    assert t["committed"]["output"] == SUM and t["harness"]["correct"]
    assert protocol(result)["answer"]["how"] == "vote" and protocol(result)["answer"]["view"] == 0
    # 6n - 4 = 14 messages from the dispatch to the reply, then completion notices and the decision notice. The
    # followers learn of the answer from the decided notice, after the client: at 724 ms the client's decision
    # notice reaches the orchestrator just before their completions, so its usual cleanup sends them a cancel, and
    # the run closes (every hold released) with both cancels still in flight.
    sent = result.metrics["messages"]["sent"]
    assert sent == {"request": 3, "ballot": 2, "verdict": 2, "store": 2, "ack": 2, "decided": 2, "reply": 1,
                    "completion": 3, "decision": 1, "cancel": 2}
    assert [m["type"] for m in result.diagnostics["undelivered_messages"]] == ["cancel", "cancel"]
    assert [e["agent_id"] for e in events(result, "work_started")] == ["a1"]        # only the leader runs the task
    m = result.memberships[0]
    assert (m["reply_threshold"], m["leaders"]) == (1, ["a1", "a2", "a3"])
    assert all(member(result, a)["release_reason"] == "COMPLETION_NOTICE" for a in ("a1", "a2", "a3"))


def test_runs_are_deterministic(envelope):
    first, second = run(envelope("cft_par_f1")), run(envelope("cft_par_f1"))
    assert first.journal == second.journal and first.tasks == second.tasks


def test_a_wrong_leader_output_goes_to_the_amendment_round(envelope):
    # a1's run gives a wrong sum; both followers reject and write their own (right) versions, which win the ranking:
    # verdicts reach a1 at 716 ms, ranking requests arrive at 718 ms, rankings end at 916/918 ms, the store at 922 ms,
    # the answer at 926 ms (DESIGN 9.8's amendment round)
    result = run(envelope("cft_par_f1"), [wrong("a1")])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == SUM and t["harness"]["correct"]
    assert protocol(result)["answer"]["how"] == "ranking" and t["decided_at_us"] == 926_000
    sent = result.metrics["messages"]["sent"]
    assert sent["version"] == 4 and sent["rank_request"] == 2 and sent["ranking"] == 2


def test_a_leader_that_crashes_before_its_ballot_makes_the_one_second_deadline_too_short(envelope):
    # the followers' waits end at 516 ms, a2 takes over at 518 ms and its own run ends at 1,018 ms (DESIGN 9.8)
    result = run(envelope("cft_par_f1"), [crash("a1", at=100)])
    assert (task(result)["state"], task(result)["reason"]) == ("EXPIRED", "NO_DECISION_BY_DEADLINE")


def test_a_leader_that_crashes_before_its_ballot_is_replaced_with_a_longer_deadline(envelope):
    data = envelope("cft_par_f1")
    data["planning"]["tasks"][0]["deadline_at"] = "2026-09-28T12:00:02Z"
    result = run(data, [crash("a1", at=100)])
    t = task(result)
    # a2 runs from 518 to 1,018 ms; ballot 1,020, a3's check ends 1,220, its approval 1,222, store 1,224, ack 1,226
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 1_228_000 and t["committed"]["output"] == SUM
    assert protocol(result)["answer"]["view"] == 1
    assert [e["agent_id"] for e in events(result, "work_started")] == ["a1", "a2"]
    assert t["harness"]["faulty_members"] == ["a1"] and t["harness"]["within_assumptions"]


def test_the_bft_side_is_unchanged(envelope):
    data = envelope("bft_rank_f1")
    data["simulation"]["agreement_backend"] = "protocols-sim-v1"
    data["simulation"]["propose_amend_rate"] = envelope("cft_par_f1")["simulation"]["propose_amend_rate"]
    result = run(data)
    assert task(result)["decided_at_us"] == 724_000 and task(result)["agreement_backend"] == "protocols-sim-v1"


@pytest.mark.parametrize("change, path", [
    (lambda s: s.pop("propose_amend_rate"), "simulation"),
    (lambda s: s.pop("rank_pbft"), "simulation"),
    (lambda s: s["propose_amend_rate"].update(store_wait_ms=0), "simulation.propose_amend_rate.store_wait_ms"),
    (lambda s: s["propose_amend_rate"].pop("check_ms"), "simulation.propose_amend_rate"),
    (lambda s: s.update(agreement_backend="rank-pbft-sim-v1"), "simulation.propose_amend_rate"),
])
def test_settings_errors(envelope, change, path):
    data = envelope("cft_par_f1")
    change(data["simulation"])
    with pytest.raises(InputError) as error:
        parse_simulation(data)
    assert error.value.path == path


def test_settings_keep_other_envelopes_identities(envelope):
    plain = parse_simulation(envelope("cft_f1")).normalized()
    assert "propose_amend_rate" not in plain["simulation"]
    with_settings = parse_simulation(envelope("cft_par_f1")).normalized()
    assert with_settings["simulation"]["propose_amend_rate"]["check_ms"] == 200
