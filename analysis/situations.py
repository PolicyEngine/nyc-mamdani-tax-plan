"""Build multi-household PolicyEngine-US situations for tests and household examples."""

NYC_COUNTIES = [
    "NEW_YORK_COUNTY_NY",
    "KINGS_COUNTY_NY",
    "QUEENS_COUNTY_NY",
    "BRONX_COUNTY_NY",
    "RICHMOND_COUNTY_NY",
]
NON_NYC_NY_COUNTIES = ["WESTCHESTER_COUNTY_NY", "NASSAU_COUNTY_NY", "ERIE_COUNTY_NY"]


def build_situation(households: list[dict], year: int) -> dict:
    """Return a situation with one tax unit per household.

    Each household dict takes: ``wages`` (head's employment income),
    ``capital_gains`` (head's long-term capital gains, default 0), ``married``
    (bool), ``kids`` (int), ``county`` (a ``county_str`` value).
    """
    situation = {
        "people": {},
        "tax_units": {},
        "families": {},
        "spm_units": {},
        "marital_units": {},
        "households": {},
    }
    for i, h in enumerate(households):
        head = f"h{i}_head"
        members = [head]
        situation["people"][head] = {
            "age": {year: 45},
            "employment_income": {year: h["wages"]},
            "long_term_capital_gains": {year: h.get("capital_gains", 0)},
        }
        marital = [head]
        if h.get("married"):
            spouse = f"h{i}_spouse"
            situation["people"][spouse] = {"age": {year: 45}}
            members.append(spouse)
            marital.append(spouse)
        situation["marital_units"][f"h{i}_mu"] = {"members": marital}
        for k in range(h.get("kids", 0)):
            kid = f"h{i}_kid{k}"
            situation["people"][kid] = {"age": {year: 8}}
            members.append(kid)
            situation["marital_units"][f"h{i}_mu_kid{k}"] = {"members": [kid]}
        situation["tax_units"][f"h{i}_tu"] = {"members": members}
        situation["families"][f"h{i}_f"] = {"members": members}
        situation["spm_units"][f"h{i}_spm"] = {"members": members}
        situation["households"][f"h{i}_hh"] = {
            "members": members,
            "state_code": {year: "NY"},
            "county_str": {year: h["county"]},
        }
    return situation
