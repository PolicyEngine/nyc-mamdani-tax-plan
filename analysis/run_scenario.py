"""Run one scenario on one dataset and year, and save per-unit results.

Usage:
    uv run python analysis/run_scenario.py <dataset.h5> <year> <scenario> <out.npz>

Scenarios:
    pinned    current law as encoded in the pinned policyengine-us (2.2.2)
    baseline  current law: pinned, plus the Chapter 127 of 2026 NYC rate extension
    <plan>    a key of ``reform.PLANS``, applied on top of ``baseline``

One process runs exactly one simulation (Fleet ops memory rule). The script saves
each tax unit's and household's values with the simulation's own weights, so
``summarize.py`` can compare scenarios as MicroSeries without rerunning. Static
analysis: weights and pre-tax incomes are identical across scenarios, and
``summarize.py`` asserts that.
"""

import hashlib
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import policyengine as pe

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reform import PLANS, nyc_rate_extension, plan_reform

# in_nyc is a household variable. policyengine-core maps one group entity to
# another through people with a "mean" step, so in_nyc mapped to tax units would
# give fractions; it is saved for households and people only. The NYC cut holds
# NYC households only, and summarize.py asserts every household is in NYC.
TAX_UNIT_VARIABLES = [
    "tax_unit_id",
    "tax_unit_size",
    "adjusted_gross_income",
    "ny_agi",
    "ny_taxable_income",
    "nyc_taxable_income",
    "nyc_income_tax_before_credits",
    "nyc_income_tax",
    "ny_income_tax",
    "income_tax",
    "employment_income",
    "long_term_capital_gains",
]
HOUSEHOLD_VARIABLES = [
    "household_id",
    "in_nyc",
    "household_net_income",
    "household_tax",
    "household_benefits",
]
PERSON_VARIABLES = ["in_nyc"]
OPTIONAL_VARIABLES = {"household_net_income", "household_tax", "household_benefits"}


def build(scenario: str):
    if scenario == "pinned":
        return None
    if scenario == "baseline":
        return nyc_rate_extension()
    if scenario in PLANS:
        return (nyc_rate_extension(), plan_reform(scenario))
    raise ValueError(f"unknown scenario {scenario!r}")


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


CODE_FILES = ["reform.py", "run_scenario.py"]


def code_hashes() -> dict:
    here = Path(__file__).resolve().parent
    return {name: sha256(str(here / name)) for name in CODE_FILES}


def main(dataset: str, year: int, scenario: str, out_path: str) -> None:
    start = time.time()
    # An explicit local cut of the certified local-area file (cut_subset.py).
    # policyengine.py's managed scoping refuses this file's legacy SPM
    # declarations, so it runs as an unmanaged dataset; the README says so.
    sim = pe.us.managed_microsimulation(
        dataset=dataset, allow_unmanaged=True, reform=build(scenario)
    )
    arrays = {}
    errors = {}
    for entity, names in [
        ("tax_unit", TAX_UNIT_VARIABLES),
        ("household", HOUSEHOLD_VARIABLES),
        ("person", PERSON_VARIABLES),
    ]:
        weights = None
        for name in names:
            try:
                series = sim.calc(name, period=year, map_to=entity)
            except Exception as error:
                # Household net income reaches benefit formulas that can need
                # inputs this file lacks. Keep the tax results, record the
                # failure, and let summarize.py report the measure as missing.
                if name not in OPTIONAL_VARIABLES:
                    raise
                errors[name] = f"{type(error).__name__}: {error}"
                continue
            arrays[f"{entity}.{name}"] = np.asarray(series.values, dtype=float)
            w = np.asarray(series.weights, dtype=float)
            if weights is None:
                weights = w
            elif not np.array_equal(weights, w):
                raise AssertionError(f"{entity} weights differ across variables")
        arrays[f"{entity}.weight"] = weights
    if scenario in PLANS:
        series = sim.calc("nyc_millionaire_tax", period=year, map_to="tax_unit")
        arrays["tax_unit.nyc_millionaire_tax"] = np.asarray(series.values, dtype=float)

    bundle = getattr(sim, "policyengine_bundle", None)
    meta = {
        "dataset": dataset,
        "dataset_sha256": sha256(dataset),
        "year": year,
        "scenario": scenario,
        "plan": PLANS[scenario].__dict__ if scenario in PLANS else None,
        # summarize.py refuses a run whose code differs from the current files.
        "code_sha256": code_hashes(),
        "errors": errors,
        "policyengine": pe.__version__ if hasattr(pe, "__version__") else None,
        "bundle": json.loads(json.dumps(bundle, default=str)) if bundle else None,
        "seconds": round(time.time() - start, 1),
        # macOS reports ru_maxrss in bytes.
        "peak_rss_gib": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30, 2
        ),
    }
    np.savez_compressed(out_path, **arrays)
    Path(out_path).with_suffix(".json").write_text(json.dumps(meta, indent=2))
    print(
        json.dumps(
            {k: meta[k] for k in ["scenario", "year", "seconds", "peak_rss_gib"]}
        )
    )


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
