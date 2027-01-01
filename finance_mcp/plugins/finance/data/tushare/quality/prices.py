"""Keep price diagnostics separate from the supplier's observed close."""

from datetime import datetime

PRICE_INPUTS = {"us_daily": ("us_adjfactor", "us_daily_adj"), "hk_daily": ("hk_adjfactor",)}
OHLC = ("open", "high", "low", "close")


def price_flags(frame):
    import polars as pl

    def number(field):
        if field not in frame.columns:
            return pl.lit(None, dtype=pl.Float64)
        return pl.col(field).cast(pl.Float64, strict=False)

    op, high, low, close = map(number, OHLC)
    volume = number("vol")
    complete = pl.all_horizontal([x.is_finite() for x in (op, high, low, close)]).fill_null(False)
    outside = (high < pl.max_horizontal(op, close, low)) | (low > pl.min_horizontal(op, close, high))
    # T24: a zero close can occur even when open/high/low are all missing.
    # Keep the observation so downstream returns cannot bridge a missing day.
    rules = {
        "incomplete_ohlc": ~complete,
        "outside_range": complete & outside,
        "zero_close": (close == 0) & volume.is_finite() & (volume > 0),
    }
    # Historical US files can contain a null symbol. Keep the row visible
    # without inferring a ticker (in particular, "NA" is a valid symbol).
    if frame["ts_code"].null_count() or frame["trade_date"].null_count():
        rules["missing_key"] = pl.col("ts_code").is_null() | pl.col("trade_date").is_null()
    flags = pl.concat_list([pl.when(expr).then(pl.lit(key)) for key, expr in rules.items()])
    rows = frame.with_columns(flags.list.drop_nulls().alias("quality_flags"))
    found = rows["quality_flags"]
    counts = {key: found.list.contains(key).sum() for key in rules}
    return {"flagged": (found.list.len() > 0).sum(), **counts}, rows


def _reference(store, name, day, sources, columns):
    import polars as pl

    info = store.info(name, day)
    if not info or info.get("status") not in (None, "conflicted"):
        return None
    with store.pinned_path(name, day, info["revision"]) as path:
        table = pl.read_parquet(path)
    if (
        len(table) != info["rows"]
        or not {"ts_code", "trade_date"} <= set(table.columns)
        or not table["trade_date"].cast(pl.String).eq(day).fill_null(False).all()
    ):
        raise ValueError(f"Invalid price reference {name}/{day}")
    if not set(columns) <= set(table.columns):
        return None
    sources[name] = {key: info[key] for key in ("revision", "observed_at")}
    # A ticker appearing on two exchanges cannot identify a single raw US quote.
    return table.filter(pl.col("ts_code").is_not_null() & ~pl.col("ts_code").is_duplicated()).select(
        "ts_code", *[pl.col(key).alias(value) for key, value in columns.items()]
    )


def _us_prices(rows, adjusted):
    import polars as pl

    c = pl.col
    price = c("_factor_close")
    close = c("close")
    # Half a cent is a screening threshold for two-decimal quotes, not a
    # decision that one of two independently delivered closes is correct.
    mismatch = (close > 0) & ((close - price).abs() > 0.005000001)
    eligible = pl.lit(False)
    if adjusted is not None and "vol" in rows:
        rows = rows.join(adjusted, on="ts_code", how="left", maintain_order="left")
        eligible = (
            (close == 0)
            & (price < 0.005)
            & (c("vol") > 0)
            & c("vol").is_finite()
            & (c("vol") == c("_adjusted_volume"))
            & (c("_adjusted_close") == 0)
            & (c("_factor_exchange") == c("_adjusted_exchange"))
            & (c("_factor_exchange").str.strip_chars() != "")
            & (c("_adjusted_factor") == 1)
            & (c("_factor") == 1)
        )
        if "exchange" in rows:
            eligible &= c("exchange") == c("_factor_exchange")
    return rows.with_columns(
        mismatch.fill_null(False).alias("_diff"), eligible.fill_null(False).alias("_ref")
    )


def inspect_prices(store, name, day, info, frame, allowed, as_of=None):
    """Check authorized, version-pinned local references. Preserve order and all raw fields."""
    import polars as pl

    quality, rows = price_flags(frame)
    inputs = PRICE_INPUTS.get(name)
    # Expose a stable projection even when a reference is absent, unauthorized
    # or newer than the caller's point in time.
    if name == "us_daily":
        rows = rows.with_columns(
            pl.lit(None, dtype=pl.Float64).alias("reference_close"),
            pl.lit(None, dtype=pl.String).alias("reference_observed_at"),
        )
    if name == "hk_daily":
        rows = rows.with_columns(pl.lit(False).alias("close_range_advisory"))
    if not inputs or inputs[0] not in allowed or "close" not in frame:
        return quality, rows
    sources = {name: {key: info[key] for key in ("revision", "observed_at")}}
    fields = {"close_price": "_factor_close"}
    if name == "us_daily":
        fields.update(exchange="_factor_exchange", cum_adjfactor="_factor")
    factor = _reference(store, inputs[0], day, sources, fields)
    if factor is None:
        return quality, rows
    adjusted = None
    if name == "us_daily" and inputs[1] in allowed:
        adjusted = _reference(
            store,
            inputs[1],
            day,
            sources,
            {
                "vol": "_adjusted_volume",
                "close": "_adjusted_close",
                "exchange": "_adjusted_exchange",
                "adj_factor": "_adjusted_factor",
            },
        )
    for dataset, source in sources.items():
        if (store.info(dataset, day) or {}).get("revision") != source["revision"]:
            raise ValueError(f"Changed price reference {dataset}/{day}")
    observed = max(datetime.fromisoformat(s["observed_at"]) for s in sources.values())
    if as_of and observed > as_of:
        return quality, rows
    c = pl.col
    # Ignore ambiguous source rows even on a raw coverage request.
    factor = factor.filter((c("_factor_close") > 0) & c("_factor_close").is_finite())
    raw = rows.columns
    unique = ~c("ts_code").is_duplicated()
    rows = rows.join(factor, on="ts_code", how="left", maintain_order="left")
    quality["sources"] = sources
    if name == "hk_daily":
        # Only the closing print is outside the range. An invalid open or
        # inverted range remains a regular warning, even if the close agrees.
        agreed = (
            (
                unique
                & c("quality_flags").list.contains("outside_range")
                & c("open").is_between(c("low"), c("high"))
                & (c("low") > 0)
                & (c("close") == c("_factor_close"))
            )
            if set(OHLC) <= set(raw)
            else pl.lit(False)
        )
        rows = rows.with_columns(agreed.fill_null(False).alias("close_range_advisory"))
        quality["advisory"] = rows["close_range_advisory"].sum()
        return quality, rows.select(raw)
    rows = _us_prices(rows, adjusted)
    diff = unique & c("_diff")
    eligible = unique & c("_ref")
    flags = c("quality_flags")
    rows = rows.with_columns(
        pl.when(diff)
        .then(flags.list.concat(pl.lit(["cross_table_close"])))
        .otherwise(flags)
        .alias("quality_flags"),
        pl.when(eligible).then(c("_factor_close")).alias("reference_close"),
        pl.when(eligible).then(pl.lit(observed.isoformat())).alias("reference_observed_at"),
    )
    quality.update(
        cross_table_close=rows["quality_flags"].list.contains("cross_table_close").sum(),
        references=rows["reference_close"].len() - rows["reference_close"].null_count(),
        flagged=(rows["quality_flags"].list.len() > 0).sum(),
    )
    return quality, rows.select(raw)
