"""The Growth Advisor agent, built on Pydantic AI.

A Pydantic AI Agent with three tools over the real public-data snapshot. Tool
calls are captured into the run's deps object so the eval harness and the web
UI can inspect exactly what the agent looked at.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_ai import Agent, RunContext

from agent import tools as data
from agent.config import AGENT_MODEL
from agent.prompts import SYSTEM


@dataclass
class AdvisorDeps:
    """Per-run state: collects the tool calls the agent made."""
    tool_calls: list = field(default_factory=list)


advisor = Agent(
    AGENT_MODEL,
    deps_type=AdvisorDeps,
    system_prompt=SYSTEM,
    retries=2,
    model_settings={"temperature": 0.0},  # stable, reproducible eval runs
)


def _record(ctx: RunContext[AdvisorDeps], name: str, args: dict, result: dict) -> dict:
    ctx.deps.tool_calls.append({"name": name, "input": args, "result": result})
    return result


@advisor.tool
def search_apps(ctx: RunContext[AdvisorDeps], category: str) -> dict:
    """Find competitor apps in a category.

    Args:
        category: App category, e.g. 'meditation' or 'language learning'.
    """
    return _record(ctx, "search_apps", {"category": category}, data.search_apps(category))


@advisor.tool
def get_app_listing(ctx: RunContext[AdvisorDeps], app_id: str) -> dict:
    """Get real subscription products, prices and free-trial terms for one app.

    Args:
        app_id: The app's ID, e.g. 'calm', as returned by search_apps.
    """
    return _record(ctx, "get_app_listing", {"app_id": app_id}, data.get_app_listing(app_id))


@advisor.tool
def get_sosa_benchmark(ctx: RunContext[AdvisorDeps], topic: str = "", edition: str = "") -> dict:
    """Get real RevenueCat State of Subscription Apps (SOSA) industry benchmarks.

    Args:
        topic: Optional keyword filter, e.g. 'trial', 'churn', 'paywall'.
        edition: Optional report year, e.g. '2026'. Defaults to the latest.
    """
    return _record(
        ctx,
        "get_sosa_benchmark",
        {"topic": topic, "edition": edition},
        data.get_sosa_benchmark(topic or None, edition or None),
    )


@dataclass
class Result:
    answer: str
    tool_calls: list


def run(question: str) -> Result:
    """Run the advisor synchronously (CLI / web request)."""
    deps = AdvisorDeps()
    res = advisor.run_sync(question, deps=deps)
    return Result(answer=res.output, tool_calls=deps.tool_calls)


async def arun(question: str) -> Result:
    """Run the advisor asynchronously (used by the concurrent eval suite)."""
    deps = AdvisorDeps()
    res = await advisor.run(question, deps=deps)
    return Result(answer=res.output, tool_calls=deps.tool_calls)
