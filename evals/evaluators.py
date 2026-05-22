"""pydantic_evals Evaluators -- the bridge between the layered grading and the
pydantic_evals harness.

The grading itself happens in harness.grade() (L1/L2 deterministic, L3 via
DeepEval). These evaluators surface each layer's result into the pydantic_evals
report so the suite gets a proper scored table, regression tracking and
per-case breakdown for free.
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic_evals.evaluators import Evaluator, EvaluatorContext


@dataclass
class FactualGrounding(Evaluator):
    """L1 -- un-cheatable factual grounding against the real snapshot."""

    def evaluate(self, ctx: EvaluatorContext) -> dict:
        l1 = ctx.output.l1
        return {
            "l1_factual_accuracy": l1["accuracy"],
            "no_hallucination": len(l1["hallucinations"]) == 0,
        }


@dataclass
class LogicalValidity(Evaluator):
    """L2 -- un-cheatable-by-math arithmetic validity of derived claims."""

    def evaluate(self, ctx: EvaluatorContext) -> dict:
        return {"l2_logical_validity": ctx.output.l2["score"]}


@dataclass
class AdviceQuality(Evaluator):
    """L3 -- DeepEval advice-quality and calibration judgment."""

    def evaluate(self, ctx: EvaluatorContext) -> dict:
        l3 = ctx.output.l3
        return {"l3_quality": l3["quality"], "l3_calibration": l3["calibration"]}
