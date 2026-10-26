"""Ed25519 keys and signatures for the networked runtime (DECISIONS DEC-93). The only module that
imports `cryptography`.

One key per party (the orchestrator and each agent) signs two kinds of things, each under its own
prefix so that a signature of one kind is never valid as the other:

- envelopes: every message on the wire (`transport.py`), so the receiver knows who sent it;
- protocol records: outputs, rankings, headers, prepares, commits, view changes and replies of the
  BFT protocol (`simulation/rank_pbft.py`), which members forward inside bundles and proofs, so a
  third member must be able to check them. Keyed hashes cannot do that between parties that do not
  trust each other; public-key signatures can.

`PublicKeys` and `Ed25519Signer` have the interfaces of the simulator's `Keys` and `Signer`.
"""

from hashlib import sha256
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from bft_mas.workloads import canonical_bytes

ENVELOPE = b"bft-mas/envelope/v1\x00"
PROTOCOL = b"bft-mas/protocol/v1\x00"
HEX = frozenset("0123456789abcdef")


def is_hex(value, length: int) -> bool:
    return isinstance(value, str) and len(value) == length and set(value) <= HEX


def public_key(hex_key: str) -> Ed25519PublicKey:
    """The public key written as 64 lowercase hex digits; ValueError if it is not one."""
    if not is_hex(hex_key, 64):
        raise ValueError("expected 64 lowercase hexadecimal digits")
    return Ed25519PublicKey.from_public_bytes(bytes.fromhex(hex_key))


class PrivateKey:
    """A party's private key. Written to disk as its 32-byte seed in hex (`interfaces/deployment.py`)."""

    def __init__(self, key: Ed25519PrivateKey):
        self._key = key
        self.public_hex = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()

    @classmethod
    def generate(cls) -> "PrivateKey":
        return cls(Ed25519PrivateKey.from_private_bytes(secrets.token_bytes(32)))

    @classmethod
    def from_seed_hex(cls, seed: str) -> "PrivateKey":
        if not is_hex(seed, 64):
            raise ValueError("expected 64 lowercase hexadecimal digits")
        return cls(Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed)))

    def seed_hex(self) -> str:
        return self._key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex()

    def sign(self, prefix: bytes, obj) -> str:
        return self._key.sign(prefix + canonical_bytes(obj)).hex()


def verify(key: Ed25519PublicKey, prefix: bytes, obj, sig) -> bool:
    if not is_hex(sig, 128):
        return False
    try:
        key.verify(bytes.fromhex(sig), prefix + canonical_bytes(obj))
        return True
    except (InvalidSignature, TypeError, ValueError):
        return False


class PublicKeys:
    """Checks protocol signatures of the members it knows; it cannot sign (`signer` raises)."""

    CACHE = 65_536            # verified (member, record, signature) triples kept; cleared when full

    def __init__(self, keys: dict[str, str]):
        self._keys = {member: public_key(k) for member, k in keys.items()}
        self._seen: dict[tuple, bool] = {}

    def signer(self, member: str):
        raise RuntimeError("a networked node signs only with its own private key")

    def verify(self, member, obj, sig) -> bool:
        key = self._keys.get(member) if isinstance(member, str) else None
        if key is None or not isinstance(sig, str):
            return False
        try:
            raw = canonical_bytes(obj)
        except (TypeError, ValueError):
            return False
        # A bundle's signatures are checked again in every prepare, certificate and view change.
        index = (member, sha256(raw).digest(), sig)
        if index not in self._seen:
            if len(self._seen) >= self.CACHE:
                self._seen.clear()
            self._seen[index] = verify(key, PROTOCOL, obj, sig)
        return self._seen[index]


class Ed25519Signer:
    """Signs protocol records as one member, like the simulator's `Signer`."""

    def __init__(self, member: str, key: PrivateKey):
        self.member, self._key = member, key

    def sign(self, obj) -> dict:
        """`obj` with its signature added under "sig"."""
        return {**obj, "sig": self._key.sign(PROTOCOL, obj)}
