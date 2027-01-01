"""Validate the provider response and publish only a verified partition."""

from contextlib import ExitStack

from finance_mcp.core.files import lock_directory

from .schedule import publication_retry


def _redundant_rows(repeated, keys):
    """Drop a sparse row only when one actual row contains every known value."""
    import pandas as pd

    for _, group in repeated.groupby(keys, dropna=False, observed=True, sort=False):
        known = {
            row[0]: {(i, v) for i, v in enumerate(row[1:]) if not pd.isna(v)}
            for row in group.itertuples(index=True, name=None)
        }
        for index, values in known.items():
            if any(values < other for other in known.values()):
                yield index


def validate(frame, spec, *, details=None):
    """Resolve unambiguous offline duplicates and flag all remaining key conflicts."""
    keys = list(spec.sort_fields) if spec else []
    if not keys:
        # General calls have no declared business key.
        unique = frame.drop_duplicates()
        if details is not None and len(unique) != len(frame):
            details["duplicates_removed"] = len(frame) - len(unique)
        return unique.reset_index(drop=True)

    frame = frame.sort_values(keys, kind="stable").reset_index(drop=True)
    if not frame.duplicated(keys).any():
        return frame
    if spec.mode in {"mins", "realtime"}:
        raise ValueError(f"Duplicate records in {spec.name}")

    count = len(frame)
    frame = frame.drop_duplicates()
    repeated = frame.loc[frame.duplicated(keys, keep=False)]
    if not repeated.empty:
        frame = frame.drop(index=list(_redundant_rows(repeated, keys)))
    if details is not None:
        details["duplicates_removed"] = count - len(frame)

    conflicts = frame.loc[frame.duplicated(keys, keep=False), keys].drop_duplicates()
    if not conflicts.empty:
        if details is None:
            raise ValueError(f"Unreported conflicts in {spec.name}")
        codes = sorted(set(conflicts["ts_code"].dropna().astype(str))) if "ts_code" in keys else []
        details.update(status="conflicted", conflict_keys=len(conflicts), conflict_codes=codes[:20])
        # Upstream tie order may change between polls. Avoid spurious revisions.
        frame = frame.sort_values(keys + [col for col in frame if col not in keys], kind="stable")
    return frame.reset_index(drop=True)


def check_response(data, spec, query, date, day):
    if spec and spec.index_param and not data[spec.index_param].eq(query[spec.index_param]).to_numpy().all():
        raise ValueError("Unexpected index code")
    if (
        spec
        and spec.mode == "financial"
        and "ts_code" in query
        and not data.ts_code.eq(query["ts_code"]).all()
    ):
        raise ValueError("Unexpected financial code")
    if spec and spec.mode == "mins":
        data["freq"] = query["freq"]
    if date in data and not data[date].astype(str).eq(day).to_numpy().all():
        raise ValueError("Provider returned a different date")


def previously_published(store, name, part, column, empty):
    import pandas as pd

    if not store.info(name, part):
        return False
    old = pd.read_parquet(store.file(name, part), columns=[column])
    return bool(set(empty).intersection(old[column]))


def publication_check(store, name, day, frame, window, now):
    """Keep a late or partial response out of the archive until a scheduled recheck."""
    if name == "margin_detail" and frame.empty and window:
        retry = publication_retry(store, name, window, day, now)
        if retry:
            return {"status": "pending", "reason": "awaiting_publication", "retry_at": retry.isoformat()}
    if name != "etf_share_size" and (not window or name not in {"adj_factor", "us_daily"}):
        return None
    reason = "awaiting_publication"
    details = {}
    if not frame.empty:
        if name == "etf_share_size":
            counts = frame.exchange.value_counts()
            markets = {k: int(counts.get(k, 0)) for k in ("SSE", "SZSE")}
            if (
                all(markets.values())
                and sum(markets.values()) == len(frame)
                and not frame.ts_code.isna().any()
                and not frame.ts_code.duplicated().any()
            ):
                return None
            reason, details = "incomplete_etf_shares", {"exchange_rows": markets}
        elif name == "adj_factor" and window == "open":
            # The limit table includes non-stock instruments. Check only
            # previously seen factors and actual premarket securities.
            expected = set()
            for source in ("adj_factor", "stk_premarket"):
                if store.info(source, day):
                    table = store.snapshot([source], day, day).table(source, day, columns=["ts_code"])
                    expected.update(table["ts_code"])
            missing = sorted(expected - set(frame.ts_code))
            if not missing and not frame.ts_code.duplicated().any() and not frame.ts_code.isna().any():
                return None
            reason, details = "incomplete_factors", {"missing": missing}
        else:
            return None
    elif store.info(name, day):
        return {"error": f"Empty previously published dataset {name}"}

    retry = publication_retry(store, name, window, day, now)
    if retry:
        return dict(details, status="pending", reason=reason, retry_at=retry.isoformat())
    return dict(details, error=f"Missing required publication {name}: {reason}")


def publish(
    store, name, day, result, frame, *, full, window, now, details, checkpoint, references, create_only=False
):
    if full:
        wait = publication_check(store, name, day, frame, window, now)
        if wait:
            return result | wait
    if name == "margin_detail" and full:
        counts = frame.ts_code.str[-2:].value_counts()
        markets = {market: int(counts.get(market, 0)) for market in ("SH", "SZ", "BJ")}
        if (
            not all(markets.values())
            or sum(markets.values()) != len(frame)
            or frame.ts_code.duplicated().any()
        ):
            pending = dict(
                result, status="pending", exchange_rows=markets, rows=len(frame), reason="incomplete_margin"
            )
            retry = publication_retry(store, name, window, day, now)
            if retry:
                pending["retry_at"] = retry.isoformat()
            return pending
        details["exchange_rows"] = markets
    # Keep the exact roster and volume references current until the minute file is visible.
    with ExitStack() as locks:
        for (source, session), revision in sorted(references.items()):
            locks.enter_context(lock_directory(store.state(source, session)))
            if (store.info(source, session) or {}).get("revision") != revision:
                raise ValueError(f"Changed {source} reference on {session}")
        info = store.publish(
            result["dataset"],
            result["day"],
            frame,
            started=now.isoformat(),
            full_refresh=full,
            create_only=create_only,
            expected_revision=details.get("repair", {}).get("previous_revision"),
            **details,
        )
    # The partition claim covers every generation of this frequency's partials.
    if checkpoint:
        for path in checkpoint.glob("*.parquet"):
            path.unlink(missing_ok=True)
    return result | info
