# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "numpy==2.3.5",
# ]
# ///
"""Tax-table benchmark for Mamdani's NYC millionaire income tax.

This is not a PolicyEngine estimate and must not be presented as one: under the
PolicyEngine CONTRIBUTING guide, every fiscal figure presented as a PolicyEngine
estimate comes from a microsimulation run of that scenario, never from a side
model like this one. It gives what the NYC Comptroller's published tax tables
imply for the tax's base and revenue, as a benchmark to compare a PolicyEngine
microsimulation with once a dataset's NYC tail passes ``benchmark_gate.py``
(PolicyEngine/microcosm#1995). A 2024 run compares with the 2024 tax base and
2024 static revenue; a 2027 run with the 2027 columns, whose growth factors are
policyengine-us 2.189.0's.

The tax is a function of one number per return, NYC taxable income, and changes
no other tax for these filers (the federal SALT cap binds, and state tax doesn't
change). So revenue depends only on how NYC taxable income is distributed above
$1 million, which the NYC Comptroller tabulates from the city's PIT study file:

- Table F-9: returns with AGI of $1 million or more (40,700 in 2024); the text
  gives about 34,700 with $1-5 million, 3,500 with $5-10 million and 2,500 with
  $10 million or more.
- Tables F-11 to F-13: each class's AGI and its wages, capital gains, dividends
  and interest, and business income.
- Table F-14: each class's taxable income ($182.8 billion in all).

All are tax year 2024 (preliminary), full-year NYC residents. The classes are NY
AGI. The June report says only "AGI", but the Comptroller's November 2025 fiscal
note on the same series heads it "NYAGI" (Table 4), and its 2019 and 2023 counts
match Table F-9's. Taxable income is 98.0% of AGI in Table F-14, as it is of NY
AGI in DTF's records (and 102.6% of their federal AGI). Within each class, AGI
follows a Pareto distribution, truncated at the class's bounds and fitted to the
class's mean AGI. Each filer's taxable income is their AGI times their class's
ratio of taxable income to AGI (97.9-98.3%). The script splits each class into
equal-probability bins, assigns each bin its exact conditional mean (so class
totals hold exactly), and applies each plan to the resulting synthetic filers.

Scenarios:

- **2024 incomes:** the latest year in the tables, static.
- **2027, central:** each class's income sources grown from 2024 to 2027 with
  policyengine-us 2.189.0's default uprating: the IRS SOI series in
  ``calibration.gov.irs.soi.*``, projected by
  ``calibration.gov.cbo.income_by_source.*``, divided by population growth
  (``calibration.gov.census.populations.total``) for income per return, as
  2.189.0 uprates dollar inputs per capita (PolicyEngine/policyengine-us#9526).
  The number of filers grows with population. Thresholds stay at $1 million and
  $2.5 million. Filers below $1 million in 2024 can cross it by 2027, so the 2027
  populations add DTF's filers with NY AGI of $500,000-999,999 (64,447 returns),
  fitted and grown the same way with their own income mix. DTF's rows are
  full-year New York State residents who lived in the city at the end of the
  year, so they include people who moved into the city during the year.
- **2027, low and high:** the central incomes moved down or up by one standard
  deviation of each class's year-over-year change in taxable income. The June
  report gives about 15, 20 and 38 percentage points for the three classes in
  its text beside Table F-14 (Table F-15 gives 38.1 for $10 million and over).
  It gives none for $500,000-999,999, which takes the $1-5 million class's 15.

Behavioral response: each affected filer's taxable income changes by
``((1 - t1) / (1 - t0)) ** e - 1``, where ``t0`` is the class's combined
federal, state and city marginal rate and ``t1`` adds the plan's extra marginal
rate. The federal part weights 23.8% (20% plus the 3.8% net investment income
tax) on capital gains and on the dividend share of dividends and interest, and
40% (37% plus about 3% of Medicare tax or NIIT) on the rest, by the class's
income mix in the scenario's year. The tables don't split dividends from
interest, so the dividend share is DTF's for NYC filers over $1 million (39%),
and every dividend counts as qualified. Short-term gains, taxed as ordinary
income, sit in capital gains. The state part is New York's bracket rate for each
class (Tax Law § 601): 6.85% for $500,000-999,999, 9.65% for $1-5 million, 10.3%
for $5-10 million and 10.9% for $10 million and over. The first class's crossers
end just over $1 million (at most $1,075,630 of taxable income in the central
case), below the 9.65% bracket, which starts at $1,077,550 for single filers.
The class rates are representative, since the brackets depend on filing status:
9.65% overstates the rate for joint filers in the $1-5 million class below
$2,155,350, and 10.9% applies only above $25 million, where the fit puts filers
with 72% of the $10 million-and-over class's taxable income. Revenue is the city's: the plan's tax on the new
income, plus the city's existing 3.876% top rate on the change in income. ``e``
is the elasticity of taxable income; 1.1 is the value the Comptroller's 2023
report "Raising Revenues" uses.

Not modeled: part-year residents (the Comptroller's tables cover full-year
residents only; DTF's filers who moved into the city count here as full-year,
though they figure city tax for part of the year on Form IT-360.1),
bunching below each threshold under the whole-income reading, migration beyond
what the elasticity captures, timing of collections across fiscal years, and the
December plan's business taxes.

Usage: uv run --frozen --script analysis/tax_table_benchmark.py [out dir]
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

COMPTROLLER = {
    "title": (
        "NYC Comptroller, Comments on New York City's Executive Budget for Fiscal "
        "Year 2027 and Financial Plan for Fiscal Years 2026-2030 (June 9, 2026), "
        "Tables F-9 and F-11 to F-15 and the text beside them"
    ),
    "url": (
        "https://comptroller.nyc.gov/reports/comments-on-new-york-citys-executive-"
        "budget-for-fiscal-year-2027-and-financial-plan-for-fiscal-years-2026-2030/"
    ),
}
COMPTROLLER_NYAGI_NOTE = {
    "title": (
        "NYC Comptroller, The NYC Personal Income Tax Before and After the Pandemic "
        "(November 12, 2025), Table 4"
    ),
    "url": (
        "https://comptroller.nyc.gov/reports/"
        "the-nyc-personal-income-tax-before-and-after-the-pandemic/"
    ),
}
RAISING_REVENUES = {
    "title": "NYC Comptroller, Raising Revenues (2023): elasticity of taxable income",
    "url": "https://comptroller.nyc.gov/reports/raising-revenues/",
}
COMPTROLLER_TI_TOTAL = 182.8e9  # Table F-14, "All $1m+" row, 2024
DTF = {
    "title": (
        "NYS DTF, Personal Income Tax Filers, Summary Dataset 2, tax year 2024, "
        "full-year residents, All New York City, NY AGI $500,000-999,999 and "
        "$1,000,000 and over"
    ),
    "url": "https://data.ny.gov/d/f3t7-zvbx",
    "returns": 41_322,
    "taxable_income": 185_940_603_836,
    # $1,000,000 and over: dividends and interest, to split the Comptroller's
    # combined component.
    "dividends": 15_546_560_799,
    "interest": 24_312_445_477,
}


@dataclass(frozen=True)
class AGIClass:
    """One NY AGI class of full-year residents, tax year 2024."""

    label: str
    lower: float
    upper: float
    returns: float
    agi: float
    taxable_income: float
    wages: float
    capital_gains: float
    dividends_interest: float
    business_income: float
    yoy_sd: float  # standard deviation of year-over-year change in taxable income


INF = float("inf")
TY2024 = (
    AGIClass(
        "$1M-$5M", 1e6, 5e6, 34_700, 66.0e9, 64.8e9, 34.6e9, 9.7e9, 7.8e9, 12.2e9, 0.15
    ),
    AGIClass(
        "$5M-$10M", 5e6, 10e6, 3_500, 24.1e9, 23.7e9, 8.1e9, 5.6e9, 3.9e9, 5.4e9, 0.20
    ),
    AGIClass(
        "$10M+", 10e6, INF, 2_500, 96.4e9, 94.4e9, 14.7e9, 36.0e9, 27.7e9, 11.4e9, 0.38
    ),
)
# DTF's full-year New York State residents who lived in the city at the end of
# 2024, with NY AGI of $500,000-999,999: the filers who can cross $1 million of
# taxable income by 2027. Capital gains are DTF's
# gains less losses from capital and supplemental income; business income adds
# business and farm income to rent, royalty, partnership, estate and trust
# income. The year-over-year SD is the $1M-$5M class's (none is published).
BELOW_THRESHOLD = AGIClass(
    "$500K-$1M",
    5e5,
    1e6,
    64_447,
    43_837_682_871,
    42_192_881_803,
    31_380_039_296,
    3_655_766_525,
    1_392_368_032 + 2_119_535_733,
    1_403_132_242 + 2_844_190_325,
    0.15,
)

# calibration.gov.irs.soi.* in policyengine-us 2.189.0 (IRS SOI series projected
# by calibration.gov.cbo.income_by_source.*): ratio of the 2027 value to the 2024
# value, and population growth (calibration.gov.census.populations.total).
# Dividends and interest blend qualified and non-qualified dividends and taxable
# interest by their 2024 totals.
UPRATING_2024_TO_2027 = {
    "wages": 12_350.8 / 10_832.6,  # employment_income
    "capital_gains": 1_627.2 / 1_277.6,  # long_term_capital_gains
    "dividends_interest": (410.6 + 106.7 + 201.7) / (374.8 + 97.4 + 163.7),
    "business_income": 1_341.1 / 1_268.8,  # partnership_s_corp_income
    "other": 12_350.8 / 10_832.6,  # remainder of AGI, grown like wages
}
POPULATION_2024_TO_2027 = 1.022254
UPRATING_SOURCE = (
    "policyengine-us 2.189.0: calibration.gov.irs.soi.* (IRS SOI series projected "
    "by calibration.gov.cbo.income_by_source.*), per capita with "
    "calibration.gov.census.populations.total"
)
LABEL = (
    "Benchmark from published tax tables, not a PolicyEngine estimate. It gives "
    "what the NYC Comptroller's tables imply, to compare a PolicyEngine "
    "microsimulation with once a dataset passes analysis/benchmark_gate.py."
)

CITY_TOP_RATE = 0.03876
FEDERAL_TOP_RATE = 0.37
MEDICARE_OR_NIIT = 0.03  # blend of 2.35% on wages and 3.8% on investment income
FEDERAL_ORDINARY_RATE = FEDERAL_TOP_RATE + MEDICARE_OR_NIIT
FEDERAL_PREFERENTIAL_RATE = 0.20 + 0.038  # long-term gains and qualified dividends
DIVIDEND_SHARE = DTF["dividends"] / (DTF["dividends"] + DTF["interest"])
# New York's bracket rate for each class (Tax Law § 601; policyengine-us 2.189.0's
# gov.states.ny.tax.income.main). The $500K-$1M class's crossers stay in the 6.85%
# bracket, which runs to $1,077,550 for single filers and $2,155,350 for joint
# filers. The other rates are representative: see the module docstring.
STATE_RATE_BY_CLASS = {
    "$500K-$1M": 0.0685,
    "$1M-$5M": 0.0965,
    "$5M-$10M": 0.103,
    "$10M+": 0.109,
}
ELASTICITIES = (0.0, 0.25, 0.5, 1.1)

# The plans, typed from the sources: (threshold, extra rate) on NYC taxable income.
PLANS = {
    "dec2026_marginal": (
        "December 2026 plan, marginal reading",
        ((1e6, 0.02), (2.5e6, 0.03)),
        "marginal",
    ),
    "dec2026_whole": (
        "December 2026 plan, whole-income reading",
        ((1e6, 0.02), (2.5e6, 0.03)),
        "whole",
    ),
    "campaign_marginal": (
        "Campaign plan, marginal reading",
        ((1e6, 0.02),),
        "marginal",
    ),
    "campaign_whole": ("Campaign plan, whole-income reading", ((1e6, 0.02),), "whole"),
}
BINS_PER_CLASS = 20_000


# ---------------------------------------------------------------- Pareto pieces
def _norm(alpha: float, lo: float, hi: float) -> float:
    return 1.0 - (lo / hi) ** alpha if np.isfinite(hi) else 1.0


def _partial_mean(
    alpha: float, lo: float, hi: float, x1: np.ndarray, x2: np.ndarray
) -> np.ndarray:
    """Integral of x f(x) over [x1, x2] for a Pareto truncated to [lo, hi].

    Computed on x / lo so large thresholds and shapes don't overflow.
    """
    r1, r2 = np.asarray(x1) / lo, np.asarray(x2) / lo
    c = lo * alpha / _norm(alpha, lo, hi)
    if abs(alpha - 1.0) < 1e-12:
        return c * (np.log(r2) - np.log(r1))
    with np.errstate(divide="ignore", over="ignore"):
        upper = np.where(np.isfinite(r2), np.power(r2, 1.0 - alpha), 0.0)
    return c * (np.power(r1, 1.0 - alpha) - upper) / (alpha - 1.0)


def truncated_pareto_mean(alpha: float, lo: float, hi: float) -> float:
    return float(_partial_mean(alpha, lo, hi, np.array(lo), np.array(hi)))


def fit_alpha(mean: float, lo: float, hi: float) -> float:
    """Shape whose truncated Pareto on [lo, hi] has this mean (bisection)."""
    if not lo < mean < (hi if np.isfinite(hi) else INF):
        raise ValueError(f"mean {mean} outside ({lo}, {hi})")
    a, b = (1.0 + 1e-9, 200.0) if not np.isfinite(hi) else (-200.0, 200.0)
    f = lambda x: truncated_pareto_mean(x, lo, hi) - mean  # decreasing in x
    for _ in range(200):
        mid = 0.5 * (a + b)
        if abs(mid) < 1e-9 or abs(mid - 1.0) < 1e-9:
            mid += 1e-7
        if f(mid) > 0:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


def inverse_cdf(alpha: float, lo: float, hi: float, u: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore"):
        return lo * np.power(1.0 - u * _norm(alpha, lo, hi), -1.0 / alpha)


def synthetic_filers(cls: AGIClass, bins: int = BINS_PER_CLASS):
    """Equal-probability bins of the class's AGI, each at its conditional mean."""
    alpha = fit_alpha(cls.agi / cls.returns, cls.lower, cls.upper)
    edges = inverse_cdf(alpha, cls.lower, cls.upper, np.linspace(0.0, 1.0, bins + 1))
    edges[0], edges[-1] = cls.lower, cls.upper
    mass = _partial_mean(alpha, cls.lower, cls.upper, edges[:-1], edges[1:])
    agi = mass * bins  # conditional mean: bin mass over bin probability 1/bins
    weight = np.full(bins, cls.returns / bins)
    return alpha, agi, weight


