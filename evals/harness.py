"""The grading pipeline: extract claims, then run the layered evaluation.

`grade()` is the single source of truth for evaluation. The offline suite runs
it across the golden cases (via pydantic_evals); the web app calls it live on
each conversation turn. One function, two surfaces.

Layers, following a layered agent-eval approach (path + outcome, not one score):
  - Trajectory -- deterministic checks on the agent's tool-use path
  - L1 factual -- deterministic, every figure vs the real snapshot
  - L2 logical -- deterministic, every derived figure recomputed
  - L3 advice  -- DeepEval rubric judge, five scored dimensions
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from agent import advisor
from agent.advisor import Result
from evals import claims as claims_mod
from evals import factual, judge, logical, trajectory


@dataclass
class GradedRun:
    question: str
    answer: str
    tool_calls: list
    trace: list
    usage: dict
    claims: list
    trajectory: dict
    l1: dict
    l2: dict
    l3: dict


def _traj_dict(rep) -> dict:
    return {
        "score": round(rep.score, 3),
        "n_tool_calls": rep.n_tool_calls,
        "checks": [{"name": c.name, "passed": c.passed, "detail": c.detail}
                   for c in rep.checks],
    }


def _l1_dict(rep) -> dict:
    return {
        "accuracy": round(rep.accuracy, 3),
        "total": rep.total,
        "passed": len(rep.passed),
        "hallucinations": [
            {"number": r.claim.number, "subject": r.claim.subject,
             "text": r.claim.text, "detail": r.detail}
            for r in rep.hallucinations
        ],
        "results": [
            {"number": r.claim.number, "subject": r.claim.subject,
             "status": r.status, "matched": r.matched, "detail": r.detail}
            for r in rep.results
        ],
    }


def _l2_dict(rep) -> dict:
    return {
        "score": round(rep.score, 3),
        "total": rep.total,
        "valid": len(rep.valid),
        "errors": [
            {"number": r.claim.number, "text": r.claim.text, "detail": r.detail}
            for r in rep.errors
        ],
        "results": [
            {"number": r.claim.number, "status": r.status,
             "derivation": r.derivation, "detail": r.detail}
            for r in rep.results
        ],
    }


def _l3_dict(rep) -> dict:
    return {"dimensions": rep.dimensions, "overall": rep.overall}


def _claims_list(cs) -> list:
    return [
        {"text": c.text, "number": c.number, "claim_type": c.claim_type,
         "subject": c.subject, "value": c.value, "unit": c.unit}
        for c in cs
    ]


def _assemble(question: str, result: Result, cs, l3) -> GradedRun:
    l1, l2 = factual.check(cs, question), logical.check(cs)
    traj = trajectory.check(result.tool_calls)
    return GradedRun(question, result.answer, result.tool_calls, result.trace,
                     result.usage, _claims_list(cs), _traj_dict(traj),
                     _l1_dict(l1), _l2_dict(l2), _l3_dict(l3))


def grade(question: str, result: Result) -> GradedRun:
    """Grade one agent run through every layer (synchronous)."""
    cs = claims_mod.extract_claims(result.answer)
    l3 = judge.judge(question, result.answer)
    return _assemble(question, result, cs, l3)


async def agrade(question: str, result: Result) -> GradedRun:
    """Grade one agent run through every layer (async, for the concurrent suite)."""
    cs = await claims_mod.aextract_claims(result.answer)
    l3 = await asyncio.to_thread(judge.judge, question, result.answer)  # DeepEval blocks
    return _assemble(question, result, cs, l3)


def run_and_grade(question: str) -> GradedRun:
    return grade(question, advisor.run(question))


async def arun_and_grade(question: str) -> GradedRun:
    return await agrade(question, await advisor.arun(question))
