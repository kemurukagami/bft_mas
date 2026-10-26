"""Signed messages over TCP between the parties of a deployment (DECISIONS DEC-93).

A frame is a 4-byte big-endian length and that many bytes of canonical JSON (at most `MAX_FRAME`).
Each frame holds one envelope:

    {"v": 1, "from": party, "to": party, "boot": 16 hex, "seq": n, "task": id, "attempt": id,
     "type": message type, "body": {...}, "sig": Ed25519 signature of the rest}

A receiver accepts an envelope only if it is addressed to it, comes from a party of the deployment,
carries that party's valid signature, and has a sequence number above every one it accepted before
from the same sender and boot. `boot` is drawn when a transport starts, so a restarted sender is
not mistaken for a replay. The sender the receiver acts on is the one the signature proves, which
is what the protocol code calls the identity the transport authenticated.

Not provided yet: encryption (anyone on the path can read messages), retransmission (a message
that cannot be delivered is dropped and counted), and limits on unauthenticated connections.
"""

import asyncio
from collections import Counter, OrderedDict
import json
import secrets
import struct

from bft_mas.network.crypto import ENVELOPE, PrivateKey, is_hex, public_key, verify
from bft_mas.network.records import Endpoint
from bft_mas.workloads import canonical_bytes

MAX_FRAME = 4 * 1024 * 1024                 # bytes
FIELDS = frozenset({"v", "from", "to", "boot", "seq", "task", "attempt", "type", "body", "sig"})
MAX_BOOTS = 16                              # boots remembered per sender for replay checks
CONNECT_TIMEOUT_S = 1.0
CONNECT_RETRIES_S = (0.0, 0.05, 0.2)        # waits before each connection attempt
DOWN_FOR_S = 0.5                            # after failing to connect, drop messages to the peer this long


class _Malformed(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _Malformed("duplicate key")
        result[key] = value
    return result


def _no_number(token):
    raise _Malformed(f"not an integer: {token}")


def strict_loads(raw: bytes):
    """JSON without duplicate keys, floats, or NaN; _Malformed otherwise."""
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_float=_no_number,
                          parse_constant=_no_number)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise _Malformed(str(exc)) from exc


def frame(raw: bytes) -> bytes:
    return struct.pack(">I", len(raw)) + raw


class _Link:
    """The outbound connection to one peer and its queue; messages leave in the order sent."""

    def __init__(self, transport: "Transport", party: str):
        self.transport, self.party = transport, party
        self.queue: asyncio.Queue = asyncio.Queue()
        self.writer = None
        self.down_until = 0.0
        self._opening = asyncio.Lock()          # `connect` and the queue may both open the connection
        self.task = asyncio.get_running_loop().create_task(self._run())

    async def open(self) -> bool:
        async with self._opening:
            return await self._open()

    async def _open(self) -> bool:
        if self.writer is not None:
            return True
        loop = asyncio.get_running_loop()
        if loop.time() < self.down_until:
            return False
        endpoint = self.transport.endpoints[self.party]
        for wait in CONNECT_RETRIES_S:
            if wait:
                await asyncio.sleep(wait)
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(endpoint.host, endpoint.port),
                                                        CONNECT_TIMEOUT_S)
            except (OSError, asyncio.TimeoutError):
                continue
            self.writer = writer
            loop.create_task(self._watch(reader, writer))
            return True
        self.down_until = loop.time() + DOWN_FOR_S
        self.transport.log("connect_failed", party=self.party)
        return False

    async def _watch(self, reader, writer):
        """The peer never writes back: a read ends only when the connection closes."""
        try:
            await reader.read()
        except (OSError, ConnectionError):
            pass
        if self.writer is writer:
            self.writer = None
        writer.close()

    async def _write(self, data: bytes) -> bool:
        for _ in range(2):                  # once more on a fresh connection if the first one broke
            if not await self.open():
                return False
            writer = self.writer
            try:
                writer.write(data)
                await writer.drain()
                return True
            except (OSError, ConnectionError):
                writer.close()
                if self.writer is writer:
                    self.writer = None
        return False

    async def _run(self):
        while True:
            kind, data = await self.queue.get()
            try:
                if not await self._write(data):
                    self.transport.count("dropped", kind, len(data))
                    self.transport.log("message_dropped", party=self.party, type=kind, reason="UNREACHABLE")
            finally:
                self.queue.task_done()

    def close(self):
        self.task.cancel()
        if self.writer is not None:
            self.writer.close()
            self.writer = None


