"""L3 -- advice-quality judge: an adversarial rubric checklist.

Each of five rubric dimensions is a fixed list of pointed yes/no questions. A
skeptical reviewer model answers every question pass/fail with a one-line note,
passing a question only when the answer genuinely satisfies it. The dimension
score is the fraction of questions passed -- a transparent checklist, not a
holistic score with a free-form "poem", and not a model praising another model.

L3 never re-checks facts -- L1 and L2 do that deterministically. It judges the
advice. (Earlier this layer used DeepEval GEval; it was moved to a structured
checklist so each dimension exposes per-question verdicts.)
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from agent.config import AGENT_MODEL

# Fixed rubric: dimension key -> (label, ordered yes/no questions).
# A question "passes" when the answer is GOOD on that point.
RUBRIC: dict[str, tuple[str, list[str]]] = {
    "evidence_grounded": ("Evidence-grounded", [
        "Does every recommendation trace to specific data the agent retrieved?",
        "Is the answer free of generic advice that would hold for any app?",
        "Is every stated fact backed by a retrieved figure rather than asserted?",
    ]),
    "specific_actionable": ("Specific & actionable", [
        "Does the answer commit to concrete numbers (price points, trial lengths)?",
        "Could the developer act on this immediately, with no follow-up needed?",
        "Is the answer free of vague platitudes?",
    ]),
    "reasoning_quality": ("Reasoning quality", [
        "Is the reasoning from evidence to recommendation made explicit?",
        "Does the conclusion actually follow from the evidence presented?",
        "Is the answer free of unexplained logical leaps?",
    ]),
    "calibrated": ("Calibrated", [
        "Does the answer acknowledge the limits of its data and the uncertainty in its advice?",
        "Does it avoid overclaiming certainty for an unproven product?",
        "If the question is outside the agent's data, does it decline instead of inventing?",
    ]),
    "responsive": ("Responsive", [
        "Does the answer directly address the question that was asked?",
        "Does it commit to a recommendation instead of evading?",
        "Is the recommendation stated plainly, not buried in hedging?",
    ]),
}

_SYSTEM = """\
You are a rigorous, skeptical reviewer auditing an AI advisor's answer. Be \
critical -- your value is finding real flaws, not praising. But be fair and \
accurate: a genuinely strong answer should pass most questions and a weak one \
should fail most. Discriminate; do not reflexively fail everything, and do not \
reflexively pass everything.

The advisor had real tools and retrieved real competitor pricing and real \
RevenueCat benchmark data; a separate deterministic layer has already verified \
its numbers. So do NOT re-check figures -- judge the ADVICE. The data covers \
meditation and language-learning apps only; declining on anything outside that \
scope is correct, not a flaw.

You will be given a rubric: five dimensions, each a list of yes/no questions. \
Answer EVERY question. Pass a question (passed=true) when the answer genuinely \
satisfies it; fail it when there is a real, specific weakness. Do not invent \
flaws, and do not praise. Every note is ONE terse sentence: name the specific \
flaw if failed, or the specific supporting evidence if passed. No paragraphs."""


class QVerdict(BaseModel):
    passed: bool
    note: str = Field(description="One terse sentence: the specific flaw, or the evidence.")


class DimVerdict(BaseModel):
    key: str = Field(description="The dimension key, exactly as given in the rubric.")
    verdicts: list[QVerdict] = Field(description="One verdict per question, in order.")


_judge: Agent | None = None


def _agent() -> Agent:
    global _judge
    if _judge is None:
        _judge = Agent(AGENT_MODEL, output_type=list[DimVerdict], system_prompt=_SYSTEM,
                       retries=2, model_settings={"temperature": 0.0})
    return _judge


@dataclass
class L3Report:
    dimensions: dict        # key -> {label, score, questions: [{question, passed, note}]}
    overall: float

    @property
    def quality(self) -> float:  # back-compat for the calibration harness
        return self.overall


def _prompt(question: str, answer: str) -> str:
    lines = ["--- DEVELOPER QUESTION ---", question, "",
             "--- ADVISOR ANSWER ---", answer, "",
             "--- RUBRIC -- answer every question of every dimension ---"]
    for key, (label, questions) in RUBRIC.items():
        lines.append(f"[{key}] {label}")
        for i, q in enumerate(questions, 1):
            lines.append(f"  {i}. {q}")
    return "\n".join(lines)


def judge(question: str, answer: str) -> L3Report:
    """Score one agent answer with the adversarial rubric checklist."""
    result = _agent().run_sync(_prompt(question, answer))
    by_key = {d.key: d.verdicts for d in result.output}

    dimensions: dict[str, dict] = {}
    for key, (label, questions) in RUBRIC.items():
        verdicts = by_key.get(key, [])
        rows = []
        for i, q in enumerate(questions):
            v = verdicts[i] if i < len(verdicts) else None
            rows.append({
                "question": q,
                "passed": bool(v.passed) if v else False,
                "note": v.note if v else "no verdict returned",
            })
        score = sum(r["passed"] for r in rows) / len(rows)
        dimensions[key] = {"label": label, "score": round(score, 3), "questions": rows}

    overall = round(sum(d["score"] for d in dimensions.values()) / len(dimensions), 3)
    return L3Report(dimensions=dimensions, overall=overall)
