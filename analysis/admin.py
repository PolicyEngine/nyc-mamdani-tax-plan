"""Administrative benchmarks for NYC's top tail, tax year 2024.

Source: New York State Department of Taxation and Finance, "Personal Income Tax
Filers, Summary Dataset 2 - Major Items and Income & Deduction Components by
Place of Residence and Broad Income Range: Beginning Tax Year 2015"
(data.ny.gov id f3t7-zvbx), rows for tax year 2024, full-year residents, place
of residence "All New York City": full-year New York State residents who lived
in New York City at the end of the year. DTF counts every return filed; nothing
in its documentation excludes dependent filers.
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
    # The same row's federal AGI and its additions to federal AGI: the four
    # addition columns. DTF's "NY addition adjustments" column adjusts itemized
    # deductions, not federal AGI, so it is left out. DTF reports "other"
    # additions as one figure; they include the add-back of pass-through
    # entity tax credits (Form IT-225, codes A-219 and A-222).
    "federal_agi_1m_plus": 181_251_653_047,
    "ny_additions_1m_plus": 17_888_429_006,
    "other_ny_additions_1m_plus": 17_279_291_232,
}
# In total, the returns over $1 million of NY AGI carry at least this much
# taxable income above $1 million: their taxable income less $1 million per
# return. Returns in the group with taxable income under $1 million make it a
# lower bound, and no return under $1 million of NY AGI has taxable income over
# $1 million, since taxable income is NY AGI less deductions and exemptions.
TY2024_NYC["taxable_income_excess_over_1m_lower_bound"] = (
    TY2024_NYC["taxable_income_1m_plus"] - TY2024_NYC["returns_1m_plus"] * 1e6
)

# The gate a dataset's 2024 NYC tail must pass before this analysis reports
# 2027 revenue from it. Written after the certified local and national files
# were run, and before screen_dataset.zsh ran on any other build.
GATE = {
    "tolerance": 0.25,
    "min_kish_n_1m_plus": 30,
}
