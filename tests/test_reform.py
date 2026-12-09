"""Invariants of the Mamdani NYC millionaire tax reforms.

Properties checked for every generated household (Hypothesis draws batches so each
example is one simulation), for every plan in ``reform.PLANS``:

1. Closed form: the change in NYC income tax equals an independent scalar
   computation of the plan from NYC taxable income for NYC residents, and 0
   elsewhere.
2. Accounting: the fall in household net income equals the rise in household tax
   less the rise in household benefits.
3. The tax is levied once per return: household size does not change it.
4. A zero rate reproduces the baseline exactly (the reform wraps, not copies,
   the baseline formula).
5. The tax is zero before the start year.
6. Monotonicity: under the marginal reading the tax never falls as wages rise.
7. The 2027 baseline correction keeps the 2026 NYC rate schedule.

The differential test against the fixed upstream reform lives in
test_upstream_differential.py.
"""

import sys
from pathlib import Path

import numpy as np
import pytest
from hypothesis import HealthCheck, Phase, given, settings
from hypothesis import strategies as st
from policyengine_us import Simulation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from reform import PLANS, build_reform, nyc_rate_extension, plan_reform
from situations import NON_NYC_NY_COUNTIES, NYC_COUNTIES, build_situation

YEAR = 2026


def scalar_extra_tax(taxable_income: float, brackets, mode: str) -> float:
    """Independent restatement of each plan, one filer at a time."""
    if mode == "marginal":
        total = 0.0
        for i, (threshold, rate) in enumerate(brackets):
            upper = brackets[i + 1][0] if i + 1 < len(brackets) else float("inf")
            if taxable_income > threshold:
                total += rate * (min(taxable_income, upper) - threshold)
        return total
    reached = [rate for threshold, rate in brackets if taxable_income > threshold]
    return reached[-1] * taxable_income if reached else 0.0


household_strategy = st.fixed_dictionaries(
    {
        "wages": st.one_of(
            st.floats(0, 4_000_000),
            st.floats(950_000, 1_100_000),
            st.floats(2_400_000, 2_600_000),
            st.just(1_000_000.0),
        ),
        "capital_gains": st.one_of(st.just(0.0), st.floats(0, 5_000_000)),
        "married": st.booleans(),
        "kids": st.integers(0, 3),
        "county": st.sampled_from(NYC_COUNTIES + NON_NYC_NY_COUNTIES),
    }
)
batch_strategy = st.lists(household_strategy, min_size=5, max_size=25)
SETTINGS = settings(
    max_examples=3,
    deadline=None,
    # Each example is a full simulation, so shrinking takes minutes; report the
    # first failing batch as drawn.
    phases=[Phase.explicit, Phase.reuse, Phase.generate],
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)

VARIABLES = [
    "nyc_income_tax",
    "nyc_income_tax_before_credits",
    "nyc_taxable_income",
    "in_nyc",
    "household_net_income",
    "household_tax",
    "household_benefits",
    "income_tax",
]


def run(households, reform=None, year=YEAR):
    sim = Simulation(situation=build_situation(households, year), reform=reform)
    return {var: np.asarray(sim.calculate(var, year), dtype=float) for var in VARIABLES}


@pytest.mark.parametrize("plan_key", sorted(PLANS))
@SETTINGS
@given(households=batch_strategy)
def test_closed_form_and_accounting(plan_key, households):
    plan = PLANS[plan_key]
    base = run(households)
    ref = run(households, plan_reform(plan_key))
    expected = [
        scalar_extra_tax(ti, plan.brackets, plan.mode)
        if h["county"] in NYC_COUNTIES
        else 0.0
        for ti, h in zip(base["nyc_taxable_income"], households)
    ]
    # PolicyEngine stores these as float32: about 7 significant digits.
    np.testing.assert_allclose(
        ref["nyc_income_tax"] - base["nyc_income_tax"], expected, rtol=1e-6, atol=0.01
    )
    d_net = ref["household_net_income"] - base["household_net_income"]
    d_tax = ref["household_tax"] - base["household_tax"]
    d_ben = ref["household_benefits"] - base["household_benefits"]
    # A multi-million-dollar net income carries about $0.25 of float32 rounding.
    np.testing.assert_allclose(-d_net, d_tax - d_ben, atol=1.0)
    assert (d_net <= 1.0).all()


@SETTINGS
@given(households=batch_strategy)
def test_zero_rate_is_baseline(households):
    base = run(households)
    zero = run(households, build_reform(((1_000_000, 0.0), (2_500_000, 0.0)), "whole"))
    for var in base:
        np.testing.assert_array_equal(zero[var], base[var], err_msg=var)


