"""Administrative benchmarks for NYC's top tail, tax year 2024.

Source: New York State Department of Taxation and Finance, "Personal Income Tax
Filers, Summary Dataset 2 - Major Items and Income & Deduction Components by
Place of Residence and Broad Income Range: Beginning Tax Year 2015"
(data.ny.gov id f3t7-zvbx), rows for tax year 2024, full-year residents, place
of residence "All New York City". The rows include returns of dependent filers.
"""

SOURCE_URL = (
    "https://data.ny.gov/Government-Finance/"
    "Personal-Income-Tax-Filers-Summary-Dataset-2-Major/f3t7-zvbx"
)
QUERY_URL = (
    "https://data.ny.gov/resource/f3t7-zvbx.json?$where=tax_year=2024 AND "
    "nys_residency_status='Full-Year Resident' AND "
    "place_of_residence='All New York City'&$order=sort_on_income_range"
)

TY2024_NYC = {
    "returns_all": 4_146_433,
    "ny_agi_all": 502.13e9,
    "taxable_income_all": 455.83e9,
    "returns_1m_plus": 41_322,
    "ny_agi_1m_plus": 189_661_071_619,
    "taxable_income_1m_plus": 185_940_603_836,
}
# The returns over $1 million of NY AGI carry this much taxable income above
# $1 million each, at least: their taxable income less $1 million per return.
# Returns whose taxable income falls below $1 million make it a lower bound.
TY2024_NYC["taxable_income_excess_over_1m_lower_bound"] = (
    TY2024_NYC["taxable_income_1m_plus"] - TY2024_NYC["returns_1m_plus"] * 1e6
)

# The gate a dataset's 2024 NYC tail must pass before this analysis reports
# 2027 revenue from it. Set before any screened dataset was run.
GATE = {
    "tolerance": 0.25,
    "min_kish_n_1m_plus": 30,
}
