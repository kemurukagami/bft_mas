"""A party's registration line. Run once on that party's own machine; the private key stays there.

  python register.py a1 192.0.2.10 7401                    (or: orchestrator HOST PORT)
"""
from pathlib import Path
import sys

from bft_mas.interfaces.deployment import parse_key, write_key
from bft_mas.interfaces.scenario import read_json
from bft_mas.network.crypto import PrivateKey

HERE = Path(__file__).resolve().parent
name, host, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
party = name if name == "orchestrator" else f"agent:{name}"
path = HERE / "keys" / f"{name}.key"
path.parent.mkdir(mode=0o700, exist_ok=True)
if not path.exists():
    write_key(path, party, PrivateKey.generate())
found, key = parse_key(read_json(path))
assert found == party, f"{path} belongs to {found}"
print(f"{name},{host},{port},{key.public_hex}")
