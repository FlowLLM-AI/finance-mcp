"""Validate full refreshes and compare successive revisions by provider key."""

import json
from math import isfinite
from numbers import Real

from ..api import ApiSpec

REPAIR_FIELDS = frozenset(
    {"origin", "previous_revision", "repair_commit", "repaired_codes", "reconciliation", "interval_repair"}
)


def validate_values(frame, spec: ApiSpec):
    """Allow isolated gaps, but never accept a whole column of unusable values."""
    for field in spec.value_fields:
        if field not in frame:
            raise ValueError(f"Missing {field} in {spec.name}")
        if not any(isinstance(v, Real) and not isinstance(v, bool) and isfinite(v) for v in frame[field]):
            raise ValueError(f"No finite {field} values in {spec.name}")


def review_revision(path, frame, spec, day, previous, revision, details, *, full_refresh):
    """Validate the candidate and decide whether its predecessor needs a repair archive."""
    import pandas as pd

    old = previous.get("revision")
    evidence = {key: previous[key] for key in REPAIR_FIELDS.intersection(previous)}
    if full_refresh and spec:
        if old and old != revision and spec.preserve_keys:
            verify_replacement(path, frame, spec, details)
        if spec.value_fields:
            validate_values(frame, spec)
        # A different Parquet encoder can reproduce the same repaired table.
        if (
            evidence
            and old != revision
            and pd.read_parquet(path).reset_index(drop=True).equals(frame.reset_index(drop=True))
        ):
            revision = old

    if revision == old:
        incoming = {key: details[key] for key in REPAIR_FIELDS.intersection(details)}
        if not incoming:
            details.update(evidence)
        if "refresh" in previous:
            details.setdefault("refresh", previous["refresh"])
        return old, bool(evidence and incoming and incoming != evidence)

    if old and spec and (review := spec.review_for(day)):
        refresh = compare_quotes(path, frame, list(spec.sort_fields), old)
        if full_refresh and review == "prices" and refresh["removed_keys"] > refresh["added_keys"]:
            raise ValueError(f"Fewer previously published quote keys in {spec.name}")
        details["refresh"] = refresh
    return revision, bool(evidence)


def verify_replacement(path, frame, spec: ApiSpec, details):
    """Check the previous partition's own identities, independent of other feeds."""
    import pandas as pd
    import pyarrow.parquet as pq

    missing_columns = set(pq.read_schema(path).names).difference(frame.columns)
    if missing_columns:
        raise ValueError(f"Missing previously published columns in {spec.name}: {sorted(missing_columns)}")
    keys = list(spec.preserve_keys)
    old = pd.read_parquet(path, columns=keys)
    if len(keys) == 1:
        # Minute timestamps are already checked by the batch grid validator.
        aliases = details.get("aliases", {}) | details.get("historical_share_classes", {})
        codes = set(old[keys[0]].dropna())
        lost = {aliases.get(code, code) for code in codes}.difference(frame[keys[0]])
        if lost:
            raise ValueError(
                f"Missing {len(lost)} previously published codes in {spec.name}: {sorted(lost)[:5]}"
            )
        return

    def identities(rows):
        values = rows[keys]
        # Separate listings can share a ticker and even an unknown listing date.
        # A name change or a newly recorded delisting must not count as a loss.
        if spec.mode == "static":
            values = values.assign(occurrence=values.groupby(keys, dropna=False).cumcount())
        return pd.MultiIndex.from_frame(values)

    missing = identities(old).difference(identities(frame), sort=False)
    if len(missing):
        raise ValueError(
            f"Missing {len(missing)} previously published {spec.mode} keys in {spec.name}: {list(missing[:3])}"
        )


def compare_quotes(path, frame, keys, revision):
    """Compare only unique pairs. A removed conflict is not a resolved conflict."""
    import pandas as pd

    before = pd.read_parquet(path).set_index(keys)
    after = frame.set_index(keys)
    old = before.index.unique()
    new = after.index.unique()
    old_conflicts = before.index[before.index.duplicated()].unique()
    new_conflicts = after.index[after.index.duplicated()].unique()
    summary: dict = {"previous_revision": revision}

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
