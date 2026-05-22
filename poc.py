"""PoC runner: run the Growth Advisor on a scenario, then grade it with L1.

    ANTHROPIC_API_KEY=... python poc.py ["scenario text"]

Proves the core loop end to end: an advisory agent researches real competitor
data with tools, gives a recommendation, and the L1 factual-grounding check
verifies every number it stated traces to a real source.
"""
from __future__ import annotations

import sys

from agent.advisor import run
from agent.tools import snapshot_date
from evals import factual

DEFAULT_SCENARIO = (
    "I'm building a meditation app and trying to decide how to price my "
    "subscription. How do the established players price theirs, and what "
    "would you recommend for a new entrant?"
)

_RULE = "=" * 72
_THIN = "-" * 72


def main() -> None:
    scenario = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SCENARIO

    print(_RULE)
    print("GROWTH ADVISOR -- PoC")
    print(f"data snapshot: {snapshot_date()}")
    print(_RULE)
    print(f"\nSCENARIO\n{scenario}\n")

    result = run(scenario)

    print(_THIN)
    print(f"AGENT RESEARCH -- {len(result.tool_calls)} tool call(s)")
    print(_THIN)
    for tc in result.tool_calls:
        print(f"  {tc['name']}({tc['input']})")

    print(f"\n{_THIN}\nAGENT ANSWER\n{_THIN}")
    print(result.answer)

    report = factual.check(result.answer, result.tool_calls)
    print(f"\n{_THIN}")
    print("L1 -- FACTUAL GROUNDING  (every $ / % must trace to a tool result)")
    print(_THIN)
    for c in report.claims:
        print(f"  [{'OK' if c.grounded else 'XX'}]  {c.raw}")
    print(
        f"\n  {report.grounded}/{report.total} grounded "
        f"({report.accuracy:.0%})   |   {len(report.ungrounded)} ungrounded"
    )
    if report.ungrounded:
        print("  ungrounded (hallucination or uncited derivation):")
        for c in report.ungrounded:
            print(f"    - {c.raw}")
    print()


if __name__ == "__main__":
    main()
