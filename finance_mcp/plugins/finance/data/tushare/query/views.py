"""Read-only projections of published offline partitions."""

from ..quality.listings import resolve_listings

US_TABLES = ("us_daily", "us_etf_daily", "us_daily_adj", "us_adjfactor")


def consensus(store, name, day, keys):
    """Project only values shared by every observation of the same US key."""
    import polars as pl

    info = store.info(name, day)
    if not info:
        return None, None
    with store.pinned_path(name, day, info["revision"]) as path:
        raw = pl.read_parquet(path)
    if (
        len(raw) != info["rows"]
        or "conflict_fields" in raw
        or any(key not in raw or raw[key].null_count() for key in keys)
        or not raw["trade_date"].cast(pl.String).eq(day).all()
    ):
        raise ValueError("Invalid US partition for consensus")
    fields = [field for field in raw.columns if field not in keys]
    # n_unique counts a null as a separate value. A partial observation
    # therefore cannot supply a value missing from a different observation.
    different = {k: pl.col(k).n_unique() > 1 for k in fields}
    flags = [pl.when(expr).then(pl.lit(k)) for k, expr in different.items()]
    conflicts = pl.concat_list(flags).list.drop_nulls() if flags else pl.lit([], dtype=pl.List(pl.String))
    rows = (
        raw.group_by(keys)
        .agg(
            *[pl.when(~expr).then(pl.col(k).first()).alias(k) for k, expr in different.items()],
            conflicts.alias("conflict_fields"),
        )
        .sort(keys)
    )
    return dict(
        info,
        view="consensus",
        rows=rows.height,
        raw_rows=raw.height,
        collapsed_rows=raw.height - rows.height,
        disputed_keys=(rows["conflict_fields"].list.len() > 0).sum(),
    ), rows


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
    snapshot = store.snapshot(list(AUCTIONS), day, day)
    directory = store.snapshot(list(AUCTIONS.values()), allow_conflicts=True)

    def listed(dataset):
        rows, review = resolve_listings(
            directory.table(dataset).iter_rows(named=True), day, etf=dataset == "etf_basic"
        )
        codes = {
            row["ts_code"]
            for row in rows
            if row["list_date"]
            and row["list_date"] <= day
            and (row["list_status"] == "L" or (row.get("delist_date") or "") > day)
        }
        return codes, review

    other = "etf_basic" if name == "stk_auction" else "stock_basic"
    own, review = listed(AUCTIONS[name])
    peer, peer_review = listed(other)
    # A disputed code in either directory cannot be assigned to the other feed.
    disputed = set(review["listing_conflicts"]) | set(peer_review["listing_conflicts"])
    review["listing_conflicts"] = sorted(set(review["listing_conflicts"]) | (own & disputed))
    expected = own - peer - disputed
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
        "sources": snapshot.partitions | directory.partitions,
        **review,
        "rows": clean.height,
        "expected": len(expected),
        "missing": sorted(expected - set(clean["ts_code"])),
        "conflict_codes": sorted(set(rows.filter(conflicts)["ts_code"])),
        "unclassified": sorted(observed - ((own ^ peer) - disputed)),
    }, clean
