# Modeling Zohran Mamdani's NYC millionaire income tax

PolicyEngine-US microsimulation of the personal income tax piece of New York City Mayor Zohran Mamdani's tax plans: the plan his office announced on December 8, 2026, and the campaign plan that the Fair Share Act (S8577/A8953) would authorize.

**Finding: PolicyEngine's current US microdata cannot score this tax for New York City.** Both plans tax only units with more than $1 million of income, and in both datasets that policyengine.py 6.24.0 ships, NYC's tax units over $1 million look nothing like the state's tax records for 2024. The local-area file (certified for state runs; its area-level receipts are uncertified) has three times too many of them, at most a quarter of their income above $1 million, and no record with more than $5.6 million of NY AGI. The national file carries even less income above $1 million. An uncertified December 5, 2026 build of the local-area file comes closer on three of the gate's four checks, including an effective sample above the gate's minimum, but it still fails three: it has 27% too many units over $1 million, 73% of their NY AGI and at most 58% of their taxable income above $1 million. It also has 401 units over $10 million of NY AGI, where the Comptroller's tables, grouped by AGI, have about 2,500. The reform, its tests and the run pipeline are ready. Until a dataset's NYC tail passes the benchmark below, `analysis/benchmark_gate.py` stops a screened build before its 2027 runs, and the summary labels every 2027 figure as not an estimate. This README reports no revenue estimate.

### Benchmark: NYC's top tail, tax year 2024

| NYC residents | Tax records | Local-area file | National file | December 5 build |
|---|---:|---:|---:|---:|
| Tax units over $1 million of NY AGI | 41,322 | 130,044 | 95,821 | 52,674 |
| Their NY AGI | $189.7 billion | $165.3 billion | not computed | $138.4 billion |
| Records over $1 million of taxable income (effective sample) | | 252 (3.5) | 24 (4.9) | 683 (33.1) |
| Taxable income above $1 million | at least $144.6 billion | $33.4 billion | $30.0 billion | $84.3 billion |
| Taxable income above $2.5 million | roughly $103 billion or more | $0.2 billion | not computed | $46.2 billion |
| Units over $10 million of NY AGI | about 2,500 (by AGI) | 0 | not computed | 401 |
| NY AGI, all units | $502.1 billion | $481.5 billion | $398.8 billion | $510.9 billion |
| Passes the gate | | no | no (fails all 3 checks its probe computes) | no |

