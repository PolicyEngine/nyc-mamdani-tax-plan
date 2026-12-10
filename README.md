# Modeling Zohran Mamdani's NYC millionaire income tax

PolicyEngine-US microsimulation of the personal income tax piece of New York City Mayor Zohran Mamdani's tax plans: the plan his office announced on December 8, 2026, and the campaign plan that the Fair Share Act (S8577/A8953) would authorize.

## What the plans mean for households

![Extra NYC income tax for a single Manhattan filer by wages, tax year 2027, under each plan and reading](results/households.svg)

This analysis applies both plans to NYC taxable income, the base the Fair Share Act names; the December release says only "incomes". Neither plan changes tax for a filer with $1 million or less of NYC taxable income. Across 11 example households in tax year 2027, PolicyEngine-US 2.189.0 gives these changes in city income tax (`results/households.md`):

| Household | NYC taxable income | NYC income tax now | December plan, marginal | December plan, whole income | Campaign plan, marginal | Campaign plan, whole income |
|---|---:|---:|---:|---:|---:|---:|
| Single, $500,000 wages | $492,000 | $17,830 | $0 | $0 | $0 | $0 |
| Single, $1,000,000 wages | $992,000 | $38,325 | $0 | $0 | $0 | $0 |
| Single, $1,010,000 wages | $1,002,000 | $38,713 | $40 | $20,040 | $40 | $20,040 |
| Single, $1,500,000 wages | $1,492,000 | $57,705 | $9,840 | $29,840 | $9,840 | $29,840 |
| Single, $2,500,000 wages | $2,492,000 | $96,465 | $29,840 | $49,840 | $29,840 | $49,840 |
| Single, $2,510,000 wages | $2,502,000 | $96,853 | $30,060 | $75,060 | $30,040 | $50,040 |
| Single, $5,000,000 wages | $4,992,000 | $193,365 | $104,760 | $149,760 | $79,840 | $99,840 |
| Single, $10,000,000 wages | $9,992,000 | $387,165 | $254,760 | $299,760 | $179,840 | $199,840 |
| Married, two children, $2,000,000 wages (Brooklyn) | $1,981,950 | $76,596 | $19,639 | $39,639 | $19,639 | $39,639 |
| Married, $400,000 wages and $5,000,000 long-term capital gains | $5,383,950 | $208,457 | $116,519 | $161,519 | $87,679 | $107,679 |
| Single, $3,000,000 wages, Westchester resident | $0 | $0 | $0 | $0 | $0 | $0 |

The households live in Manhattan unless the table says otherwise, and they have no deductions beyond New York's standard deduction and dependent exemptions.