# ---------------------------------------------------------------- the plans
def extra_tax(taxable_income: np.ndarray, brackets, mode: str) -> np.ndarray:
    tax = np.zeros_like(taxable_income)
    if mode == "marginal":
        for threshold, rate in brackets:
            prev = [r for t, r in brackets if t < threshold]
            step = rate - (prev[-1] if prev else 0.0)
            tax += step * np.maximum(taxable_income - threshold, 0.0)
    elif mode == "whole":
        rate = np.zeros_like(taxable_income)
        for threshold, r in brackets:
            rate = np.where(taxable_income > threshold, r, rate)
        tax = rate * taxable_income
    else:
        raise ValueError(mode)
    return tax


def marginal_extra_rate(taxable_income: np.ndarray, brackets) -> np.ndarray:
    rate = np.zeros_like(taxable_income)
    for threshold, r in brackets:
        rate = np.where(taxable_income > threshold, r, rate)
    return rate


# ---------------------------------------------------------------- scenarios
def class_parts(cls: AGIClass, grown: bool = False) -> dict:
    """The class's AGI by income source, in 2024 or grown to 2027 (aggregate)."""
    other = (
        cls.agi
        - cls.wages
        - cls.capital_gains
        - cls.dividends_interest
        - cls.business_income
    )
    parts = {
        "wages": cls.wages,
        "capital_gains": cls.capital_gains,
        "dividends_interest": cls.dividends_interest,
        "business_income": cls.business_income,
        "other": other,
    }
    if grown:
        parts = {k: v * UPRATING_2024_TO_2027[k] for k, v in parts.items()}
    return parts


