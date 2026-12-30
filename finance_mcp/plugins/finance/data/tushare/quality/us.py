"""Evidence for US directory withdrawals and consistent fiscal label revisions."""

from math import isfinite


def _quote_evidence(store, old, new, as_of):
    """Require a joint quote or a handoff between consecutive US sessions."""
    import pandas as pd

    if not store.info("us_tradecal"):
        return None
    calendar = store.snapshot(["us_tradecal"]).table("us_tradecal")
    sessions = sorted(
        str(day)
        for day, opened in calendar.select("cal_date", "is_open").iter_rows()
        if str(opened) == "1" and str(day) <= as_of
    )
    fields = ["open", "high", "low", "close", "pre_close", "vol", "amount"]
    following = None
    for day in reversed(sessions[-7:]):
        info = store.info("us_daily", day)
        if not info:
            following = None
            continue
        with store.pinned_path("us_daily", day, info["revision"]) as path:
            quotes = pd.read_parquet(path, filters=[("ts_code", "in", [old, new])])
        if (
            quotes.ts_code.duplicated().any()
            or not set(fields).issubset(quotes)
            or not quotes.trade_date.eq(day).all()
        ):
            return None
        quotes = quotes.set_index("ts_code")[fields]
        if not all(pd.notna(x) and isfinite(x) and x > 0 for x in quotes.to_numpy().flat):
            return None
        if old in quotes.index and new in quotes.index:
            if quotes.loc[old].equals(quotes.loc[new]):
                return {"evidence": "same_quote", "daily": {day: info["revision"]}}
            return None
        if following and old in quotes.index:
            next_day, revision, price = following
            if quotes.at[old, "close"] == price:
                return {"evidence": "previous_close", "daily": {day: info["revision"], next_day: revision}}
            return None
        following = (day, info["revision"], quotes.at[new, "pre_close"]) if new in quotes.index else None
    return None


def directory_changes(store, old, held, fresh, previous, as_of):
    """Return candidates for review only. Never rewrite a symbol or infer a delisting."""
    import pandas as pd

    if "classify" not in held or "name" not in held:
        return []
    prior = {item["from"]: item for item in previous.get("symbol_changes", [])}
    incoming = fresh[~fresh.ts_code.isin(old.ts_code) | fresh.ts_code.isin([p["to"] for p in prior.values()])]
    incoming = incoming[~incoming.ts_code.duplicated(keep=False) & incoming.delist_date.isna()]
    changes = []
    existing = set(old.ts_code)
    for row in held[held.delist_date.isna()].itertuples():
        if (old.ts_code == row.ts_code).sum() != 1 or not isinstance(row.classify, str) or not row.classify:
            continue
        candidates = incoming[incoming.classify == row.classify]
        if pd.isna(row.list_date):
            candidates = candidates[candidates.list_date.isna() & candidates.name.eq(row.name)]
        elif pd.notna(pd.to_datetime(row.list_date, format="%Y%m%d", errors="coerce")):
            candidates = candidates[candidates.list_date.eq(row.list_date)]
        else:
            continue
        if len(candidates) != 1:
            continue
        target = candidates.iloc[0]
        if not all(isinstance(s, str) and s.strip() for s in (target.ts_code, target["name"], row.name)):
            continue
        match = {"from": row.ts_code, "to": target.ts_code, "name": target["name"], "classify": row.classify}
        if target.ts_code in existing:
            # An accepted candidate is now present in both directory versions.
            saved = prior.get(row.ts_code)
            if saved and match.items() <= saved.items():
                changes.append(saved)
        elif row.name == target["name"]:
            changes.append(dict(match, evidence="same_name"))
        elif evidence := _quote_evidence(store, row.ts_code, target.ts_code, as_of):
            changes.append(match | evidence)
    targets = [item["to"] for item in changes]
    return sorted((item for item in changes if targets.count(item["to"]) == 1), key=lambda item: item["from"])


def fiscal_revision(old, fresh, previous):
    """Only a uniform one-year shift over an entire reporting history is a relabeling."""
    import pandas as pd

    if len(old) < 4 or previous.get("status") or previous.get("retained_keys"):
        return None
    identity = ["ts_code", "end_date", "date_type", "notice_date"]
    for rows in (old, fresh):
        if (
            rows.ts_code.nunique() != 1
            or rows[identity].isna().any().any()
            or rows.end_date.duplicated().any()
            or not rows.date_type.astype(str).str.strip().ne("").all()
            or not rows.report_type.astype(str).str.fullmatch(r"[0-9]{4}/(FY|Q1|Q6|Q9)").all()
            or any(
                pd.to_datetime(rows[c], format="%Y%m%d", errors="coerce").isna().any()
                for c in ("end_date", "notice_date")
            )
        ):
            return None
    # New periods can extend the history, but cannot replace a missing period.
    labels = old.merge(fresh, on=identity, suffixes=("_old", "_new"))
    if (
        len(labels) != len(old)
        or (fresh.loc[~fresh.end_date.isin(old.end_date), "end_date"] <= old.end_date.max()).any()
    ):
        return None
    before, after = labels.report_type_old.str, labels.report_type_new.str
    if set(before[5:]) != {"FY", "Q1", "Q6", "Q9"} or not before[5:].eq(after[5:]).all():
        return None
    shift = after[:4].astype(int) - before[:4].astype(int)
    if shift.nunique() != 1 or abs(shift.iloc[0]) != 1:
        return None
    return {"previous_revision": previous["revision"], "periods": len(old), "shift": int(shift.iloc[0])}
