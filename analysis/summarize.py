"""Compare saved scenario runs and write the results tables.

Usage: uv run python analysis/summarize.py <runs dir> <out dir> <NYC cut manifest>

Reads ``<scenario>_<year>.npz`` files written by run_scenario.py and writes
``summary.json`` and ``tables.md``. It refuses any run whose metadata names a
different scenario, year, plan, dataset, code or policyengine-us version than the
current files and environment. Every weighted figure is a MicroSeries sum or
groupby over the simulation's own weights; raw weight arrays are read only for
record counts and the Kish effective sample size.
"""

import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
from microdf import MicroSeries

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reform import PLANS

YEAR = 2027
BENCHMARK_YEAR = 2024
AGI_CLASSES = [
    ("under $1M", -np.inf, 1e6),
    ("$1M-$5M", 1e6, 5e6),
    ("$5M-$10M", 5e6, 1e7),
    ("$10M+", 1e7, np.inf),
]
TI_CLASSES = [
    ("under $1M", -np.inf, 1e6),
    ("$1M-$2.5M", 1e6, 2.5e6),
    ("$2.5M-$5M", 2.5e6, 5e6),
    ("$5M-$10M", 5e6, 1e7),
    ("$10M+", 1e7, np.inf),
]


CODE_FILES = ["dataset.py", "reform.py", "run_scenario.py"]
RUN_META: dict = {}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(runs: Path, scenario: str, year: int, dataset_sha256: str) -> dict:
    """Load one run after checking it was made by the current code and data."""
    path = runs / f"{scenario}_{year}.npz"
    meta = json.loads(path.with_suffix(".json").read_text())
    here = Path(__file__).resolve().parent
    expected = {
        "scenario": scenario,
        "year": year,
        "dataset_sha256": dataset_sha256,
        "code_sha256": {name: sha256(here / name) for name in CODE_FILES},
        "policyengine_us": version("policyengine-us"),
        "plan": json.loads(json.dumps(PLANS[scenario].__dict__))
        if scenario in PLANS
        else None,
    }
    for key, value in expected.items():
        if meta.get(key) != value:
            raise AssertionError(f"{path.name}: stale or mismatched {key}")
    RUN_META[path.stem] = {
        k: meta[k]
        for k in ["seconds", "peak_rss_gib", "policyengine_us", "policyengine_core"]
    }
    with np.load(path) as f:
        return {k: f[k] for k in f.files}


def ms(run: dict, entity: str, values) -> MicroSeries:
    return MicroSeries(np.asarray(values, dtype=float), weights=run[f"{entity}.weight"])


def kish(weights: np.ndarray) -> float:
    weights = weights[weights > 0]
    return float(weights.sum() ** 2 / (weights**2).sum()) if weights.size else 0.0


def cell(run: dict, mask: np.ndarray) -> dict:
    """Weighted count, records and Kish n of the tax units in ``mask``."""
    return {
        "tax_units": float(ms(run, "tax_unit", mask).sum()),
        "records": int(mask.sum()),
        "kish_n": round(kish(run["tax_unit.weight"][mask]), 1),
    }


def in_class(values: np.ndarray, lo: float, hi: float) -> np.ndarray:
    # Thresholds read "over $1 million": a unit at exactly $1M is below.
    return (values > lo) & (values <= hi)


def check_nyc_only(run: dict) -> None:
    if not (run["household.in_nyc"] == 1).all():
        raise AssertionError("the NYC cut holds a household outside NYC")


def benchmark(run: dict) -> dict:
    """NYC full-year resident tax units by NY AGI class, for admin comparison."""
    check_nyc_only(run)
    agi = run["tax_unit.ny_agi"]
    out = {
        "nyc_people": float(ms(run, "person", run["person.in_nyc"]).sum()),
        "nyc_tax_units": float(ms(run, "tax_unit", np.ones_like(agi)).sum()),
        "classes": {},
    }
    measures = {
        "ny_agi": "tax_unit.ny_agi",
        "ny_taxable_income": "tax_unit.ny_taxable_income",
        "nyc_taxable_income": "tax_unit.nyc_taxable_income",
        "nyc_tax_before_credits": "tax_unit.nyc_income_tax_before_credits",
        "nyc_tax": "tax_unit.nyc_income_tax",
    }
    classes = AGI_CLASSES + [("$1M+", 1e6, np.inf), ("all", -np.inf, np.inf)]
    for label, lo, hi in classes:
        mask = in_class(agi, lo, hi)
        row = cell(run, mask)
        for name, key in measures.items():
            row[name] = float(ms(run, "tax_unit", run[key] * mask).sum())
        out["classes"][label] = row
    ti = run["tax_unit.nyc_taxable_income"]
    over = ti > 1e6
    out["nyc_ti_over_1m"] = cell(run, over)
    out["nyc_ti_excess_over_1m"] = float(
        ms(run, "tax_unit", np.clip(ti - 1e6, 0, None)).sum()
    )
    out["nyc_ti_excess_over_2_5m"] = float(
        ms(run, "tax_unit", np.clip(ti - 2.5e6, 0, None)).sum()
    )
    return out


