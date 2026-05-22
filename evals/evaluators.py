"""pydantic_evals Evaluators -- the bridge between the layered grading and the
pydantic_evals harness.

The grading happens in harness.grade(); these evaluators surface each layer's
result into the pydantic_evals report, so the suite gets a scored table,
regression tracking and a per-case breakdown for free.
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic_evals.evaluators import Evaluator, EvaluatorContext


@dataclass
class Trajectory(Evaluator):
    """Deterministic checks on the agent's tool-use path."""

    def evaluate(self, ctx: EvaluatorContext) -> dict:
        return {"trajectory": ctx.output.trajectory["score"]}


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
    """L3 -- DeepEval rubric judge: five scored dimensions plus an overall."""

    def evaluate(self, ctx: EvaluatorContext) -> dict:
        l3 = ctx.output.l3
        out = {"l3_overall": l3["overall"]}
        for key, dim in l3["dimensions"].items():
            out[f"l3_{key}"] = dim["score"]
        return out
