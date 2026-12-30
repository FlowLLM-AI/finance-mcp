"""Validate full refreshes and compare successive revisions by provider key."""

import json
from math import isfinite
from numbers import Real

from finance_mcp.plugins.finance.resources.tushare.api import ApiSpec

from .us import directory_changes, fiscal_revision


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
    repair = previous.get("repair")
    if "repair" in details and (not isinstance(details["repair"], dict) or not details["repair"]):
        raise ValueError("Expected a nonempty repair record")
    if full_refresh and spec:
        if spec.value_fields:
            validate_values(frame, spec)
        # A different Parquet encoder can reproduce the same repaired table.
        if (
            repair
            and old != revision
            and pd.read_parquet(path).reset_index(drop=True).equals(frame.reset_index(drop=True))
        ):
            revision = old

    if revision == old:
        for key in ("origin", "repair", "refresh", "fiscal_year_revision"):
            if key in previous:
                details.setdefault(key, previous[key])
        return old, bool(repair and details["repair"] != repair)

    if old and spec and (review := spec.review_for(day)):
        refresh = compare_quotes(path, frame, list(spec.sort_fields), old)
        if full_refresh and review == "prices" and refresh["removed_keys"] > refresh["added_keys"]:
            raise ValueError(f"Fewer previously published quote keys in {spec.name}")
        details["refresh"] = refresh
    return revision, bool(
        repair or details.get("fiscal_year_revision") or previous.get("fiscal_year_revision")
    )


def reconcile_replacement(path, frame, spec: ApiSpec, details, *, store, previous, as_of):
    """Preserve the previous identities and require evidence for provider revisions."""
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
        return frame

    def identities(rows):
        values = rows[keys]
        # Separate listings can share a ticker and even an unknown listing date.
        # A name change or a newly recorded delisting must not count as a loss.
        if spec.mode == "static":
            values = values.assign(occurrence=values.groupby(keys, dropna=False).cumcount())
        return pd.MultiIndex.from_frame(values)

    prior = identities(old)
    missing = prior.difference(identities(frame), sort=False)
    if not len(missing):
        return frame

    # The provider can withdraw undated symbols and revise announcement dates.
    # Keep whole original rows, never invent a delisting or splice two filings.
    held = pd.read_parquet(path).loc[prior.isin(missing)]
    if spec.name == "us_basic":
        # A ticker returning with a new listing date could be a correction or
        # a new issuer. Neither case justifies inventing a second listing.
        retired = pd.to_datetime(held.delist_date, format="%Y%m%d", errors="coerce").notna()
        changes = directory_changes(store, old, held, frame, previous, as_of)
        if changes:
            details["symbol_changes"] = changes
        allowed = (
            len(missing) < len(prior)
            and not held.ts_code.isin(frame.ts_code).any()
            and (held.list_date.isna() | retired | held.ts_code.isin([c["from"] for c in changes])).all()
        )
    elif spec.name == "us_fina_indicator":
        if (
            not details.get("status")
            and len(held) == len(old)
            and (revision := fiscal_revision(held, frame, previous, cutoff=details.get("cutoff", as_of)))
        ):
            details["fiscal_year_revision"] = revision
            return frame
        # Matching nulls are not evidence of an amendment. Require complete
        # report identities and real notice dates on both sides.
        report = [k for k in keys if k != "notice_date"]

        def confirmed(rows):
            complete = rows[keys].notna().all(axis=1)
            dated = pd.to_datetime(
                rows.notice_date.astype("string"), format="%Y%m%d", errors="coerce"
            ).notna()
            return pd.MultiIndex.from_frame(rows.loc[complete & dated, report])

        originals = confirmed(held)
        allowed = len(originals) == len(held) and originals.isin(confirmed(frame)).all()
    else:
        allowed = False
    if not allowed or details.get("status") or held.duplicated(keys).any() or held.ts_code.isna().any():
        raise ValueError(
            f"Missing {len(missing)} previously published {spec.mode} keys in {spec.name}: {list(missing[:3])}"
        )

    details["retained_keys"] = json.loads(held[keys].to_json(orient="records"))
    combined = pd.concat([frame, held], ignore_index=True)
    return combined.sort_values(list(spec.sort_fields), kind="stable", ignore_index=True)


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
