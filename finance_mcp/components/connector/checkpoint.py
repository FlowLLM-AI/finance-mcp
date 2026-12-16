"""Coverage is the union of committed half-open windows."""


def coalesce(windows):
    merged = []
    for start, end in sorted(windows):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def gaps(window, covered):
    current, stop = window
    result = []
    for a, b in coalesce(covered):
        if a >= stop:
            break
        if current < a:
            result.append((current, a))
        current = max(current, b)
    if current < stop:
        result.append((current, stop))
    return result


def clipped(window, covered):
    a, b = window
    return coalesce([(max(a, start), min(b, end)) for start, end in covered])


def advance(state, covered, window, token, *, target=None, following=None):
    union = coalesce([*state.covered, *covered])
    anchor = state.anchor or window[0]
    for start, end in union:
        if start <= anchor <= end:
            anchor = end
    return state.model_copy(
        update={
            "anchor": anchor,
            "covered": union,
            "page_token": token,
            "window": window if token else None,
            "target": target if following else None,
            "next_start": following[0] if following else None,
        }
    )
