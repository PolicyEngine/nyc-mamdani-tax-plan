"""Compare the tax-year-2024 baseline run under policyengine-us 2.2.2 and now.

Usage:
    uv run python analysis/compare_versions.py <old run .npz> <new run .npz> \
        <NYC cut .h5> <out .json>

Both runs are run_scenario.py outputs for 2024 on the same NYC cut, each with its
metadata (.json) beside it. The old run is commit 859c9c0's "pinned" scenario,
made under policyengine.py 6.24.0, which pins policyengine-us 2.2.2
(results/runs/pinned_2024.json records it); the new one is the current
"baseline". The script refuses runs with another version, year or dataset, and
runs whose tax units, households, weights, wages or long-term capital gains
differ.

It reports weighted totals for all NYC tax units and for those over $1 million
of NY AGI under each version, and measures, from the cut and the two runs, the
inputs that policyengine-us reads differently since 2.2.2:
- estate and trust income, which federal gross income counts since #9633;
- state income tax refunds, which federal gross income counts and New York
  subtracts since #9422;
- the stored tax-unit roles, which policyengine-us uses since #9617 (2.2.2
  assigned head and spouse by age), measured over tax units where the file
  marks an adult as a dependent;
- the tax-unit mortgage-interest inputs, which policyengine-us stopped reading
  in #9605 (2.2.2 used them when the person-level input was zero).
Sums over people count only the head and spouse the file names, since
policyengine-us leaves dependents' income out of the unit's gross income.
"""

import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from microdf import MicroSeries

