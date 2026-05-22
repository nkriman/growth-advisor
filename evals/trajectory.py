"""Trajectory check -- did the agent take a sound path, not just reach a sound answer?

Layered agent evaluation looks at the reasoning/action layers, not only the
final response. These are deterministic checks on the agent's tool-use trace --
no LLM -- covering the failure modes a trajectory review catches: redundant
calls, malformed tool calls, runaway loops.
"""
from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass
class TrajCheck:
    name: str
    passed: bool
    detail: str


@dataclass
class TrajectoryReport:
    checks: list[TrajCheck]
    n_tool_calls: int

    @property
    def passed(self) -> list[TrajCheck]:
        return [c for c in self.checks if c.passed]

    @property
    def score(self) -> float:
        return len(self.passed) / len(self.checks) if self.checks else 1.0


def check(tool_calls: list[dict]) -> TrajectoryReport:
    """Deterministic checks on the agent's tool-use trajectory."""
    n = len(tool_calls)
    checks: list[TrajCheck] = []

    seen: set = set()
    dupes = 0
    for t in tool_calls:
        key = (t["name"], json.dumps(t.get("input", {}), sort_keys=True))
        if key in seen:
            dupes += 1
        seen.add(key)
    checks.append(TrajCheck(
        "no redundant tool calls", dupes == 0,
        "no repeated calls" if not dupes else f"{dupes} duplicate call(s)"))

    failed = sum(1 for t in tool_calls if isinstance(t.get("result"), dict)
                 and "error" in t["result"])
    checks.append(TrajCheck(
        "tool calls well-formed", failed == 0,
        "every call returned cleanly" if not failed else f"{failed} call(s) errored"))

    checks.append(TrajCheck(
        "bounded -- no runaway loop", n <= 14, f"{n} tool call(s)"))

    return TrajectoryReport(checks=checks, n_tool_calls=n)
