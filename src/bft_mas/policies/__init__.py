"""Shared eligibility semantics for generation and independent plan validation."""

from datetime import datetime, timedelta

from bft_mas.domain import AgentSpec, ExecutionQuote, Mode, PlanningSnapshot, TaskSpec


def microseconds(delta: timedelta) -> int:
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds


def eligibility_reason(agent: AgentSpec, task: TaskSpec, mode: Mode,
                       snapshot: PlanningSnapshot, quote: ExecutionQuote | None,
                       now: datetime | None = None) -> str | None:
    """Why the agent cannot serve the task in this mode, or None. Time checks use `now`,
    which defaults to the snapshot's planning time (the dispatch recheck passes a later one)."""
    now = snapshot.planning_time if now is None else now
    if not agent.available:
        return "UNAVAILABLE"
    if microseconds(now - agent.last_heartbeat) > snapshot.config.heartbeat_max_age_ms * 1000:
        return "STALE_HEARTBEAT"
    if not task.required_skills <= agent.skills:
        return "MISSING_SKILLS"
    if mode not in agent.modes:
        return "UNSUPPORTED_MODE"
    if task.executor not in agent.executors:
        return "UNSUPPORTED_EXECUTOR"
    if task.result_policy not in agent.result_policies:
        return "UNSUPPORTED_RESULT_POLICY"
    if quote is None:
        return "MISSING_QUOTE"
    if quote.expires_at <= now:
        return "EXPIRED_QUOTE"
    return None


def remaining_microseconds(task: TaskSpec, snapshot: PlanningSnapshot, now: datetime | None = None) -> int:
    return microseconds(task.deadline_at - (snapshot.planning_time if now is None else now))
