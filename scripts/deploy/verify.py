"""Check the deployed service without contacting a data provider."""

import asyncio
import json
import os
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

import httpx
import pandas as pd
import psutil
from fastmcp import Client
from remote import private_settings

from finance_mcp import FinanceMcpApp, Market, __version__


def check_storage():
    subprocess.run(
        [sys.executable, "-m", "finance_mcp.plugins.finance.data.tushare.audit.cli", "--help"],
        stdout=subprocess.DEVNULL,
        check=True,
        timeout=15,
    )
    with TemporaryDirectory() as temp:
        store = Market(temp)
        day = "20240103"
        for market, prefix in (("a_stock", "rt"), ("a_etf", "rt_etf")):
            root = store.root / market / "realtime" / day
            # Daily snapshots are direct queries. Scheduled windows archive minutes only.
            paths = {
                f"{prefix}_k": store.root / "queries" / f"{prefix}_k" / f"{day}.json",
                f"{prefix}_min_0930": root / f"{prefix}_min/0930.json",
                f"{prefix}_min_0945": root / f"{prefix}_min/0945.json",
                f"{prefix}_min_daily_1505": root / f"{prefix}_min_daily/1505.json",
            }
            for dataset, expected in paths.items():
                store.publish(dataset, day, pd.DataFrame({"source": [dataset]}))
                snapshot = store.snapshot([dataset])
                if (
                    store.metadata(dataset, day) != expected
                    or snapshot.path(dataset, day)
                    != expected.with_suffix(f".{snapshot.partitions[dataset][day]}.parquet")
                    or snapshot.table(dataset, day).item() != dataset
                ):
                    raise RuntimeError(f"Temporary partition failed verification: {dataset}")


def check_config():
    private = private_settings()
    os.environ.update(private)
    service = FinanceMcpApp.plan({"config": "config.yaml"}, managed=True).config.service
    # A private deployment requires authentication even on loopback.
    token = private.get(service.token_env, "")
    if not token.strip():
        raise ValueError(f"Set {service.token_env} in the private .env")
    return service, token


async def verify(service, token, supervisor=None):
    url = service.client_url
    deadline = time.monotonic() + (60 if supervisor else 5)
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=5) as client:
        while True:
            if supervisor and not psutil.pid_exists(supervisor):
                raise RuntimeError("Supervisor exited. Check service.log")
            try:
                response = await client.post("/jobs/health_check", json={})
                if response.status_code != 401:
                    raise RuntimeError("Expected unauthenticated health check to return 401")
                client.headers["Authorization"] = f"Bearer {token}"
                health = (
                    (await client.post("/jobs/health_check", json={})).raise_for_status().json()["answer"]
                )
                if health["ready"]:
                    break
            except httpx.TransportError:
                pass
            client.headers.pop("Authorization", None)
            if time.monotonic() > deadline:
                raise RuntimeError("Service is not ready. Check service.log")
            await asyncio.sleep(0.5)
        version = (await client.post("/jobs/version", json={})).raise_for_status().json()["answer"]
        status = json.loads(
            await asyncio.to_thread(
                subprocess.check_output,
                [sys.executable, "-m", "finance_mcp", "daemon", "status", "config=config.yaml"],
                timeout=15,
            )
        )
        if not status["ready"] or status["worker_id"] != health["worker_id"] or version != __version__:
            raise RuntimeError("HTTP worker does not match the local deployment")
        if supervisor and supervisor not in [p.pid for p in psutil.Process(status["pid"]).parents()]:
            raise RuntimeError("Unexpected supervisor for HTTP worker")
    if service.mcp.enabled:
        async with Client(url + service.mcp.path, auth=token, timeout=10) as client:
            if not await client.list_tools():
                raise RuntimeError("No MCP tools available")
    check_storage()
    print(
        f"Finance MCP {version} ready | HTTP auth OK | MCP {'OK' if service.mcp.enabled else 'off'} | Parquet OK"
    )


if __name__ == "__main__":
    service, token = check_config()
    if sys.argv[1:] != ["--check"]:
        asyncio.run(verify(service, token, int(sys.argv[1]) if len(sys.argv) > 1 else None))