def test_once_per_return_regardless_of_household_size():
    households = [
        {"wages": 2_000_000, "married": m, "kids": k, "county": "KINGS_COUNTY_NY"}
        for m, k in [(False, 0), (True, 0), (True, 2), (False, 3)]
    ]
    base = run(households)
    ref = run(households, plan_reform("campaign_marginal"))
    delta = ref["nyc_income_tax"] - base["nyc_income_tax"]
    np.testing.assert_allclose(
        delta, 0.02 * (base["nyc_taxable_income"] - 1_000_000), rtol=1e-6, atol=0.01
    )
    # Every unit owes roughly 2% of about $1M, never a multiple of it.
    assert (delta < 21_000).all() and (delta > 19_000).all()


def test_zero_before_start_year():
    households = [{"wages": 3_000_000, "county": "NEW_YORK_COUNTY_NY"}]
    late = build_reform(((1_000_000, 0.02),), "marginal", start_year=2027)
    base = run(households, year=2026)
    ref = run(households, late, year=2026)
    np.testing.assert_array_equal(ref["nyc_income_tax"], base["nyc_income_tax"])
    base27 = run(households, year=2027)
    ref27 = run(households, late, year=2027)
    assert ref27["nyc_income_tax"][0] - base27["nyc_income_tax"][0] > 30_000


def test_marginal_reading_monotone_in_wages():
    wages = np.linspace(500_000, 4_000_000, 36)
    households = [{"wages": float(w), "county": "QUEENS_COUNTY_NY"} for w in wages]
    base = run(households)
    ref = run(households, plan_reform("dec2026_marginal"))
    delta = ref["nyc_income_tax"] - base["nyc_income_tax"]
    assert (np.diff(delta) >= -1e-6).all()


def test_whole_reading_jumps_at_thresholds():
    # Just over each threshold, the whole-income reading charges the rate on all
    # income: about $20,000 at $1M and $75,000 at $2.5M of NYC taxable income.
    households = [
        {"wages": w, "county": "NEW_YORK_COUNTY_NY"} for w in [1_020_000, 2_520_000]
    ]
    base = run(households)
    ref = run(households, plan_reform("dec2026_whole"))
    delta = ref["nyc_income_tax"] - base["nyc_income_tax"]
    ti = base["nyc_taxable_income"]
    assert ti[0] > 1_000_000 and ti[1] > 2_500_000
    np.testing.assert_allclose(delta, [0.02 * ti[0], 0.03 * ti[1]], rtol=1e-6)


def test_plans_on_top_of_2027_rate_extension():
    # The scenario runner applies (rate extension, plan) as one reform tuple.
    households = [
        {"wages": w, "married": m, "county": "KINGS_COUNTY_NY"}
        for w, m in [(800_000, False), (1_800_000, True), (6_000_000, False)]
    ]
    base = run(households, nyc_rate_extension(), year=2027)
    for key, plan in PLANS.items():
        ref = run(households, (nyc_rate_extension(), plan_reform(key)), year=2027)
        expected = [
            scalar_extra_tax(ti, plan.brackets, plan.mode)
            for ti in base["nyc_taxable_income"]
        ]
        np.testing.assert_allclose(
            ref["nyc_income_tax"] - base["nyc_income_tax"],
            expected,
            rtol=1e-6,
            atol=0.01,
            err_msg=key,
        )


def test_2027_baseline_keeps_2026_nyc_schedule():
    households = [{"wages": 500_000, "county": "BRONX_COUNTY_NY"}]
    fixed = run(households, nyc_rate_extension(), year=2027)
    ti = fixed["nyc_taxable_income"][0]
    # Single schedule, 2026 rates: 3.078% to $12k, 3.762% to $25k, 3.819% to $50k,
    # 3.876% above. Compare tax before credits: at this income the filer still
    # gets the refundable NYC school tax credit (taxable income under $500,000).
    schedule = (
        0.03078 * 12_000 + 0.03762 * 13_000 + 0.03819 * 25_000 + 0.03876 * (ti - 50_000)
    )
    assert fixed["nyc_income_tax_before_credits"][0] == pytest.approx(
        schedule, rel=1e-5
    )
    unfixed = run(households, year=2027)
    assert (
        unfixed["nyc_income_tax_before_credits"][0]
        < 0.5 * fixed["nyc_income_tax_before_credits"][0]
    )
