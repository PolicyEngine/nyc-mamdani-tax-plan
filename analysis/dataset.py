"""Load a local cut of a certified dataset for policyengine-us.

The certified files predate some inputs that policyengine-us now defines. The
local-area file stores the person-level parent links (``parent_1_id``,
``parent_2_id``) as 0, which policyengine-us reads as "unknown", for most people
and leaves them empty (NaN) for the rest, and policyengine-core refuses NaN
inputs. Neither column names any parent, so the loader drops both and every
person gets the model's default, 0: the same as under policyengine-us 2.2.2,
which does not define them. It refuses a column that holds any other value, and
each run records what it dropped.
"""

import pandas as pd
from policyengine_us.data.dataset_schema import USSingleYearDataset

TABLES = ["person", "household", "tax_unit", "spm_unit", "family", "marital_unit"]
# Columns the loader may drop, each with the only value it may hold besides NaN.
DROPPABLE = {("person", "parent_1_id"): 0.0, ("person", "parent_2_id"): 0.0}


def load(path: str) -> tuple[USSingleYearDataset, list[dict]]:
    """Return the dataset at ``path`` and a record of each column dropped."""
    with pd.HDFStore(path, mode="r") as store:
        frames = {
            name: store[f"/{name}"] if f"/{name}" in store else pd.DataFrame()
            for name in TABLES
        }
        time_period = int(store["/_time_period"].iloc[0])
    dropped = []
    for (table, column), value in DROPPABLE.items():
        frame = frames[table]
        if column not in frame.columns:
            continue
        stored = frame[column].dropna()
        if not (stored == value).all():
            raise ValueError(f"{table}.{column} holds values other than {value} or NaN")
        dropped.append(
            {
                "column": f"{table}.{column}",
                "rows": len(frame),
                "nan": int(frame[column].isna().sum()),
                "other_value": value,
            }
        )
        frames[table] = frame.drop(columns=column)
    return USSingleYearDataset(**frames, time_period=time_period), dropped
