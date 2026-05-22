"""L2 -- logical validity (un-cheatable by math).

Checks every DERIVED claim against the agent's own stated facts. The agent is
instructed to show its work: when it derives a figure (a per-month equivalent,
a price gap, a percentage difference) it should state the retrieved numbers it
came from. L2 takes the agent's factual claims as the basis and asks: can each
derived number be reproduced from that basis by a standard arithmetic step?

Using the agent's *own* facts as the basis -- rather than the whole snapshot --
keeps the basis small, so a derived number only validates when the agent
genuinely showed operands that produce it. That avoids the false positives a
blind search over hundreds of snapshot values would create.

Pure recomputation -- no LLM. Arithmetic is not a matter of opinion.
"""
from __future__ import annotations

from dataclasses import dataclass

from evals.claims import Claim

_REL_TOL = 0.05
_ABS_TOL = 0.05


@dataclass
class L2Result:
    claim: Claim
    status: str   # valid | unverified | unverifiable
    detail: str


@dataclass
class L2Report:
    results: list[L2Result]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def graded(self) -> list[L2Result]:
        return [r for r in self.results if r.status != "unverifiable"]

    @property
    def valid(self) -> list[L2Result]:
        return [r for r in self.results if r.status == "valid"]

    @property
    def errors(self) -> list[L2Result]:
        return [r for r in self.results if r.status == "unverified"]

    @property
    def score(self) -> float:
        graded = self.graded
        return len(self.valid) / len(graded) if graded else 1.0


def _close(x: float, target: float) -> bool:
    return abs(x - target) <= max(_ABS_TOL, _REL_TOL * abs(target))


def _reproducible(value: float, unit: str, basis: list[float]) -> bool:
    """True if `value` is recomputable from the agent's own stated numbers.

    The basis always includes 100, so percentage complements (retention =
    100 - churn) reproduce. Operations cover per-period splits, annualizing,
    differences, ratios, products (e.g. 6 seats x price) and percent-of
    (e.g. installs x conversion-rate).
    """
    if not basis:
        return False
    if unit == "usd":
        for a in basis:
            for split in (a / 2, a / 3, a / 4, a / 6, a / 12, a / 52, a / 365,
                          a * 12, a * 2, a * 3, a * 4, a * 6):
                if _close(split, value):
                    return True
        for a in basis:
            for b in basis:
                for x in (abs(a - b), a * b, a * b / 100):
                    if _close(x, value):
                        return True
        return False
    if unit == "percent":
        for a in basis:
            for b in basis:
                if a == b:
                    continue
                cands = [abs(a - b)]
                if b:
                    cands += [(a - b) / b * 100, (b - a) / b * 100, a / b * 100]
                for x in cands:
                    if _close(x, value):
                        return True
        return False
    # days / counts / multiples
    for a in basis:
        for b in basis:
            cands = [abs(a - b), a + b, a * b, a * b / 100]
            if b:
                cands.append(a / b)
            for x in cands:
                if _close(x, value):
                    return True
    return False


def check(claims: list[Claim]) -> L2Report:
    """Grade derived claims by recomputing them from the agent's own facts."""
    # Basis: every non-derived number the agent stated (facts, comparatives and
    # proposed/hypothetical figures it then computes from), plus 100 for
    # percentage complements.
    basis = [
        c.value for c in claims if c.claim_type != "derived" and c.value is not None
    ] + [100.0]
    results: list[L2Result] = []
    for c in claims:
        if c.claim_type != "derived":
            continue
        if c.value is None:
            results.append(L2Result(c, "unverifiable", "no parseable number"))
            continue
        ok = _reproducible(abs(c.value), c.unit, basis)
        results.append(
            L2Result(
                c,
                "valid" if ok else "unverified",
                "reproducible from the agent's stated figures"
                if ok
                else "not reproducible from the agent's stated figures "
                "(arithmetic error, or operands not shown)",
            )
        )
    return L2Report(results)
