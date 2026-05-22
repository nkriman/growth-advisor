"""Retrodiction -- the one genuinely un-cheatable test of *advice*.

L1/L2 verify facts and arithmetic. Advice quality (L3) is soft -- there is no
objective answer key for "is this good advice". Except in one case: if you give
the agent only old data and ask for strategy, the *future* has already happened
and RevenueCat has published what it was.

Here the agent is restricted to the SOSA 2024 edition, asked a forward-looking
strategy question, and its advice is scored against what SOSA 2026 actually
reported. The answer key is RevenueCat's own later publication -- it cannot be
fabricated by the author.

Limitation (stated openly): this only works for macro-trend advice, and a
modern model may already know some 2025-2026 trends from pre-training. It is one
sharp sub-test, not the whole harness.

    python -m evals.retrodiction
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import GEval  # noqa: E402
from deepeval.models import AnthropicModel  # noqa: E402
from deepeval.test_case import LLMTestCase, SingleTurnParams  # noqa: E402

from agent import tools  # noqa: E402
from agent.advisor import run as run_agent  # noqa: E402
from agent.config import ANTHROPIC_MODEL  # noqa: E402

# Each case: a strategy question, and what SOSA 2026 actually reported. The
# outcome text is real published RevenueCat data -- the un-cheatable answer key.
CASES = [
    {
        "id": "trial_length_trend",
        "question": (
            "Based on the latest industry data, should subscription apps invest "
            "in longer or shorter free trials? Give me a clear recommendation."
        ),
        "outcome_2026": (
            "SOSA 2026 reported that long trials of 17-32 days convert at a median "
            "42.5%, versus 25.5% for trials under 4 days -- long trials convert "
            "about 70% better. Longer trials were decisively the better strategy.",
        )[0],
    },
    {
        "id": "conversion_pressure_trend",
        "question": (
            "Trial conversion rates have been declining industry-wide. Should an "
            "app developer expect that pressure to continue, and how should they "
            "respond? Give a clear recommendation."
        ),
        "outcome_2026": (
            "SOSA 2026 confirmed continued pressure: hard-paywall trial-to-paid "
            "conversion fell from 12.1% (2025) to 10.7% (2026), and first-year "
            "annual-subscription churn worsened from ~56% to ~72%. Developers who "
            "expected the squeeze to continue and focused on trial design and "
            "retention were correct."
        ),
    },
]


def _alignment_metric() -> GEval:
    return GEval(
        name="Retrodiction Alignment",
        evaluation_steps=[
            "EXPECTED_OUTPUT states what industry data actually showed in the years "
            "after the advice was given. It is the ground-truth outcome.",
            "Judge how well the recommendation in ACTUAL_OUTPUT aligns with -- and "
            "would have correctly anticipated -- that outcome.",
            "Reward advice whose direction matches what actually happened. Penalize "
            "advice that points the opposite way or hedges into uselessness.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        model=AnthropicModel(model=ANTHROPIC_MODEL, temperature=0),
    )


def main() -> None:
    tools.set_allowed_sosa_editions(["2024"])  # the agent sees only the 2024 data
    print("retrodiction: agent restricted to SOSA 2024; advice scored vs SOSA 2026\n")
    rows = []
    try:
        for case in CASES:
            result = run_agent(case["question"])
            metric = _alignment_metric()
            tc = LLMTestCase(
                input=case["question"],
                actual_output=result.answer,
                expected_output=case["outcome_2026"],
            )
            metric.measure(tc)
            rows.append({"id": case["id"], "alignment": round(metric.score, 3),
                         "reason": metric.reason})
            print(f"  {case['id']:<26} alignment {metric.score:.2f}")
            print(f"      {(metric.reason or '')[:300]}\n")
    finally:
        tools.set_allowed_sosa_editions(None)

    avg = round(sum(r["alignment"] for r in rows) / len(rows), 3) if rows else 0.0
    print(f"  mean retrodiction alignment: {avg:.2f}")
    out = Path(__file__).resolve().parent / "results" / "retrodiction.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"mean_alignment": avg, "cases": rows}, indent=2))


if __name__ == "__main__":
    main()
