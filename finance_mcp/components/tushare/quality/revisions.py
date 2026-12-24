"""Compare successive quote revisions by provider key, independent of row order."""

import json


def compare_quotes(path, frame, keys, revision):
    """Compare only unique pairs. A removed conflict is not a resolved conflict."""
    import pandas as pd

    before = pd.read_parquet(path).set_index(keys)
    after = frame.set_index(keys)
    old = before.index.unique()
    new = after.index.unique()
    old_conflicts = before.index[before.index.duplicated()].unique()
    new_conflicts = after.index[after.index.duplicated()].unique()
    summary = {"previous_revision": revision}

    def record(label, index):
        summary[label] = len(index)
        if len(index):
            summary[label + "_sample"] = json.loads(
                index[:20].to_frame(index=False).to_json(orient="records")
            )

    record("added_keys", new.difference(old, sort=False))
    record("removed_keys", old.difference(new, sort=False))
    record("new_conflicts", new_conflicts.difference(old_conflicts, sort=False))
    record("resolved_conflicts", old_conflicts.intersection(new).difference(new_conflicts, sort=False))

    # Never choose a CRIS row for a field comparison, even if the two rows
    # appear complementary. Compare NXGLW volume and amount independently.
    shared = old.intersection(new).difference(old_conflicts.union(new_conflicts), sort=False)
    left = before.loc[~before.index.duplicated(keep=False)].reindex(shared)
    right = after.loc[~after.index.duplicated(keep=False)].reindex(shared)
    columns = left.columns.union(right.columns, sort=False)
    left, right = left.reindex(columns=columns), right.reindex(columns=columns)
    changes = ~(left.eq(right).fillna(False) | (left.isna() & right.isna()))
    record("revised_keys", shared[changes.any(axis=1)])
    summary["changed_fields"] = {k: int(n) for k, n in changes.sum().items() if n}
    return summary
