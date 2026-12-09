# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "policyengine-us==2.184.2",
#     "matplotlib==3.11.2",
# ]
# ///
"""Hypothetical New York City households under each plan, tax year 2027.

This runs policyengine-us 2.184.2 directly, not the policyengine.py bundle. The
bundle pins policyengine-us 2.2.2, which cuts NYC's rates from 2027 and levies
the contributed campaign-plan reform once per tax-unit member. 2.184.2 carries
NYC's current rates through 2029 (PolicyEngine/policyengine-us#9664) and levies
that reform once per tax unit (#9683), so these runs need no baseline correction.

Every figure is a PolicyEngine-US household simulation. Before writing anything,
the script checks that:

- for every filing status, the NYC rates in 2026 and 2027 both equal
  ``reform.NYC_2026_RATES``, and the bracket thresholds are the same in both
  years;
- this repo's campaign-plan reform (marginal reading) gives every household the
  same change in NYC income tax as policyengine-us's own contributed reform;
- each household's change in NYC income tax equals an independent closed form of
  the plan (``scalar_extra_tax`` below, not the reform's own formula, with the
  brackets typed from the sources in ``PLAN_TEXT``, not read from reform.PLANS) on
  its NYC taxable income, which the plans do not change;
- the household's net income falls by exactly its change in NYC income tax.

Usage: uv run --frozen --script analysis/households.py <out dir>
(``analysis/households.zsh`` runs it twice and checks the outputs match.)
"""

import json
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reform import (
    NYC_2026_RATES,
    NYC_FILING_STATUSES,
    PLANS,
    plan_reform,
)
from situations import build_situation

YEAR = 2027
MANHATTAN = "NEW_YORK_COUNTY_NY"
CONTRIB = {"gov.local.ny.mamdani_income_tax.in_effect": {"2026-01-01.2100-12-31": True}}

# label, wages, long-term capital gains, married, children, county
EXAMPLES = [
    ("Single, $500,000 wages", 500_000, 0, False, 0, MANHATTAN),
    ("Single, $1,000,000 wages", 1_000_000, 0, False, 0, MANHATTAN),
    ("Single, $1,010,000 wages", 1_010_000, 0, False, 0, MANHATTAN),
    ("Single, $1,500,000 wages", 1_500_000, 0, False, 0, MANHATTAN),
    ("Single, $2,500,000 wages", 2_500_000, 0, False, 0, MANHATTAN),
    ("Single, $2,510,000 wages", 2_510_000, 0, False, 0, MANHATTAN),
    ("Single, $5,000,000 wages", 5_000_000, 0, False, 0, MANHATTAN),
    ("Single, $10,000,000 wages", 10_000_000, 0, False, 0, MANHATTAN),
    (
        "Married, two children, $2,000,000 wages (Brooklyn)",
        2_000_000,
        0,
        True,
        2,
        "KINGS_COUNTY_NY",
    ),
    (
        "Married, $400,000 wages and $5,000,000 long-term capital gains",
        400_000,
        5_000_000,
        True,
        0,
        MANHATTAN,
    ),
    (
        "Single, $3,000,000 wages, Westchester resident",
        3_000_000,
        0,
        False,
        0,
        "WESTCHESTER_COUNTY_NY",
    ),
]

# Single Manhattan filers, wages from $800,000 to $3,300,000 in $5,000 steps.
SWEEP_WAGES = np.arange(800_000, 3_300_001, 5_000)


# Each plan's brackets as the sources state them, typed here rather than read from
# reform.PLANS, so the closed-form check also catches a wrong rate or threshold.
PLAN_TEXT = {
    "dec2026_marginal": (((1_000_000, 0.02), (2_500_000, 0.03)), "marginal"),
    "dec2026_whole": (((1_000_000, 0.02), (2_500_000, 0.03)), "whole"),
    "campaign_marginal": (((1_000_000, 0.02),), "marginal"),
    "campaign_whole": (((1_000_000, 0.02),), "whole"),
}