class Transport:
    """One party's end: a server for inbound envelopes and a link per peer for outbound ones.

    `deliver(sender, envelope)` is called on the event loop for every accepted envelope; `log(event,
    **detail)` records what the transport did. Exceptions raised by `deliver` are kept in `errors`.
    """

    def __init__(self, me: str, key: PrivateKey, endpoints: dict[str, Endpoint], deliver, log):
        if me not in endpoints or endpoints[me].public_key != key.public_hex:
            raise ValueError(f"{me}: the private key does not match the deployment's public key")
        self.me, self._key, self.endpoints = me, key, dict(endpoints)
        self._keys = {party: public_key(e.public_key) for party, e in endpoints.items()}
        self.deliver, self.log = deliver, log
        self.boot = secrets.token_hex(8)
        self._seq = Counter()                  # receiver -> last sequence number sent
        self._last: dict[str, OrderedDict] = {}       # sender -> {boot: highest sequence number accepted}
        self._links: dict[str, _Link] = {}
        self._server = None
        self._inbound: set = set()
        self.counts = {kind: Counter() for kind in ("sent", "received", "dropped")}
        self.bytes = {kind: Counter() for kind in ("sent", "received", "dropped")}
        self.rejected = Counter()              # reason -> envelopes refused
        self.errors: list[str] = []
        self.port = None

    def count(self, kind: str, type_: str, size: int):
        self.counts[kind][type_] += 1
        self.bytes[kind][type_] += size

    # -- inbound ---------------------------------------------------------------------------------

    async def listen(self, host: str, port: int) -> int:
        """Start accepting connections; returns the bound port (useful with port 0)."""
        self._server = await asyncio.start_server(self._serve, host, port)
        self.port = self._server.sockets[0].getsockname()[1]
        return self.port

    async def _serve(self, reader, writer):
        self._inbound.add(writer)
        try:
            while True:
                size = struct.unpack(">I", await reader.readexactly(4))[0]
                if size > MAX_FRAME:
                    self._reject("FRAME_TOO_LARGE")
                    break
                self.receive(await reader.readexactly(size))
        except (asyncio.IncompleteReadError, OSError, ConnectionError):
            pass
        finally:
            self._inbound.discard(writer)
            writer.close()

    def _reject(self, reason: str, **detail):
        self.rejected[reason] += 1
        self.log("envelope_rejected", reason=reason, **detail)

    def receive(self, raw: bytes):
        """Check one frame's envelope and hand it on if it is accepted."""
        try:
            envelope = strict_loads(raw)
        except _Malformed:
            return self._reject("MALFORMED")
        if not isinstance(envelope, dict) or set(envelope) != FIELDS or envelope["v"] != 1 or type(envelope["v"]) is not int:
            return self._reject("MALFORMED")
        sender, boot, seq = envelope["from"], envelope["boot"], envelope["seq"]
        if envelope["to"] != self.me:
            return self._reject("WRONG_RECEIVER")
        if not isinstance(sender, str) or sender not in self._keys or sender == self.me:
            return self._reject("UNKNOWN_SENDER")
        if (not is_hex(boot, 16) or type(seq) is not int or seq < 1 or not isinstance(envelope["body"], dict)
                or not all(isinstance(envelope[k], str) for k in ("task", "attempt", "type"))):
            return self._reject("MALFORMED", sender=sender)
        body = {k: v for k, v in envelope.items() if k != "sig"}
        if not verify(self._keys[sender], ENVELOPE, body, envelope["sig"]):
            return self._reject("BAD_SIGNATURE", sender=sender)
        boots = self._last.setdefault(sender, OrderedDict())
        if seq <= boots.get(boot, 0):
            return self._reject("REPLAYED", sender=sender, seq=seq)
        boots[boot] = seq
        boots.move_to_end(boot)
        if len(boots) > MAX_BOOTS:          # a sender that keeps inventing boots replays only its own messages
            boots.popitem(last=False)
        self.count("received", envelope["type"], len(raw))
        try:
            self.deliver(sender, envelope)
        except Exception as exc:              # a bug in the receiving code, never a property of the input
            self.errors.append(f"{type(exc).__name__}: {exc}")
            self.log("handler_error", sender=sender, type=envelope["type"], error=repr(exc))

    # -- outbound --------------------------------------------------------------------------------

    def _link(self, party: str) -> _Link:
        link = self._links.get(party)
        if link is None:
            link = self._links[party] = _Link(self, party)
        return link

    def send(self, to: str, type_: str, task: str, attempt: str, body: dict):
        """Sign and queue one message; it is dropped and counted if it cannot be delivered."""
        if to not in self.endpoints or to == self.me:
            raise ValueError(f"no such peer: {to}")
        self._seq[to] += 1
        envelope = {"v": 1, "from": self.me, "to": to, "boot": self.boot, "seq": self._seq[to], "task": task,
                    "attempt": attempt, "type": type_, "body": body}
        envelope["sig"] = self._key.sign(ENVELOPE, envelope)
        raw = canonical_bytes(envelope)
        if len(raw) > MAX_FRAME:
            self.count("dropped", type_, len(raw))
            self.log("message_dropped", party=to, type=type_, reason="FRAME_TOO_LARGE")
            return
        self.count("sent", type_, len(raw))
        self._link(to).queue.put_nowait((type_, frame(raw)))

    async def connect(self, party: str) -> bool:
        """Open the connection to a peer now; False if it cannot be reached."""
        return await self._link(party).open()

    async def flush(self, timeout_s: float = 5.0):
        """Wait until every queued message has been written or dropped."""
        links = list(self._links.values())
        if links:
            await asyncio.wait_for(asyncio.gather(*(link.queue.join() for link in links)), timeout_s)

    async def close(self):
        for link in self._links.values():
            link.close()
        self._links.clear()
        for writer in list(self._inbound):
            writer.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
