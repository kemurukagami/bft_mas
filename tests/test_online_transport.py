"""The networked runtime's transport (`network/transport.py`): signed envelopes over TCP, what a
receiver refuses, ordering, unreachable peers, and reconnection."""

import asyncio
import struct

import pytest

from bft_mas.interfaces.deployment import parse_deployment
from bft_mas.network.crypto import ENVELOPE, PrivateKey
from bft_mas.network.transport import MAX_FRAME, Transport, frame
from bft_mas.workloads import canonical_bytes

from online import deployment_document, new_keys, wait_until

ORCH, A1, A2 = "orchestrator", "agent:a1", "agent:a2"


class Pair:
    """The orchestrator's transport and agent a1's, listening on their deployment ports; a2 is deployed
    but not listening."""

    def __init__(self):
        self.keys = new_keys(("a1", "a2"))
        self.deployment = parse_deployment(deployment_document(self.keys))
        self.got, self.log = [], []
        self.orch = self.transport(ORCH, lambda s, e: None)
        self.a1 = self.transport(A1, lambda s, e: self.got.append((s, e)))

    def transport(self, party, deliver):
        return Transport(party, self.keys[party], self.deployment.parties, deliver,
                         lambda event, **d: self.log.append((party, event, d)))

    def port(self, party):
        return self.deployment.parties[party].port

    async def start(self):
        await self.orch.listen("127.0.0.1", self.port(ORCH))
        await self.a1.listen("127.0.0.1", self.port(A1))

    async def close(self):
        await self.orch.close()
        await self.a1.close()


def envelope(key: PrivateKey, sender=ORCH, to=A1, seq=1, boot="0" * 16, **changes) -> dict:
    env = {"v": 1, "from": sender, "to": to, "boot": boot, "seq": seq, "task": "t", "attempt": "att",
           "type": "request", "body": {"x": 1}}
    env.update(changes)
    env["sig"] = key.sign(ENVELOPE, env)
    return env


async def raw_send(port: int, *payloads: bytes, read=False):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    for payload in payloads:
        writer.write(frame(payload))
    await writer.drain()
    closed = None
    if read:
        closed = await asyncio.wait_for(reader.read(), 2.0) == b""
    writer.close()
    return closed


def run(test):
    async def main():
        pair = Pair()
        await pair.start()
        try:
            await test(pair)
        finally:
            await pair.close()
    asyncio.run(main())


def test_messages_arrive_in_order_with_the_authenticated_sender():
    async def test(pair):
        for i in range(100):
            pair.orch.send(A1, "request", "t", "att", {"i": i})
        await pair.orch.flush()
        await wait_until(lambda: len(pair.got) == 100)
        assert [e["body"]["i"] for _, e in pair.got] == list(range(100))
        assert {s for s, _ in pair.got} == {ORCH}
        assert [e["seq"] for _, e in pair.got] == list(range(1, 101))
        assert pair.orch.counts["sent"]["request"] == pair.a1.counts["received"]["request"] == 100
        assert pair.orch.bytes["sent"]["request"] == pair.a1.bytes["received"]["request"]
        assert not pair.a1.rejected and not pair.a1.errors
    run(test)


@pytest.mark.parametrize("case,reason", [
    ("other_key", "BAD_SIGNATURE"), ("tampered", "BAD_SIGNATURE"), ("wrong_receiver", "WRONG_RECEIVER"),
    ("unknown_sender", "UNKNOWN_SENDER"), ("from_itself", "UNKNOWN_SENDER"), ("not_json", "MALFORMED"),
    ("duplicate_key", "MALFORMED"), ("float", "MALFORMED"), ("missing_field", "MALFORMED"),
    ("extra_field", "MALFORMED"), ("version_true", "MALFORMED"), ("seq_zero", "MALFORMED"),
    ("body_list", "MALFORMED"), ("bad_boot", "MALFORMED"), ("not_object", "MALFORMED"),
])
def test_refused_envelopes(case, reason):
    async def test(pair):
        key = pair.keys[ORCH]
        if case == "other_key":
            raw = canonical_bytes(envelope(pair.keys[A2]))
        elif case == "tampered":
            raw = canonical_bytes({**envelope(key), "body": {"x": 2}})
        elif case == "wrong_receiver":
            raw = canonical_bytes(envelope(key, to=A2))
        elif case == "unknown_sender":
            raw = canonical_bytes(envelope(key, sender="agent:zz"))
        elif case == "from_itself":
            raw = canonical_bytes(envelope(pair.keys[A1], sender=A1))
        elif case == "not_json":
            raw = b"\xff not json"
        elif case == "duplicate_key":
            raw = canonical_bytes(envelope(key))[:-1] + b',"v":1}'
        elif case == "float":
            raw = canonical_bytes(envelope(key, body={"x": 1})).replace(b'"x":1', b'"x":1.5')
        elif case == "missing_field":
            raw = canonical_bytes({k: v for k, v in envelope(key).items() if k != "task"})
        elif case == "extra_field":
            raw = canonical_bytes({**envelope(key), "extra": 1})
        elif case == "version_true":
            raw = canonical_bytes(envelope(key, v=True))
        elif case == "seq_zero":
            raw = canonical_bytes(envelope(key, seq=0))
        elif case == "body_list":
            raw = canonical_bytes(envelope(key, body=[1]))
        elif case == "bad_boot":
            raw = canonical_bytes(envelope(key, boot="xyz"))
        else:
            raw = b"[1, 2]"
        await raw_send(pair.port(A1), raw)
        await wait_until(lambda: sum(pair.a1.rejected.values()) == 1)
        assert pair.a1.rejected == {reason: 1} and pair.got == []
    run(test)


