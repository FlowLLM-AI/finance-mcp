"""Use a real local worker to check HTTP and MCP share durable reader positions."""

import asyncio
import json
import os
import sys
from pathlib import Path

import flowllm
import httpx
import yaml
from fastmcp import Client

import finance_mcp


async def test_reader_continues_over_mcp_after_http_worker_restart(tmp_path, unused_tcp_port):
    root = tmp_path / ".finance-mcp/resource/news/cls/2026"
    root.mkdir(parents=True)
    items = [{"news_id": str(i), "published_at": "2026-01-01T12:00:00+08:00"} for i in (1, 2)]
    (root / "20260101.jsonl").write_text("".join(json.dumps(item) + "\n" for item in items))

    config = {
        "presets": ["operations"],
        "daemon": {"drain_timeout": 1},
        "service": {"port": unused_tcp_port},
        "jobs": {name: {"enable_serve": True} for name in ("manage_service", "manage_task")},
    }
    # Keep this worker offline and preserve the two synthetic articles across restarts.
    defaults = Path(finance_mcp.__file__).parent / "builtin/config/default.yaml"
    for name, job in yaml.safe_load(defaults.read_text())["jobs"].items():
        if job.get("backend") == "cron":
            config["jobs"][name] = {"enabled": False}
    (tmp_path / "test.yaml").write_text(yaml.safe_dump(config))
    paths = [str(Path(finance_mcp.__file__).parents[1]), str(Path(flowllm.__file__).parents[1])]
    env = dict(os.environ, FLOWLLM_TOKEN="test-only", PYTHONPATH=os.pathsep.join(paths))
    url = f"http://127.0.0.1:{unused_tcp_port}"
    headers = {"Authorization": "Bearer test-only"}
    async with httpx.AsyncClient(base_url=url, headers=headers, trust_env=False) as http:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "finance_mcp", "start", "config=test.yaml", env=env, cwd=tmp_path
        )

        async def call(job, **args):
            reply = (await http.post("/" + job, json=args)).json()
            assert reply["success"], reply["metadata"]
            return reply["answer"]

        async def wait_for_worker(previous=None):
            async with asyncio.timeout(30):
                while process.returncode is None:
                    try:
                        status = await call("manage_service", action="status")
                        if status["worker_id"] != previous:
                            return status["worker_id"]
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(0.1)
                raise AssertionError(f"Server exited with {process.returncode}")

        try:
            worker = await wait_for_worker()
            for route in ("/health_check", "/news_read", "/mcp"):
                request = http.build_request("POST", route, json={})
                del request.headers["authorization"]
                assert (await http.send(request)).status_code == 401
            args = {"source": "cls", "consumer": "desk", "limit": 1}
            assert (await call("news_read", **args))["items"] == items[:1]
            await call("manage_service", action="restart", request_key="deploy")
            await wait_for_worker(worker)
            async with Client(url + "/mcp", auth="test-only") as mcp:
                tools = {tool.name for tool in await mcp.list_tools()}
                assert {
                    "news_read",
                    "news_download",
                    "market_download",
                    "manage_task",
                } <= tools
                assert "manage_service" not in tools
                result = await mcp.call_tool("news_read", args)
                assert result.structured_content is not None
                assert result.structured_content["answer"]["items"] == items[1:]
            assert (await call("news_read", **args))["items"] == []
        finally:
            if process.returncode is None:
                process.terminate()
                await asyncio.wait_for(process.wait(), 20)
