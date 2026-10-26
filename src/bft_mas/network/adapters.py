"""How a node produces a member's output and ranking (DECISIONS DEC-93).

An adapter has two coroutines: `execute(job)` returns the raw output text of one task, and
`rank(job, own, values)` orders the outputs a member holds (digest -> validated value), best
first. They are where a model would be called; the node calls them off its event loop.

`reference` is the only adapter so far. It is not a model: it computes the workloads exactly as
the simulator's honest members do, and ranks as the simulator's honest judge does (its own output
first, then the outputs the workload's check finds correct, then the rest in a fixed order of its
own). That check knows the right answer, which a real member would not. With `emulate_quotes` it
waits each task's quoted execution time before answering, and `ranking_ms` before ranking.
"""

import asyncio
from dataclasses import dataclass
from hashlib import sha256

from bft_mas.workloads import EXECUTORS, canonical_bytes


@dataclass(frozen=True)
class Job:
    task_id: str
    attempt_id: str
    agent_id: str
    executor: str
    result_policy: str
    payload: dict
    quoted_execution_ms: int


class ReferenceAdapter:
    name = "reference"

    def __init__(self, emulate_quotes: bool = False, ranking_ms: int = 0):
        self.emulate_quotes, self.ranking_ms = emulate_quotes, ranking_ms

    async def execute(self, job: Job) -> str:
        if self.emulate_quotes:
            await asyncio.sleep(job.quoted_execution_ms / 1000)
        workload = EXECUTORS[job.executor]
        value = await asyncio.to_thread(workload.execute, job.payload, job.agent_id)
        return canonical_bytes(value).decode()

    async def rank(self, job: Job, own: str | None, values: dict) -> list[str]:
        if self.ranking_ms:
            await asyncio.sleep(self.ranking_ms / 1000)
        workload = EXECUTORS[job.executor]

        def order():
            others = [d for d in values if d != own]
            others.sort(key=lambda d: (not workload.correct(values[d], job.payload),
                                       sha256(f"{job.agent_id}|{d}".encode()).hexdigest()))
            return ([own] if own in values else []) + others
        return await asyncio.to_thread(order)


ADAPTERS = {"reference": ReferenceAdapter}
