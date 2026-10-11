"""Seeded sampling for the stochastic latency model (DECISIONS DEC-38).

Every draw is a pure function of the seed and a label naming what is drawn (for example a task
and member's output tokens), computed from SHA-256 rather than a shared random stream. Samples
therefore do not depend on the order of events, and adding a fault leaves the other draws
unchanged. Only uniform draws are hashed; the shapes use closed-form inverses, so the samples do
not depend on the Python version.
"""

from hashlib import sha256
from math import exp, log
from statistics import NormalDist

from bft_mas.simulation.records import Distribution, LatencyModel

_NORMAL = NormalDist()


def uniform(seed: int, label: str) -> float:
    """A number in (0, 1), fixed by the seed and the label."""
    bits = int.from_bytes(sha256(f"{seed}|{label}".encode()).digest()[:7], "big") >> 3      # 53 bits
    return (bits + 0.5) / 2**53


def sample(distribution: Distribution, seed: int, label: str) -> float:
    d = distribution
    if d.kind == "mixture":
        total = sum(weight for weight, _ in d.components)
        point, acc = uniform(seed, label + "|component") * total, 0.0
        chosen = d.components[-1][1]
        for weight, component in d.components:
            acc += weight
            if point < acc:
                chosen = component
                break
        value = sample(chosen, seed, label + "|value")
    elif d.kind == "fixed":
        value = d.value
    elif d.kind == "exponential":
        value = -d.mean * log(1.0 - uniform(seed, label))
    else:                                                    # lognormal
        value = d.median * exp(d.sigma * _NORMAL.inv_cdf(uniform(seed, label)))
    return value if d.max is None else min(value, d.max)


def jitter(sigma: float, seed: int, label: str) -> float:
    """A lognormal factor with median 1; exactly 1 when sigma is 0."""
    return 1.0 if sigma == 0 else exp(sigma * _NORMAL.inv_cdf(uniform(seed, label)))


class Sampler:
    """The latency model for one replication (one seed)."""

    def __init__(self, model: LatencyModel, seed: int):
        self.model, self.seed = model, seed
        profiles = {p.name: p for p in model.profiles}
        self.profile = {agent: profiles[name] for agent, name in model.agents}
        self.prompt = dict(model.prompt_tokens)

    def covers(self, agent_id: str) -> bool:
        return agent_id in self.profile

    def execution(self, task_id: str, agent_id: str, category: str) -> tuple[int, int]:
        """(duration in microseconds, output tokens) of one member's work on one task."""
        profile = self.profile[agent_id]
        tokens_by_category = dict(profile.output_tokens)
        distribution = tokens_by_category.get(category, tokens_by_category.get("default"))
        label = f"execution|{task_id}|{agent_id}"
        tokens = max(1, int(sample(distribution, self.seed, label + "|tokens") + 0.5))
        ms = (profile.ttft_ms + profile.prefill_ms_per_1k_tokens * self.prompt.get(task_id, 0) / 1000
              + tokens * profile.tpot_ms) * jitter(profile.jitter_sigma, self.seed, label + "|jitter")
        return int(ms * 1000 + 0.5), tokens

    def link_factor(self, label: str) -> float:
        return jitter(self.model.link_jitter_sigma, self.seed, "link|" + label)
