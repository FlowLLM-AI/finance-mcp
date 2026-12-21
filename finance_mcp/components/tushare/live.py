"""Read scheduled minutes and their repairs without rewriting the feed."""

from ...utils.files import read


def live_view(store, api, day, slots, *, traded=False):
    """Prefer the feed over repairs. A repair file can cover many earlier slots."""
    import polars as pl

    codes = read(store.state(api, day) / "universe.json")
    frames = []
    columns = ["ts_code", "slot", "vol"] if traded else None
    for slot in slots:
        name = f"{api}_{slot}"
        info = store.info(name, day)
        if info:
            with store.pinned_path(name, day, info["revision"]) as path:
                frame = pl.read_parquet(path, columns=columns)
            frames.append(frame)
            if codes is None and "missing" in info:
                # Older sessions predate the frozen daily roster.
                codes = frame["ts_code"].to_list() + info["missing"]

    folder = store.file(f"{api}_daily_1505", day).parent
    for path in sorted(folder.glob("[0-9][0-9][0-9][0-9].parquet")):
        if path.stem <= slots[0]:
            continue
        name = f"{api}_daily_{path.stem}"
        info = store.info(name, day)
        if info:
            with store.pinned_path(name, day, info["revision"]) as pinned:
                repairs = pl.read_parquet(pinned, columns=columns).filter(pl.col("slot").is_in(slots))
            if not repairs.is_empty():
                frames.append(repairs)
    if not frames:
        return None, None

    bars = pl.concat(frames, how="diagonal_relaxed").unique(["ts_code", "slot"], keep="first")
    if codes:
        bars = bars.filter(pl.col("ts_code").is_in(codes))
    counts = bars.group_by("ts_code").len()
    complete_codes = counts.filter(pl.col("len") == len(slots))["ts_code"]
    expected = len(codes) * len(slots) if codes else None
    rows = bars
    if traded:
        rows = (
            bars.filter(pl.col("vol") > 0).group_by("ts_code").agg(pl.col("slot").min().alias("first_slot"))
        )
    return {
        "dataset": f"{api}_{slots[-1]}",
        "day": day,
        "view": "traded" if traded else "combined",
        "rows": rows.height,
        "expected": expected,
        "received": bars.height,
        "coverage": bars.height / expected if expected else None,
        "missing": sorted(set(codes) - set(complete_codes)) if codes else None,
    }, rows.sort("ts_code")
