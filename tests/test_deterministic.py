"""Tests for the deterministic eval layers (L1, L2) and the data tools.

These run with no API key and no network -- they exercise exactly the parts of
the harness whose verdicts must be un-cheatable. The LLM layers (claim
extraction, L3 judge) are exercised by the live suite, not here.
"""
from __future__ import annotations

from agent import tools
from evals import factual, logical
from evals.claims import Claim


def _claim(number, ctype, value, unit="usd", subject=""):
    return Claim(text="", number=number, claim_type=ctype, subject=subject,
                 attribute="", value=value, unit=unit)


# --- data tools --------------------------------------------------------------
def test_snapshot_loads():
    assert len(tools.all_apps()) >= 8
    assert "meditation" in tools.all_categories()
    assert "language learning" in tools.all_categories()


def test_get_app_listing_real_app():
    calm = tools.get_app_listing("calm")
    assert calm["name"] == "Calm"
    assert any(s["price_usd"] == 79.99 for s in calm["subscriptions"])


def test_get_app_listing_unknown_app():
    assert "error" in tools.get_app_listing("not_a_real_app")


def test_sosa_benchmarks_present():
    bench = tools.get_sosa_benchmark(edition="2026")
    assert len(bench["benchmarks"]) > 5


# --- L1: factual grounding ---------------------------------------------------
def test_l1_passes_a_real_price():
    rep = factual.check([_claim("$79.99", "factual", 79.99, subject="Calm")])
    assert rep.hallucinations == []
    assert rep.accuracy == 1.0


def test_l1_catches_a_fabricated_number():
    rep = factual.check([_claim("$1234.00", "factual", 1234.0, subject="Calm")])
    assert len(rep.hallucinations) == 1


def test_l1_accepts_a_number_from_the_users_question():
    # The agent may restate a figure the developer gave it.
    rep = factual.check(
        [_claim("65%", "factual", 65.0, unit="percent", subject="my app")],
        question="About 65% of my annual subscribers cancel in year one.",
    )
    assert rep.hallucinations == []


def test_l1_ignores_non_factual_claims():
    # A proposed price is not a factual claim and must not be graded by L1.
    rep = factual.check([_claim("$59.99", "recommendation", 59.99, subject="my app")])
    assert rep.total == 0


# --- L2: logical validity ----------------------------------------------------
def test_l2_validates_a_correct_derivation():
    claims = [
        _claim("$79.99", "factual", 79.99, subject="Calm"),
        _claim("$6.67", "derived", 6.67, subject="Calm"),  # 79.99 / 12
    ]
    rep = logical.check(claims)
    assert rep.errors == []


def test_l2_catches_bad_arithmetic():
    claims = [
        _claim("$79.99", "factual", 79.99, subject="Calm"),
        _claim("$9.00", "derived", 9.00, subject="Calm"),  # not 79.99 / 12
    ]
    rep = logical.check(claims)
    assert len(rep.errors) == 1


def test_l2_validates_a_percentage_complement():
    claims = [
        _claim("72%", "factual", 72.0, unit="percent", subject="churn"),
        _claim("28%", "derived", 28.0, unit="percent", subject="retention"),  # 100 - 72
    ]
    rep = logical.check(claims)
    assert rep.errors == []