def assert_static(base: dict, ref: dict) -> None:
    """Weights and pre-tax incomes must not move between scenarios."""
    for key in [
        "tax_unit.tax_unit_id",
        "tax_unit.weight",
        "household.household_id",
        "household.weight",
        "person.weight",
    ]:
        np.testing.assert_array_equal(base[key], ref[key], err_msg=key)
    for key in [
        "tax_unit.adjusted_gross_income",
        "tax_unit.ny_agi",
        "tax_unit.nyc_taxable_income",
        "tax_unit.employment_income",
    ]:
        np.testing.assert_allclose(
            base[key], ref[key], rtol=1e-6, atol=1.0, err_msg=key
        )


def compare(base: dict, ref: dict, plan_key: str) -> dict:
    assert_static(base, ref)
    check_nyc_only(ref)
    plan = PLANS[plan_key]
    ti = base["tax_unit.nyc_taxable_income"]
    d_nyc = ref["tax_unit.nyc_income_tax"] - base["tax_unit.nyc_income_tax"]
    d_before = (
        ref["tax_unit.nyc_income_tax_before_credits"]
        - base["tax_unit.nyc_income_tax_before_credits"]
    )
    # The reform's own variable must account for the whole change before credits.
    np.testing.assert_allclose(
        d_before, ref["tax_unit.nyc_millionaire_tax"], rtol=1e-5, atol=1.0
    )
    d_fed = ref["tax_unit.income_tax"] - base["tax_unit.income_tax"]
    d_nys = ref["tax_unit.ny_income_tax"] - base["tax_unit.ny_income_tax"]
    net = "household.household_net_income"
    # run_scenario.py omits net income when a benefit formula can't run on
    # this file; the tax figures don't depend on it.
    d_net = ref[net] - base[net] if net in ref and net in base else None
    affected = d_nyc > 1.0
    people = float(ms(base, "person", base["person.in_nyc"]).sum())
    affected_people = float(
        ms(base, "tax_unit", base["tax_unit.tax_unit_size"] * affected).sum()
    )
    total = float(ms(base, "tax_unit", d_nyc).sum())
    out = {
        "plan": plan.__dict__,
        "nyc_revenue": total,
        "nyc_revenue_before_credits": float(ms(base, "tax_unit", d_before).sum()),
        "federal_income_tax_change": float(ms(base, "tax_unit", d_fed).sum()),
        "ny_state_income_tax_change": float(ms(base, "tax_unit", d_nys).sum()),
        "household_net_income_change": None
        if d_net is None
        else float(ms(base, "household", d_net).sum()),
        "affected": cell(base, affected),
        "affected_people": affected_people,
        "affected_share_of_nyc_people": affected_people / people,
        "mean_change_per_affected_unit": total
        / float(ms(base, "tax_unit", affected).sum()),
        "by_nyc_taxable_income": {},
    }
    agi = base["tax_unit.ny_agi"]
    for label, lo, hi in TI_CLASSES:
        mask = in_class(ti, lo, hi)
        row = cell(base, mask)
        row["nyc_taxable_income"] = float(ms(base, "tax_unit", ti * mask).sum())
        row["nyc_tax_change"] = float(ms(base, "tax_unit", d_nyc * mask).sum())
        row["share_of_revenue"] = row["nyc_tax_change"] / total if total else 0.0
        row["mean_change"] = (
            row["nyc_tax_change"] / row["tax_units"] if row["tax_units"] else 0.0
        )
        row["change_as_share_of_ny_agi"] = (
            row["nyc_tax_change"] / float(ms(base, "tax_unit", agi * mask).sum())
            if row["tax_units"]
            else 0.0
        )
        out["by_nyc_taxable_income"][label] = row
    return out


def money(x, unit: float = 1e9, digits: int = 2) -> str:
    if x is None:
        return "not computed"
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x) / unit:,.{digits}f}"


