"""Mamdani's NYC millionaire income tax as PolicyEngine-US structural reforms.

Two plans, each under two readings of how the extra rate applies:

- **December 2026 plan** (nyc.gov release, 2026-12-08): the city income tax rate
  rises 2 percentage points (3.876% to 5.876%) for taxpayers with incomes between
  $1 million and $2.5 million, and 3 points (to 6.876%) above $2.5 million.
- **Campaign plan / Fair Share Act** (campaign revenue plan, 2025; S8577/A8953):
  2% on NYC taxable income above $1 million.

The sources disagree on whether the extra rate applies only to income above each
threshold (``marginal``, a new top bracket) or to all of a filer's income once it
crosses the threshold (``whole``, which creates a jump at each threshold), and
none settles it. The Fair Share Act's sponsors describe the marginal reading; the
bill text and the campaign plan's "$20,000 at $1 million" example fit the
whole-income reading; the December release says neither. So the pipeline runs
every plan both ways.

The base is NYC taxable income (Form IT-201 line 47, ``nyc_taxable_income``), the
base the Fair Share Act names. Thresholds are the same for every filing status,
as in every source.

policyengine-us carries a contributed version of the campaign plan
(``policyengine_us.reforms.local.ny.mamdani_income_tax``). The version pinned by
the latest policyengine.py bundle (policyengine-us 2.2.2) levies it once per
tax-unit member, which multiplies the tax by the number of people in the tax
unit. policyengine-us fixed that in PolicyEngine/policyengine-us#9683
(2026-09-29), but the 2.2 release line that policyengine.py pins does not carry
the fix. This module implements the fixed semantics so the analysis can run on
the certified bundle. ``tests/`` checks it against a closed form, the baseline,
and the fixed upstream reform.

The reform wraps the baseline ``nyc_income_tax_before_credits`` formula rather
than copying it, so a zero rate reproduces the baseline by construction.
"""

from dataclasses import dataclass

from policyengine_core.reforms import Reform as CoreReform
from policyengine_us.model_api import USD, YEAR, Reform, TaxUnit, Variable, where


@dataclass(frozen=True)
class Plan:
    """An extra NYC income tax: ``brackets`` are (threshold, extra rate) pairs."""

    key: str
    label: str
    brackets: tuple[tuple[float, float], ...]
    mode: str  # "marginal" or "whole"


PLANS = {
    "dec2026_marginal": Plan(
        "dec2026_marginal",
        "December 2026 plan, marginal reading",
        ((1_000_000, 0.02), (2_500_000, 0.03)),
        "marginal",
    ),
    "dec2026_whole": Plan(
        "dec2026_whole",
        "December 2026 plan, whole-income reading",
        ((1_000_000, 0.02), (2_500_000, 0.03)),
        "whole",
    ),
    "campaign_marginal": Plan(
        "campaign_marginal",
        "Campaign plan (Fair Share Act), marginal reading",
        ((1_000_000, 0.02),),
        "marginal",
    ),
    "campaign_whole": Plan(
        "campaign_whole",
        "Campaign plan (Fair Share Act), whole-income reading",
        ((1_000_000, 0.02),),
        "whole",
    ),
}


def extra_tax(taxable_income, brackets, mode):
    """Closed form of the extra tax on an array of NYC taxable incomes.

    ``marginal``: each bracket's rate applies to income between its threshold and
    the next one. ``whole``: the rate of the highest bracket reached applies to
    all of the taxable income, and nothing is due at or below the first threshold.
    """
    thresholds = [t for t, _ in brackets]
    rates = [r for _, r in brackets]
    if mode == "marginal":
        total = 0 * taxable_income
        for i, (threshold, rate) in enumerate(brackets):
            upper = thresholds[i + 1] if i + 1 < len(brackets) else float("inf")
            span = (taxable_income.clip(min=threshold) - threshold).clip(
                max=upper - threshold
            )
            total = total + rate * span
        return total
    if mode == "whole":
        rate = 0 * taxable_income
        for threshold, r in zip(thresholds, rates):
            rate = where(taxable_income > threshold, r, rate)
        return rate * taxable_income
    raise ValueError(f"mode must be 'marginal' or 'whole', not {mode!r}")


def build_reform(
    brackets=((1_000_000, 0.02),),
    mode: str = "marginal",
    start_year: int = 2026,
):
    """Return a Reform class levying the extra NYC tax from ``start_year`` on."""
    brackets = tuple((float(t), float(r)) for t, r in brackets)

    class nyc_millionaire_tax(Variable):
        value_type = float
        entity = TaxUnit
        label = "Mamdani NYC income tax on NYC taxable income above the threshold"
        unit = USD
        definition_period = YEAR
        defined_for = "in_nyc"

        def formula(tax_unit, period, parameters):
            taxable_income = tax_unit("nyc_taxable_income", period)
            active = period.start.year >= start_year
            return active * extra_tax(taxable_income, brackets, mode)

    class mamdani_reform(Reform):
        def apply(self):
            # policyengine-us can apply the same reform to one system twice
            # (once while preparing its SPM system). A second pass would wrap
            # the already-wrapped formula and levy the tax twice.
            if "nyc_millionaire_tax" in self.variables:
                return
            baseline_variable = self.get_variable("nyc_income_tax_before_credits")
            baseline_formula = baseline_variable.get_formula()

            class nyc_income_tax_before_credits(Variable):
                value_type = float
                entity = TaxUnit
                label = "NYC income tax before credits"
                unit = USD
                definition_period = YEAR
                defined_for = "in_nyc"

                def formula(tax_unit, period, parameters):
                    return baseline_formula(tax_unit, period, parameters) + tax_unit(
                        "nyc_millionaire_tax", period
                    )

            self.update_variable(nyc_millionaire_tax)
            self.update_variable(nyc_income_tax_before_credits)

    return mamdani_reform


def plan_reform(plan_key: str, start_year: int = 2026):
    plan = PLANS[plan_key]
    return build_reform(plan.brackets, plan.mode, start_year)


# Baseline correction. Chapter 127 of 2026 (A.11561 Part D, signed 2026-06-05)
# extended NYC's resident income tax rates and its 14% additional tax through
# taxable years beginning before 2030. policyengine-us 2.2.2 predates that and
# drops the rates to the lower Tax Law § 1304(b) schedule from 2027.
# policyengine-us fixed it upstream in PolicyEngine/policyengine-us#9664.
# This keeps the 2026 schedule for 2027-2029, as #9664 does.
NYC_FILING_STATUSES = [
    "single",
    "joint",
    "head_of_household",
    "surviving_spouse",
    "separate",
]
NYC_2026_RATES = [0.03078, 0.03762, 0.03819, 0.03876]


def nyc_rate_extension_dict():
    period = "2027-01-01.2029-12-31"
    return {
        f"gov.local.ny.nyc.tax.income.rates.{fs}[{i}].rate": {period: rate}
        for fs in NYC_FILING_STATUSES
        for i, rate in enumerate(NYC_2026_RATES)
    }


def nyc_rate_extension():
    return CoreReform.from_dict(nyc_rate_extension_dict(), country_id="us")
