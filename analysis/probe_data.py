"""Probe a certified dataset's NYC coverage and top tail before scoring the reform.

Usage: uv run python analysis/probe_data.py <New York cut .h5> <cut manifest> <year> <output json>

Runs the baseline only, on a New York State cut of the dataset (cut_subset.py),
and reports the weighted NYC population, NYC income tax, tax units with NYC
taxable income above $1M, their unweighted record count and Kish effective sample
size.
"""

import hashlib
import json
import sys
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
from policyengine_us import Microsimulation

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dataset import load


def kish(weights: np.ndarray) -> float:
    weights = weights[weights > 0]
    if weights.size == 0:
        return 0.0
    return float(weights.sum() ** 2 / (weights**2).sum())


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            digest.update(block)
    return digest.hexdigest()


def main(dataset: str, manifest_path: str, year: int, out_path: str) -> None:
    start = time.time()
    with open(manifest_path) as f:
        manifest = json.load(f)
    if sha256(dataset) != manifest["output_sha256"] or manifest["state_fips"] != 36:
        raise AssertionError("the dataset is not the New York cut its manifest names")
    data, dropped = load(dataset)
    sim = Microsimulation(dataset=data)

    in_nyc_person = sim.calc("in_nyc", period=year, map_to="person")
    county = sim.calc("county_str", period=year, map_to="household")
    # in_nyc is a household variable; policyengine-core maps it to tax units as
    # each unit's share of its household's people, so test for a positive share.
    in_nyc_tu = sim.calc("in_nyc", period=year, map_to="tax_unit") > 0
    nyc_ti = sim.calc("nyc_taxable_income", period=year)
    nyc_tax = sim.calc("nyc_income_tax", period=year)
    agi = sim.calc("adjusted_gross_income", period=year)
    ny_agi = sim.calc("ny_agi", period=year)

    # Unweighted arrays only for record counts and the Kish effective sample size;
    # every weighted figure comes from MicroSeries methods.
    tu_weight = np.asarray(nyc_ti.weights)
    over = (nyc_ti > 1_000_000) & in_nyc_tu
    over_arr = np.asarray(over.values, dtype=bool)

    county_counts = {}
    county_values = np.asarray(county.values).astype(str)
    hh_weight = np.asarray(county.weights)
    for name in np.unique(county_values):
        mask = county_values == name
        county_counts[name] = {
            "records": int(mask.sum()),
            "weighted_households": float(hh_weight[mask].sum()),
        }
    top_counties = dict(
        sorted(county_counts.items(), key=lambda kv: -kv[1]["weighted_households"])[:15]
    )

    result = {
        "dataset": manifest["source"],
        "dataset_sha256": manifest["source_sha256"],
        "new_york_cut_sha256": manifest["output_sha256"],
        "year": year,
        "policyengine_us": version("policyengine-us"),
        "policyengine_core": version("policyengine-core"),
        "dropped_columns": dropped,
        "ny_people_weighted": float(
            in_nyc_person.count() if hasattr(in_nyc_person, "count") else 0
        ),
        "ny_people_weighted_sum": float((in_nyc_person * 0 + 1).sum()),
        "nyc_people_weighted": float(in_nyc_person.sum()),
        "nyc_tax_units_weighted": float(in_nyc_tu.sum()),
        "nyc_income_tax_total": float(nyc_tax.sum()),
        "nyc_taxable_income_total": float(nyc_ti.sum()),
        "nyc_tax_units_over_1m_weighted": float(over.sum()),
        "nyc_tax_units_over_1m_records": int(over_arr.sum()),
        "nyc_tax_units_over_1m_kish_n": kish(tu_weight[over_arr]),
        "nyc_taxable_income_over_1m_total": float(nyc_ti[over].sum()),
        "nyc_taxable_income_excess_over_1m_total": float(
            ((nyc_ti - 1_000_000) * over).sum()
        ),
        "nyc_agi_over_1m_weighted_units": float(((agi > 1_000_000) & in_nyc_tu).sum()),
        "nyc_ny_agi_over_1m_weighted_units": float(
            ((ny_agi > 1_000_000) & in_nyc_tu).sum()
        ),
        "nyc_ny_agi_total": float((ny_agi * in_nyc_tu).sum()),
        "top_counties": top_counties,
        "seconds": round(time.time() - start, 1),
    }
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(
        json.dumps({k: v for k, v in result.items() if k != "top_counties"}, indent=2)
    )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4])
