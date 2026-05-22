"""The grading pipeline: extract claims, then run L1 + L2 + L3.

`grade()` is the single source of truth for evaluation. The offline suite runs
it across the golden cases (via pydantic_evals); the web app calls it live on
each conversation turn. One function, two surfaces.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from agent import advisor
from evals import claims as claims_mod
from evals import factual, judge, logical


@dataclass
class GradedRun:
    question: str
    answer: str
    tool_calls: list
    claims: list
    l1: dict
    l2: dict
    l3: dict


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
    }


def _l3_dict(rep) -> dict:
    return {
        "quality": rep.quality,
        "calibration": rep.calibration,
        "overall": rep.overall,
        "quality_reason": rep.quality_reason,
        "calibration_reason": rep.calibration_reason,
    }


def _claims_list(cs) -> list:
    return [
        {"text": c.text, "number": c.number, "claim_type": c.claim_type,
         "subject": c.subject, "value": c.value, "unit": c.unit}
        for c in cs
    ]


def grade(question: str, answer: str, tool_calls: list) -> GradedRun:
    """Grade one answer through all three layers (synchronous)."""
    cs = claims_mod.extract_claims(answer)
    l1, l2, l3 = factual.check(cs, question), logical.check(cs), judge.judge(question, answer)
    return GradedRun(question, answer, tool_calls, _claims_list(cs),
                     _l1_dict(l1), _l2_dict(l2), _l3_dict(l3))


async def agrade(question: str, answer: str, tool_calls: list) -> GradedRun:
    """Grade one answer through all three layers (async, for the concurrent suite)."""
    cs = await claims_mod.aextract_claims(answer)
    l1, l2 = factual.check(cs, question), logical.check(cs)
    l3 = await asyncio.to_thread(judge.judge, question, answer)  # DeepEval is blocking
    return GradedRun(question, answer, tool_calls, _claims_list(cs),
                     _l1_dict(l1), _l2_dict(l2), _l3_dict(l3))


def run_and_grade(question: str) -> GradedRun:
    r = advisor.run(question)
    return grade(question, r.answer, r.tool_calls)


async def arun_and_grade(question: str) -> GradedRun:
    r = await advisor.arun(question)
    return await agrade(question, r.answer, r.tool_calls)