def tables(summary: dict) -> str:
    lines = ["## Benchmark: NYC tax units by NY AGI, tax year 2024 (current law)", ""]
    lines.append(
        "| NY AGI class | Tax units | Records | Kish n | NY AGI ($B) | NYC TI ($B) "
        "| NYC tax before credits ($B) |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for label, row in summary["benchmark_2024"]["classes"].items():
        lines.append(
            f"| {label} | {row['tax_units']:,.0f} | {row['records']:,} | "
            f"{row['kish_n']:,.1f} | {money(row['ny_agi'])} | "
            f"{money(row['nyc_taxable_income'])} | "
            f"{money(row['nyc_tax_before_credits'])} |"
        )
    lines += ["", "## Tax year 2027 static effects", ""]
    lines.append(
        "| Plan | Change in NYC tax ($B) | Federal income tax ($B) | Net income ($B) "
        "| Tax units paying | Kish n | People in them | Mean per paying unit |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key, row in summary["plans"].items():
        lines.append(
            f"| {PLANS[key].label} | {money(row['nyc_revenue'])} | "
            f"{money(row['federal_income_tax_change'])} | "
            f"{money(row['household_net_income_change'])} | "
            f"{row['affected']['tax_units']:,.0f} | {row['affected']['kish_n']:,.1f} | "
            f"{row['affected_people']:,.0f} "
            f"({row['affected_share_of_nyc_people']:.2%}) | "
            f"${row['mean_change_per_affected_unit']:,.0f} |"
        )
    for key, row in summary["plans"].items():
        lines += ["", f"### {PLANS[key].label}: by NYC taxable income", ""]
        lines.append(
            "| NYC taxable income | Tax units | Records | Kish n | NYC tax change ($M) "
            "| Share | Mean per unit | Share of NY AGI |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for label, c in row["by_nyc_taxable_income"].items():
            lines.append(
                f"| {label} | {c['tax_units']:,.0f} | {c['records']:,} | "
                f"{c['kish_n']:,.1f} | {money(c['nyc_tax_change'], 1e6, 1)} | "
                f"{c['share_of_revenue']:.1%} | ${c['mean_change']:,.0f} | "
                f"{c['change_as_share_of_ny_agi']:.2%} |"
            )
    return "\n".join(lines) + "\n"


def main(runs_dir: str, out_dir: str, manifest_path: str) -> None:
    runs, out = Path(runs_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(manifest_path).read_text())
    dataset_sha = manifest["output_sha256"]
    if sha256(Path(manifest["output"])) != dataset_sha:
        raise AssertionError("the NYC cut differs from its manifest")
    base_2024 = load(runs, "baseline", BENCHMARK_YEAR, dataset_sha)
    base = load(runs, "baseline", YEAR, dataset_sha)
    plans = {key: load(runs, key, YEAR, dataset_sha) for key in PLANS}
    summary = {
        "dataset": {
            "nyc_cut_sha256": dataset_sha,
            "nyc_cut_manifest": manifest,
        },
        "benchmark_2024": benchmark(base_2024),
        "baseline_2027": benchmark(base),
        "nyc_income_tax_2027": float(
            ms(base, "tax_unit", base["tax_unit.nyc_income_tax"]).sum()
        ),
        "plans": {key: compare(base, plans[key], key) for key in PLANS},
        "runs": RUN_META,
    }
    gate_path = out / "gate.json"
    gate = json.loads(gate_path.read_text()) if gate_path.exists() else None
    if gate is not None:
        # benchmark_gate imports this module, so import it here, not at the top.
        from benchmark_gate import gate as check_gate

        # Trust gate.json only if the checked 2024 baseline, the current gate
        # and the current tax records reproduce it.
        expected = {
            "nyc_cut_sha256": dataset_sha,
            "benchmark_2024": summary["benchmark_2024"],
            **check_gate(summary["benchmark_2024"]),
        }
        if any(gate.get(key) != value for key, value in expected.items()):
            raise AssertionError("gate.json is stale: rerun benchmark_gate.py")
    summary["gate_passes"] = None if gate is None else gate["passes"]
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    text = tables(summary)
    if not summary["gate_passes"]:
        text = (
            "**Not estimates.** This dataset's 2024 NYC top tail "
            + ("fails" if gate else "has not passed")
            + " the benchmark gate (gate.json), so the 2027 figures below are "
            "model output only.\n\n" + text
        )
    (out / "tables.md").write_text(text)
    print((out / "tables.md").read_text())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
