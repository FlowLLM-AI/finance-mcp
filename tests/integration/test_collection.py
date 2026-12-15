import asyncio
import contextlib
import json
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

import flowllm
import httpx
import pytest
import yaml
from fastmcp import Client

import finance_mcp


def wait_for(check, timeout=30):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            value = check()
            if value:
                return value
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise AssertionError("timed out waiting for " + check.__name__)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def provider():
    requests = []
    release = Event()

    class Market(BaseHTTPRequestHandler):
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(req["params"])
            if len(requests) == 2:
                assert release.wait(timeout=20)
            assert req["api_name"] == "news"
            assert req["token"] == "test-provider"
            body = {
                "code": 0,
                "data": {
                    "fields": ["datetime", "title", "content"],
                    "items": [[req["params"]["start_date"], "test", "news"]],
                },
            }
            self.send_response(200)
            self.end_headers()
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(json.dumps(body).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Market) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", requests, release
        finally:
            release.set()
            server.shutdown()
            thread.join()


async def check_tools(port, key):
    async with Client(f"http://127.0.0.1:{port}/mcp", auth="test-only") as client:
        tools = {tool.name for tool in await client.list_tools()}
        assert {"collect", "manage_task", "data_notes", "data_list", "data_read"} <= tools
        assert "manage_service" not in tools
        assert not any(name.startswith("finance_mcp_") for name in tools)
        notes = await client.call_tool("data_notes", {"provider": "tushare"})
        assert notes.structured_content is not None
        assert notes.structured_content["answer"][0]["name"] == "README"
        assert notes.structured_content["answer"][0]["language"] == "en"
        chinese = await client.call_tool("data_notes", {"provider": "tushare", "language": "zh"})
        assert chinese.structured_content is not None
        assert chinese.structured_content["answer"][0]["language"] == "zh"
        data = await client.call_tool("data_read", key)
        assert data.structured_content is not None
        assert data.structured_content["answer"]["content"] == "news"


def test_collect_query_and_ack(provider, tmp_path, monkeypatch):
    url, requests, release = provider
    monkeypatch.setenv("TUSHARE_API_TOKEN", "test-provider")
    paths = [str(Path(flowllm.__file__).parents[1]), str(Path(finance_mcp.__file__).parents[1])]
    entrypoint = ["-m", "finance_mcp"]
    port = free_port()
    presets = ["collection", "operations"]
    overrides = {"components": {"provider": {"market": {"url": url}}}}
    jobs = {
        name: {"enable_serve": True}
        for name in ("collect", "collection_get", "inbox_list", "inbox_ack", "manage_jobs", "manage_service")
    }
    for job in ("daily_updates", "cls_updates", "resource_cleanup"):
        jobs[job] = {"enabled": False}
    config = {"presets": presets, "service": {"port": port}, "jobs": jobs, **overrides}
    config["daemon"] = {"drain_timeout": 1}
    # Expose task inspection only for this test, to prove collection never enqueues work.
    jobs["manage_task"] = {"enable_serve": True}
    (tmp_path / "test.yaml").write_text(yaml.safe_dump(config))
    env = dict(os.environ, FLOWLLM_TOKEN="test-only", PYTHONPATH=os.pathsep.join(paths))
    process = subprocess.Popen(
        [sys.executable, *entrypoint, "start", "config=test.yaml"],
        env=env,
        cwd=tmp_path,
    )
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", headers={"Authorization": "Bearer test-only"}, trust_env=False
    ) as client:

        def call(job, **args):
            assert process.poll() is None
            reply = client.post("/" + job, json=args).json()
            assert reply["success"], reply["metadata"]
            return reply["answer"]

        try:
            wait_for(lambda: call("data_notes"))
            args = {
                "connector": "cls",
                "mode": "backfill",
                "start": "2026-01-01",
                "end": "2026-01-03",
                "request_key": "batch",
            }
            before = call("manage_service", action="status")["worker_id"]
            with ThreadPoolExecutor(max_workers=1) as pool:
                download = pool.submit(client.post, "/collect", json=args, timeout=20)
                try:
                    wait_for(lambda: len(requests) == 2)
                    active = call("manage_jobs", action="running", name="collect")["items"]
                    assert len(active) == 1
                    assert active[0]["task_ids"] == []
                    assert call("manage_task", action="types") == []
                    assert call("manage_task", action="list")["items"] == []
                    assert client.post("/collect", json={**args, "end": "2026-01-05"}).status_code == 409
                    (start,) = tmp_path.glob(".finance-mcp/state/cls/runs/*/start.json")
                    old_id = start.parent.name
                    progress = call("collection_get", run_id=old_id, cursor=0)
                    assert progress["state"] == "pending"
                    assert len(progress["pages"]) == 1
                    call("manage_service", action="restart", request_key="deploy")
                    wait_for(lambda: call("manage_service", action="status")["worker_id"] != before)
                    assert download.done()
                finally:
                    release.set()

            def recovered():
                result = call("collection_get", run_id=old_id)
                return result.get("metadata") if result.get("delivery") == "delivered" else None

            interrupted = wait_for(recovered)
            assert interrupted["status"] in {"cancelled", "partial"}
            assert interrupted["pages"] == 1
            assert len(interrupted["gaps"]) == 1
            assert call("collect", **args) == interrupted
            args["request_key"] = "resume"
            run = call("collect", **args)
            assert run["status"] == "succeeded"
            assert not run["gaps"]
            assert run["created"] == 1
            assert "task_id" not in run
            assert call("collect", **args) == run
            assert len(requests) == 3
            assert requests[1] == requests[2]
            assert call("manage_task", action="list")["items"] == []
            page = call("collection_get", run_id=run["run_id"], cursor=0, limit=1)
            assert page["metadata"] == run
            assert page["delivery"] == "delivered"
            assert len(page["pages"][0]["created"]) == 1
            items = call("data_list", connector="cls")["items"]
            assert len(items) == 2
            assert call("data_read", **items[0]["key"])["content"] == "news"
            asyncio.run(check_tools(port, items[0]["key"]))
            events = call("inbox_list")
            assert len(events) == 2
            for event in events:
                call("inbox_ack", event_id=event["event"]["event_id"])
            assert not call("inbox_list")
            assert len(list(tmp_path.glob(".finance-mcp/resource/cls/items/*/content.json"))) == 2
        finally:
            release.set()
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=20)
