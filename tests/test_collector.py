import pytest

from bft_mas.domain import Mode
from bft_mas.simulation.collector import CONTEXT, Collector
from bft_mas.workloads import ExactIntV1, canonical_bytes, digest

CONTEXT_VALUES = {"task_id": "t", "task_version": 1, "attempt_id": "att", "epoch": 1, "input_digest": "in",
                  "result_policy": "exact-int-v1", "agreement_backend": "central-sim-v1"}


def collector(mode=Mode.BFT, f=1, members=("a1", "a2", "a3", "a4")):
    return Collector("t", dict(CONTEXT_VALUES), members, mode, f, ExactIntV1())


def message(sender, value=21, changes=None):
    body = dict(CONTEXT_VALUES, sender=sender, output=canonical_bytes({"sum": value}).decode(),
                output_digest=digest({"sum": value}))
    body.update(changes or {})
    return body


@pytest.mark.parametrize("mode,f,size,needed", [(Mode.DIRECT, 0, 1, 1), (Mode.CFT, 0, 1, 1), (Mode.BFT, 0, 1, 1),
                                               (Mode.CFT, 1, 3, 2), (Mode.CFT, 2, 5, 3), (Mode.BFT, 1, 4, 3),
                                               (Mode.BFT, 2, 7, 5)])
def test_thresholds(mode, f, size, needed):
    members = tuple(f"a{i}" for i in range(size))
    c = collector(mode, f, members)
    assert c.threshold == needed
    for i, member in enumerate(members[:needed]):
        assert c.status() == "PENDING"
        assert c.receive(i, member, message(member)) == "VOTE"
    assert c.status() == "QUORUM"


def test_duplicates_and_equivocation_add_no_weight():
    c = collector()
    assert c.receive(0, "a1", message("a1")) == "VOTE"
    assert c.receive(1, "a1", message("a1")) == "DUPLICATE"
    assert c.receive(2, "a1", message("a1", value=99)) == "EQUIVOCATION"
    assert c.votes == {"a1": digest({"sum": 21})}               # the first valid result stays fixed
    assert c.duplicates == 1 and c.equivocations == [(2, "a1", digest({"sum": 99}))]


@pytest.mark.parametrize("sender,changes,reason", [
    ("a9", {}, "UNKNOWN_SENDER"),
    ("a2", {"sender": "a1"}, "SPOOFED_SENDER"),                  # a claimed identity grants nothing
    ("a2", {"attempt_id": "old"}, "WRONG_CONTEXT:attempt_id"),   # replay from another attempt
    ("a2", {"epoch": 2}, "WRONG_CONTEXT:epoch"),
    ("a2", {"epoch": True}, "WRONG_CONTEXT:epoch"),              # type-strict: true is not 1
    ("a2", {"input_digest": "other"}, "WRONG_CONTEXT:input_digest"),
    ("a2", {"task_version": "1"}, "WRONG_CONTEXT:task_version"),
    ("a2", {"agreement_backend": "pbft"}, "WRONG_CONTEXT:agreement_backend"),
    ("a2", {"output_digest": "0" * 64}, "OUTPUT_DIGEST_MISMATCH"),
    ("a2", {"output": "{"}, "MALFORMED_OUTPUT"),
    ("a2", {"output": 21}, "MALFORMED_MESSAGE"),
])
def test_invalid_messages_contribute_no_vote(sender, changes, reason):
    c = collector()
    assert c.receive(0, sender, message(sender, changes=changes)) == reason
    assert c.votes == {} and c.first_vote_at is None
    assert set(CONTEXT) == set(CONTEXT_VALUES)


def test_invalid_message_does_not_block_a_later_valid_one():
    c = collector()
    assert c.receive(0, "a2", message("a2", changes={"output": "garbage"})) == "MALFORMED_OUTPUT"
    assert c.receive(5, "a2", message("a2")) == "VOTE"
    assert c.first_vote_at == 5


def test_minority_disagreement_waits():
    c = collector()
    for member, value in (("a1", 21), ("a2", 99), ("a3", 21)):
        c.receive(0, member, message(member, value=value))
    assert c.status() == "PENDING"                               # a4 can still complete 21
    c.receive(1, "a4", message("a4"))
    assert c.status() == "QUORUM" and c.select_quorum(1) == digest({"sum": 21})


def test_fails_as_soon_as_no_value_can_reach_the_threshold():
    c = collector()
    c.receive(0, "a1", message("a1", value=1))
    c.receive(0, "a2", message("a2", value=2))
    assert c.status() == "PENDING"                               # 1 + 2 unfixed votes can still make 3
    c.receive(0, "a3", message("a3", value=3))
    assert c.status() == "IMPOSSIBLE"                            # before a4 votes (DEC-36)
    cft = collector(Mode.CFT, 1, ("a1", "a2", "a3"))
    cft.receive(0, "a1", message("a1", value=1))
    cft.receive(0, "a2", message("a2", value=2))
    assert cft.status() == "PENDING"
    cft.receive(0, "a3", message("a3", value=3))
    assert cft.status() == "IMPOSSIBLE"


def test_evidence_distinguishes_silence_invalid_and_conflict():
    c = collector()
    c.receive(0, "a1", message("a1"))
    c.receive(0, "a2", message("a2", value=7))
    c.receive(0, "a3", message("a3", changes={"output": "nope"}))
    evidence = c.evidence()
    assert evidence["silent_members"] == ["a4"]
    assert evidence["members_without_valid_vote"] == ["a3", "a4"]
    assert evidence["rejected"] == [{"at_us": 0, "sender": "a3", "reason": "MALFORMED_OUTPUT"}]
    assert sorted(evidence["vote_counts"].values()) == [1, 1] and evidence["quorum"] is None
