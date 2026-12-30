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


def _notice_revision(old, current, extra, cutoff):
    """A comparative period may inherit the next year's announcement date (T38)."""
    changed = current.loc[old.notice_date.ne(current.notice_date)]
    if len(changed) != 1 or set(old.columns) != set(current.columns):
        return None
    row = changed.iloc[0]
    prior = old.loc[row.name]
    year, suffix = row.report_type.split("/")
    # The new filing must independently anchor the postponed date. A different
    # notice alone is not enough evidence to discard a historical identity.
    matches = extra.loc[extra.notice_date.eq(row.notice_date)]
    if len(matches) != 1:
        return None
    filing = matches.iloc[0]
    if (
        filing.date_type != row.date_type
        or filing.report_type != f"{int(year) + 1}/{suffix}"
        or not row.name <= prior.notice_date < filing.name <= row.notice_date <= cutoff
    ):
        return None

    # Compare the complete history, including null positions. Only labels and
    # the single confirmed notice can differ in this combined revision.
    fields = old.columns.difference(["report_type", "notice_date"])
    left, right = old[fields], current[fields]
    if not (left.eq(right).fillna(False) | (left.isna() & right.isna())).all().all():
        return None
    return {
        "end_date": row.name,
        "previous_notice_date": prior.notice_date,
        "notice_date": row.notice_date,
        "related_end_date": filing.name,
    }


def fiscal_revision(old, fresh, previous, *, cutoff):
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
                not all(isinstance(value, str) and len(value) == 8 and value.isdigit() for value in rows[c])
                or pd.to_datetime(rows[c], format="%Y%m%d", errors="coerce").isna().any()
                for c in ("end_date", "notice_date")
            )
        ):
            return None
    # Align by period before comparing labels. Later periods cannot replace
    # missing ones, even when the provider returns more rows overall.
    old = old.set_index("end_date")
    fresh = fresh.set_index("end_date")
    extra = fresh.loc[~fresh.index.isin(old.index)]
    if not old.index.isin(fresh.index).all() or (extra.index <= old.index.max()).any():
        return None
    current = fresh.loc[old.index]
    if not old.ts_code.eq(current.ts_code).all() or not old.date_type.eq(current.date_type).all():
        return None
    before, after = old.report_type.str, current.report_type.str
    if set(before[5:]) != {"FY", "Q1", "Q6", "Q9"} or not before[5:].eq(after[5:]).all():
        return None
    shift = after[:4].astype(int) - before[:4].astype(int)
    if shift.nunique() != 1 or abs(shift.iloc[0]) != 1:
        return None
    result = {"previous_revision": previous["revision"], "periods": len(old), "shift": int(shift.iloc[0])}
    if old.notice_date.ne(current.notice_date).any():
        notice = _notice_revision(old, current, extra, cutoff)
        if not notice:
            return None
        result["notice_revision"] = notice
    return result
