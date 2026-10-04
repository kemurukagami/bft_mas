"""Shared eligibility semantics for generation and independent plan validation."""

from bft_mas.domain import AgentSpec, ExecutionQuote, Mode, PlanningSnapshot, TaskSpec


def eligibility_reason(agent: AgentSpec, task: TaskSpec, mode: Mode,
                       snapshot: PlanningSnapshot, quote: ExecutionQuote | None) -> str | None:
    if not agent.available:
        return "UNAVAILABLE"
    age = snapshot.planning_time - agent.last_heartbeat
    age_us = (age.days * 86400 + age.seconds) * 1000000 + age.microseconds
    if age_us > snapshot.config.heartbeat_max_age_ms * 1000:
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
    if quote.expires_at <= snapshot.planning_time:
        return "EXPIRED_QUOTE"
    if mode != Mode.DIRECT and mode not in dict(quote.communication_costs):
        return "MISSING_COMMUNICATION_QUOTE"
    return None


def remaining_microseconds(task: TaskSpec, snapshot: PlanningSnapshot) -> int:
    delta = task.deadline_at - snapshot.planning_time
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