def class_growth(cls: AGIClass) -> float:
    return (
        sum(class_parts(cls, grown=True).values()) / cls.agi / POPULATION_2024_TO_2027
    )


def federal_rate(cls: AGIClass, grown: bool = False) -> float:
    """Federal marginal rate weighted by the class's income mix."""
    parts = class_parts(cls, grown)
    preferential = parts["capital_gains"] + DIVIDEND_SHARE * parts["dividends_interest"]
    share = preferential / sum(parts.values())
    return share * FEDERAL_PREFERENTIAL_RATE + (1 - share) * FEDERAL_ORDINARY_RATE


def baseline_rate(cls: AGIClass, grown: bool = False) -> float:
    """t0: the class's combined federal, state and city marginal rate."""
    return federal_rate(cls, grown) + STATE_RATE_BY_CLASS[cls.label] + CITY_TOP_RATE


def build_population(scenario: str, scale_to_dtf: bool = False):
    """Synthetic filers for a scenario: taxable income, weight, t0, class label.

    2027 scenarios add the $500K-$1M class, whose filers can cross $1M.
    """
    ti, w, t0, labels = [], [], [], []
    count_scale = (
        DTF["returns"] / sum(c.returns for c in TY2024) if scale_to_dtf else 1.0
    )
    classes = TY2024 if scenario == "2024" else (BELOW_THRESHOLD, *TY2024)
    for cls in classes:
        _, agi, weight = synthetic_filers(cls)
        income = agi * (cls.taxable_income / cls.agi)
        if cls is not BELOW_THRESHOLD:
            weight = weight * count_scale
        if scenario != "2024":
            income = income * class_growth(cls)
            weight = weight * POPULATION_2024_TO_2027
        if scenario == "2027_low":
            income = income * (1.0 - cls.yoy_sd)
        elif scenario == "2027_high":
            income = income * (1.0 + cls.yoy_sd)
        ti.append(income)
        w.append(weight)
        t0.append(np.full_like(income, baseline_rate(cls, grown=scenario != "2024")))
        labels.append(np.full(income.shape, cls.label, dtype=object))
    return (
        np.concatenate(ti),
        np.concatenate(w),
        np.concatenate(t0),
        np.concatenate(labels),
    )


