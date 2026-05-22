"""L2 -- logical validity (un-cheatable by math).

Checks every DERIVED claim against the agent's own stated facts. The agent is
told to show its work; L2 takes its factual claims as the basis and recomputes
each derived number from them. When a derivation reproduces, L2 records the
exact operation it found (e.g. "79.99 / 12") -- so the evaluation surface can
show the real arithmetic, not a verdict word.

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
    status: str        # valid | unverified | unverifiable
    derivation: str    # the operation found, e.g. "79.99 / 12" -- "" if none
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


def _n(x: float) -> str:
    return f"{x:g}"


def _reproduce(value: float, unit: str, basis: list[tuple[float, str]]) -> str | None:
    """Return the arithmetic operation that reproduces `value`, or None.

    `basis` carries units, so a same-unit operation (a price gap, a percentage
    change) only ever uses operands of that unit -- which keeps the reported
    derivation sensible. Cross-unit products (seats x price, installs x rate)
    are still allowed, since those are real derivations.
    """
    if not basis:
        return None
    allv = [v for v, _ in basis]
    usd = [v for v, u in basis if u == "usd"]
    pct = [v for v, u in basis if u == "percent"]

    if unit == "usd":
        for a in usd:
            for b in usd:                              # price gap
                if a > b and _close(a - b, value):
                    return f"{_n(a)} - {_n(b)}"
        for a in usd:                                  # per-period split
            for label, x in (("/ 2", a / 2), ("/ 3", a / 3), ("/ 4", a / 4),
                             ("/ 6", a / 6), ("/ 12", a / 12), ("/ 52", a / 52),
                             ("/ 365", a / 365), ("x 12", a * 12)):
                if _close(x, value):
                    return f"{_n(a)} {label}"
        for a in usd:                                  # price x (seats / rate)
            for b in allv:
                if _close(a * b, value):
                    return f"{_n(a)} x {_n(b)}"
                if b and _close(a * b / 100, value):
                    return f"{_n(a)} x {_n(b)}%"
        return None

    if unit == "percent":
        # point difference -- only meaningful between two percentages
        for a in pct:
            for b in pct:
                if a != b and _close(abs(a - b), value):
                    return f"{_n(max(a, b))} - {_n(min(a, b))} pts"
        # %-change / ratio -- any same-unit pair (a % premium between two
        # prices, a % change between two counts, ...). Never cross-unit.
        others = [v for v, u in basis if u not in ("usd", "percent")]
        for group in (pct, usd, others):
            for a in group:
                for b in group:
                    if a == b or not b:
                        continue
                    if _close((a - b) / b * 100, value) or _close((b - a) / b * 100, value):
                        return f"%-change of {_n(a)} vs {_n(b)}"
                    if _close(a / b * 100, value):
                        return f"{_n(a)} / {_n(b)} x 100"
        return None

    for a in allv:
        for b in allv:
            if _close(abs(a - b), value):
                return f"{_n(max(a, b))} - {_n(min(a, b))}"
            if _close(a + b, value):
                return f"{_n(a)} + {_n(b)}"
            if _close(a * b, value):
                return f"{_n(a)} x {_n(b)}"
            if b and _close(a * b / 100, value):
                return f"{_n(a)} x {_n(b)}%"
            if b and _close(a / b, value):
                return f"{_n(a)} / {_n(b)}"
    return None


def check(claims: list[Claim]) -> L2Report:
    """Grade derived claims by recomputing them from the agent's own facts."""
    # Basis: every non-derived number the agent stated, with its unit, plus 100
    # for percentage complements (retention = 100 - churn).
    basis = [
        (c.value, c.unit)
        for c in claims
        if c.claim_type != "derived" and c.value is not None
    ]
    basis.append((100.0, "percent"))
    results: list[L2Result] = []
    for c in claims:
        if c.claim_type != "derived":
            continue
        if c.value is None:
            results.append(L2Result(c, "unverifiable", "", "no parseable number"))
            continue
        op = _reproduce(abs(c.value), c.unit, basis)
        if op:
            results.append(L2Result(c, "valid", op, "recomputed from the agent's own figures"))
        else:
            results.append(L2Result(
                c, "unverified", "",
                "not reproducible from the agent's stated figures",
            ))
    return L2Report(results)
