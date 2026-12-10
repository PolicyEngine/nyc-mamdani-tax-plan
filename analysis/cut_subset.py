"""Cut New York State or New York City rows out of a certified US dataset.

Usage: uv run python analysis/cut_subset.py <source .h5> <output .h5> <manifest .json> [--nyc]

With ``--nyc``, keep only households in the five boroughs (county FIPS 36005,
36047, 36061, 36081, 36085); households elsewhere pay no NYC income tax, so the
reform cannot change them.

A run over all 1.6M households of the local-area file
(``populace_us_2024_acs_local``) needs far more memory than one state. So this
script keeps every household with state FIPS 36 and every person and group
entity that belongs to one, leaving all columns and weights unchanged. The
analysis then runs on the subset as a local dataset, and the manifest records the
source hash, row counts and weight sums so the cut can be checked and rebuilt.
The national file (``populace_us_2024``) has no staging-metadata table, so the
cut copies that table only when the source has it.
"""

import hashlib
import json
import sys

import pandas as pd

GROUP_ENTITIES = ["tax_unit", "spm_unit", "family", "marital_unit"]
NYC_COUNTY_FIPS = ["36005", "36047", "36061", "36081", "36085"]


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(
    source: str,
    output: str,
    manifest_path: str,
    state_fips: int = 36,
    nyc: bool = False,
) -> None:
    manifest = {
        "script_sha256": sha256(__file__),
        "source": source,
        "source_sha256": sha256(source),
        "state_fips": state_fips,
        "county_fips": NYC_COUNTY_FIPS if nyc else None,
    }
    with pd.HDFStore(source, mode="r") as store:
        household = store["/household"]
        person = store["/person"]
        groups = {name: store[f"/{name}"] for name in GROUP_ENTITIES}
        time_period = store["/_time_period"]
        # HDFStore.get takes no default, so test membership first.
        staging_metadata = (
            store["/_populace_staging_metadata"]  # noqa: SIM401
            if "/_populace_staging_metadata" in store
            else None
        )

    keep_hh = household["state_fips"] == state_fips
    if nyc:
        keep_hh &= household["county_fips"].astype(str).isin(NYC_COUNTY_FIPS)
        # Cross-check the string filter with a numeric parse of the same codes,
        # so a stored form such as 36005.0 or 36_005 can't silently drop NYC.
        numeric = pd.to_numeric(household["county_fips"], errors="coerce")
        numeric_keep = (household["state_fips"] == state_fips) & numeric.isin(
            [int(code) for code in NYC_COUNTY_FIPS]
        )
        if not keep_hh.equals(numeric_keep):
            raise AssertionError("county_fips string and numeric filters disagree")
        manifest["households_by_county_fips"] = {
            code: int((household.loc[keep_hh, "county_fips"].astype(str) == code).sum())
            for code in NYC_COUNTY_FIPS
        }
    hh_ids = set(household.loc[keep_hh, "household_id"])
    keep_person = person["person_household_id"].isin(hh_ids)
    out = {"household": household[keep_hh], "person": person[keep_person]}
    for name, frame in groups.items():
        member_ids = set(person.loc[keep_person, f"person_{name}_id"])
        out[name] = frame[frame[f"{name}_id"].isin(member_ids)]
        # Every kept group must keep all of its members: a group with a member
        # in a dropped household would be cut in half.
        all_members = person.loc[person[f"person_{name}_id"].isin(member_ids)]
        straddling = int((~all_members["person_household_id"].isin(hh_ids)).sum())
        if straddling:
            raise AssertionError(f"{straddling} {name} members fall outside the cut")
        if len(out[name]) != len(member_ids):
            raise AssertionError(f"{name}: kept members reference missing groups")

    manifest["rows"] = {
        name: {"source": len(frame), "subset": len(out[name])}
        for name, frame in [
            ("household", household),
            ("person", person),
            *groups.items(),
        ]
    }
    manifest["household_weight_sum"] = {
        "source": float(household["household_weight"].sum()),
        "subset": float(out["household"]["household_weight"].sum()),
    }

    with pd.HDFStore(output, mode="w") as store:
        for name, frame in out.items():
            store.put(f"/{name}", frame.reset_index(drop=True), format="fixed")
        store.put("/_time_period", time_period, format="table")
        if staging_metadata is not None:
            store.put("/_populace_staging_metadata", staging_metadata, format="table")
    manifest["output"] = output
    manifest["output_sha256"] = sha256(output)
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], nyc="--nyc" in sys.argv[4:])