def revenue(ti, w, t0, plan_key: str, elasticity: float) -> dict:
    _, brackets, mode = PLANS[plan_key]
    dt = marginal_extra_rate(ti, brackets)
    response = np.power((1.0 - t0 - dt) / (1.0 - t0), elasticity)
    ti_new = ti * response
    change = extra_tax(ti_new, brackets, mode) + CITY_TOP_RATE * (ti_new - ti)
    paying = extra_tax(ti_new, brackets, mode) > 0
    return {
        "revenue": float(np.sum(change * w)),
        "returns_paying": float(np.sum(w[paying])),
        "static_tax_on_new_income": float(
            np.sum(extra_tax(ti_new, brackets, mode) * w)
        ),
    }


# ---------------------------------------------------------------- checks
def checks() -> dict:
    out = {}
    for cls in (BELOW_THRESHOLD, *TY2024):
        alpha, agi, weight = synthetic_filers(cls)
        assert abs(np.sum(weight) - cls.returns) < 1e-6 * cls.returns, cls.label
        assert abs(np.sum(agi * weight) - cls.agi) < 1e-6 * cls.agi, cls.label
        assert np.all(agi >= cls.lower - 1) and np.all(agi <= cls.upper), cls.label
        assert np.all(np.diff(agi) > 0), cls.label
        out[cls.label] = {"alpha": alpha, "mean_agi": cls.agi / cls.returns}
    # The two readings differ by a fixed sum at each threshold.
    x = np.array([5e5, 1e6, 1.2e6, 2.5e6, 3e6, 4e7])
    _, b, _ = PLANS["dec2026_marginal"]
    diff = extra_tax(x, b, "whole") - extra_tax(x, b, "marginal")
    expected = np.where(x > 1e6, 2e4, 0) + np.where(x > 2.5e6, 2.5e4, 0)
    assert np.allclose(diff, expected), diff
    # Closed-form values: 2% of $500,000; 2% of $1.5M plus 3% of $500,000; 3% of $3M.
    assert np.isclose(extra_tax(np.array([1.5e6]), b, "marginal")[0], 10_000)
    assert np.isclose(extra_tax(np.array([3.0e6]), b, "marginal")[0], 45_000)
    assert np.isclose(extra_tax(np.array([3.0e6]), b, "whole")[0], 90_000)
    # Zero elasticity reproduces the static tax.
    ti, w, t0, _ = build_population("2024")
    r = revenue(ti, w, t0, "dec2026_marginal", 0.0)
    assert np.isclose(r["revenue"], np.sum(extra_tax(ti, b, "marginal") * w))
    return out