def scalar_extra_tax(taxable_income: float, brackets, mode: str) -> float:
    """Independent restatement of each plan, one filer at a time."""
    if mode == "marginal":
        total = 0.0
        for i, (threshold, rate) in enumerate(brackets):
            upper = brackets[i + 1][0] if i + 1 < len(brackets) else float("inf")
            if taxable_income > threshold:
                total += rate * (min(taxable_income, upper) - threshold)
        return total
    reached = [rate for threshold, rate in brackets if taxable_income > threshold]
    return reached[-1] * taxable_income if reached else 0.0


def households(rows):
    return [
        {"wages": w, "capital_gains": cg, "married": m, "kids": k, "county": c}
        for w, cg, m, k, c in rows
    ]


def run(situation: dict, reform) -> dict:
    sim = Simulation(situation=situation, reform=reform)
    out = {
        name: np.asarray(sim.calculate(name, YEAR), dtype=float)
        for name in (
            "nyc_taxable_income",
            "nyc_income_tax",
            "income_tax",
            "ny_income_tax",
        )
    }
    out["household_net_income"] = np.asarray(
        sim.calculate("household_net_income", YEAR), dtype=float
    )
    return out


def run_all(situation: dict) -> tuple[dict, dict]:
    base = run(situation, None)
    plans = {key: run(situation, plan_reform(key)) for key in PLANS}
    contrib = run(situation, CONTRIB)
    assert set(PLAN_TEXT) == set(PLANS), (set(PLAN_TEXT), set(PLANS))
    for key, (brackets, mode) in PLAN_TEXT.items():
        r = plans[key]
        np.testing.assert_allclose(
            r["nyc_taxable_income"], base["nyc_taxable_income"], atol=0.01
        )
        closed = np.array(
            [
                scalar_extra_tax(ti, brackets, mode) if ti > 0 else 0.0
                for ti in base["nyc_taxable_income"]
            ]
        )
        np.testing.assert_allclose(
            r["nyc_income_tax"] - base["nyc_income_tax"], closed, atol=1.0
        )
        np.testing.assert_allclose(
            r["household_net_income"] - base["household_net_income"],
            -(r["nyc_income_tax"] - base["nyc_income_tax"]),
            atol=1.0,
        )
    np.testing.assert_allclose(
        contrib["nyc_income_tax"],
        plans["campaign_marginal"]["nyc_income_tax"],
        atol=1.0,
    )
    return base, plans


def check_rates() -> None:
    rates = CountryTaxBenefitSystem().parameters.gov.local.ny.nyc.tax.income.rates
    for status in NYC_FILING_STATUSES:
        schedule = getattr(rates, status)
        for instant in (f"{YEAR}-01-01", "2026-01-01"):
            got = [round(b.rate(instant), 6) for b in schedule.brackets]
            assert got == NYC_2026_RATES, (status, instant, got)
        thresholds = {
            instant: [b.threshold(instant) for b in schedule.brackets]
            for instant in (f"{YEAR}-01-01", "2026-01-01")
        }
        assert thresholds[f"{YEAR}-01-01"] == thresholds["2026-01-01"], (
            status,
            thresholds,
        )


