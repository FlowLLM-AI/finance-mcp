"""Exercise the standalone relay entirely in memory."""

import importlib
import json
from pathlib import Path

import httpx
import pytest

URL = "https://provider.invalid/tushare"
REQUEST = {"api_name": "daily", "token": "test-only", "params": {"trade_date": "20261218"}}


@pytest.fixture
def proxy(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("tushare_proxy")


@pytest.mark.parametrize(("url", "token"), [("", "test-only"), ("file:///tmp", "test-only"), (URL, "")])
def test_requires_http_endpoint_and_token(proxy, url, token):
    with pytest.raises(ValueError, match="TUSHARE_BASE_URL"):
        proxy.create_app(url, token)


@pytest.fixture
async def relay(proxy):
    def provider(request):
        assert request.method == "POST"
        assert str(request.url) == URL
        assert json.loads(request.content) == REQUEST
        response = replies.pop()
        if isinstance(response, Exception):
            raise response
        return response

    replies = []
    app = proxy.create_app(URL, REQUEST["token"])
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(provider)) as upstream,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://relay") as client,
    ):
        app.state.client = upstream
        yield client, replies
        assert not replies


async def test_reject_before_forwarding(proxy, relay):
    client, _ = relay
    assert (await client.get("/tushare")).status_code == 405
    assert (await client.post("/tushare", content=b"{")).status_code == 400
    assert (await client.post("/tushare", content=b"x" * (proxy.MAX_BODY + 1))).status_code == 413
    assert (await client.post("/tushare", json={"token": "test-only"})).status_code == 400
    for payload in ([], {}, REQUEST | {"token": "wrong"}):
        assert (await client.post("/tushare", json=payload)).status_code == 401


async def test_forward_provider_json_and_status(relay):
    client, replies = relay
    replies.append(
        httpx.Response(
            429, content=b'{"code":429}', headers={"Content-Type": "Application/JSON; charset=utf-8"}
        )
    )
    result = await client.post("/tushare", json=REQUEST)
    assert result.status_code == 429
    assert result.json() == {"code": 429}


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        (httpx.Response(302, json={"redirect": "private"}), 502),
        (httpx.Response(200, text="private"), 502),
        (httpx.Response(200, text="private", headers={"content-type": "application/jsonp"}), 502),
        (httpx.ReadTimeout("private"), 504),
        (httpx.ConnectError("private"), 502),
    ],
)
async def test_do_not_disclose_upstream_errors(relay, outcome, expected):
    client, replies = relay
    replies.append(outcome)
    result = await client.post("/tushare", json=REQUEST)
    assert result.status_code == expected
    assert not result.content
