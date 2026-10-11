"""Quotes from node profiles and prices (DECISIONS DEC-40).

A quote's `execution_ms` and `compute_cost` are derived from the same latency profile the
simulator samples, so the planner and the simulator agree. For each node, workload category,
and prompt length, the response time and output length are sampled from the profile; the
quoted time is a percentile of the time, and the quoted cost the mean (or the same percentile)
of the price:

- GPU time:  price = GPUs x share x time x US$ per GPU-hour, where `share` is the fraction of
  the node's GPUs this request occupies (1 for exclusive use, less when requests are batched);
- tokens:    price = prompt tokens x input price + output tokens x output price.

Prices are converted to integer credits with `credit_usd`, rounding up.
"""

from dataclasses import dataclass
from math import ceil

from bft_mas.simulation.latency import jitter, sample
from bft_mas.simulation.records import NodeProfile


@dataclass(frozen=True)
class GpuBilling:
    usd_per_gpu_hour: float
    gpus: int
    share: float = 1.0
    kind: str = "gpu_time"


@dataclass(frozen=True)
class TokenBilling:
    usd_per_m_input: float
    usd_per_m_output: float
    kind: str = "tokens"


@dataclass(frozen=True)
class Node:
    profile: NodeProfile
    billing: GpuBilling | TokenBilling


@dataclass(frozen=True)
class Catalog:
    credit_usd: float
    time_percentile: int
    cost_basis: str                                  # "mean" or "percentile"
    quote_validity_s: int
    samples: int
    seed: int
    nodes: tuple[Node, ...]
    agents: tuple[tuple[str, str], ...]               # agent -> node name
    tasks: tuple[tuple[str, str | None, int | None], ...]    # task -> category, prompt tokens (None: default)
    default_prompt_tokens: int = 0


@dataclass(frozen=True)
class Estimate:
    """Sampled response of one node to one kind of request."""
    mean_ms: float
    percentile_ms: float
    mean_tokens: float
    percentile_tokens: float


def _percentile(sorted_values, q):
    """Nearest rank."""
    return sorted_values[max(0, -(-q * len(sorted_values) // 100) - 1)]


def estimate(node: Node, category: str, prompt_tokens: int, catalog: Catalog) -> Estimate:
    profile = node.profile
    by_category = dict(profile.output_tokens)
    distribution = by_category.get(category, by_category.get("default"))
    times, counts = [], []
    for i in range(catalog.samples):
        label = f"quote|{profile.name}|{category}|{i}"
        tokens = max(1, int(sample(distribution, catalog.seed, label + "|tokens") + 0.5))
        ms = (profile.ttft_ms + profile.prefill_ms_per_1k_tokens * prompt_tokens / 1000 + tokens * profile.tpot_ms) \
            * jitter(profile.jitter_sigma, catalog.seed, label + "|jitter")
        times.append(ms)
        counts.append(tokens)
    times.sort()
    counts.sort()
    q = catalog.time_percentile
    return Estimate(sum(times) / len(times), _percentile(times, q), sum(counts) / len(counts), _percentile(counts, q))


def price_usd(node: Node, est: Estimate, prompt_tokens: int, basis: str) -> float:
    billing = node.billing
    if isinstance(billing, GpuBilling):
        ms = est.mean_ms if basis == "mean" else est.percentile_ms
        return billing.gpus * billing.share * ms / 3_600_000 * billing.usd_per_gpu_hour
    tokens = est.mean_tokens if basis == "mean" else est.percentile_tokens
    return (prompt_tokens * billing.usd_per_m_input + tokens * billing.usd_per_m_output) / 1_000_000


def quote_values(node: Node, est: Estimate, prompt_tokens: int, catalog: Catalog) -> tuple[int, int, float]:
    """(execution_ms, compute_cost in credits, price in US$) for one quote."""
    usd = price_usd(node, est, prompt_tokens, catalog.cost_basis)
    credits = ceil(usd / catalog.credit_usd - 1e-9)
    return ceil(est.percentile_ms - 1e-9), max(credits, 0), usd