def single_pareto_diagnostic() -> dict:
    """Does one Pareto fitted to all $1M+ filers reproduce the Comptroller's $5M+ split?"""
    n = sum(c.returns for c in TY2024)
    agi = sum(c.agi for c in TY2024)
    alpha = fit_alpha(agi / n, 1e6, INF)
    share_n = (1e6 / 5e6) ** alpha
    agi_above_5m = n * float(
        _partial_mean(alpha, 1e6, INF, np.array(5e6), np.array(INF))
    )
    actual_n = TY2024[1].returns + TY2024[2].returns
    actual_agi = TY2024[1].agi + TY2024[2].agi
    return {
        "alpha": alpha,
        "returns_over_5m": {"single_pareto": n * share_n, "comptroller": actual_n},
        "agi_over_5m": {"single_pareto": agi_above_5m, "comptroller": actual_agi},
    }


# ---------------------------------------------------------------- run
SCENARIOS = {
    "2024": "Tax year 2024 incomes (latest tables)",
    "2027_central": "Tax year 2027, central growth",
    "2027_low": "Tax year 2027, one year-over-year SD lower",
    "2027_high": "Tax year 2027, one year-over-year SD higher",
}


def run() -> dict:
    fits = checks()
    results = {}
    for scen in SCENARIOS:
        ti, w, t0, _ = build_population(scen)
        results[scen] = {}
        for plan in PLANS:
            results[scen][plan] = {
                str(e): revenue(ti, w, t0, plan, e) for e in ELASTICITIES
            }
    ti, w, t0, _ = build_population("2027_central", scale_to_dtf=True)
    dtf_scaled = {plan: revenue(ti, w, t0, plan, 0.0)["revenue"] for plan in PLANS}
    ti24, w24, _, _ = build_population("2024")
    direct = [c for c in TY2024 if c.lower >= 5e6]  # every filer here is over $2.5M
    tables = {
        "returns_over_1m_ti": float(np.sum(w24[ti24 > 1e6])),
        "ti_above_1m": float(np.sum(np.maximum(ti24 - 1e6, 0) * w24)),
        "returns_over_2_5m_ti": float(np.sum(w24[ti24 > 2.5e6])),
        "ti_above_2_5m": float(np.sum(np.maximum(ti24 - 2.5e6, 0) * w24)),
        "ti_all_classes": float(np.sum(ti24 * w24)),
        "returns_over_2_5m_from_5m_plus_classes": float(sum(c.returns for c in direct)),
        "ti_above_2_5m_from_5m_plus_classes": float(
            sum(c.taxable_income - 2.5e6 * c.returns for c in direct)
        ),
    }
    ti27, w27, _, labels27 = build_population("2027_central")
    crossers = (labels27 == BELOW_THRESHOLD.label) & (ti27 > 1e6)
    return {
        "label": LABEL,
        "sources": {
            "comptroller": COMPTROLLER,
            "comptroller_nyagi_note": COMPTROLLER_NYAGI_NOTE,
            "raising_revenues": RAISING_REVENUES,
            "dtf": {k: DTF[k] for k in ("title", "url")},
        },
        "classes": [
            asdict(c)
            | {
                "growth_2024_2027_per_return": class_growth(c),
                "baseline_marginal_rate_2024": baseline_rate(c),
                "baseline_marginal_rate_2027": baseline_rate(c, grown=True),
            }
            for c in (BELOW_THRESHOLD, *TY2024)
        ],
        "crossers_2027_central": {
            "returns": float(np.sum(w27[crossers])),
            "ti_above_1m": float(np.sum((ti27[crossers] - 1e6) * w27[crossers])),
        },
        "pareto_fits": fits,
        "single_pareto_diagnostic": single_pareto_diagnostic(),
        "distribution_2024": tables,
        "scenarios": SCENARIOS,
        "elasticities": list(ELASTICITIES),
        "results": results,
        "sensitivity_dtf_count_scaling_2027_static": dtf_scaled,
        "assumptions": {
            "uprating_2024_to_2027": UPRATING_2024_TO_2027,
            "population_2024_to_2027": POPULATION_2024_TO_2027,
            "uprating_source": UPRATING_SOURCE,
            "federal_rates": {
                "ordinary": FEDERAL_ORDINARY_RATE,
                "preferential": FEDERAL_PREFERENTIAL_RATE,
                "dividend_share_of_dividends_and_interest": DIVIDEND_SHARE,
            },
            "state_rate_by_class": STATE_RATE_BY_CLASS,
            "bins_per_class": BINS_PER_CLASS,
        },
    }