def chart(sweep: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("svg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams.update(
        {
            "svg.hashsalt": "nyc-mamdani-households",
            "font.family": "sans-serif",
            "font.size": 10,
            "axes.edgecolor": "#b3b3b3",
            "axes.labelcolor": "#191919",
            "xtick.color": "#666666",
            "ytick.color": "#666666",
        }
    )
    colors = {"marginal": "#257de0", "whole": "#f47230"}
    names = {"marginal": "Marginal reading", "whole": "Whole-income reading"}
    wages_m = SWEEP_WAGES / 1e6
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
    for ax, (plan, title) in zip(
        axes,
        [
            ("dec2026", "December 2026 plan"),
            ("campaign", "Campaign plan (Fair Share Act)"),
        ],
    ):
        for mode in ("marginal", "whole"):
            y = sweep[f"{plan}_{mode}"] / 1e3
            ax.plot(wages_m, y, color=colors[mode], linewidth=2, label=names[mode])
            ax.annotate(
                names[mode].split()[0],
                (wages_m[-1], y[-1]),
                xytext=(4, 0),
                textcoords="offset points",
                va="center",
                color="#191919",
            )
        ax.set_title(title, loc="left", color="#191919", fontsize=11)
        ax.set_xlabel("Wages ($ million)")
        ax.set_xlim(wages_m[0], wages_m[-1] + 0.45)
        ax.set_xticks(np.arange(1.0, 3.01, 0.5))
        ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Extra NYC income tax ($ thousand)")
    axes[0].legend(frameon=False, loc="upper left")
    fig.suptitle(
        "Single Manhattan filer, tax year 2027 (PolicyEngine-US 2.184.2)",
        x=0.01,
        ha="left",
        color="#666666",
        fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(
        path, format="svg", metadata={"Date": None}, bbox_inches="tight", pad_inches=0.1
    )


def main(out_dir: str) -> None:
    out = Path(out_dir)
    check_rates()

    examples = households(row[1:] for row in EXAMPLES)
    base, plans = run_all(build_situation(examples, YEAR))
    rows = []
    for i, (label, wages, gains, married, kids, county) in enumerate(EXAMPLES):
        rows.append(
            {
                "household": label,
                "wages": wages,
                "long_term_capital_gains": gains,
                "filing": "joint" if married else "single",
                "children": kids,
                "county": county,
                "baseline_nyc_taxable_income": round(
                    float(base["nyc_taxable_income"][i])
                ),
                "baseline_nyc_income_tax": round(float(base["nyc_income_tax"][i])),
                "change_in_nyc_income_tax": {
                    key: round(
                        float(
                            plans[key]["nyc_income_tax"][i] - base["nyc_income_tax"][i]
                        )
                    )
                    for key in PLANS
                },
                "change_in_federal_income_tax": {
                    key: round(
                        float(plans[key]["income_tax"][i] - base["income_tax"][i])
                    )
                    for key in PLANS
                },
                "change_in_ny_state_income_tax": {
                    key: round(
                        float(plans[key]["ny_income_tax"][i] - base["ny_income_tax"][i])
                    )
                    for key in PLANS
                },
            }
        )

    sweep_hh = [(int(w), 0, False, 0, MANHATTAN) for w in SWEEP_WAGES]
    s_base, s_plans = run_all(build_situation(households(sweep_hh), YEAR))
    sweep = {
        key: s_plans[key]["nyc_income_tax"] - s_base["nyc_income_tax"] for key in PLANS
    }

    result = {
        "year": YEAR,
        "policyengine_us": version("policyengine-us"),
        "policyengine_core": version("policyengine-core"),
        "plans": {key: plan.label for key, plan in PLANS.items()},
        "examples": rows,
        "sweep": {
            "household": "Single, Manhattan, wages only",
            "wages": SWEEP_WAGES.tolist(),
            "baseline_nyc_taxable_income": [
                round(float(v)) for v in s_base["nyc_taxable_income"]
            ],
            "change_in_nyc_income_tax": {
                key: [round(float(v)) for v in vals] for key, vals in sweep.items()
            },
            "household_net_income": {
                key: [round(float(v)) for v in run["household_net_income"]]
                for key, run in {"baseline": s_base, **s_plans}.items()
            },
        },
    }
    (out / "households.json").write_text(json.dumps(result, indent=1) + "\n")

    def usd(v):
        return f"${v:,.0f}"

    lines = [
        f"Change in 2027 NYC income tax, PolicyEngine-US {result['policyengine_us']}.",
        "",
        (
            "| Household | NYC taxable income | NYC income tax now"
            " | December plan, marginal | December plan, whole income"
            " | Campaign plan, marginal | Campaign plan, whole income |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        c = r["change_in_nyc_income_tax"]
        lines.append(
            f"| {r['household']} | {usd(r['baseline_nyc_taxable_income'])}"
            f" | {usd(r['baseline_nyc_income_tax'])}"
            + "".join(
                f" | {usd(c[k])}"
                for k in (
                    "dec2026_marginal",
                    "dec2026_whole",
                    "campaign_marginal",
                    "campaign_whole",
                )
            )
            + " |"
        )
    (out / "households.md").write_text("\n".join(lines) + "\n")
    chart(sweep, out / "households.svg")
    print(json.dumps({"examples": len(rows), "sweep": len(SWEEP_WAGES)}))


if __name__ == "__main__":
    main(sys.argv[1])
