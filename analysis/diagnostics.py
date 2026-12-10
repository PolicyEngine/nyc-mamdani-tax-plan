"""Record-level diagnostics of a dataset's 2024 NYC top tail.

Usage: uv run python analysis/diagnostics.py <runs dir> <NYC cut manifest> <out json>

Reads the 2024 baseline run (checked by summarize.load) and the NYC cut it ran on,
and writes how concentrated the weight of NYC's tax units over $1 million of NY
AGI is: the share on the heaviest records, the heaviest record, the share on
households the local-area file carries over from the national file, and the
largest income input on any record. Weighted totals are MicroSeries sums;
raw weights are read only to rank records and count them.

Run it only on a public dataset: it reports single records.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from microdf import MicroSeries
from policyengine_us import CountryTaxBenefitSystem

sys.path.insert(0, str(Path(__file__).resolve().parent))

from summarize import BENCHMARK_YEAR, check_nyc_only, in_class, load, ms, sha256

TOP_RECORDS = 5
DONOR_SPINE = "asec_puf"


def income_inputs(columns) -> list[str]:
    """Person-level dollar inputs of the model whose names mark them as income."""
    variables = CountryTaxBenefitSystem().variables
    keys = ("income", "gains", "dividend", "interest")
    return sorted(
        c
        for c in columns
        if c in variables
        and variables[c].unit == "currency-USD"
        and not variables[c].formulas
        and not getattr(variables[c], "adds", None)
        and any(k in c for k in keys)
    )


def main(runs_dir: str, manifest_path: str, out_path: str) -> None:
    manifest = json.loads(Path(manifest_path).read_text())
    dataset_sha = manifest["output_sha256"]
    if sha256(Path(manifest["output"])) != dataset_sha:
        raise AssertionError("the NYC cut differs from its manifest")
    run = load(Path(runs_dir), "baseline", BENCHMARK_YEAR, dataset_sha)
    check_nyc_only(run)

    with pd.HDFStore(manifest["output"], "r") as store:
        person = store["person"]
        household = store["household"]

    units = pd.DataFrame(
        {
            "tax_unit_id": run["tax_unit.tax_unit_id"],
            "weight": run["tax_unit.weight"],
            "ny_agi": run["tax_unit.ny_agi"],
            "nyc_ti": run["tax_unit.nyc_taxable_income"],
        }
    )
    links = person[["person_tax_unit_id", "person_household_id"]].drop_duplicates(
        "person_tax_unit_id"
    )
    units = units.merge(
        links, left_on="tax_unit_id", right_on="person_tax_unit_id", how="left"
    ).merge(
        household[["household_id", "household_spine"]],
        left_on="person_household_id",
        right_on="household_id",
        how="left",
    )
    if units["household_spine"].isna().any():
        raise AssertionError("a tax unit has no household in the NYC cut")

    top_mask = in_class(units["ny_agi"].to_numpy(), 1e6, np.inf)
    top = units[top_mask]
    top_weight = float(ms(run, "tax_unit", top_mask).sum())
    heaviest = top.nlargest(TOP_RECORDS, "weight")
    heaviest_mask = units.index.isin(heaviest.index)
    donor_unit = (units["household_spine"] == DONOR_SPINE).to_numpy()
    over_2_5m = in_class(units["nyc_ti"].to_numpy(), 2.5e6, np.inf)

    is_donor = (household["household_spine"] == DONOR_SPINE).to_numpy(dtype=float)
    hh_weights = household["household_weight"].to_numpy()
    donor_hh_share = float(
        MicroSeries(is_donor, weights=hh_weights).sum()
        / MicroSeries(np.ones_like(is_donor), weights=hh_weights).sum()
    )

    inputs = income_inputs(person.columns)
    largest = person[inputs].max()

    out = {
        "dataset_sha256": dataset_sha,
        "units_over_1m_ny_agi": {
            "records": int(top_mask.sum()),
            "weighted": top_weight,
            "share_on_top_records": float(
                ms(run, "tax_unit", top_mask & heaviest_mask).sum() / top_weight
            ),
            "top_records": TOP_RECORDS,
            "heaviest_record": {
                "weight": float(heaviest["weight"].iloc[0]),
                "ny_agi": float(heaviest["ny_agi"].iloc[0]),
            },
            "donor_records": int((top_mask & donor_unit).sum()),
            "share_on_donor_records": float(
                ms(run, "tax_unit", top_mask & donor_unit).sum() / top_weight
            ),
            "largest_ny_agi": float(top["ny_agi"].max()),
        },
        "units_over_2_5m_nyc_taxable_income": {
            "records": int(over_2_5m.sum()),
            "weighted": float(ms(run, "tax_unit", over_2_5m).sum()),
            "nyc_taxable_income": float(
                ms(run, "tax_unit", np.where(over_2_5m, units["nyc_ti"], 0)).sum()
            ),
        },
        "donor_households": {
            "spine": DONOR_SPINE,
            "records": int(is_donor.sum()),
            "share_of_household_weight": donor_hh_share,
        },
        "largest_income_input": {
            "variable": str(largest.idxmax()),
            "value": float(largest.max()),
            "inputs_checked": inputs,
        },
    }
    Path(out_path).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "largest_income_input"}))
    print(
        "largest income input:",
        out["largest_income_input"]["variable"],
        out["largest_income_input"]["value"],
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
