"""The committee protocols, as state machines that read no clock, open no socket and call no model. The simulator
(`simulation/engine.py`) and the networked runtime (`network/node.py`) both run them (DECISIONS DEC-152).

- `bft.py`: the BFT protocol of DESIGN.md section 9.7: rank, then agree by PBFT; rankings go to the primary.
- `bft_rank_broadcast.py`: the same with every ranking sent to every member, and a bundle accepted only if it holds
  every ranking the member received in time (DESIGN.md section 9.7, DEC-153).
- `cft.py`: the CFT protocol of section 9.8: propose, amend, rate.
"""