def test_replays_are_refused_per_sender_and_boot():
    async def test(pair):
        key = pair.keys[ORCH]
        first, older = canonical_bytes(envelope(key, seq=5)), canonical_bytes(envelope(key, seq=4))
        fresh_boot = canonical_bytes(envelope(key, seq=1, boot="1" * 16))
        await raw_send(pair.port(A1), first, first, older, fresh_boot)
        await wait_until(lambda: len(pair.got) + sum(pair.a1.rejected.values()) == 4)
        assert pair.a1.rejected == {"REPLAYED": 2}
        assert [(e["boot"], e["seq"]) for _, e in pair.got] == [("0" * 16, 5), ("1" * 16, 1)]
    run(test)


def test_an_oversized_frame_closes_the_connection():
    async def test(pair):
        reader, writer = await asyncio.open_connection("127.0.0.1", pair.port(A1))
        writer.write(struct.pack(">I", MAX_FRAME + 1))
        await writer.drain()
        assert await asyncio.wait_for(reader.read(), 2.0) == b""
        writer.close()
        assert pair.a1.rejected == {"FRAME_TOO_LARGE": 1}
    run(test)


def test_an_unreachable_peer_drops_messages_and_says_so():
    async def test(pair):
        assert not await pair.orch.connect(A2)
        pair.orch.send(A2, "request", "t", "att", {})
        await pair.orch.flush()
        assert pair.orch.counts["dropped"]["request"] == 1
        assert any(event == "message_dropped" and d["party"] == A2 for _, event, d in pair.log)
        assert any(event == "connect_failed" for _, event, _ in pair.log)
    run(test)


def test_a_restarted_receiver_is_reached_again():
    async def test(pair):
        pair.orch.send(A1, "request", "t", "att", {"i": 1})
        await wait_until(lambda: len(pair.got) == 1)
        await pair.a1.close()
        restarted = pair.transport(A1, lambda s, e: pair.got.append((s, e)))
        await restarted.listen("127.0.0.1", pair.port(A1))
        try:
            await asyncio.sleep(0.05)          # the sender notices the closed connection
            pair.orch.send(A1, "request", "t", "att", {"i": 2})
            await wait_until(lambda: len(pair.got) == 2)
            assert pair.got[1][1]["body"] == {"i": 2}
        finally:
            await restarted.close()
    run(test)


def test_a_handler_error_is_recorded_not_raised():
    async def test(pair):
        def broken(sender, env):
            raise KeyError("bug")
        pair.a1.deliver = broken
        pair.orch.send(A1, "request", "t", "att", {})
        await wait_until(lambda: pair.a1.errors)
        assert pair.a1.errors == ["KeyError: 'bug'"]
    run(test)


def test_a_key_that_does_not_match_the_deployment_is_refused():
    pair = Pair()
    with pytest.raises(ValueError):
        Transport(A1, pair.keys[A2], pair.deployment.parties, None, None)
    with pytest.raises(ValueError):
        pair.orch.send("agent:zz", "request", "t", "att", {})
    with pytest.raises(ValueError):
        pair.orch.send(ORCH, "request", "t", "att", {})


def test_boots_remembered_per_sender_are_bounded(monkeypatch):
    import bft_mas.network.transport as transport

    monkeypatch.setattr(transport, "MAX_BOOTS", 3)

    async def test(pair):
        key = pair.keys[ORCH]
        frames = [canonical_bytes(envelope(key, boot=f"{i:016x}")) for i in range(6)]
        await raw_send(pair.port(A1), *frames)
        await wait_until(lambda: len(pair.got) == 6)
        assert list(pair.a1._last[ORCH]) == [f"{i:016x}" for i in (3, 4, 5)]
    run(test)
