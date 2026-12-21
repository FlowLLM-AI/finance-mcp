"""Read-only projections of published offline partitions."""


def unambiguous(store, name, day, keys):
    """Omit every row of a conflicting key, even beyond the metadata sample."""
    info = store.info(name, day)
    if not info:
        return None, None
    import polars as pl

    with store.pinned_path(name, day, info["revision"]) as path:
        raw = pl.read_parquet(path)
    rows = raw.filter(~raw.select(keys).is_duplicated())
    return dict(info, view="unambiguous", rows=rows.height, excluded_rows=raw.height - rows.height), rows


AUCTIONS = {"stk_auction": "stock_basic", "etf_auction": "etf_basic"}


def classified(store, name, day):
    """The provider may move a security between auction feeds during collection."""
    import polars as pl

    names = [*AUCTIONS, *AUCTIONS.values()]
    if not all(store.info(n, day if n in AUCTIONS else "static") for n in names):
        return None, None
    snapshot = store.snapshot(names, day, day)

    def listed(dataset):
        rows = snapshot.table(dataset)
        return {
            row["ts_code"]
            for row in rows.iter_rows(named=True)
            if row["list_date"]
            and row["list_date"] <= day
            and (row["list_status"] == "L" or (row.get("delist_date") or "") > day)
        }

    stocks, funds = (listed(n) for n in AUCTIONS.values())
    expected = (stocks if name == "stk_auction" else funds) - (stocks & funds)
    quotes = pl.concat([snapshot.table(n, day) for n in AUCTIONS], how="diagonal_relaxed").unique()
    observed = set(quotes["ts_code"])
    rows = quotes.filter(pl.col("ts_code").is_in(sorted(expected)))
    # Never choose a winner when the two feeds disagree.
    conflicts = rows["ts_code"].is_duplicated()
    clean = rows.filter(~conflicts).sort("ts_code")
    return {
        "dataset": name,
        "day": day,
        "view": "classified",
        "sources": snapshot.partitions,
        "rows": clean.height,
        "expected": len(expected),
        "missing": sorted(expected - set(clean["ts_code"])),
        "conflict_codes": sorted(set(rows.filter(conflicts)["ts_code"])),
        "unclassified": sorted(observed - (stocks ^ funds)),
    }, clean
