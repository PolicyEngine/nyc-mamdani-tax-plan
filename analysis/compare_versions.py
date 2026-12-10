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
of NY AGI under each version, then splits the change in federal AGI and in NY
AGI by cause, from the cut and the two runs:
- Estate and trust income, which federal gross income counts since #9633, and
  state income tax refunds, which federal gross income counts and New York
  subtracts since #9422. Both are summed over each unit's head and spouse,
  since policyengine-us leaves dependents' income out of gross income.
- What remains of each unit's change, grouped by the first of these it meets:
  - its set of head and spouse differs between the versions (2.2.2 assigned them by
    age; since #9617 policyengine-us reads the roles the file stores);
  - a head or spouse has disability benefits (counted in gross income since
    #10185);
  - federal: a head or spouse has traditional IRA contributions (deduction
    phased out with income since #10032); New York: a head or spouse has
    taxable retirement distributions (in New York's pension exclusion since
    #9423);
  - other units.
  A unit's remainder can mix causes; the groups say where the change sits,
  not what each rule change alone does.
It also counts the units that lose mortgage interest because policyengine-us
stopped reading the file's tax-unit mortgage-interest columns in #9605 (2.2.2
used them when the person-level input was zero).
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
ROLE_FLAGS = [
    "is_tax_unit_head",
    "is_tax_unit_spouse",
    "is_tax_unit_dependent",
    "is_tax_unit_head_or_spouse",
    "is_child",
    "tax_unit_roles_supplied",
]
RETIREMENT_DISTRIBUTIONS = [
    "taxable_ira_distributions",
    "taxable_401k_distributions",
    "taxable_403b_distributions",
    "taxable_sep_distributions",
    "keogh_distributions",
]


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


def first_by_age(unit, age, eligible) -> np.ndarray:
    """The oldest eligible member of each unit, earlier members first on ties.

    policyengine-core's get_rank sorts with a stable argsort over members in
    file order, so equal ages go to the member listed first.
    """
    order = np.arange(len(unit))
    frame = pd.DataFrame({"unit": unit, "age": age, "order": order})[eligible]
    first = frame.sort_values(
        ["unit", "age", "order"], ascending=[True, False, True]
    ).groupby("unit", sort=False)
    chosen = np.zeros(len(unit), dtype=bool)
    chosen[first.head(1)["order"].to_numpy()] = True
    return chosen


def filers_222(person: pd.DataFrame) -> np.ndarray:
    """Head and spouse as policyengine-us 2.2.2 assigns them.

    2.2.2's is_tax_unit_head takes the oldest member who isn't a child
    (is_child: age under 18). Its is_tax_unit_spouse takes the next oldest
    such member, unless any member of the unit is separated.
    """
    unit = person["person_tax_unit_id"].to_numpy()
    age = person["age"].to_numpy()
    adult = age >= 18
    head = first_by_age(unit, age, adult)
    separated = (
        pd.Series(person["is_separated"].astype(bool).to_numpy())
        .groupby(unit)
        .transform("any")
        .to_numpy()
    )
    spouse = first_by_age(unit, age, adult & ~head & ~separated)
    return head | spouse


def main(old_path: str, new_path: str, dataset: str, out_path: str) -> None:
    old_npz, new_npz, cut = Path(old_path), Path(new_path), Path(dataset)
    old_meta = json.loads(old_npz.with_suffix(".json").read_text())
    new_meta = json.loads(new_npz.with_suffix(".json").read_text())
    cut_sha = sha256(cut)
    expected = {
        "old": (old_meta, OLD_VERSION, "pinned"),
        "new": (new_meta, version("policyengine-us"), "baseline"),
    }
    for name, (meta, want, scenario) in expected.items():
        if model_version(meta) != want:
            raise AssertionError(f"{name} run used {model_version(meta)}, not {want}")
        if meta["scenario"] != scenario or meta.get("plan") is not None:
            raise AssertionError(f"{name} run is not the {scenario} scenario")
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
        if not np.array_equal(old[f"tax_unit.{name}"], new[f"tax_unit.{name}"]):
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

    def change(name):
        return new[f"tax_unit.{name}"] - old[f"tax_unit.{name}"]

    def above_1m(run):
        return np.maximum(run["tax_unit.nyc_taxable_income"] - OVER, 0)

    tail_old = old["tax_unit.ny_agi"] > OVER
    tail_new = new["tax_unit.ny_agi"] > OVER
    either_tail = tail_old | tail_new
    largest_ny_agi = np.maximum(old["tax_unit.ny_agi"], new["tax_unit.ny_agi"])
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
            "old": total(above_1m(old)),
            "new": total(above_1m(new)),
        },
        "totals": {
            name: {
                "all_old": total(old[f"tax_unit.{name}"]),
                "all_new": total(new[f"tax_unit.{name}"]),
                "over_1m_old": total(old[f"tax_unit.{name}"], tail_old),
                "over_1m_new": total(new[f"tax_unit.{name}"], tail_new),
                "tax_units_changed": int((np.abs(change(name)) > 1).sum()),
            }
            for name in VARIABLES
        },
    }

    with pd.HDFStore(cut, mode="r") as store:
        person = store["/person"].reset_index(drop=True)
        tax_unit = store["/tax_unit"].set_index("tax_unit_id")
    if set(person["person_tax_unit_id"]) != set(ids) or set(tax_unit.index) != set(ids):
        raise AssertionError("the cut's tax units differ from the runs'")
    # policyengine-us 2.189.0 reads the stored roles when every member of a
    # unit has one (tax_unit_roles_supplied). A stored role flag would override
    # the formulas in either version, and filers_222 rebuilds is_child from age.
    stored_flags = set(ROLE_FLAGS) & (set(person.columns) | set(tax_unit.columns))
    if stored_flags:
        raise AssertionError(f"the cut stores role flags {sorted(stored_flags)}")
    role = person["tax_unit_role_input"]
    heads = (role == "HEAD").groupby(person["person_tax_unit_id"]).sum()
    if not role.isin(["HEAD", "SPOUSE", "DEPENDENT"]).all() or (heads != 1).any():
        raise AssertionError("the cut doesn't store one head and a role for everyone")
    filer = role.isin(["HEAD", "SPOUSE"]).to_numpy()
    filer_changed = filer != filers_222(person)

    def filer_sum(column):
        return np.where(filer, person[column].clip(lower=0), 0)

    people = pd.DataFrame(
        {
            "tax_unit": person["person_tax_unit_id"],
            "estate_income": filer_sum("estate_income"),
            "salt_refund_income": filer_sum("salt_refund_income"),
            "disability_benefits": filer_sum("disability_benefits"),
            "ira_contributions": filer_sum("traditional_ira_contributions_desired"),
            "retirement_distributions": sum(
                filer_sum(column) for column in RETIREMENT_DISTRIBUTIONS
            ),
            "home_mortgage_interest": person["home_mortgage_interest"],
            "filer_changed": filer_changed,
        }
    )
    by_unit = people.groupby("tax_unit").agg("sum").reindex(ids)
    tax_unit = tax_unit.reindex(ids)
    estate = by_unit["estate_income"].to_numpy()
    refunds = by_unit["salt_refund_income"].to_numpy()
    roles = by_unit["filer_changed"].to_numpy() > 0

    def split(remainder, groups) -> dict:
        """Each group's share of the remainder; a unit joins its first group."""
        left = np.ones(len(ids), dtype=bool)
        result = {}
        for name, mask in [*groups, ("other", left)]:
            members = left & mask
            left &= ~mask
            moved = members & (np.abs(remainder) > 1)
            result[name] = {
                "tax_units": int(members.sum()),
                "change": total(remainder, members),
                "tax_units_changed": {
                    **count(moved),
                    "over_1m_either_version": int((moved & either_tail).sum()),
                    "largest_ny_agi_either_version": float(
                        largest_ny_agi[moved].max() if moved.any() else 0
                    ),
                },
            }
        return result

    federal = change("adjusted_gross_income")
    new_york = change("ny_agi")
    federal_rest = federal - estate - refunds
    # New York subtracts the refunds that federal AGI now counts.
    new_york_rest = new_york - federal + refunds
    out["federal_agi_change"] = {
        "all": total(federal),
        "over_1m": total(federal, tail_new),
        "estate_income": {"all": total(estate), "over_1m": total(estate, tail_new)},
        "state_income_tax_refunds": {
            "all": total(refunds),
            "over_1m": total(refunds, tail_new),
        },
        "rest": split(
            federal_rest,
            [
                ("head_or_spouse_changed", roles),
                ("disability_benefits", by_unit["disability_benefits"].to_numpy() > 0),
                ("ira_contributions", by_unit["ira_contributions"].to_numpy() > 0),
            ],
        ),
    }
    out["ny_agi_change"] = {
        "all": total(new_york),
        "over_1m": total(new_york, tail_new),
        "federal_agi_change_less_refunds": total(federal - refunds),
        "rest_of_new_york_change": split(
            new_york_rest,
            [
                ("head_or_spouse_changed", roles),
                ("disability_benefits", by_unit["disability_benefits"].to_numpy() > 0),
                (
                    "retirement_distributions",
                    by_unit["retirement_distributions"].to_numpy() > 0,
                ),
            ],
        ),
    }
    with_estate = estate > 0
    out["taxable_income_above_1m_change"] = {
        "all": total(above_1m(new) - above_1m(old)),
        "units_with_estate_income": total(above_1m(new) - above_1m(old), with_estate),
        "other_units": total(above_1m(new) - above_1m(old), ~with_estate),
    }
    structured = (
        tax_unit["first_home_mortgage_interest"]
        + tax_unit["second_home_mortgage_interest"]
    ).to_numpy()
    dropped = (by_unit["home_mortgage_interest"].to_numpy() <= 0) & (structured > 0)
    out["mortgage_interest_dropped"] = {
        **count(dropped),
        "interest": total(structured, dropped),
        "over_1m_either_version": {
            **count(dropped & either_tail),
            "interest": total(structured, dropped & either_tail),
        },
    }
    Path(out_path).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
