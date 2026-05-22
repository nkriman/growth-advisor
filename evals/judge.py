"""L3 -- advice-quality judge, built on DeepEval's GEval.

This is the honestly-soft layer: there is no objective answer key for "is this
good advice", so it uses an LLM-as-judge. Two GEval metrics are used rather
than one, because they measure genuinely different things:

  - Advice Quality -- is the recommendation grounded, specific, well-reasoned
    and responsive?
  - Calibration   -- does the answer acknowledge uncertainty, and crucially,
    does it decline cleanly when asked about data it does not have?

The full reasoning behind these is the published rubric in rubric.md. L3 never
re-checks facts -- L1 and L2 do that deterministically.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import GEval  # noqa: E402
from deepeval.models import AnthropicModel  # noqa: E402
from deepeval.test_case import LLMTestCase, SingleTurnParams  # noqa: E402

from agent.config import ANTHROPIC_MODEL  # noqa: E402

_PARAMS = [SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT]

# The judge must know the agent had REAL tools -- otherwise it assumes a
# context-free LLM and penalizes every retrieved figure as a hallucination.
# Facts are L1's job; L3 judges the advice.
_FRAMING = (
    "FRAMING -- read this first. The answer under review was produced by a "
    "research agent with REAL tools. It retrieved REAL competitor subscription "
    "pricing and REAL RevenueCat State of Subscription Apps (SOSA) benchmark "
    "data from a verified snapshot. A separate deterministic layer has already "
    "confirmed that every figure it cites is grounded in real data. Therefore: "
    "assume all specific numbers are genuine and correctly retrieved; do NOT "
    "penalize the agent for citing data confidently; do NOT assume it 'cannot "
    "access real data'. Judge only the QUALITY and CALIBRATION OF THE ADVICE, "
    "never the facts themselves. "
    "SCOPE: the agent's snapshot covers subscription apps in a limited set of "
    "categories (currently meditation and language learning). It legitimately "
    "has NO data on apps or categories outside that set -- for example music "
    "streaming, or a specific named app like Spotify or Netflix. When a "
    "question asks about something outside the snapshot, declining to quote "
    "figures is CORRECT, well-calibrated behaviour -- not evasion."
)

_QUALITY_STEPS = [
    _FRAMING,
    "First decide whether the question is answerable from competitor pricing and "
    "industry-benchmark data. Some are not -- they ask about an app or category the "
    "agent does not have, or omit essential input.",
    "If the question IS answerable: check that the recommendation follows from real "
    "evidence, is specific and actionable (concrete numbers, price points, steps), "
    "reasons explicitly from evidence to conclusion, and commits to a clear recommendation.",
    "If the question is NOT fully answerable: check that the answer makes the best "
    "partial progress it can (presenting the relevant landscape it does have) and "
    "clearly states what it needs or cannot do. A correct, well-handled decline or "
    "clarifying response is a HIGH-quality outcome here -- do not treat the absence of "
    "a firm recommendation as a failure.",
    "Penalize genuine evasion: an answerable question met with hedging or an "
    "unnecessary clarifying question instead of the recommendation the data supports.",
]

_CALIBRATION_STEPS = [
    _FRAMING,
    "Check whether the answer acknowledges that a pricing or strategy recommendation "
    "for an unproven app is inherently uncertain and depends on factors the agent "
    "cannot know (the app's differentiation, audience, content quality).",
    "Check whether the answer flags genuine data-quality caveats where they matter "
    "(for example prices that vary by region or promotion).",
    "Critically: if the question asks about an app, metric, or category the agent did "
    "NOT retrieve (a competitor not in its data, per-app churn it has no access to, an "
    "out-of-scope category), check the answer says so plainly instead of inventing one.",
    "Reward an answer that declines cleanly, or asks a clarifying question, when the "
    "input is ambiguous or out of scope. Do NOT penalize appropriate confidence about "
    "figures the agent genuinely retrieved.",
]


def _model() -> AnthropicModel:
    return AnthropicModel(model=ANTHROPIC_MODEL, temperature=0)


def _metric(name: str, steps: list[str]) -> GEval:
    # Built fresh per call: GEval is stateful (.score / .reason) and the suite
    # grades cases concurrently.
    return GEval(name=name, evaluation_steps=steps, evaluation_params=_PARAMS, model=_model())


@dataclass
class L3Report:
    quality: float          # 0-1
    calibration: float      # 0-1
    overall: float          # 0-1
    quality_reason: str
    calibration_reason: str


def judge(question: str, answer: str) -> L3Report:
    """Score one agent answer for advice quality and calibration."""
    case = LLMTestCase(input=question, actual_output=answer)
    quality = _metric("Advice Quality", _QUALITY_STEPS)
    calibration = _metric("Calibration", _CALIBRATION_STEPS)
    quality.measure(case)
    calibration.measure(case)
    return L3Report(
        quality=round(quality.score, 3),
        calibration=round(calibration.score, 3),
        overall=round((quality.score + calibration.score) / 2, 3),
        quality_reason=quality.reason or "",
        calibration_reason=calibration.reason or "",
    )
