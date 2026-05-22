"""L1 -- factual grounding (the un-cheatable layer).

Verifies every FACTUAL claim against ground truth: the committed public-data
snapshot, plus any number the user supplied in their own question (the agent
may legitimately restate a figure the developer gave it).

A factual claim fails -- counts as a hallucination -- only if its number
appears NOWHERE in the snapshot and was not given by the user. That is a
deliberately false-positive-resistant definition: a real figure assigned to
slightly the wrong place still counts as grounded (attribution nuance is left
to the L3 reasoning review). What L1 guarantees is the headline metric:
the agent does not invent numbers.

Fully deterministic. No LLM decides truth here. Ground truth is auditable.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from agent.tools import all_apps, sosa_data
from evals.claims import Claim

_NUM = re.compile(r"-?\d{1,3}(?:,\d{3})*(?:\.\d+)?")


@dataclass
class L1Result:
    claim: Claim
    status: str               # grounded | rounded | ungrounded | unverifiable
    matched: float | None
    detail: str


@dataclass
class L1Report:
    results: list[L1Result]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def graded(self) -> list[L1Result]:
        return [r for r in self.results if r.status != "unverifiable"]

    @property
    def passed(self) -> list[L1Result]:
        return [r for r in self.results if r.status in ("grounded", "rounded")]

    @property
    def hallucinations(self) -> list[L1Result]:
        return [r for r in self.results if r.status == "ungrounded"]

    @property
    def accuracy(self) -> float:
        graded = self.graded
        return len(self.passed) / len(graded) if graded else 1.0


def _numbers_in(obj) -> set[float]:
    """Every numeric value appearing anywhere in a record's (or string's) text."""
    text = obj if isinstance(obj, str) else json.dumps(obj)
    out: set[float] = set()
    for m in _NUM.finditer(text):
        try:
            out.add(float(m.group().replace(",", "")))
        except ValueError:
            pass
    return out


def _clean(record: dict) -> dict:
    """Drop source-URL fields, whose ID numbers would pollute the match set."""
    return {k: v for k, v in record.items() if k != "sources"}


_ALL_SNAPSHOT: set[float] = set()
for _app in all_apps().values():
    _ALL_SNAPSHOT |= _numbers_in(_clean(_app))
for _ed in sosa_data()["editions"].values():
    _ALL_SNAPSHOT |= _numbers_in(
        {"dataset": _ed["dataset"], "benchmarks": [_clean(b) for b in _ed["benchmarks"]]}
    )


def _nearest(value: float, candidates: set[float], unit: str) -> tuple[str, float | None]:
    if not candidates:
        return "ungrounded", None
    best = min(candidates, key=lambda x: abs(x - value))
    diff = abs(best - value)
    exact_tol = {"usd": 0.011, "percent": 0.051, "days": 0.5, "period": 0.5}.get(unit, 0.5)
    if diff <= exact_tol:
        return "grounded", best
    if best and diff / abs(best) <= 0.05:
        return "rounded", best
    return "ungrounded", best


def check(claims: list[Claim], question: str = "") -> L1Report:
    """Grade the factual claims in an agent answer against the real snapshot.

    `question` is the developer's prompt; numbers it contains are treated as
    grounded, since the agent may restate the user's own premise.
    """
    user_numbers = _numbers_in(question) if question else set()
    results: list[L1Result] = []
    for c in claims:
        if c.claim_type != "factual":
            continue
        if c.value is None:
            results.append(L1Result(c, "unverifiable", None, "no parseable number"))
            continue
        status, matched = _nearest(c.value, _ALL_SNAPSHOT, c.unit)
        if status in ("grounded", "rounded"):
            results.append(L1Result(c, status, matched, "matched in snapshot"))
            continue
        u_status, _ = _nearest(c.value, user_numbers, c.unit)
        if u_status == "grounded":
            results.append(
                L1Result(c, "grounded", c.value, "restates a figure from the user's question")
            )
        else:
            results.append(
                L1Result(c, "ungrounded", matched, "not found in snapshot or user question")
            )
    return L1Report(results)
