"""Print each test household's change in NYC income tax under one implementation.

Usage: python tests/upstream_delta.py {local|contrib} <year>

``local`` applies this repo's reform (analysis/reform.py). ``contrib`` switches on
policyengine-us's own contributed reform through its parameter,
``gov.local.ny.mamdani_income_tax.in_effect``. Run ``contrib`` under the latest
policyengine-us (fixed in #9683) for a differential check, or under the pinned
2.2.2 to show the per-member levy it fixed.
"""

import json
import sys
from pathlib import Path

import numpy as np
from policyengine_us import Simulation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from situations import build_situation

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


def main(mode: str, year: int) -> None:
    if mode == "local":
        from reform import plan_reform

        reform = plan_reform("campaign_marginal")
    elif mode == "contrib":
        reform = {
            "gov.local.ny.mamdani_income_tax.in_effect": {"2026-01-01.2100-12-31": True}
        }
    else:
        raise ValueError(mode)
    situation = build_situation(HOUSEHOLDS, year)
    base = Simulation(situation=situation)
    ref = Simulation(situation=situation, reform=reform)
    delta = np.asarray(ref.calculate("nyc_income_tax", year)) - np.asarray(
        base.calculate("nyc_income_tax", year)
    )
    taxable = np.asarray(base.calculate("nyc_taxable_income", year))
    print(json.dumps({"delta": delta.tolist(), "nyc_taxable_income": taxable.tolist()}))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
