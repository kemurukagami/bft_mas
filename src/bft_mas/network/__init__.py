"""The networked runtime (DECISIONS DEC-93): the orchestrator and one node per agent, as separate
processes that exchange signed messages over TCP.

- `crypto.py`: Ed25519 keys; envelope and protocol signatures (the only module importing `cryptography`).
- `transport.py`: framing, signed envelopes, replay protection, one outbound link per peer.
- `adapters.py`: how a node gets a member's output and ranking (`reference` computes the workloads).
- `node.py`: an agent's node; hosts the BFT protocol's member state machine (`simulation/rank_pbft.py`).
- `orchestrator.py`: plans, rechecks, dispatches, collects, and reports one batch.
- `records.py`: the deployment and the batch, as parsed by `interfaces/deployment.py`.
"""
