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
    stamp = "2026-01-01T12:00:00+08:00"
    items = [
        {"news_id": str(i), "published_at": stamp, "received_at": stamp, "first_seen_at": stamp}
        for i in (1, 2)
    ]
    (root / "20260101.jsonl").write_text("".join(json.dumps(item) + "\n" for item in items))

    config = {
        "plugins": ["finance-news"],
        "daemon": {"drain_timeout": 1},
        "service": {"port": unused_tcp_port},
        # Keep the worker offline across restarts.
        "schedules": {
            "finance-news.news_poll_cron": {"enabled": False},
            "finance-news.news_calendar_cron": {"enabled": False},
        },
    }
    (tmp_path / "test.yaml").write_text(yaml.safe_dump(config))
    paths = [str(Path(finance_mcp.__file__).parents[1]), str(Path(flowllm.__file__).parents[1])]
    if os.environ.get("PYTHONPATH"):
        paths.insert(0, os.environ["PYTHONPATH"])
    env = dict(os.environ, FLOWLLM_TOKEN="test-only", PYTHONPATH=os.pathsep.join(paths))
    url = f"http://127.0.0.1:{unused_tcp_port}"
    headers = {"Authorization": "Bearer test-only"}
    async with httpx.AsyncClient(base_url=url, headers=headers, trust_env=False) as http:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "finance_mcp", "start", "config=test.yaml", env=env, cwd=tmp_path
        )

        async def cli(*args, success=True):
            command = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "finance_mcp",
                *args,
                env=env,
                cwd=tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(command.communicate(), timeout=15)
            assert (command.returncode == 0) == success, (stdout, stderr)
            if success:
                return json.loads(stdout)

        async def call(job, **args):
            reply = (await http.post("/jobs/" + job, json=args)).json()
            assert reply["success"], reply["metadata"]
            return reply["answer"]

        async def wait_for_worker(previous=None):
            async with asyncio.timeout(30):
                while process.returncode is None:
                    try:
                        status = await call("health_check")
                        if status["worker_id"] != previous:
                            return status["worker_id"]
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(0.1)
                raise AssertionError(f"Server exited with {process.returncode}")

        try:
            worker = await wait_for_worker()
            for route in ("/jobs/health_check", "/jobs/news_read", "/mcp"):
                request = http.build_request("POST", route, json={})
                del request.headers["authorization"]
                assert (await http.send(request)).status_code == 401
            public = {"version", "help", "health_check", "news_catalog", "news_read", "news_read_changes"}
            assert {item["name"] for item in await call("help")} == public
            for hidden in ("news_download", "manage_task", "manage_service", "build_skill", "market_read"):
                assert (await http.post("/jobs/" + hidden, json={})).status_code == 404
            args = {"source": "cls", "consumer": "desk", "limit": 1}
            assert (await http.post("/jobs/news_read", json=args)).status_code == 422
            assert (await call("news_read", source="cls"))["items"] == items[::-1]
            via_cli = await cli("news_read_changes", "--url", url, "source=cls", 'cursor=""', "limit=1")
            assert via_cli is not None
            assert via_cli["items"] == items[:1]
            await cli("run", "config=test.yaml", "news_download", 'sources=["not-a-provider"]', success=False)
            assert (await call("news_read_changes", **args))["items"] == items[:1]
            await cli("daemon", "restart", "config=test.yaml")
            await wait_for_worker(worker)
            async with Client(url + "/mcp", auth="test-only") as mcp:
                tools = {tool.name: tool.input_schema for tool in await mcp.list_tools()}
                assert tools.keys() == public
                assert len(tools["news_read_changes"]["anyOf"]) == 2
                assert "cursor" not in tools["news_read"]["properties"]
                result = await mcp.call_tool("news_read_changes", args)
                assert result.structured_content is not None
                assert result.structured_content["answer"]["items"] == items[1:]
            assert (await call("news_read_changes", **args))["items"] == []
        finally:
            if process.returncode is None:
                process.terminate()
                await asyncio.wait_for(process.wait(), 20)
