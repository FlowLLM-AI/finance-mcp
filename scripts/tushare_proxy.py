"""Forward authenticated Tushare POST requests to one upstream endpoint.

Server example (run in the directory containing the deployed script):

    python3 -m pip install httpx python-dotenv starlette uvicorn
    # Create a private .env beside tushare_proxy.py with these two entries:
    # TUSHARE_BASE_URL=http://<upstream-host>:4000/tushare
    # TUSHARE_TOKEN=<upstream-token>
    chmod 600 .env
    python3 tushare_proxy.py --host 10.0.0.45 --port 4000

Replace 10.0.0.45 with the server's private address. The default bind address
is 127.0.0.1. Use HTTP only on a trusted network. Never point the server at itself.

Client example (run in the local finance-mcp root with httpx and python-dotenv):

    # The local .env points to the relay and uses the same token:
    # TUSHARE_BASE_URL=http://10.0.0.45:4000/tushare
    # TUSHARE_TOKEN=<upstream-token>
    python3 - <<'PY'
    import httpx
    from dotenv import dotenv_values

    env = dotenv_values(".env")
    response = httpx.post(env["TUSHARE_BASE_URL"], timeout=20, json={
        "api_name": "daily",
        "token": env["TUSHARE_TOKEN"],
        "params": {"ts_code": "000001.SZ", "trade_date": "20240102"},
        "fields": "ts_code,trade_date,open,close",
    })
    response.raise_for_status()
    result = response.json()
    if result["code"] != 0:
        raise RuntimeError(f"Tushare error {result['code']}")
    print(result["data"]["items"])
    PY

To run finance-mcp with the local file, prefix the command with
`dotenv -f .env run --` (requires python-dotenv[cli]).
"""

import argparse
import json
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import compare_digest

import httpx
import uvicorn
from dotenv import dotenv_values
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

MAX_BODY = 1024 * 1024


def create_app(url: str, token: str) -> Starlette:
    upstream = httpx.URL(url)
    if upstream.scheme not in {"http", "https"} or not upstream.host or not token:
        raise ValueError("Set TUSHARE_BASE_URL and TUSHARE_TOKEN in the proxy .env")

    @asynccontextmanager
    async def lifespan(app: Starlette):
        async with httpx.AsyncClient(timeout=18, trust_env=False, follow_redirects=False) as client:
            app.state.client = client
            yield

    async def query(request: Request) -> Response:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY:
                return Response(status_code=413)
            body.extend(chunk)
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            return Response(status_code=400)
        supplied = payload.get("token") if isinstance(payload, dict) else None
        if not isinstance(supplied, str) or not compare_digest(
            supplied.encode("utf-8", "surrogatepass"), token.encode()
        ):
            return JSONResponse({"code": 401, "msg": "Invalid token"}, status_code=401)
        if not isinstance(payload.get("api_name"), str) or not payload["api_name"]:
            return Response(status_code=400)

        try:
            result = await request.app.state.client.post(upstream, json=payload)
        except httpx.TimeoutException:
            return Response(status_code=504)
        except httpx.HTTPError:
            return Response(status_code=502)
        except (ValueError, RecursionError):
            return Response(status_code=400)
        media_type = result.headers.get("content-type", "").partition(";")[0].strip().lower()
        if result.is_redirect or media_type != "application/json":
            return Response(status_code=502)
        return Response(result.content, status_code=result.status_code, media_type="application/json")

    return Starlette(routes=[Route("/tushare", query, methods=["POST"])], lifespan=lifespan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4000)
    args = parser.parse_args()
    env = dotenv_values(Path(__file__).with_name(".env"), interpolate=False)
    proxy = create_app(env.get("TUSHARE_BASE_URL") or "", env.get("TUSHARE_TOKEN") or "")
    uvicorn.run(proxy, host=args.host, port=args.port, access_log=False, proxy_headers=False, ws="none")
