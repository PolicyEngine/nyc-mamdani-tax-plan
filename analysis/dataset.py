"""Load a local cut of a dataset for policyengine-us, and record how it reads it.

The certified local-area file predates some inputs that policyengine-us now
defines. It stores the person-level parent links (``parent_1_id``,
``parent_2_id``) as 0, which policyengine-us reads as "unknown", for most people
and leaves them empty (NaN) for the rest, and policyengine-core refuses NaN
inputs. Where a parent-link column holds NaN, it names no parent, so the loader
drops it and every person gets the model's default, 0: the same as under
policyengine-us 2.2.2, which does not define them. It refuses such a column if
any non-empty value is nonzero, since dropping it would then lose real links. A
column without NaN, as in newer builds that carry real links, stays as stored.

The loader also records the stored tax-unit roles (``tax_unit_role_input``).
policyengine-us uses them for head, spouse and dependent when every member of a
tax unit has one (PolicyEngine/policyengine-us#9617); 2.2.2 ignored them and
assigned head and spouse by age.
"""

import pandas as pd
from policyengine_us.data.dataset_schema import USSingleYearDataset

TABLES = ["person", "household", "tax_unit", "spm_unit", "family", "marital_unit"]
# Columns the loader drops when they hold NaN, each with the only other value
# they may then hold.
DROP_IF_EMPTY = {("person", "parent_1_id"): 0.0, ("person", "parent_2_id"): 0.0}


def load(path: str) -> tuple[USSingleYearDataset, dict]:
    """Return the dataset at ``path`` and a record of how the loader read it."""
    with pd.HDFStore(path, mode="r") as store:
        frames = {
            name: store[f"/{name}"] if f"/{name}" in store else pd.DataFrame()
            for name in TABLES
        }
        time_period = int(store["/_time_period"].iloc[0])
    dropped, kept = [], []
    for (table, column), value in DROP_IF_EMPTY.items():
        frame = frames[table]
        if column not in frame.columns:
            continue
        nan = int(frame[column].isna().sum())
        record = {"column": f"{table}.{column}", "rows": len(frame), "nan": nan}
        if nan == 0:
            kept.append({**record, "nonzero": int((frame[column] != 0).sum())})
            continue
        stored = frame[column].dropna()
        if not (stored == value).all():
            raise ValueError(
                f"{table}.{column} holds NaN and values other than {value}: "
                "dropping it would lose real links"
            )
        dropped.append({**record, "other_value": value})
        frames[table] = frame.drop(columns=column)
    person = frames["person"]
    roles = (
        {
            str(k): int(v)
            for k, v in person["tax_unit_role_input"].value_counts().items()
        }
        if "tax_unit_role_input" in person.columns
        else None
    )
    record = {"dropped_columns": dropped, "kept_columns": kept, "tax_unit_roles": roles}
    return USSingleYearDataset(**frames, time_period=time_period), record
