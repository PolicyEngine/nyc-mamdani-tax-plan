**Benchmark from published tax tables, not a PolicyEngine estimate.** It gives what the NYC Comptroller's tables imply, for checking a PolicyEngine microsimulation against once a dataset passes `analysis/benchmark_gate.py`. See `analysis/tax_table_benchmark.py` for the method and sources.

## Tax base a 2024 microsimulation should reproduce

Full-year NYC residents, tax year 2024, by NYC taxable income.

| Measure | Benchmark |
|---|---:|
| Returns over $1M | 39,779 |
| Taxable income above $1M | $142.21B |
| Returns over $2.5M | 12,971 |
| Taxable income above $2.5M | $109.39B |

`analysis/benchmark_gate.py` already checks taxable income above $1M, against a lower bound from DTF's records: $185.94B of taxable income for the 41,322 returns over $1M of NY AGI, less $1M a return, or $144.62B. The figure here is a second source for it, from the Comptroller's tables by federal AGI class, and is 1.7% lower because those tables total 40,700 returns and $182.90B of taxable income. The gate has no check above $2.5M.

## Implied annual NYC revenue by plan, reading and scenario (static)

| Plan | Tax year 2024 incomes (latest tables), static | Tax year 2027, incomes grown with PolicyEngine-US uprating | Tax year 2027, incomes one year-over-year SD lower | Tax year 2027, incomes one year-over-year SD higher |
|---|---:|---:|---:|---:|
| December 2026 plan, marginal reading | $3.94B | $4.74B | $3.05B | $6.45B |
| December 2026 plan, whole-income reading | $5.06B | $5.96B | $4.13B | $7.73B |
| Campaign plan, marginal reading | $2.84B | $3.42B | $2.24B | $4.59B |
| Campaign plan, whole-income reading | $3.64B | $4.25B | $3.01B | $5.43B |

## Implied tax year 2027 revenue (central incomes) by elasticity

| Plan | e = 0.0 | e = 0.25 | e = 0.5 | e = 1.1 |
|---|---:|---:|---:|---:|
| December 2026 plan, marginal reading | $4.74B | $4.52B | $4.30B | $3.78B |
| December 2026 plan, whole-income reading | $5.96B | $5.72B | $5.49B | $4.96B |
| Campaign plan, marginal reading | $3.42B | $3.28B | $3.14B | $2.82B |
| Campaign plan, whole-income reading | $4.25B | $4.11B | $3.97B | $3.65B |

## Inputs and checks

- Pareto shapes by class: $1M-$5M 1.28, $5M-$10M 1.17, $10M+ 1.35.
- One Pareto fitted to all $1M+ filers (shape 1.28) would put 5,194 returns and $119.00B of AGI above $5M; the Comptroller has 6,000 and $120.50B. The class-by-class fit uses the Comptroller's split instead.
- Scaling filer counts to DTF's 41,322 returns over $1M of NY AGI (Comptroller: 40,700) changes 2027 static revenue to: December 2026 plan, marginal reading $4.82B; December 2026 plan, whole-income reading $6.05B; Campaign plan, marginal reading $3.47B; Campaign plan, whole-income reading $4.32B.
- Growth in income per return, 2024 to 2027: $1M-$5M 1.118, $5M-$10M 1.126, $10M+ 1.152.
