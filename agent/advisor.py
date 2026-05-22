"""The Growth Advisor agent, built on Pydantic AI.

A Pydantic AI Agent with three tools over the real public-data snapshot. Each
run captures three things for the eval harness and the UI:
  - tool_calls -- what the agent looked at (name, input, result)
  - trace      -- the ordered step-by-step: intermediate reasoning + tool calls
  - usage      -- model requests and token counts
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
    trace: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)


def _build_trace(run_result, answer: str) -> list:
    """Flatten the run's messages into an ordered reasoning + tool-call trace."""
    trace: list = []
    try:
        messages = run_result.all_messages()
    except Exception:
        return trace
    for msg in messages:
        for part in getattr(msg, "parts", []):
            kind = getattr(part, "part_kind", "")
            if kind == "thinking":
                text = (getattr(part, "content", "") or "").strip()
                if text:
                    trace.append({"kind": "thinking", "text": text})
            elif kind == "text":
                text = (getattr(part, "content", "") or "").strip()
                if text and text != answer.strip():
                    trace.append({"kind": "narration", "text": text})
            elif kind == "tool-call":
                args = getattr(part, "args", None)
                trace.append({
                    "kind": "tool",
                    "name": getattr(part, "tool_name", "tool"),
                    "args": args if isinstance(args, dict) else {},
                })
    return trace


def _usage(run_result) -> dict:
    try:
        u = run_result.usage()
    except Exception:
        return {}
    return {
        "requests": getattr(u, "requests", 0),
        "input_tokens": getattr(u, "input_tokens", 0) or 0,
        "output_tokens": getattr(u, "output_tokens", 0) or 0,
        "total_tokens": getattr(u, "total_tokens", 0) or 0,
    }


def run(question: str) -> Result:
    """Run the advisor synchronously (CLI / web request)."""
    deps = AdvisorDeps()
    res = advisor.run_sync(question, deps=deps)
    return Result(res.output, deps.tool_calls, _build_trace(res, res.output), _usage(res))


async def arun(question: str) -> Result:
    """Run the advisor asynchronously (used by the concurrent eval suite)."""
    deps = AdvisorDeps()
    res = await advisor.run(question, deps=deps)
    return Result(res.output, deps.tool_calls, _build_trace(res, res.output), _usage(res))
