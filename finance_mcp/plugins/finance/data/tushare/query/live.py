"""Read scheduled minutes and their repairs without rewriting the feed."""

from finance_mcp.core.files import read


def live_view(store, api, day, slots, *, traded=False, audit=None):
    """Prefer the feed over repairs. A repair file can cover many earlier slots."""
    import polars as pl

    codes = read(store.state(api, day) / "universe.json")
    if not codes:
        return None, None

    review = read(store.state(api, day) / "listing-review.json", {})
    frames = []
    columns = ["ts_code", "slot", "vol"] if traded else None

    def load(name, info, slot=None):
        with store.pinned_path(name, day, info["revision"]) as path:
            frame = pl.read_parquet(path, columns=columns)
        if audit is None:
            return frame
        audit["revisions"][name] = info["revision"]
        if (
            info.get("status")
            or frame.height != info["rows"]
            or frame.select("ts_code", "slot").is_duplicated().any()
        ):
            raise ValueError(f"Unexpected live rows in {name}")
        if frame["slot"].null_count() or (slot and not frame["slot"].eq(slot).all()):
            raise ValueError(f"Unexpected slot in {name}")
        if frame["ts_code"].null_count() or not set(frame["ts_code"]).issubset(allowed):
            raise ValueError(f"Unexpected live symbols in {name}")
        dtype = str(frame.schema["amount"])
        audit["amount_types"].setdefault(dtype, []).append(name)
        if frame.schema["amount"] != pl.Float64:
            raise ValueError(f"Unexpected minute amount type in {name}")
        return frame

    allowed = set(codes)
    for slot in slots:
        name = f"{api}_{slot}"
        info = store.info(name, day)
        if info:
            frames.append(load(name, info, slot))

    if audit is not None:
        audit["raw_rows"] = sum(frame.height for frame in frames)
        audit["raw_missing_slots"] = [s for s in slots if f"{api}_{s}" not in audit["revisions"]]

    folder = store.metadata(f"{api}_daily_1505", day).parent
    for path in sorted(folder.glob("[0-9][0-9][0-9][0-9].json")):
        if path.stem <= slots[0]:
            continue
        name = f"{api}_daily_{path.stem}"
        info = store.info(name, day)
        if info:
            repairs = load(name, info).filter(pl.col("slot").is_in(slots))
            if not repairs.is_empty():
                frames.append(repairs)
    if not frames:
        return None, None

    bars = pl.concat(frames, how="diagonal_relaxed").unique(["ts_code", "slot"], keep="first")
    bars = bars.filter(pl.col("ts_code").is_in(codes))
    counts = bars.group_by("ts_code").len()
    complete_codes = counts.filter(pl.col("len") == len(slots))["ts_code"]
    expected = len(codes) * len(slots)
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
        **{key: review[key] for key in ("listed_over_unlisted", "listing_conflicts") if key in review},
        "expected": expected,
        "received": bars.height,
        "coverage": bars.height / expected,
        "missing": sorted(set(codes) - set(complete_codes)),
    }, rows.sort("ts_code")
