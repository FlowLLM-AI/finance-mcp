"""Schedule missing fund symbols when the provider expands its fund directory."""

from finance_mcp.core.files import atomic, read

from ..data.store import source
from ..quality.roster import fund_gaps


def queue_fund_gaps(store, end):
    """Advance the scan checkpoint only after every affected batch has a durable retry."""
    with store.claim("etf_basic", "minute-roster"):
        roster = store.snapshot(["etf_basic"])
        codes = set(roster.table("etf_basic", columns=["ts_code"])["ts_code"])
        state = store.state("etf_basic", "static") / "minute-roster.json"
        known = set(read(state, []))
        added = codes - known
        if not added:
            return []
        queued = []
        errors = []
        for gap in fund_gaps(store, codes, added=added if known else None, end=end):
            day = gap["day"]
            if "error" in gap:
                errors.append(gap)
                continue
            targets = {}
            for dataset in gap["missing"]:
                targets.setdefault(source(dataset), set()).add(dataset.rsplit("_", 1)[1])
            for name, frequencies in targets.items():
                with store.claim(name, day):
                    marker = store.checked(".pending", day, name)
                    pending = read(marker)
                    # A scheduled full refresh already covers both frequencies.
                    # Preserve its scope even if a roster expansion overlaps it.
                    if pending is not None:
                        if "missing_only" not in pending:
                            continue
                        frequencies.update(pending["missing_only"])
                    atomic(marker, {"missing_only": sorted(frequencies)})
                    if pending is None:
                        queued.append((name, day))
        if errors:
            raise ValueError(f"Unverified fund sessions: {len(errors)}, first: {errors[0]}")
        if (store.info("etf_basic") or {}).get("revision") != roster.partitions["etf_basic"]["static"]:
            raise ValueError("Changed fund roster during scan")
        atomic(state, sorted(codes))
        return queued
