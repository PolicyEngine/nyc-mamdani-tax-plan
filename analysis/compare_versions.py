"""Compare the tax-year-2024 baseline run under two policyengine-us versions.

Usage: uv run python analysis/compare_versions.py <old run .npz> <new run .npz> <NYC cut .h5> <out .json>

Both runs are run_scenario.py outputs on the same NYC cut: the old one made under
policyengine.py 6.24.0 (policyengine-us 2.2.2) by commit 859c9c0, the new one under
the current environment. The script checks that the two runs hold the same tax
units, households and people with the same weights, then reports weighted totals
for all NYC tax units and for those over $1 million of NY AGI, and how much of
the change in AGI two inputs account for: estate and trust income and state
income tax refunds, which policyengine-us added to gross income after 2.2.2
(PolicyEngine/policyengine-us#9633 and #9422).
"""

import json
import sys

import numpy as np
import pandas as pd
from microdf import MicroSeries

VARIABLES = [
    "employment_income",
    "long_term_capital_gains",
    "adjusted_gross_income",
    "ny_agi",
    "ny_taxable_income",
    "nyc_taxable_income",
    "nyc_income_tax",
    "ny_income_tax",
    "income_tax",
]
ADDED_SOURCES = ["estate_income", "salt_refund_income"]


def main(old_path: str, new_path: str, dataset: str, out_path: str) -> None:
    old, new = dict(np.load(old_path)), dict(np.load(new_path))
    for entity in ["tax_unit", "household", "person"]:
        if not np.array_equal(old[f"{entity}.weight"], new[f"{entity}.weight"]):
            raise AssertionError(f"{entity} weights differ between the runs")
    if not np.array_equal(old["tax_unit.tax_unit_id"], new["tax_unit.tax_unit_id"]):
        raise AssertionError("tax unit ids differ between the runs")
    weight = new["tax_unit.weight"]

    def total(values, mask=None) -> float:
        values = np.asarray(values, dtype=float)
        if mask is not None:
            values = values * mask
        return float(MicroSeries(values, weights=weight).sum())

    tail_old = old["tax_unit.ny_agi"] > 1e6
    tail_new = new["tax_unit.ny_agi"] > 1e6
    out = {
        "tax_units_over_1m_ny_agi": {
            "old": total(tail_old),
            "new": total(tail_new),
            "records_old": int(tail_old.sum()),
            "records_new": int(tail_new.sum()),
        },
        "taxable_income_above_1m": {
            "old": total(np.maximum(old["tax_unit.nyc_taxable_income"] - 1e6, 0)),
            "new": total(np.maximum(new["tax_unit.nyc_taxable_income"] - 1e6, 0)),
        },
    }
    for name in VARIABLES:
        a, b = old[f"tax_unit.{name}"], new[f"tax_unit.{name}"]
        out[name] = {
            "all_old": total(a),
            "all_new": total(b),
            "over_1m_old": total(a, tail_old),
            "over_1m_new": total(b, tail_new),
            "tax_units_changed": int((np.abs(b - a) > 1).sum()),
        }
    with pd.HDFStore(dataset, mode="r") as store:
        person = store["/person"]
    added = (
        person.groupby("person_tax_unit_id")[ADDED_SOURCES]
        .sum()
        .reindex(new["tax_unit.tax_unit_id"])
        .fillna(0)
    )
    d_agi = (
        new["tax_unit.adjusted_gross_income"] - old["tax_unit.adjusted_gross_income"]
    )
    out["agi_change_from_added_sources"] = {
        "agi_change": total(d_agi),
        **{name: total(added[name].to_numpy()) for name in ADDED_SOURCES},
        "agi_change_over_1m": total(d_agi, tail_new),
        **{
            f"{name}_over_1m": total(added[name].to_numpy(), tail_new)
            for name in ADDED_SOURCES
        },
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
