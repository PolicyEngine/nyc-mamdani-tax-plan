"""Differential check: this repo's reform against policyengine-us's own.

policyengine-us's contributed reform (``gov.local.ny.mamdani_income_tax``,
levied once per tax unit since PolicyEngine/policyengine-us#9683) and this
repo's campaign-plan reform under the marginal reading are two implementations
of one rule, so each household's change in NYC income tax must match, and both
must equal 2% of NYC taxable income above $1 million.
"""

import sys
from pathlib import Path

import numpy as np
from policyengine_us import Simulation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from reform import plan_reform
from situations import build_situation

YEAR = 2027
CONTRIB = {"gov.local.ny.mamdani_income_tax.in_effect": {"2026-01-01.2100-12-31": True}}
HOUSEHOLDS = [
    {"wages": w, "capital_gains": cg, "married": m, "kids": k, "county": c}
    for w, cg, m, k, c in [
        (2_000_000, 0, False, 0, "NEW_YORK_COUNTY_NY"),
        (2_000_000, 0, True, 2, "NEW_YORK_COUNTY_NY"),
        (900_000, 0, True, 1, "KINGS_COUNTY_NY"),
        (1_000_000, 50_000, False, 0, "QUEENS_COUNTY_NY"),
        (400_000, 5_000_000, True, 0, "NEW_YORK_COUNTY_NY"),
        (25_000_000, 10_000_000, True, 3, "RICHMOND_COUNTY_NY"),
        (3_000_000, 0, False, 2, "BRONX_COUNTY_NY"),
        (3_000_000, 0, True, 0, "WESTCHESTER_COUNTY_NY"),
        (60_000, 0, False, 1, "KINGS_COUNTY_NY"),
    ]
]


def test_matches_contributed_reform():
    situation = build_situation(HOUSEHOLDS, YEAR)
    base = Simulation(situation=situation)
    tax = np.asarray(base.calculate("nyc_income_tax", YEAR), dtype=float)
    ti = np.asarray(base.calculate("nyc_taxable_income", YEAR), dtype=float)
    in_nyc = np.array([h["county"] != "WESTCHESTER_COUNTY_NY" for h in HOUSEHOLDS])
    expected = np.where(in_nyc, 0.02 * np.maximum(ti - 1_000_000, 0), 0.0)
    deltas = {}
    for name, reform in [
        ("local", plan_reform("campaign_marginal")),
        ("contrib", CONTRIB),
    ]:
        sim = Simulation(situation=situation, reform=reform)
        deltas[name] = np.asarray(sim.calculate("nyc_income_tax", YEAR)) - tax
        np.testing.assert_allclose(
            deltas[name], expected, rtol=1e-6, atol=0.01, err_msg=name
        )
    # Guard against a vacuous pass: several households owe the tax, including
    # the married couple with two children, whom a per-member levy would charge
    # four times.
    assert (deltas["local"] > 0).sum() >= 4
    np.testing.assert_allclose(deltas["local"], deltas["contrib"], atol=1.0)
