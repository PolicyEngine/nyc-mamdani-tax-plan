"""Checks of the tax-table benchmark (analysis/tax_table_benchmark.py).

Needs only numpy, pytest and hypothesis, so it also runs without the project's
PolicyEngine environment:

    uv run --no-project --with numpy==2.3.5 --with pytest==9.2.0 \
        --with hypothesis==6.170.35 pytest tests/test_tax_table_benchmark.py
"""

import itertools
import sys
from pathlib import Path

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import tax_table_benchmark as tb


def scalar_extra_tax(ti: float, brackets, mode: str) -> float:
    """Restatement of each plan for one filer, written apart from extra_tax."""
    if mode == "marginal":
        tax, prev_rate = 0.0, 0.0
        for threshold, rate in brackets:
            if ti > threshold:
                tax += (rate - prev_rate) * (ti - threshold)
            prev_rate = rate
        return tax
    rate = 0.0
    for threshold, r in brackets:
        if ti > threshold:
            rate = r
    return rate * ti


@settings(max_examples=200, deadline=None)
@given(
    st.floats(min_value=0, max_value=5e8, allow_nan=False),
    st.sampled_from(sorted(tb.PLANS)),
)
def test_extra_tax_matches_scalar_restatement(ti, plan):
    _, brackets, mode = tb.PLANS[plan]
    got = tb.extra_tax(np.array([ti]), brackets, mode)[0]
    assert np.isclose(got, scalar_extra_tax(ti, brackets, mode), rtol=1e-12, atol=1e-6)


@settings(max_examples=100, deadline=None)
@given(
    st.floats(min_value=1e5, max_value=1e7),
    st.floats(min_value=1.5, max_value=20.0),
    st.floats(min_value=0.05, max_value=0.95),
)
def test_fit_alpha_recovers_bounded_mean(lo, ratio, position):
    hi = lo * ratio
    mean = lo + position * (hi - lo)
    alpha = tb.fit_alpha(mean, lo, hi)
    assert np.isclose(tb.truncated_pareto_mean(alpha, lo, hi), mean, rtol=1e-8)


@settings(max_examples=50, deadline=None)
@given(st.floats(min_value=1.05, max_value=10.0))
def test_fit_alpha_recovers_open_top_class(alpha):
    lo = 1e7
    mean = alpha / (alpha - 1.0) * lo  # untruncated Pareto mean
    assert np.isclose(tb.fit_alpha(mean, lo, tb.INF), alpha, rtol=1e-6)


def test_synthetic_filers_keep_class_totals():
    for cls in tb.TY2024:
        _, agi, weight = tb.synthetic_filers(cls)
        assert np.isclose(weight.sum(), cls.returns, rtol=1e-9)
        assert np.isclose((agi * weight).sum(), cls.agi, rtol=1e-6)
        assert agi.min() >= cls.lower - 1 and agi.max() <= cls.upper


def test_population_reproduces_comptroller_taxable_income():
    ti, w, _, _ = tb.build_population("2024")
    expected = sum(c.taxable_income for c in tb.TY2024)
    assert np.isclose((ti * w).sum(), expected, rtol=1e-6)


def test_readings_differ_by_fixed_sums():
    _, brackets, _ = tb.PLANS["dec2026_marginal"]
    ti, _, _, _ = tb.build_population("2024")
    gap = tb.extra_tax(ti, brackets, "whole") - tb.extra_tax(ti, brackets, "marginal")
    expected = np.where(ti > 1e6, 20_000.0, 0.0) + np.where(ti > 2.5e6, 25_000.0, 0.0)
    assert np.allclose(gap, expected)


def test_revenue_falls_with_elasticity_and_rises_with_income():
    for plan in tb.PLANS:
        by_e = []
        for e in tb.ELASTICITIES:
            ti, w, t0, _ = tb.build_population("2027_central")
            by_e.append(tb.revenue(ti, w, t0, plan, e)["revenue"])
        assert all(a > b for a, b in itertools.pairwise(by_e)), (plan, by_e)
        by_scen = []
        for scen in ("2027_low", "2027_central", "2027_high"):
            ti, w, t0, _ = tb.build_population(scen)
            by_scen.append(tb.revenue(ti, w, t0, plan, 0.0)["revenue"])
        assert by_scen[0] < by_scen[1] < by_scen[2], (plan, by_scen)


def test_zero_elasticity_is_static_tax():
    ti, w, t0, _ = tb.build_population("2027_central")
    for plan, (_, brackets, mode) in tb.PLANS.items():
        static = (tb.extra_tax(ti, brackets, mode) * w).sum()
        assert np.isclose(
            tb.revenue(ti, w, t0, plan, 0.0)["revenue"], static, rtol=1e-12
        )
