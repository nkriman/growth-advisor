"""Structured claim extraction, built on Pydantic AI typed output.

An LLM reads the agent's answer and extracts every numeric claim, classifying
each by the ROLE the number plays -- factual, derived, comparative, or
recommendation. The LLM does extraction and classification ONLY; it never
decides whether a number is correct. Truth-checking happens downstream in
factual.py (L1) and logical.py (L2), deterministically, against real data.

That separation keeps the verdict un-cheatable: no LLM ever grades truth, it
only triages what kind of statement each number is.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from agent.config import AGENT_MODEL

ClaimType = Literal["factual", "derived", "comparative", "recommendation"]

_INSTRUCTIONS = """\
You extract every NUMERIC claim from an AI subscription advisor's answer and \
classify each by the ROLE the number plays. You do NOT judge whether numbers \
are correct.

claim_type:
- "factual": stated as a real fact about a competitor app or an industry \
benchmark (e.g. "Calm's annual plan is $79.99", "long trials convert at 42.5%").
- "derived": computed by the advisor from other numbers (e.g. a per-month \
equivalent of an annual price, a percentage difference, "$20 cheaper", or a \
multiple/ratio such as "2x" or "3x more expensive").
- "comparative": an approximate threshold or rounded reference, not an exact \
stated value (e.g. "above $70", "the $399-$499 range", "around $80").
- "recommendation": a number the advisor PROPOSES, or introduces as a \
hypothetical / illustrative assumption -- not a claim about a real app or a \
real benchmark (e.g. "price at $59.99", "if you get 10,000 installs").

Classify by rhetorical role, not by accuracy. Include every number: prices, \
percentages, trial lengths, counts. For `subject`, name the app or benchmark \
the number describes ('' if none). For `attribute`, say what about it ('' if \
none)."""


class RawClaim(BaseModel):
    """One numeric claim, as extracted by the LLM (before parsing the value)."""
    text: str = Field(description="Short phrase containing the claim.")
    number: str = Field(description="The number exactly as written, e.g. '$79.99', '42.5%'.")
    claim_type: ClaimType
    subject: str = Field(description="App or benchmark the number describes; '' if none.")
    attribute: str = Field(description="What about the subject; '' if none.")


@dataclass
class Claim:
    """A claim consumed by the L1/L2 layers: RawClaim plus a parsed value/unit."""
    text: str
    number: str
    claim_type: str
    subject: str
    attribute: str
    value: float | None = None
    unit: str = "other"


_extractor: Agent | None = None


def _get_extractor() -> Agent:
    # Built lazily so importing this module (e.g. for the Claim type, or in
    # tests of the deterministic layers) does not require an API key.
    global _extractor
    if _extractor is None:
        _extractor = Agent(
            AGENT_MODEL,
            output_type=list[RawClaim],
            system_prompt=_INSTRUCTIONS,
            retries=2,
            model_settings={"temperature": 0.0},
        )
    return _extractor


def _parse_number(s: str) -> tuple[float | None, str]:
    s = s.replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    value = float(m.group()) if m else None
    if "%" in s:
        return value, "percent"
    if "$" in s:
        return value, "usd"
    if re.search(r"day", s, re.I):
        return value, "days"
    if re.search(r"week|month|year", s, re.I):
        return value, "period"
    return value, "count"


def _to_claim(raw: RawClaim) -> Claim:
    value, unit = _parse_number(raw.number)
    return Claim(
        text=raw.text,
        number=raw.number,
        claim_type=raw.claim_type,
        subject=raw.subject,
        attribute=raw.attribute,
        value=value,
        unit=unit,
    )


def extract_claims(answer: str) -> list[Claim]:
    res = _get_extractor().run_sync(f"--- ANSWER ---\n{answer}")
    return [_to_claim(r) for r in res.output]


async def aextract_claims(answer: str) -> list[Claim]:
    res = await _get_extractor().run(f"--- ANSWER ---\n{answer}")
    return [_to_claim(r) for r in res.output]
