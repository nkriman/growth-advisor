"""The Growth Advisor agentic loop.

Runs Claude with tool use: the model researches with tools, then answers.
PoC is non-streaming -- streaming arrives with the web-app phase.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import anthropic

from agent.prompts import SYSTEM
from agent.tools import TOOLS, run_tool

MODEL = "claude-sonnet-4-6"
MAX_TURNS = 12


@dataclass
class Result:
    answer: str
    tool_calls: list = field(default_factory=list)  # [{name, input, result}]
    transcript: list = field(default_factory=list)  # raw message list


def run(scenario: str) -> Result:
    client = anthropic.Anthropic()
    messages: list = [{"role": "user", "content": scenario}]
    tool_calls: list = []

    for _ in range(MAX_TURNS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=3000,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            answer = "".join(b.text for b in resp.content if b.type == "text")
            return Result(answer=answer, tool_calls=tool_calls, transcript=messages)

        tool_results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            output = run_tool(block.name, dict(block.input))
            tool_calls.append(
                {"name": block.name, "input": dict(block.input), "result": output}
            )
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(output),
                }
            )
        messages.append({"role": "user", "content": tool_results})

    return Result(
        answer="(stopped: max turns reached)",
        tool_calls=tool_calls,
        transcript=messages,
    )
