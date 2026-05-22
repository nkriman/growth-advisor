"""L1 -- factual grounding check (PoC slice).

Full L1 verifies every factual claim against the real external source.
This PoC slice checks numeric groundedness: every price ($) and percentage (%)
the agent states in its answer must appear in a tool result it actually
received. It is deterministic -- no LLM judge -- and catches the core failure
mode: hallucinated pricing. Because the tools read directly from the real
public-data snapshot, "appears in a tool result" == "traces to real data".

Known PoC limitation: a *derived* figure (e.g. a $/month equivalent the agent
computed from an annual price) will not be in any tool result and shows here as
ungrounded. Distinguishing hallucination from honest arithmetic is exactly what
layer L2 (logical validity) adds -- so this limitation motivates the next layer
rather than hiding it.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

_MONEY = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)")
_PCT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
_ANYNUM = re.compile(r"\d{1,3}(?:,\d{3})*(?:\.\d+)?")


def _norm(num: str) -> str:
    return f"{float(num.replace(',', '')):g}"


@dataclass
class Claim:
    raw: str       # the matched substring, e.g. "$79.99"
    kind: str      # "price" | "percent"
    value: str     # normalized numeric value, e.g. "79.99"
    grounded: bool


@dataclass
class FactualReport:
    claims: list[Claim]

    @property
    def total(self) -> int:
        return len(self.claims)

    @property
    def grounded(self) -> int:
        return sum(c.grounded for c in self.claims)

    @property
    def ungrounded(self) -> list[Claim]:
        return [c for c in self.claims if not c.grounded]

    @property
    def accuracy(self) -> float:
        return self.grounded / self.total if self.total else 1.0


def check(answer: str, tool_calls: list[dict]) -> FactualReport:
    """Grade an agent answer against the tool results it received."""
    evidence = json.dumps([tc["result"] for tc in tool_calls])
    evidence_nums = {_norm(m.group(0)) for m in _ANYNUM.finditer(evidence)}

    claims: list[Claim] = []
    for m in _MONEY.finditer(answer):
        val = _norm(m.group(1))
        claims.append(Claim(m.group(0), "price", val, val in evidence_nums))
    for m in _PCT.finditer(answer):
        val = _norm(m.group(1))
        claims.append(Claim(m.group(0), "percent", val, val in evidence_nums))
    return FactualReport(claims)
