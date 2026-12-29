"""Use a real local worker to check HTTP and MCP share durable reader positions."""

import asyncio
import json
import os
import sys

import httpx
import yaml
from fastmcp import Client


async def test_reader_continues_over_mcp_after_http_worker_restart(
    tmp_path, unused_tcp_port, disabled_schedules
):
    root = tmp_path / "data/feeds/news/cls/2026"
    root.mkdir(parents=True)
    stamp = "2026-01-01T12:00:00+08:00"
    items = [
        {"news_id": str(i), "published_at": stamp, "received_at": stamp, "first_seen_at": stamp}
        for i in (1, 2)
    ]
    (root / "20260101.jsonl").write_text("".join(json.dumps(item) + "\n" for item in items))

    config = {
        "extends": "default",
        "schedules": disabled_schedules,
        "workspace": {"root": "data", "resource_dir": "feeds", "state_root": "run", "instance": "reader"},
        "daemon": {"drain_timeout": 1},
        "service": {"port": unused_tcp_port},
    }
    (tmp_path / "test.yaml").write_text(yaml.safe_dump(config))
    url = f"http://127.0.0.1:{unused_tcp_port}"
    env = dict(os.environ, FINANCE_MCP_TOKEN="test-only", FINANCE_MCP_URL=url)
    headers = {"Authorization": "Bearer test-only"}
    async with httpx.AsyncClient(base_url=url, headers=headers, trust_env=False) as http:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "finance_mcp", "start", "config=test.yaml", env=env, cwd=tmp_path
        )

        async def cli(*args, success=True, cwd=tmp_path):
            command = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "finance_mcp",
                *args,
                env=env,
                cwd=cwd,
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
                        response = await http.post("/jobs/health_check", json={})
                        # The previous worker can still accept a connection while draining.
                        if previous is None or response.status_code != 503:
                            reply = response.raise_for_status().json()
                            assert reply["success"], reply["metadata"]
                            status = reply["answer"]
                            if status["ready"] and status["worker_id"] != previous:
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
            public = {
                "version",
                "help",
                "health_check",
                "news_catalog",
                "news_read",
                "news_read_changes",
                "market_catalog",
                "market_read",
                "market_coverage",
                "tushare_catalog",
            }
            assert {item["name"] for item in await call("help")} == public
            for hidden in (
                "news_download",
                "manage_task",
                "manage_service",
                "tushare_read",
                "market_download",
            ):
                assert (await http.post("/jobs/" + hidden, json={})).status_code == 404
            args = {"source": "cls", "consumer": "desk", "limit": 1}
            assert (await http.post("/jobs/news_read", json=args)).status_code == 422
            assert (await call("news_read", source="cls"))["items"] == items[::-1]
            # A remote client has no access to the daemon state in the server's workspace.
            client_dir = tmp_path / "client"
            client_dir.mkdir()
            via_cli = await cli("news_read_changes", "source=cls", 'cursor=""', "limit=1", cwd=client_dir)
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
