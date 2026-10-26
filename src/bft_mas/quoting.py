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

A member's judgments (DECISIONS DEC-102, DEC-103) are quoted the same way: a CFT check reads a template, the task,
and one output, and a ranking reads a template, the task, and every candidate output, each output at the node's mean
output length for the task's category; each writes a number of tokens drawn from the catalog's distribution for that
judgment. Their lengths are assumptions until E1 measures them.
"""

from dataclasses import dataclass
from math import ceil

from bft_mas.simulation.latency import jitter, sample
from bft_mas.simulation.records import Distribution, NodeProfile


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
    judgments: tuple[tuple[str, "Judgment"], ...] = ()       # "check" and "ranking", when the catalog gives them


@dataclass(frozen=True)
class Judgment:
    """The extra prompt and the output of a judgment call (a check or a ranking)."""
    template_tokens: int
    per_candidate_tokens: int
    output_tokens: Distribution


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
    by_category = dict(node.profile.output_tokens)
    distribution = by_category.get(category, by_category.get("default"))
    return _sampled(node, distribution, prompt_tokens, f"quote|{node.profile.name}|{category}", catalog)


def judgment_estimate(node: Node, kind: str, category: str, prompt_tokens: int, candidates: int, catalog: Catalog,
                      run: Estimate) -> tuple[Estimate, int]:
    """A judgment's estimate and its prompt length: `kind` is "check" (one candidate) or "ranking"; `run` is the
    node's estimate for the task itself, whose mean output length stands for each candidate's."""
    judgment = dict(catalog.judgments)[kind]
    prompt = (judgment.template_tokens + candidates * judgment.per_candidate_tokens + prompt_tokens
              + round(candidates * run.mean_tokens))
    label = f"quote|{node.profile.name}|{kind}|{category}|{candidates}"
    return _sampled(node, judgment.output_tokens, prompt, label, catalog), prompt


def _sampled(node: Node, distribution, prompt_tokens: int, base: str, catalog: Catalog) -> Estimate:
    profile = node.profile
    times, counts = [], []
    for i in range(catalog.samples):
        label = f"{base}|{i}"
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
