from datetime import UTC, datetime, timedelta, timezone
from hashlib import sha256
from itertools import pairwise

import pytest

from finance_mcp.data import ResourceKey, content_revision, iter_windows, unseen

END = datetime(2026, 1, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def test_partial_window():
    start = datetime(2026, 1, 1, 8, tzinfo=timezone(timedelta(hours=8)))
    end = datetime(2026, 1, 1, 5, tzinfo=UTC)
    points = [end - timedelta(hours=n) for n in (5, 3, 1, 0)]
    assert list(iter_windows(start, end, timedelta(hours=2))) == list(pairwise(points))


def test_lookback():
    windows = list(iter_windows(END - 60 * DAY, END, DAY))
    assert len(windows) == 60
    assert windows[-1][1] == END
    assert all(a[1] == b[0] for a, b in pairwise(windows))


def test_equal_and_large():
    end = datetime.max.replace(tzinfo=UTC)
    assert list(iter_windows(end, end, timedelta.max)) == []
    start = end - timedelta(seconds=1)
    assert list(iter_windows(start, end, timedelta.max)) == [(start, end)]


@pytest.mark.parametrize(
    ("start", "end", "step", "message"),
    [
        (END, END, -DAY, "step must be positive"),
        (END, END, timedelta(), "step must be positive"),
        (END, END - DAY, DAY, "end precedes start"),
        (END.replace(tzinfo=None), END, DAY, "timezone-aware"),
        (END, END.replace(tzinfo=None), DAY, "timezone-aware"),
    ],
)
def test_invalid_window(start, end, step, message):
    with pytest.raises(ValueError, match=message):
        list(iter_windows(start, end, step))


def test_unseen():
    first = ResourceKey("a", "7", "1")
    revised = ResourceKey("a", "7", "2")
    other = ResourceKey("b", "7", "1")
    known = {first}
    assert list(unseen(iter([first, revised, other, revised]), known=known)) == [revised, other]
    assert known == {first}


def test_digest():
    assert content_revision("news 📰") == sha256("news 📰".encode()).hexdigest()
    assert content_revision(b"abc") == content_revision("abc")
    expected = sha256('["news 📰","a/b","2"]'.encode()).hexdigest()
    assert ResourceKey("news 📰", "a/b", "2").digest() == expected
    assert ResourceKey("a:b", "c", "1").digest() != ResourceKey("a", "b:c", "1").digest()


@pytest.mark.parametrize(
    ("connector", "source_id", "revision"), [("", "7", "1"), ("a", " ", "2"), ("a", "1", None)]
)
def test_invalid_key(connector, source_id, revision):
    with pytest.raises(ValueError, match="non-empty string"):
        ResourceKey(connector, source_id, revision)


@pytest.mark.parametrize("content", [1, None])
def test_invalid_content(content):
    with pytest.raises(TypeError, match="content must be str or bytes"):
        content_revision(content)