- **In this model, the threshold applies to taxable income, not wages.** A single filer with $1,000,000 of wages has $992,000 of NYC taxable income and pays nothing more under either plan or reading. The campaign plan's example, $20,000 for someone earning $1 million, holds in this model only for a filer just over $1 million of taxable income under the whole-income reading.
- **The whole-income reading adds a fixed sum on top of the marginal reading:** $20,000 once NYC taxable income passes $1 million and, under the December plan, $45,000 once it passes $2.5 million. Just above $1 million, that sum is nearly all of the added tax: at $1,010,000 of wages, the marginal reading adds $40 and the whole-income reading adds $20,040. Just above $2.5 million under the December plan, it is $45,000 of $75,060.
- **The whole-income reading makes earning more leave a filer with less at each threshold.** For the single Manhattan filer in the chart, net income falls by $17,543 when wages rise from $1,005,000 to $1,010,000, and does not regain its level until wages reach about $1,050,000. Under the December plan, it falls again, by $22,764, when wages rise from $2,505,000 to $2,510,000, and does not regain its level until about $2,565,000 (`results/households.json`, `sweep.household_net_income`). The marginal readings add no such drop. Current law already lowers this filer's net income as wages rise from $1,085,000 to $1,125,000, under every plan and reading, because New York State's supplemental tax phases in a higher rate on all of the filer's taxable income over that range ([Tax Law § 601](https://www.nysenate.gov/legislation/laws/TAX/601)).
- **The plans differ only above $2.5 million.** Up to $2.5 million of taxable income, the December plan and the campaign plan give the same tax. At $5 million of wages, the December plan adds $104,760 under the marginal reading and the campaign plan adds $79,840.
- **Federal and New York State income tax do not change** for any example household, so each household's net income falls by exactly its added city tax.
- **Only city residents pay.** The Westchester resident with $3 million of wages pays nothing, because the city income tax applies only to city residents ([Tax Law § 1301](https://www.nysenate.gov/legislation/laws/TAX/1301)).

These examples and the population runs below both run policyengine-us 2.189.0 directly (see Method). Household results do not depend on the microdata, so the benchmark failure below does not affect them.

## Revenue: no estimate yet

**Finding: PolicyEngine's current US microdata cannot score this tax for New York City.** Both plans tax only units with more than $1 million of income, and in both datasets that policyengine.py 6.25.0 ships, NYC's tax units over $1 million look nothing like the state's tax records for 2024. The local-area file (certified for state runs; its area-level receipts are uncertified) has three times too many of them, at most 28% of their taxable income above $1 million, and no record with more than $5.5 million of NY AGI. The national file carries even less income above $1 million. An uncertified December 5, 2026 build of the local-area file, screened under policyengine-us 2.2.2, comes closer on three of the gate's four checks, including an effective sample above the gate's minimum, but it still fails three: it has 27% too many units over $1 million, 73% of their NY AGI and at most 58% of their taxable income above $1 million. It also has 401 units over $10 million of NY AGI, where the Comptroller's tables, grouped by AGI, have about 2,500. The reform, its tests and the run pipeline are ready. Until a dataset's NYC tail passes the benchmark below, `analysis/benchmark_gate.py` stops a screened build before its 2027 runs, and the summary labels every 2027 figure as not an estimate. This README reports no revenue estimate.

### Benchmark: NYC's top tail, tax year 2024

| NYC residents | Tax records | Local-area file | National file | December 5 build (under 2.2.2) |
|---|---:|---:|---:|---:|
| Tax units over $1 million of NY AGI | 41,322 | 130,526 | 95,821 | 52,674 |
| Their NY AGI | $189.7 billion | $174.2 billion | not computed | $138.4 billion |
| Records over $1 million of taxable income (effective sample) | | 259 (3.5) | 23 (4.9) | 683 (33.1) |
| Taxable income above $1 million | at least $144.6 billion | $41.2 billion | $33.5 billion | $84.3 billion |
| Taxable income above $2.5 million | roughly $103 billion or more | $0.3 billion | not computed | $46.2 billion |
| Units over $10 million of NY AGI | about 2,500 (by AGI) | 0 | not computed | 401 |
| NY AGI, all units | $502.1 billion | $489.4 billion | $402.2 billion | $510.9 billion |
| Passes the gate | | no | no (fails all 3 checks its probe computes) | no |

- **Tax records:** [New York State Department of Taxation and Finance, Personal Income Tax Filers, Summary Dataset 2](https://data.ny.gov/Government-Finance/Personal-Income-Tax-Filers-Summary-Dataset-2-Major/f3t7-zvbx), tax year 2024, full-year New York State residents who lived in New York City at the end of the year. Their taxable income is New York State taxable income, which a full-year city resident also enters as NYC taxable income unless they deducted a gift to the Charitable Gifts Trust Fund ([Form IT-201 instructions](https://www.tax.ny.gov/pdf/2024/inc/it201i_2024.pdf), line 47). A state resident who moved into the city during the year counts in this group too, but figures city tax separately on Form IT-360.1. DTF counts every return received in the following calendar year, and nothing in its documentation excludes dependent filers. "At least $144.6 billion" is the group's taxable income, $185.9 billion, less $1 million per return; returns with taxable income under $1 million make it a lower bound.
- **New York additions:** in the same DTF row, NY AGI is $8.4 billion (4.6%) above federal AGI of $181.3 billion. These returns add $17.9 billion to federal AGI, $17.3 billion of it as "other" additions that DTF doesn't itemize. Those include the add-back of pass-through entity tax credits ([Form IT-225 instructions](https://www.tax.ny.gov/pdf/2024/inc/it225i_2024.pdf), codes A-219 and A-222). policyengine-us 2.189.0 takes New York additions only as an input, which the local-area file doesn't carry, and it has no pass-through entity tax amounts ([PolicyEngine/policyengine-us#11838](https://github.com/PolicyEngine/policyengine-us/pull/11838) adds them). The same returns subtract $9.5 billion, $4.4 billion of it as "other" subtractions, which 2.189.0 also takes only as an input. So a dataset whose federal incomes matched the records would still give these returns less NY AGI and taxable income than DTF reports, by these additions less those other subtractions: about $13.5 billion, if the model computed every remaining subtraction. NY AGI decides which units count as over $1 million in three of the gate's four checks, and taxable income sets the fourth, so the shortfall reaches all four.
- **Above $2.5 million and over $10 million:** [NYC Comptroller, June 9, 2026](https://comptroller.nyc.gov/reports/comments-on-new-york-citys-executive-budget-for-fiscal-year-2027-and-financial-plan-for-fiscal-years-2026-2030/), preliminary 2024 tables for full-year residents, grouped by AGI. About 3,500 returns with $5-10 million of AGI had $23.7 billion of taxable income, and about 2,500 returns over $10 million had $94.4 billion. Less $2.5 million per return, that is roughly $103 billion above $2.5 million (the Comptroller rounds the return counts), before counting returns between $2.5 million and $5 million.
- **Local-area file:** the local-area dataset, which we cut to NYC and ran under 2024 law with policyengine-us 2.189.0 (`results/summary.json`, `results/gate.json`; record-level figures in `results/diagnostics.json`). Five records carry 83% of the weight of its tax units over $1 million, and one record with $1.28 million of NY AGI stands for 65,164 of them. Their NY AGI falls 8% short of the records, which passes that check, only because three times too many units each have too little. About 68% of NYC's household weight sits on 881 households carried over from the national file, the same number of NYC households as that file holds, and 25 tax units in those households carry 85% of the weight over $1 million. The largest single income input on any NYC record is $3.9 million. Even statewide, the calibrated weights carry 85% too many New York returns over $500,000 (351,000 against a target of 190,000) while matching their total AGI ([calibration diagnostics](https://huggingface.co/datasets/policyengine/populace-us/blob/28f355b8931d14fd9705ebe818554f578f1719d6/releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/calibration_diagnostics.json)).
- **National file:** policyengine.py's default national dataset, `populace_us_2024`, run under 2024 law with policyengine-us 2.189.0 and restricted to NYC households (`results/probe/`). The probe does not compute the rows marked "not computed".
- **December 5 build:** an uncertified Microcosm build of the local-area file (`populace-us-2024-buildo-acs-local-5e8944bfa`), which we screened with `analysis/screen_dataset.zsh` at commit `fd78a6a` (`results/screen/dec5/`). We screened it under policyengine-us 2.2.2, before this analysis moved to 2.189.0, so its column comes from 2.2.2. On the local-area file, that move raised the total NY AGI of each version's units over $1 million by 4.7 points of the records and their taxable income above $1 million by 5.4 points, mostly through estate income, and the count of those units by 1.2 points. A shift of that size could close this build's 2-point miss on NY AGI. It wouldn't help the count, where this build already has too many units, and the build's taxable income above $1 million misses by 17 points. That version ignored 272 of the build's columns, which it doesn't define, among them raw survey fields (`results/screen/dec5/screen.log` names the first 10). Against the records, it has 27% too many units over $1 million (the gate allows 25%), 73% of their NY AGI (the gate needs 75%) and at most 58% of their taxable income above $1 million. Its effective sample of units over $1 million of NY AGI, 35.7, passes. The gate stopped it before any 2027 run, so this README reports nothing from it beyond the 2024 aggregates above.

The gap matters differently for each reading of the plans. Under the marginal reading, revenue scales with income above each threshold, of which the local-area file holds at most 28%, and the December plan's 3-point tier above $2.5 million has almost nothing to tax. Under the whole-income reading, the campaign plan's revenue scales with the taxable income of units over $1 million. DTF groups returns only by NY AGI, so these comparisons use units over $1 million of NY AGI, whose taxable income the file gets within 8% only because three times too many units each have too little. That agreement is not a check: it matches the statewide pattern above, and it rests on an effective sample of 3.5. The December plan's whole-income reading also charges 3% on all income of units over $2.5 million, which the file almost lacks ($2.2 billion of taxable income, against at least $118 billion for returns over $5 million of AGI in the Comptroller's tables). Under 2.2.2, the December 5 build is closer than the local-area file under the marginal reading and further under the campaign plan's whole-income reading. It holds at most 58% of taxable income above $1 million and at most 45% above $2.5 million ($46.2 billion against roughly $103 billion or more), but only 74% of the taxable income of units over $1 million ($136.9 billion against $185.9 billion), where the local-area file held 88% under the same version (92% under 2.189.0). For the December plan's 3-point whole-income tier it is far closer: its units over $5 million of NY AGI have $53.4 billion of taxable income, against at least $118 billion in the Comptroller's tables.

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

- **Model:** [policyengine-us](https://github.com/PolicyEngine/policyengine-us) 2.189.0 and policyengine-core 3.43.0, run directly for both the population runs (`uv.lock`) and the household examples (`analysis/households.py.lock`). policyengine.py 6.25.0, the latest release of PolicyEngine's Python interface on December 9, 2026, pins policyengine-us 2.2.2. That version cuts NYC's rates from 2027, which [Chapter 127 of the Laws of 2026](https://www.nysenate.gov/legislation/bills/2025/A11561) (Part D) postponed to 2030 ([PolicyEngine/policyengine-us#9664](https://github.com/PolicyEngine/policyengine-us/pull/9664)). It also subtracts New York's overall limit on itemized deductions (Form IT-196, line 40) twice for filers over $1 million of NY AGI, which [#10246](https://github.com/PolicyEngine/policyengine-us/pull/10246) fixed.
- **Tax year:** 2027, the first year the Fair Share Act allows. The December plan names no year.
- **Data:** `populace_us_2024_acs_local` ([policyengine/populace-us](https://huggingface.co/datasets/policyengine/populace-us/tree/28f355b8931d14fd9705ebe818554f578f1719d6) at revision `28f355b8`, SHA-256 `3ce781c4...`), the local-area dataset that policyengine.py's bundle uses for state and congressional-district runs.
  - It combines 2024 American Community Survey records with households carried over from the national CPS-ASEC and IRS tax-model file. Microcosm calibrates its weights to state-level IRS income statistics, SNAP and Medicaid targets, and state and congressional-district population. No target pins incomes inside NYC or any county, so nothing in the calibration holds NYC's share of the state's top tail to tax records. The benchmark above checks it against NYC tax records.
  - The survey identifies where people live only by state and Public Use Microdata Area (PUMA). The dataset assigns each survey record a county from its PUMA. Each of NYC's 55 PUMAs lies within one borough ([Census 2020 tract-to-PUMA file](https://www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt)), so the borough of each survey record is exact. The households from the national file, which carry 68% of NYC's household weight, keep the county that file assigned them.
  - The bundle certifies the file for policyengine-us 2.2.2 on an accepted model mismatch (Microcosm built it with 2.2.1). Its area-level receipts are uncertified. This analysis runs the file under 2.189.0, outside that certification. 2.189.0 ignores stored columns it doesn't define, and several of its rule changes since 2.2.2 reach this file. `analysis/compare_versions.py` splits the change between the 2024 baseline runs under both versions on the same NYC cut, which hold the same tax units, weights, wages and long-term capital gains (`results/version_effect_2024.json`). Across NYC, federal AGI rises $11.4 billion and NY AGI $7.9 billion:
    - **Estate and trust income** counts in federal gross income since [#9633](https://github.com/PolicyEngine/policyengine-us/pull/9633): $9.5 billion, $8.5 billion of it in tax units over $1 million of NY AGI under 2.189.0. That is nearly all of those units' $8.5 billion rise in NY AGI. Taxable income above $1 million rises from $33.4 billion to $41.2 billion: units with estate income gain $7.9 billion of it, and other units lose $0.1 billion.
    - **State income tax refunds** count in federal gross income, and New York subtracts them again ([#9422](https://github.com/PolicyEngine/policyengine-us/pull/9422)): $1.9 billion of federal AGI, none of NY AGI.
    - **Tax-unit roles:** 2.189.0 takes head, spouse and dependent from the roles the file stores ([#9617](https://github.com/PolicyEngine/policyengine-us/pull/9617)). 2.2.2 made the oldest adult the head and the next oldest the spouse (no spouse in a unit with a separated member, and no head in a unit with no adult), so it could count an adult the file marks as a dependent as a spouse, with their income in the unit's AGI. The two rules count a different set of people as head or spouse in 577 records. AGI changes in 138 of them, which stand for 67,082 tax units, and falls $1.0 billion in all beyond the estate and refund changes. None of the 138 has more than $780,000 of NY AGI under either version.
    - **Taxable disability benefits** count in federal gross income since [#10185](https://github.com/PolicyEngine/policyengine-us/pull/10185), and the file marks none as tax-exempt: $0.7 billion, in five records that stand for 46,727 tax units, partly through Social Security benefits they make taxable. In those units, New York, which doesn't tax Social Security, takes $0.1 billion off NY AGI.
    - **Traditional IRA contributions:** the deduction phases out with income ([26 USC 219(g)](https://www.law.cornell.edu/uscode/text/26/219)) since [#10032](https://github.com/PolicyEngine/policyengine-us/pull/10032). Units with these contributions gain $0.2 billion of AGI beyond the changes above, and other units $0.1 billion.
    - **New York's pension exclusion**, up to $20,000 for each filer aged 59½ or older, covers IRA, 401(k) and 403(b) distributions since [#9423](https://github.com/PolicyEngine/policyengine-us/pull/9423). In the units with these distributions, New York's own rules take $1.4 billion off NY AGI beyond the federal changes above.
    - **Mortgage interest:** 2.189.0 reads only the person-level input. 2.2.2 fell back to the file's tax-unit mortgage-interest columns when that input was zero, and [#9605](https://github.com/PolicyEngine/policyengine-us/pull/9605) removed them. That takes $2.6 billion of interest from 6,224 records, which stand for 244,560 tax units, including $81 million from 38 records (2,539 tax units) over $1 million of NY AGI under either version.
    - **Parent links:** 2.189.0 defines person-level parent links. The file stores them as 0 ("unknown") or leaves them empty, and the model refuses empty inputs, so `analysis/dataset.py` drops both columns and every link reads as unknown, as under 2.2.2. It refuses to drop a column that holds any other value, keeps parent links that a build stores without gaps, and records what it dropped in each run's metadata.
    - **Growth to 2027:** 2.189.0 grows each dollar input that follows a national total, such as wages and capital gains, by that total divided by population ([#9526](https://github.com/PolicyEngine/policyengine-us/pull/9526)) and grows the weights with population. 2.2.2 grows those inputs by the total itself and the weights with population too, so it counts population growth (2.2% from 2024 to 2027) twice in them. This change reaches the 2027 runs; the 2024 comparison above can't show it.
  - `analysis/cut_subset.py` keeps the households in New York State, then those in the five NYC counties, and writes a manifest with row counts, weight totals and hashes (`results/data/`). Earlier versions of the script made both cuts with the same filters. The statewide manifest uses an older layout (a different weight-sum key and no script hash), and the NYC manifest records the earlier script's hash. `run_all.zsh` reuses each cut while its manifest's hashes match.
  - policyengine-us loads the NYC cut as a local file and ages its 2024 incomes and weights to 2027 with its default uprating.
- **Why not the national dataset:** it fails every benchmark check its probe computes (see above), and it places 7.2 million people in NYC, against 8.5 million in the local-area file.
- **The reform:** `analysis/reform.py` adds the plan's tax to the baseline formula for NYC income tax before credits, once per tax unit. policyengine-us ships a contributed version of the campaign plan's marginal reading, levied once per tax unit since [PolicyEngine/policyengine-us#9683](https://github.com/PolicyEngine/policyengine-us/pull/9683); the 2.2.2 that policyengine.py pins levies it once per member of the tax unit. `tests/test_upstream_differential.py` checks that this reform and the contributed one give each test household the same change in tax.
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
6. policyengine-us's 2027 baseline keeps the 2026 NYC rate schedule for tax before credits, and each plan adds its closed form on top of it.

`tests/test_upstream_differential.py` checks that this repo's campaign-plan reform and policyengine-us's contributed reform give nine test households the same change in NYC income tax, and that both equal 2% of NYC taxable income above $1 million.

`analysis/households.py` writes nothing unless four checks pass:
- for every filing status, the 2026 and 2027 NYC rates equal the ones in `analysis/reform.py`, and the bracket thresholds are the same in both years;
- this repo's campaign-plan reform gives every household the same change in city tax as policyengine-us's own contributed reform, which implements the marginal reading;
- every change matches an independent closed form of the plan, written separately from the reform's own formula, with each plan's rates and thresholds typed in from the sources;
- net income falls by exactly the added city tax.

`analysis/households.zsh` runs the script twice and fails unless the two runs' outputs are byte-identical. `results/runs/households.log` records each run's time, peak memory and output hashes.

`summarize.py` refuses any run whose metadata names another scenario, year, plan, dataset hash, code hash or policyengine-us version than the current files. It also refuses a `gate.json` that the checked 2024 baseline and the current gate don't reproduce. It also asserts that weights and pre-tax incomes match across scenarios, and that the reform's own tax variable accounts for the whole change in tax before credits. `cut_subset.py` fails if a kept tax unit, SPM unit, family or marital unit loses a member, or if string and numeric readings of the county codes disagree.

`benchmark_gate.py` compares a dataset's 2024 NYC tail with the tax records in `analysis/admin.py`. It passes only if the count of units over $1 million, their NY AGI and their taxable income above $1 million each fall within 25% of the records, and their effective sample is at least 30. We wrote the gate after running the local-area and national files, which miss by far more than any reasonable threshold would allow, and before screening the December 5 build. Under policyengine-us 2.2.2, that build misses two checks by 2 to 3 points, and its taxable income above $1 million also misses by 2 points at a 40% tolerance.

## Reproduce

The household examples need only uv and a network connection. This command installs the versions locked in `analysis/households.py.lock` and writes `results/households.json`, `results/households.md` and `results/households.svg`:

```bash
uv run --frozen --script analysis/households.py results/
```

This one runs it twice and checks that the outputs match. Like `run_all.zsh`, it needs zsh and macOS's `/usr/bin/time -l`. `results/runs/households.log` records the double run that made the committed outputs, with each run's time and peak memory:

```bash
zsh -f analysis/households.zsh
```

The population runs use the project environment:

```bash
uv sync
```

Download the local-area dataset to `data/releases/` (about 9.8 GB):

```bash
uv run python -c "from huggingface_hub import hf_hub_download; hf_hub_download('policyengine/populace-us', 'releases/microcosm-us-2024-local/populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5', repo_type='dataset', revision='28f355b8931d14fd9705ebe818554f578f1719d6', local_dir='data')"
```

and the national dataset that the probe compares (about 0.8 GB):

```bash
uv run python -c "from huggingface_hub import hf_hub_download; hf_hub_download('policyengine/populace-us', 'releases/microcosm-us-2024-national/populace-us-2024-spm-20260915/populace_us_2024.h5', repo_type='dataset', revision='0ff35303e4e5c10bf1cfb2da8f65c83d7dfa9ab3', local_dir='data')"
```

Then run the tests, the cuts, every scenario, the gate, the diagnostics, the summary and the national probe:

```bash
zsh -f analysis/run_all.zsh
```

Each scenario runs as its own process. `results/runs/` holds each run's metadata (the per-unit results stay local), `results/summary.json` and `results/tables.md` hold the benchmark and the 2027 outputs, and `results/gate.json` holds the gate's result. `results/diagnostics.json` holds the record-level figures for the 2024 tail. The committed `results/runs/run_all.log` records the run of `run_all.zsh` that produced all of these files and `results/probe/`, with each step's time and maximum resident set size. Each run's metadata records the policyengine-us and policyengine-core versions, the hashes of the `dataset.py`, `reform.py` and `run_scenario.py` it used, and the columns `dataset.py` dropped or kept.

`analysis/compare_versions.py` compares the 2024 baseline with the 2.2.2 run that commit `859c9c0` made, recorded in `results/runs/pinned_2024.json`. To remake that run, check out `859c9c0`, run `uv sync`, and run `analysis/run_scenario.py` on the NYC cut for 2024 and the `pinned` scenario. Then, back on this version:

```bash
uv run python analysis/compare_versions.py results/runs/pinned_2024.npz results/runs/baseline_2024.npz data/derived/populace_us_2024_acs_local_nyc.h5 results/version_effect_2024.json
```

To screen another build, pass its file and a short name; the 2027 scenarios run only if its 2024 tail passes the gate. `results/screen/dec5/` holds the December 5 build's screen; its manifest records the build file's SHA-256:

```bash
zsh -f analysis/screen_dataset.zsh <path to the build's .h5> <name>
```