def fmt_b(x: float) -> str:
    return f"${x / 1e9:,.2f}B"


def fmt_m(x: float) -> str:
    """Millions, rounded down to $0.1M, for "more than" statements."""
    return f"${int(x / 1e5) / 10:,.1f}M"


def to_markdown(r: dict) -> str:
    d = r["distribution_2024"]
    dtf_bound = DTF["taxable_income"] - DTF["returns"] * 1e6
    comptroller_returns = sum(c.returns for c in TY2024)
    class_ti = sum(c.taxable_income for c in TY2024)
    fit_returns = (
        d["returns_over_2_5m_ti"] - d["returns_over_2_5m_from_5m_plus_classes"]
    )
    fit_ti = d["ti_above_2_5m"] - d["ti_above_2_5m_from_5m_plus_classes"]
    class_bound = class_ti - 1e6 * comptroller_returns
    fit_adds = d["ti_above_1m"] - class_bound
    over_5m = [c for c in TY2024 if c.lower >= 5e6]
    ratios = " and ".join(f"{c.taxable_income / c.agi:.1%}" for c in over_5m)
    min_ti_5m = min(c.lower * c.taxable_income / c.agi for c in over_5m)
    x = r["crossers_2027_central"]
    lines = [
        (
            f"**{r['label']}** See `analysis/tax_table_benchmark.py` for the method and "
            "sources."
        ),
        "",
        "## Tax base implied by the Comptroller's tables, tax year 2024",
        "",
        (
            "Full-year NYC residents, by NYC taxable income. A 2024 baseline run is "
            "compared with these."
        ),
        "",
        "| Measure | Implied by the tables |",
        "|---|---:|",
        f"| Returns over $1M | {d['returns_over_1m_ti']:,.0f} |",
        f"| Taxable income above $1M | {fmt_b(d['ti_above_1m'])} |",
        f"| Returns over $2.5M | {d['returns_over_2_5m_ti']:,.0f} |",
        f"| Taxable income above $2.5M | {fmt_b(d['ti_above_2_5m'])} |",
        "",
        (
            "`analysis/benchmark_gate.py` already checks taxable income above $1M, "
            "against a lower bound from DTF's records: "
            f"{fmt_b(DTF['taxable_income'])} of taxable income for the "
            f"{DTF['returns']:,} returns over $1M of NY AGI, less $1M a return, or "
            f"{fmt_b(dtf_bound)}. The figure here, from the Comptroller's NY AGI "
            f"classes, is {1 - d['ti_above_1m'] / dtf_bound:.1%} lower. Both group "
            "returns by NY AGI, and the gap is almost entirely in the source "
            f"totals: the Comptroller's tables count {comptroller_returns:,.0f} "
            f"returns and {fmt_b(class_ti)} of taxable income in their class rows "
            f"({fmt_b(COMPTROLLER_TI_TOTAL)} in Table F-14's total row), which less "
            f"$1M a return is {fmt_b(class_bound)}. The fit adds "
            f"${fit_adds / 1e6:,.1f} million, because filers with NY AGI just over "
            "$1M have taxable income just under it. The gate has no check above "
            "$2.5M."
        ),
        "",
        (
            "Of the returns over $2.5M, "
            f"{d['returns_over_2_5m_from_5m_plus_classes']:,.0f} come from the "
            "tables' $5M-and-over classes, which count that many returns over $5M "
            "of NY AGI. At those classes' ratios of taxable income to AGI "
            f"({ratios}), each has more than {fmt_m(min_ti_5m)} of taxable income, "
            "so their "
            f"{fmt_b(d['ti_above_2_5m_from_5m_plus_classes'])} above $2.5M follows "
            f"from the class totals. The other {fit_returns:,.0f} returns and "
            f"{fmt_b(fit_ti)} come from the Pareto fit inside the $1M-$5M class."
        ),
        "",
        (
            "## Implied annual NYC revenue from full-year state residents living in "
            "NYC, by plan, reading and scenario (static)"
        ),
        "",
        (
            "The Comptroller's tables cover full-year residents. The 2027 columns "
            "add DTF's filers with NY AGI of $500K-$1M, full-year New York State "
            "residents who lived in NYC at the end of the year, so they include "
            "people who moved into the city during the year."
        ),
        "",
        "| Plan | " + " | ".join(r["scenarios"][s] for s in r["scenarios"]) + " |",
        "|---|" + "---:|" * len(r["scenarios"]),
    ]
    for plan, (label, _, _) in PLANS.items():
        cells = [fmt_b(r["results"][s][plan]["0.0"]["revenue"]) for s in r["scenarios"]]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += [
        "",
        (
            "## Implied tax year 2027 revenue from full-year state residents living "
            "in NYC (central growth), by elasticity"
        ),
        "",
        "| Plan | " + " | ".join(f"e = {e}" for e in r["elasticities"]) + " |",
        "|---|" + "---:|" * len(r["elasticities"]),
    ]
    for plan, (label, _, _) in PLANS.items():
        cells = [
            fmt_b(r["results"]["2027_central"][plan][str(e)]["revenue"])
            for e in r["elasticities"]
        ]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    sp = r["single_pareto_diagnostic"]
    lines += [
        "",
        "## Inputs and checks",
        "",
        (
            f"- 2027 includes {x['returns']:,.0f} filers from the $500K-$1M class "
            f"who cross $1M of taxable income in the central case, with "
            f"{fmt_b(x['ti_above_1m'])} above $1M."
        ),
        "- Combined marginal rate t0 by class, 2024 and 2027 income mix: "
        + ", ".join(
            f"{c['label']} {c['baseline_marginal_rate_2024']:.1%} and "
            f"{c['baseline_marginal_rate_2027']:.1%}"
            for c in r["classes"]
        )
        + ".",
        "- Pareto shapes by class: "
        + ", ".join(f"{k} {v['alpha']:.2f}" for k, v in r["pareto_fits"].items())
        + ".",
        (
            f"- One Pareto fitted to all $1M+ filers (shape {sp['alpha']:.2f}) "
            f"would put {sp['returns_over_5m']['single_pareto']:,.0f} returns and "
            f"{fmt_b(sp['agi_over_5m']['single_pareto'])} of NY AGI above $5M; the "
            f"Comptroller has {sp['returns_over_5m']['comptroller']:,.0f} and "
            f"{fmt_b(sp['agi_over_5m']['comptroller'])}. The class-by-class fit "
            "uses the Comptroller's split instead."
        ),
        "- Scaling filer counts to DTF's 41,322 returns over $1M of NY AGI (Comptroller: 40,700) "
        "changes 2027 static revenue to: "
        + "; ".join(
            f"{PLANS[k][0]} {fmt_b(v)}"
            for k, v in r["sensitivity_dtf_count_scaling_2027_static"].items()
        )
        + ".",
        "- Growth in income per return, 2024 to 2027: "
        + ", ".join(
            f"{c['label']} {c['growth_2024_2027_per_return']:.3f}" for c in r["classes"]
        )
        + ".",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Tax-table benchmark for the NYC millionaire income tax."
    )
    parser.add_argument(
        "out_dir", nargs="?", default="results", help="output folder (results)"
    )
    out = Path(parser.parse_args(argv).out_dir)
    out.mkdir(parents=True, exist_ok=True)
    r = run()
    (out / "tax_table_benchmark.json").write_text(
        json.dumps(r, indent=2, sort_keys=True) + "\n"
    )
    (out / "tax_table_benchmark.md").write_text(to_markdown(r))
    print(to_markdown(r))


if __name__ == "__main__":
    main()
