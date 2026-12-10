**Benchmark from published tax tables, not a PolicyEngine estimate. It gives what the NYC Comptroller's tables imply, to compare a PolicyEngine microsimulation with once a dataset passes analysis/benchmark_gate.py.** See `analysis/tax_table_benchmark.py` for the method and sources.

## Tax base implied by the Comptroller's tables, tax year 2024

Full-year NYC residents, by NYC taxable income. A 2024 baseline run is compared with these.

| Measure | Implied by the tables |
|---|---:|
| Returns over $1M | 39,779 |
| Taxable income above $1M | $142.21B |
| Returns over $2.5M | 12,971 |
| Taxable income above $2.5M | $109.39B |

`analysis/benchmark_gate.py` already checks taxable income above $1M, against a lower bound from DTF's records: $185.94B of taxable income for the 41,322 returns over $1M of NY AGI, less $1M a return, or $144.62B. The figure here, from the Comptroller's NY AGI classes, is 1.7% lower. Both group returns by NY AGI, and the gap is almost entirely in the source totals: the Comptroller's tables count 40,700 returns and $182.90B of taxable income in their class rows ($182.80B in Table F-14's total row), which less $1M a return is $142.20B. The fit adds $8.4 million, because filers with NY AGI just over $1M have taxable income just under it. The gate has no check above $2.5M.

Of the returns over $2.5M, 6,000 come from the tables' $5M-and-over classes, which count that many returns over $5M of NY AGI. At those classes' ratios of taxable income to AGI (98.3% and 97.9%), each has more than $4.9M of taxable income, so their $103.10B above $2.5M follows from the class totals. The other 6,971 returns and $6.29B come from the Pareto fit inside the $1M-$5M class.

## Implied annual NYC revenue from full-year state residents living in NYC, by plan, reading and scenario (static)

The Comptroller's tables cover full-year residents. The 2027 columns add DTF's filers with NY AGI of $500K-$1M, full-year New York State residents who lived in NYC at the end of the year, so they include people who moved into the city during the year.

| Plan | Tax year 2024 incomes (latest tables) | Tax year 2027, central growth | Tax year 2027, one year-over-year SD lower | Tax year 2027, one year-over-year SD higher |
|---|---:|---:|---:|---:|
| December 2026 plan, marginal reading | $3.94B | $4.75B | $3.05B | $6.48B |
| December 2026 plan, whole-income reading | $5.06B | $6.04B | $4.13B | $8.03B |
| Campaign plan, marginal reading | $2.84B | $3.42B | $2.24B | $4.62B |
| Campaign plan, whole-income reading | $3.64B | $4.34B | $3.01B | $5.73B |

## Implied tax year 2027 revenue from full-year state residents living in NYC (central growth), by elasticity

| Plan | e = 0.0 | e = 0.25 | e = 0.5 | e = 1.1 |
|---|---:|---:|---:|---:|
| December 2026 plan, marginal reading | $4.75B | $4.55B | $4.35B | $3.89B |
| December 2026 plan, whole-income reading | $6.04B | $5.82B | $5.61B | $5.11B |
| Campaign plan, marginal reading | $3.42B | $3.30B | $3.17B | $2.88B |
| Campaign plan, whole-income reading | $4.34B | $4.20B | $4.07B | $3.75B |

## Inputs and checks

- 2027 includes 4,200 filers from the $500K-$1M class who cross $1M of taxable income in the central case, with $0.15B above $1M.
- Combined marginal rate t0 by class, 2024 and 2027 income mix: $500K-$1M 48.9% and 48.7%, $1M-$5M 50.4% and 50.1%, $5M-$10M 49.4% and 49.0%, $10M+ 46.9% and 46.5%.
- Pareto shapes by class: $500K-$1M 1.48, $1M-$5M 1.28, $5M-$10M 1.17, $10M+ 1.35.
- One Pareto fitted to all $1M+ filers (shape 1.28) would put 5,194 returns and $119.00B of NY AGI above $5M; the Comptroller has 6,000 and $120.50B. The class-by-class fit uses the Comptroller's split instead.
- Scaling filer counts to DTF's 41,322 returns over $1M of NY AGI (Comptroller: 40,700) changes 2027 static revenue to: December 2026 plan, marginal reading $4.82B; December 2026 plan, whole-income reading $6.13B; Campaign plan, marginal reading $3.47B; Campaign plan, whole-income reading $4.40B.
- Growth in income per return, 2024 to 2027: $500K-$1M 1.118, $1M-$5M 1.118, $5M-$10M 1.126, $10M+ 1.152.
