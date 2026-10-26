"""Ed25519 keys and signatures of the networked runtime (`network/crypto.py`), and the BFT protocol's
state machine running on them instead of the simulator's keyed hashes."""

import random

import pytest

from bft_mas.network.crypto import ENVELOPE, PROTOCOL, Ed25519Signer, PrivateKey, PublicKeys, public_key, verify
from bft_mas.simulation.rank_pbft import valid_ranking

from test_rank_pbft import Net, byz


def keyring(f=1):
    ids = [f"a{i}" for i in range(1, 3 * f + 2)]
    keys = {m: PrivateKey.generate() for m in ids}
    return PublicKeys({m: k.public_hex for m, k in keys.items()}), {m: Ed25519Signer(m, k) for m, k in keys.items()}


def test_sign_and_verify_with_domain_separation():
    key, other = PrivateKey.generate(), PrivateKey.generate()
    obj = {"type": "output", "n": 1}
    sig = key.sign(PROTOCOL, obj)
    pub = public_key(key.public_hex)
    assert verify(pub, PROTOCOL, obj, sig)
    assert not verify(pub, ENVELOPE, obj, sig)               # a protocol signature is not an envelope signature
    assert not verify(pub, PROTOCOL, {**obj, "n": 2}, sig)
    assert not verify(public_key(other.public_hex), PROTOCOL, obj, sig)
    for bad in (None, 7, "", sig[:-2], sig.upper(), "zz" * 64):
        assert not verify(pub, PROTOCOL, obj, bad)


def test_seed_round_trip_and_invalid_keys():
    key = PrivateKey.generate()
    again = PrivateKey.from_seed_hex(key.seed_hex())
    assert again.public_hex == key.public_hex and len(key.public_hex) == 64
    for bad in ("", "00" * 31, "XX" * 32, key.seed_hex().upper(), 5):
        with pytest.raises(ValueError):
            PrivateKey.from_seed_hex(bad)
        with pytest.raises(ValueError):
            public_key(bad)


def test_public_keys_verify_members_only_and_cannot_sign():
    keys, signers = keyring()
    record = signers["a1"].sign({"type": "x", "ranker": "a1"})
    body = {k: v for k, v in record.items() if k != "sig"}
    assert keys.verify("a1", body, record["sig"])
    assert keys.verify("a1", body, record["sig"])            # served from the cache
    assert not keys.verify("a2", body, record["sig"])
    assert not keys.verify("a9", body, record["sig"])
    assert not keys.verify(["a1"], body, record["sig"])
    assert not keys.verify("a1", {"bad": float("nan")}, record["sig"])
    with pytest.raises(RuntimeError):
        keys.signer("a1")


def test_cache_is_bounded(monkeypatch):
    monkeypatch.setattr(PublicKeys, "CACHE", 4)
    keys, signers = keyring()
    for i in range(10):
        record = signers["a2"].sign({"i": i})
        assert keys.verify("a2", {"i": i}, record["sig"])
    assert len(keys._seen) <= 4


def test_normal_case_on_ed25519():
    net = Net(keyring=keyring()).run()
    assert len(net.bundles()) == 1 and net.accepted_at is not None
    assert net.sent == {"output": 12, "ranking": 3, "pre_prepare": 3, "prepare": 9, "commit": 12, "reply": 4}
    ranking = net.members["a2"].ranking
    assert len(ranking["sig"]) == 128 and valid_ranking(net.ctx, net.keys, ranking)


def test_a_silent_primary_is_replaced_on_ed25519():
    net = Net(keyring=keyring(), behaviors={"a1": byz("a1", silent_primary=True)}).run()
    assert {net.members[m].decided[0] for m in ("a2", "a3", "a4")} == {1} and net.accepted_at is not None


def test_an_equivocating_primary_is_exposed_on_ed25519():
    net = Net(keyring=keyring(), behaviors={"a1": byz("a1", equivocate_to=("a2",), equivocate_omit=("a4",))}).run()
    assert net.logged("proof") and len(net.bundles(liars=("a1",))) == 1


@pytest.mark.parametrize("seed", range(12))
def test_honest_members_never_decide_different_bundles_on_ed25519(seed):
    """A sample of `test_rank_pbft`'s random schedules, with real signatures."""
    rng = random.Random(1000 + seed)
    f = 1 if seed % 3 else 2
    ids = [f"a{i}" for i in range(1, 3 * f + 2)]
    liars = rng.sample(ids, f)
    split = rng.sample(ids, len(ids) // 2)
    options = [dict(equivocate_to=tuple(split), equivocate_omit=tuple(rng.sample([m for m in ids if m not in split], 1))),
               dict(silent_primary=True), dict(forge_prepare=True), dict(skip=("commit",)), dict(omit=tuple(rng.sample(ids, f)))]
    behaviors = {m: byz(m, **rng.choice(options)) for m in liars}
    net = Net(f=f, behaviors=behaviors, leader=liars[0], keyring=keyring(f),
              delay=lambda kind, s, r: rng.randint(1, 300_000),
              run_us={m: rng.randint(50_000, 400_000) for m in ids}).run(until=60_000_000)
    assert len(net.bundles(liars=liars)) <= 1
