"""Immutable simulation input (archive/docs/MILESTONE_2_PLAN.md sections 1 and 4). Built only by
`interfaces/simulation.py`, which validates every field."""

from dataclasses import dataclass
from functools import cached_property
from typing import Any

from bft_mas.domain import Mode, PlanningSnapshot, stable_id, to_data

MESSAGE_TYPES = ("request", "result", "completion", "decision", "cancel")
CLAIMABLE = ("task_id", "task_version", "attempt_id", "epoch", "input_digest", "result_policy",
             "agreement_backend", "sender", "output_digest")


@dataclass(frozen=True)
class ExecutionOverride:
    task_id: str
    agent_id: str
    duration_ms: int


@dataclass(frozen=True)
class LinkOverride:
    region_a: str            # region_a <= region_b
    region_b: str
    latency_ms: int


@dataclass(frozen=True)
class RawResult:
    """A result message as sent: raw output text and claimed metadata, validated only by the collector."""
    output: str
    claimed: tuple[tuple[str, Any], ...] = ()     # overrides of the honest metadata (CLAIMABLE keys)


@dataclass(frozen=True)
class Selector:
    message: str                     # one of MESSAGE_TYPES
    task_id: str
    agent_id: str | None             # the worker end of the message; None for decision notices
    occurrence: int | None = None    # only the nth matching send (1-based); None: every one


# Fault script entries. Times are integer milliseconds after batch dispatch.

@dataclass(frozen=True)
class Crash:
    fault_id: str
    agent_id: str
    at_ms: int
    kind: str = "crash"


@dataclass(frozen=True)
class Silent:
    """The member sends nothing for the task: no result and no completion notice."""
    fault_id: str
    task_id: str
    agent_id: str
    kind: str = "silent"


@dataclass(frozen=True)
class ResultOverride:
    """The member sends these result messages, in order, instead of its honest result."""
    fault_id: str
    task_id: str
    agent_id: str
    messages: tuple[RawResult, ...]
    kind: str = "result"


@dataclass(frozen=True)
class Inject:
    """An extra result message from `agent_id` (the authenticated sender, member or not) at `at_ms`."""
    fault_id: str
    task_id: str
    agent_id: str
    at_ms: int
    message: RawResult
    kind: str = "inject"


@dataclass(frozen=True)
class MessageFault:
    fault_id: str
    kind: str                        # delay, drop, or duplicate
    selector: Selector
    extra_ms: int = 0                # delay
    copies: int = 0                  # duplicate
    after_ms: int = 0                # duplicate: copies arrive this long after the original's base delay


@dataclass(frozen=True)
class Partition:
    """Directed links unavailable over [start_ms, end_ms); endpoints are `orchestrator`,
    `agent:<id>`, and `collector:<task_id>`, and every link has exactly one agent end."""
    fault_id: str
    links: tuple[tuple[str, str], ...]
    start_ms: int
    end_ms: int
    kind: str = "partition"


@dataclass(frozen=True)
class Cancel:
    fault_id: str
    task_id: str
    at_ms: int
    kind: str = "cancel"


Fault = Crash | Silent | ResultOverride | Inject | MessageFault | Partition | Cancel


# Stochastic latency (DECISIONS DEC-38).

@dataclass(frozen=True)
class Distribution:
    kind: str                                   # fixed, exponential, lognormal, or mixture
    value: float | None = None                  # fixed
    mean: float | None = None                   # exponential
    median: float | None = None                 # lognormal
    sigma: float | None = None                  # lognormal
    components: tuple[tuple[float, "Distribution"], ...] = ()    # mixture: (weight, distribution)
    max: float | None = None                    # optional cap on every sample


@dataclass(frozen=True)
class NodeProfile:
    """A model on some hardware: response time = ttft_ms + prefill_ms_per_1k_tokens x prompt/1000
    + output tokens x tpot_ms, times a lognormal jitter with median 1."""
    name: str
    ttft_ms: float
    prefill_ms_per_1k_tokens: float
    tpot_ms: float
    jitter_sigma: float
    output_tokens: tuple[tuple[str, Distribution], ...]     # workload category -> tokens; "default" otherwise


@dataclass(frozen=True)
class LatencyModel:
    seed: int
    replications: int
    profiles: tuple[NodeProfile, ...]
    agents: tuple[tuple[str, str], ...]          # agent -> profile; other agents keep their quotes
    prompt_tokens: tuple[tuple[str, int], ...]   # task -> prompt tokens (default 0)
    link_jitter_sigma: float


@dataclass(frozen=True)
class SimulationInput:
    simulation_schema_version: int
    planning: PlanningSnapshot
    inputs: tuple[tuple[str, dict], ...]                  # artifact reference -> workload payload
    planning_delay_ms: int
    stop_grace_ms: int
    agreement_backend: str
    execution_ms: tuple[ExecutionOverride, ...]
    link_latency_ms: tuple[LinkOverride, ...]
    collector_ms: tuple[tuple[Mode, int], ...]
    faults: tuple[Fault, ...]
    latency_model: LatencyModel | None = None

    def normalized(self) -> dict:
        """Everything but the planning scenario, which is identified by its snapshot ID."""
        return {
            "simulation_schema_version": self.simulation_schema_version,
            "planning_snapshot_id": self.planning.snapshot_id,
            "inputs": {ref: payload for ref, payload in self.inputs},
            "simulation": {
                "planning_delay_ms": self.planning_delay_ms, "stop_grace_ms": self.stop_grace_ms,
                "agreement_backend": self.agreement_backend,
                "execution_ms": to_data(self.execution_ms), "link_latency_ms": to_data(self.link_latency_ms),
                "collector_ms": {str(mode): ms for mode, ms in self.collector_ms},
                "faults": to_data(self.faults),
                # Only present when used, so that deterministic inputs keep their identities.
                **({"latency_model": to_data(self.latency_model)} if self.latency_model else {}),
            },
        }

    @cached_property
    def simulation_id(self) -> str:
        return stable_id(self.normalized())
