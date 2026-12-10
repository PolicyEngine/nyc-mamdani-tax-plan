"""Checks of the tax-table benchmark (analysis/tax_table_benchmark.py).

    uv run --frozen pytest tests/test_tax_table_benchmark.py

They need only numpy, pytest and hypothesis, so they also run without the
project's PolicyEngine environment:

    uv run --no-project --python 3.12 --with numpy==2.3.5 --with pytest==9.2.0 \
        --with hypothesis==6.170.35 pytest tests/test_tax_table_benchmark.py
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "analysis"))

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


def test_checks_pass():
    """The script's own checks, including the strict > at each threshold."""
    tb.checks()


def same(a, b, rel=1e-9):
    """Whether two JSON values match, with floats equal to a relative tolerance.

    Sums over the fitted bins differ in the last digits between platforms.
    """
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], rel) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, rel) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return a == pytest.approx(b, rel=rel, abs=0)
    return a == b


def test_committed_results_match_the_script():
    """results/tax_table_benchmark.json is what the script produces now."""
    r = tb.run()
    committed = json.loads((REPO / "results" / "tax_table_benchmark.json").read_text())
    assert same(committed, json.loads(json.dumps(r, sort_keys=True)))
    md = (REPO / "results" / "tax_table_benchmark.md").read_text()
    assert md == tb.to_markdown(r)


def test_both_outputs_carry_the_label():
    r = tb.run()
    assert "not a PolicyEngine estimate" in r["label"]
    assert tb.to_markdown(r).startswith(f"**{r['label']}**")


def test_2027_adds_filers_who_cross_1m():
    _, _, _, labels24 = tb.build_population("2024")
    ti27, w27, _, labels27 = tb.build_population("2027_central")
    below = labels27 == tb.BELOW_THRESHOLD.label

    assert tb.BELOW_THRESHOLD.label not in set(labels24)
    assert np.all(ti27[below] < 1e6 * tb.class_growth(tb.BELOW_THRESHOLD))
    assert 0 < np.sum(w27[below & (ti27 > 1e6)]) < np.sum(w27[below])
    # Crossers add to the whole-income reading more than to the marginal one.
    _, b, _ = tb.PLANS["dec2026_marginal"]
    whole = np.sum(tb.extra_tax(ti27[below], b, "whole") * w27[below])
    marginal = np.sum(tb.extra_tax(ti27[below], b, "marginal") * w27[below])
    assert whole > 10 * marginal > 0


def test_crossers_stay_in_the_6_85_bracket():
    """Every central-case crosser is below New York's 9.65% bracket."""
    ti, _, _, labels = tb.build_population("2027_central")
    crossers = (labels == tb.BELOW_THRESHOLD.label) & (ti > 1e6)
    assert crossers.any()
    # 9.65% starts at $1,077,550 of taxable income for single filers (Tax Law § 601)
    # and higher for the other filing statuses.
    assert ti[crossers].max() < 1_077_550
    assert tb.STATE_RATE_BY_CLASS[tb.BELOW_THRESHOLD.label] == 0.0685


def test_federal_rate_weights_the_income_mix():
    for cls in (tb.BELOW_THRESHOLD, *tb.TY2024):
        for grown in (False, True):
            parts = tb.class_parts(cls, grown)
            share = (
                parts["capital_gains"] + tb.DIVIDEND_SHARE * parts["dividends_interest"]
            ) / sum(parts.values())
            expected = 0.238 * share + 0.40 * (1 - share)
            assert np.isclose(tb.federal_rate(cls, grown), expected)
            assert 0.238 < tb.federal_rate(cls, grown) < 0.40
    # The top class, with the most capital income, has the lowest federal rate.
    rates = [tb.federal_rate(c) for c in tb.TY2024]
    assert rates == sorted(rates, reverse=True)


def test_help_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        tb.main(["--help"])
    assert not any(tmp_path.iterdir())