- **Tax records:** [New York State Department of Taxation and Finance, Personal Income Tax Filers, Summary Dataset 2](https://data.ny.gov/Government-Finance/Personal-Income-Tax-Filers-Summary-Dataset-2-Major/f3t7-zvbx), tax year 2024, full-year New York State residents who lived in New York City at the end of the year. DTF counts every return received in the following calendar year, and nothing in its documentation excludes dependent filers. "At least $144.6 billion" is the group's taxable income, $185.9 billion, less $1 million per return; returns with taxable income under $1 million make it a lower bound.
- **Above $2.5 million and over $10 million:** [NYC Comptroller, June 9, 2026](https://comptroller.nyc.gov/reports/comments-on-new-york-citys-executive-budget-for-fiscal-year-2027-and-financial-plan-for-fiscal-years-2026-2030/), preliminary 2024 tables for full-year residents, grouped by AGI. About 3,500 returns with $5-10 million of AGI had $23.7 billion of taxable income, and about 2,500 returns over $10 million had $94.4 billion. Less $2.5 million per return, that is roughly $103 billion above $2.5 million (the Comptroller rounds the return counts), before counting returns between $2.5 million and $5 million.
- **Local-area file:** the local-area dataset, which we cut to NYC and ran under 2024 law (`results/summary.json`, `results/gate.json`; record-level figures in `results/diagnostics.json`). Five records carry 84% of the weight of its tax units over $1 million, and one record with $1.15 million of NY AGI stands for 65,164 of them. About 68% of NYC's household weight sits on 881 households carried over from the national file, matching borough by borough the count of NYC households in that file, and 25 tax units in those households carry 85% of the weight over $1 million. The largest single income input on any NYC record is $3.9 million. Even statewide, the calibrated weights carry 85% too many New York returns over $500,000 (351,000 against a target of 190,000) while matching their total AGI ([calibration diagnostics](https://huggingface.co/datasets/policyengine/populace-us/blob/28f355b8931d14fd9705ebe818554f578f1719d6/releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/calibration_diagnostics.json)).
- **National file:** policyengine.py's default national dataset, `populace_us_2024`, run under 2024 law and restricted to NYC households (`results/probe/`). The probe does not compute the rows marked "not computed".
- **December 5 build:** an uncertified Microcosm build of the local-area file (`populace-us-2024-buildo-acs-local-5e8944bfa`), which we screened with `analysis/screen_dataset.zsh` at commit `fd78a6a` (`results/screen/dec5/`). Its build manifest records policyengine-us 2.145.3. The pinned 2.2.2 ignores the columns it does not know: raw survey fields, build bookkeeping, and seven inputs that only newer policyengine-us versions define (tax-unit roles, parent links and student loans). None is an income input. Against the records, it has 27% too many units over $1 million (the gate allows 25%), 73% of their NY AGI (the gate needs 75%) and at most 58% of their taxable income above $1 million. Its effective sample of units over $1 million of NY AGI, 35.7, passes. The gate stopped it before any 2027 run, so this README reports nothing from it beyond the 2024 aggregates above.

The gap matters differently for each reading of the plans. Under the marginal reading, revenue scales with income above each threshold, which the local-area file holds at most at about a quarter of the true amount, and the December plan's 3-point tier above $2.5 million has almost nothing to tax. Under the whole-income reading, the campaign plan's revenue scales with the total income of units over $1 million, which the file gets within 13% only because three times too many units each have too little. That agreement is not a check: it matches the statewide pattern above, and it rests on an effective sample of 3.5. The December plan's whole-income reading also charges 3% on all income of units over $2.5 million, which the file almost lacks ($1.1 billion of taxable income, against at least $118 billion for returns over $5 million of AGI in the Comptroller's tables). The December 5 build is closer than the local-area file under the marginal reading and further under the campaign plan's whole-income reading. It holds at most 58% of taxable income above $1 million and at most 45% above $2.5 million ($46.2 billion against roughly $103 billion or more), but only 74% of the taxable income of units over $1 million ($136.9 billion against $185.9 billion), where the local-area file holds 88%. For the December plan's 3-point whole-income tier it is far closer: its units over $5 million of NY AGI have $53.4 billion of taxable income, against at least $118 billion in the Comptroller's tables.

`results/tables.md` holds the 2027 outputs of every plan on the local-area file. They come from a dataset whose 2024 NYC tail fails the benchmark gate, so they are not estimates.

## The plans

| | December 2026 plan | Campaign plan / Fair Share Act |
|---|---|---|
| Rate change | +2 points (3.876% to 5.876%) for incomes from $1 million to $2.5 million; +3 points (to 6.876%) above $2.5 million | +2% of city taxable income for residents with more than $1 million (see the two readings below) |
| Income measure | "incomes" (not defined) | city taxable income |
| Thresholds by filing status | none stated | none stated |
| First tax year | not stated | years beginning after 2026 (bill text) |
| Stated revenue figure | more than $8 billion a year, for the income tax, the Business Corporation Tax and the Unincorporated Business Tax together, with no split | $4 billion a year (campaign, sponsor memo); $3 billion a year (mayor's office, March 2026) |
| Source | [NYC Mayor's Office, December 8, 2026](https://www.nyc.gov/mayors-office/news/2026/12/mayor-mamdani-calls-to-tax-the-rich-to-cut-our-costs--) | [campaign revenue plan](https://web.archive.org/web/20260303162905/https://drive.usercontent.google.com/download?id=14-aM9DKG337SDMilmfQtLRR-pDwyWSTc) (archived copy); [S8577](https://www.nysenate.gov/legislation/bills/2025/S8577) |

The December plan also raises the top Business Corporation Tax rate from 8.85% to 10.85% (9% to 11% for financial corporations) and the Unincorporated Business Tax rate from 4% to 5% for businesses with income over $1 million. PolicyEngine-US does not model city business taxes, so this analysis leaves them out.

Neither plan is law. The state legislature must authorize any change to the city's income tax rates ([IBO, March 2026](https://www.ibo.nyc.gov/assets/ibo/downloads/pdf/city-budget-overview/2026/2026-march-evaluation-of-economic-trends-and-tax-revenue-projections-for-nyc.pdf)). On December 9, 2026, the Fair Share Act ([S8577](https://www.nysenate.gov/legislation/bills/2025/S8577)) was still in the Senate Investigations and Government Operations Committee. [Chapter 127 of the Laws of 2026](https://www.nysenate.gov/legislation/bills/2025/A11561) (Part D) extended the city's current rates through 2029 without changing them.

### Two readings of each plan

The sources disagree on whether the higher rate applies only to income above each threshold or to all of a filer's income once it crosses the threshold, and none settles it. The December release says neither.

- **Marginal reading:** the extra rate applies to the slice of income above each threshold, like a new top bracket. The Fair Share Act's sponsors describe it this way: "only the $500,000 above $1 million would be subject" for a $1.5 million earner ([Senator Liu, November 14, 2025](https://www.nysenate.gov/newsroom/press-releases/2025/john-c-liu/liusouffrant-forrest-introduce-fair-share-act-address-new)).
- **Whole-income reading:** once income exceeds a threshold, the extra rate applies to all of it. The bill text ("an additional tax of two percent on the annual city taxable income of every city resident ... reporting any return in excess of one million dollars") fits this reading, and so does the campaign plan's example, "someone earning $1 million will pay an additional $20,000": $20,000 is 2% of the whole $1 million. It creates a jump in tax at each threshold.

The pipeline runs every plan both ways. Both readings use NYC taxable income (Form IT-201 line 47), the base the Fair Share Act names, with the same thresholds for every filing status.

## Other published estimates

This analysis has no estimate to set beside these. They also measure different things: the mayor's, the sponsors' and the IBO's figures are annual revenue with no year or method given, and Cato's are static arithmetic on tax year 2023 records.

| Source | Plan | Figure | What it measures |
|---|---|---|---|
| [NYC Mayor's Office, December 8, 2026](https://www.nyc.gov/mayors-office/news/2026/12/mayor-mamdani-calls-to-tax-the-rich-to-cut-our-costs--) | December plan | more than $8 billion a year | income tax, Business Corporation Tax and Unincorporated Business Tax together; no split by tax |
| Mayor's office revenue sheet, March 2026 ([archived copy](https://web.archive.org/web/20260306120951id_/https://s3.documentcloud.org/documents/27772948/mamdani-2026-revenue-proposals.pdf)) | 2% on filers earning $1 million or more | $3 billion a year | no year or method |
| [NYC Independent Budget Office, March 2026](https://www.ibo.nyc.gov/assets/ibo/downloads/pdf/city-budget-overview/2026/2026-march-evaluation-of-economic-trends-and-tax-revenue-projections-for-nyc.pdf) | 2 points on AGI of $1 million or more | about $3 billion a year | IBO's own estimate; no year or method |
| [Campaign revenue plan](https://web.archive.org/web/20260303162905/https://drive.usercontent.google.com/download?id=14-aM9DKG337SDMilmfQtLRR-pDwyWSTc) (archived copy); [S8577 sponsor memo](https://www.nysenate.gov/legislation/bills/2025/S8577) | 2% for incomes over $1 million | $4 billion a year | no year or method |
| [Cato Institute, October 29, 2025](https://www.cato.org/blog/mamdanis-wishful-thinking-tax-revenues) ([archived copy](https://web.archive.org/web/20261207054622/https://www.cato.org/blog/mamdanis-wishful-thinking-tax-revenues)) | 2% for incomes over $1 million | $2.19 billion marginal; $2.89 billion on all income | static, tax year 2023: 34,693 full-year-resident returns with NY AGI over $1 million and $144 billion of NY AGI (Cato calls it taxable income; the group's taxable income was $141.4 billion) |

## Method

- **Model:** [policyengine.py](https://github.com/PolicyEngine/policyengine.py) 6.24.0, the latest release as of December 9, 2026, which pins policyengine-us 2.2.2 and policyengine-core 3.34.10.
- **Tax year:** 2027, the first year the Fair Share Act allows. The December plan names no year.
- **Data:** `populace_us_2024_acs_local` ([policyengine/populace-us](https://huggingface.co/datasets/policyengine/populace-us/tree/28f355b8931d14fd9705ebe818554f578f1719d6) at revision `28f355b8`, SHA-256 `3ce781c4...`), the local-area dataset that the policyengine.py 6.24.0 bundle uses for state and congressional-district runs.
  - It combines 2024 American Community Survey records with households carried over from the national CPS-ASEC and IRS tax-model file. Microcosm calibrates its weights to state-level IRS income statistics, SNAP and Medicaid targets, and state and congressional-district population. No target pins incomes inside NYC or any county, so nothing in the calibration holds NYC's share of the state's top tail to tax records. The benchmark above checks it against NYC tax records.
  - The survey identifies where people live only by state and Public Use Microdata Area (PUMA). The dataset assigns each survey record a county from its PUMA. Each of NYC's 55 PUMAs lies within one borough ([Census 2020 tract-to-PUMA file](https://www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt)), so the borough of each survey record is exact. The households from the national file, which carry 68% of NYC's household weight, keep the county that file assigned them.
  - The bundle certifies the file for policyengine-us 2.2.2 on an accepted model mismatch (Microcosm built it with 2.2.1). Its area-level receipts are uncertified.
  - `analysis/cut_subset.py` keeps the households in New York State, then those in the five NYC counties, and writes a manifest with row counts, weight totals and hashes (`results/data/`). An earlier version of the script made the statewide cut with the same filter; its manifest uses an older layout (a different weight-sum key and no script hash).
  - policyengine.py's managed scoping refuses this file's legacy SPM declarations, so the runs load the NYC cut as an explicit local file (`allow_unmanaged=True`). policyengine-us ages the 2024 incomes and weights to 2027 with its default uprating.
- **Why not the national dataset:** it fails every benchmark check its probe computes (see above), and it places 7.2 million people in NYC, against 8.5 million in the local-area file.
- **The reform:** `analysis/reform.py` adds the plan's tax to the baseline formula for NYC income tax before credits, once per tax unit. policyengine-us ships a contributed version of the campaign plan, but the version in policyengine-us 2.2.2 levies it once per tax-unit member, multiplying it by the number of people in the tax unit. policyengine-us fixed that in [PolicyEngine/policyengine-us#9683](https://github.com/PolicyEngine/policyengine-us/pull/9683), but the 2.2 release line that policyengine.py pins does not carry the fix. `tests/test_upstream_differential.py` shows the bug in the pinned release and checks this reform against the fixed upstream one.
- **Baseline correction:** [Chapter 127 of the Laws of 2026](https://www.nysenate.gov/legislation/bills/2025/A11561) (Part D) extended NYC's current income tax rates, including the 14% additional tax, through tax year 2029. policyengine-us 2.2.2 does not encode it and cuts the rates from 2027 to 1.345%-1.687% (1.18%-1.48% before the additional tax). The baseline restores the 2026 rates for 2027-2029, as [PolicyEngine/policyengine-us#9664](https://github.com/PolicyEngine/policyengine-us/pull/9664) does upstream. On the local-area file, the correction raises 2027 NYC income tax from $7.1 billion to $18.0 billion (model output on a file that fails the benchmark, not an estimate of collections).
- **Static scoring:** the pipeline holds incomes and population fixed across scenarios. It leaves out behavioral responses. The [NYC Comptroller's 2023 analysis](https://comptroller.nyc.gov/reports/raising-revenues/) of similar options found migration effects small, but assumed a large income-shifting response (an elasticity of taxable income of 1.1).

### What the model leaves out

- The December plan's Business Corporation Tax and Unincorporated Business Tax increases.
- Part-year residents and joint returns where only one spouse lives in NYC all year. The model treats every household in the five counties as full-year residents.
- Behavioral responses (see above).
- The NYC pass-through entity tax credit. The extra tax raises tax before credits, and the credit depends on entity-level tax paid, so we expect the credit not to change static revenue, but the model does not show this.

## Tests

`tests/test_reform.py` checks these properties, items 1, 2 and 4 on Hypothesis-generated households (for every plan in items 1 and 2), and the rest on fixed households:

1. The change in NYC income tax equals an independent closed form of the plan for NYC residents, and zero elsewhere.
2. The fall in household net income equals the rise in taxes less the rise in benefits.
3. A filer owes the tax once, whatever the household size.
4. A zero rate reproduces the baseline exactly.
5. The marginal reading never lowers tax as wages rise; the whole-income reading jumps at each threshold.
6. The 2027 baseline keeps the 2026 NYC rate schedule for tax before credits, and the plan adds its closed form on top of it.

`tests/test_upstream_differential.py` always checks that the pinned contributed reform levies the tax per member. Its comparison with the fixed upstream reform needs policyengine-us 2.184.2 in `.venv-upstream` and skips without it:

```bash
uv venv .venv-upstream --python 3.12
```

```bash
uv pip install --python .venv-upstream policyengine-us==2.184.2
```

`summarize.py` refuses any run whose metadata names another scenario, year, plan, dataset hash or code hash than the current files. It also asserts that weights and pre-tax incomes match across scenarios, and that the reform's own tax variable accounts for the whole change in tax before credits. `cut_subset.py` fails if a kept tax unit, SPM unit, family or marital unit loses a member, or if string and numeric readings of the county codes disagree.

`benchmark_gate.py` compares a dataset's 2024 NYC tail with the tax records in `analysis/admin.py`. It passes only if the count of units over $1 million, their NY AGI and their taxable income above $1 million each fall within 25% of the records, and their effective sample is at least 30. We wrote the gate after running the local-area and national files, which miss by far more than any reasonable threshold would allow, and before screening the December 5 build. That build misses two checks by 2 to 3 points, but its taxable income above $1 million would fail even at a 40% tolerance.

## Reproduce

```bash
uv sync
```

Download the local-area dataset to `data/releases/` (about 9.8 GB):

```bash
uv run python -c "from huggingface_hub import hf_hub_download; hf_hub_download('policyengine/populace-us', 'releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5', repo_type='dataset', revision='28f355b8931d14fd9705ebe818554f578f1719d6', local_dir='data')"
```

Then run the tests, the cuts, every scenario, the gate, the diagnostics, the summary and the national probe:

```bash
zsh -f analysis/run_all.zsh
```

Each scenario runs as its own process. `results/runs/` holds each run's metadata (the per-unit results stay local), `results/summary.json` and `results/tables.md` hold the benchmark and the 2027 outputs, and `results/gate.json` holds the gate's result. `results/diagnostics.json` holds the record-level figures for the 2024 tail. The committed `results/runs/run_all.log` records the simulation runs, and each run's metadata records the hashes of the `reform.py` and `run_scenario.py` it used. We then regenerated the gate, summary and tables from those runs and computed the diagnostics from them. Since then, `reform.py` has changed only in its docstring, so regenerating any of them needs fresh runs, which `run_all.zsh` makes.

To screen another build, pass its file and a short name; the 2027 scenarios run only if its 2024 tail passes the gate. `results/screen/dec5/` holds the December 5 build's screen; its manifest records the build file's SHA-256:

```bash
zsh -f analysis/screen_dataset.zsh <path to the build's .h5> <name>
```