OLD_VERSION = "2.2.2"
OVER = 1e6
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
# Inputs whose per-unit values must match exactly across versions.
UNCHANGED = ["employment_income", "long_term_capital_gains"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def model_version(meta: dict) -> str:
    """The policyengine-us version a run used (old runs record it in the bundle)."""
    if "policyengine_us" in meta:
        return meta["policyengine_us"]
    return meta["bundle"]["model_version"]


def main(old_path: str, new_path: str, dataset: str, out_path: str) -> None:
    old_npz, new_npz, cut = Path(old_path), Path(new_path), Path(dataset)
    old_meta = json.loads(old_npz.with_suffix(".json").read_text())
    new_meta = json.loads(new_npz.with_suffix(".json").read_text())
    cut_sha = sha256(cut)
    expected = {
        "old": (old_meta, OLD_VERSION),
        "new": (new_meta, version("policyengine-us")),
    }
    for name, (meta, want) in expected.items():
        if model_version(meta) != want:
            raise AssertionError(f"{name} run used {model_version(meta)}, not {want}")
        if meta["year"] != 2024 or meta["dataset_sha256"] != cut_sha:
            raise AssertionError(f"{name} run is not a 2024 run on this NYC cut")
    old, new = dict(np.load(old_npz)), dict(np.load(new_npz))
    for key in ["tax_unit.tax_unit_id", "household.household_id"]:
        if not np.array_equal(old[key], new[key]):
            raise AssertionError(f"{key} differs between the runs")
    for entity in ["tax_unit", "household", "person"]:
        if not np.array_equal(old[f"{entity}.weight"], new[f"{entity}.weight"]):
            raise AssertionError(f"{entity} weights differ between the runs")
    for name in UNCHANGED:
        if not np.allclose(old[f"tax_unit.{name}"], new[f"tax_unit.{name}"], atol=0.01):
            raise AssertionError(f"{name} differs between the runs")
    ids = new["tax_unit.tax_unit_id"]
    weight = new["tax_unit.weight"]

    def total(values, mask=None) -> float:
        values = np.asarray(values, dtype=float)
        if mask is not None:
            values = np.where(mask, values, 0.0)
        return float(MicroSeries(values, weights=weight).sum())

    def count(mask) -> dict:
        return {"tax_units": int(mask.sum()), "weighted": total(mask)}

    tail_old = old["tax_unit.ny_agi"] > OVER
    tail_new = new["tax_unit.ny_agi"] > OVER
    out = {
        "inputs": {
            "nyc_cut_sha256": cut_sha,
            **{
                name: {
                    "run": path.name,
                    "run_sha256": sha256(path),
                    "scenario": meta["scenario"],
                    "policyengine_us": model_version(meta),
                }
                for name, path, meta in [
                    ("old", old_npz, old_meta),
                    ("new", new_npz, new_meta),
                ]
            },
        },
        "over_1m_ny_agi": {"old": count(tail_old), "new": count(tail_new)},
        "taxable_income_above_1m": {
            "old": total(np.maximum(old["tax_unit.nyc_taxable_income"] - OVER, 0)),
            "new": total(np.maximum(new["tax_unit.nyc_taxable_income"] - OVER, 0)),
        },
        "totals": {
            name: {
                "all_old": total(old[f"tax_unit.{name}"]),
                "all_new": total(new[f"tax_unit.{name}"]),
                "over_1m_old": total(old[f"tax_unit.{name}"], tail_old),
                "over_1m_new": total(new[f"tax_unit.{name}"], tail_new),
                "tax_units_changed": int(
                    (
                        np.abs(new[f"tax_unit.{name}"] - old[f"tax_unit.{name}"]) > 1
                    ).sum()
                ),
            }
            for name in VARIABLES
        },
    }

    with pd.HDFStore(cut, mode="r") as store:
        person = store["/person"]
        tax_unit = store["/tax_unit"].set_index("tax_unit_id")
    if set(person["person_tax_unit_id"]) != set(ids) or set(tax_unit.index) != set(ids):
        raise AssertionError("the cut's tax units differ from the runs'")
    filer = person["tax_unit_role_input"].isin(["HEAD", "SPOUSE"])
    adult_dependent = (person["tax_unit_role_input"] == "DEPENDENT") & (
        person["age"] >= 18
    )
    people = pd.DataFrame(
        {
            "tax_unit": person["person_tax_unit_id"],
            "estate_income": np.where(filer, person["estate_income"].clip(lower=0), 0),
            "salt_refund_income": np.where(
                filer, person["salt_refund_income"].clip(lower=0), 0
            ),
            "home_mortgage_interest": person["home_mortgage_interest"],
            "adult_dependent": adult_dependent,
        }
    )
    by_unit = (
        people.groupby("tax_unit")
        .agg(
            estate_income=("estate_income", "sum"),
            salt_refund_income=("salt_refund_income", "sum"),
            home_mortgage_interest=("home_mortgage_interest", "sum"),
            adult_dependent=("adult_dependent", "any"),
        )
        .reindex(ids)
    )
    tax_unit = tax_unit.reindex(ids)

    def change(name):
        return new[f"tax_unit.{name}"] - old[f"tax_unit.{name}"]

    def largest(name, mask) -> float:
        values = np.maximum(old[f"tax_unit.{name}"], new[f"tax_unit.{name}"])
        return float(values[mask].max()) if mask.any() else 0.0

    out["changes"] = {
        "federal_agi": {
            "all": total(change("adjusted_gross_income")),
            "over_1m": total(change("adjusted_gross_income"), tail_new),
        },
        "ny_agi": {
            "all": total(change("ny_agi")),
            "over_1m": total(change("ny_agi"), tail_new),
        },
        "taxable_income_above_1m": out["taxable_income_above_1m"]["new"]
        - out["taxable_income_above_1m"]["old"],
    }
    out["estate_income"] = {
        "all": total(by_unit["estate_income"]),
        "over_1m": total(by_unit["estate_income"], tail_new),
    }
    out["state_income_tax_refunds"] = {
        "all": total(by_unit["salt_refund_income"]),
        "over_1m": total(by_unit["salt_refund_income"], tail_new),
    }
    either_tail = tail_old | tail_new

    def above_1m_change(mask) -> float:
        above = {
            run: np.maximum(r["tax_unit.nyc_taxable_income"] - OVER, 0)
            for run, r in [("old", old), ("new", new)]
        }
        return total(above["new"] - above["old"], mask)

    # The AGI change that estate income and refunds leave unexplained.
    residual = (
        change("adjusted_gross_income")
        - by_unit["estate_income"].to_numpy()
        - by_unit["salt_refund_income"].to_numpy()
    )
    roles = by_unit["adult_dependent"].to_numpy()
    moved = roles & (np.abs(residual) > 1)
    out["adult_dependents"] = {
        **count(roles),
        "federal_agi_change_less_estate_and_refunds": total(residual, roles),
        "with_that_change": {
            **count(moved),
            "tax_units_over_1m_either_version": int((moved & either_tail).sum()),
            "largest_ny_agi_either_version": largest("ny_agi", moved),
        },
    }
    structured = (
        tax_unit["first_home_mortgage_interest"]
        + tax_unit["second_home_mortgage_interest"]
    ).to_numpy()
    dropped = (by_unit["home_mortgage_interest"].to_numpy() <= 0) & (structured > 0)
    out["mortgage_interest_dropped"] = {
        **count(dropped),
        "interest": total(structured, dropped),
        "ny_taxable_income_change": total(change("ny_taxable_income"), dropped),
        "over_1m_either_version": {
            **count(dropped & either_tail),
            "interest": total(structured, dropped & either_tail),
            "taxable_income_above_1m_change": above_1m_change(dropped),
        },
    }
    out["changes"]["taxable_income_above_1m_from_estate_income_units"] = (
        above_1m_change(by_unit["estate_income"].to_numpy() > 0)
    )
    Path(out_path).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
