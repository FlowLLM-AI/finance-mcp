"""Exercise the deployment boundary without a network connection or live service."""

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from reme_app.services.cli import parse

from finance_mcp import FinanceMcpApp

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/deploy"


def test_container_collection_requires_opt_in(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(SCRIPTS.parent))
    monkeypatch.delenv("FINANCE_MCP_COLLECT", raising=False)
    monkeypatch.setenv("FINANCE_MCP_TOKEN", "test-only")
    container = importlib.import_module("finance_container")

    def schedules():
        executable, action, *options = container.command()
        assert (executable, action) == ("finance-mcp", "start")
        return FinanceMcpApp.plan(parse(options), managed=True).config.schedules

    local = schedules()
    assert local
    assert not any(item.enabled for item in local.values())
    monkeypatch.setenv("FINANCE_MCP_COLLECT", "1")
    assert schedules() == FinanceMcpApp.plan({}, managed=True).config.schedules
    monkeypatch.setenv("FINANCE_MCP_COLLECT", "invalid")
    with pytest.raises(SystemExit, match="FINANCE_MCP_COLLECT"):
        container.command()


def test_check_sends_only_templates_and_helpers(tmp_path):
    scripts = tmp_path / "scripts/deploy"
    scripts.mkdir(parents=True)
    for name in ("manage.sh", "config.example.yaml", ".env.example", "remote.py", "verify.py"):
        shutil.copyfile(SCRIPTS / name, scripts / name)
    (scripts / ".env").write_text("LOCAL_ONLY=private\n")
    (tmp_path / ".env").write_text(
        "DEPLOY_USER=operator\nDEPLOY_HOST=example.org\nDEPLOY_PORT=2222\n"
        f"DEPLOY_ROOT={tmp_path}/remote\nDEPLOY_PYTHON={sys.executable}\n"
        "TUSHARE_TOKEN=$(touch unwanted)"
    )
    ssh = tmp_path / "ssh"
    ssh.write_text(
        "#!/bin/bash\nset -eu\n"
        '[[ " $* " == *" -p 2222 -l operator example.org "* ]]\n'
        'tee payload.tar | bash -c "${!#}"\n'
    )
    ssh.chmod(0o700)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}"}
    cmd = ["bash", scripts / "manage.sh", "check"]
    result = subprocess.run(cmd, text=True, capture_output=True, check=True, env=env)
    assert "Managed release False" in result.stdout
    assert not (tmp_path / "remote").exists()
    assert not (tmp_path / "unwanted").exists()
    listing = subprocess.check_output(["tar", "-tf", tmp_path / "payload.tar"], text=True)
    assert {Path(line).name for line in listing.splitlines()} - {""} == {
        "config.example.yaml",
        ".env.example",
        "remote.py",
        "verify.py",
    }
    env["DEPLOY_HOST"] = "example.org; false"
    assert subprocess.run(cmd, env=env, capture_output=True).returncode == 2


@pytest.fixture
def remote(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.chdir(tmp_path)
    return importlib.import_module("remote")


def test_private_settings_are_preserved_and_permissions_checked(remote, tmp_path, monkeypatch):
    local_keys = {
        "FINANCE_MCP_TOKEN",
        "FINANCE_MCP_URL",
        "FINANCE_METALS_ENABLED",
        "TUSHARE_TOKEN",
        "TUSHARE_RPM",
        "TUSHARE_BASE_URL",
        "GOLD_API_KEY",
    }
    for key in local_keys:
        monkeypatch.setenv(key, "inherited")
    config = tmp_path / "config.yaml"
    config.write_text("workspace: {root: custom}\n")
    remote.initialize(tmp_path)
    settings = tmp_path / ".env"
    settings.chmod(0o600)
    inherited = remote.environment()
    assert local_keys.isdisjoint(inherited)
    private = remote.private_settings()
    token = private["FINANCE_MCP_TOKEN"]
    assert token
    assert token != "inherited"
    settings.write_text(settings.read_text() + "GOLD_API_KEY=private\n")
    assert remote.private_settings()["GOLD_API_KEY"] == "private"
    remote.initialize(tmp_path)
    assert config.read_text() == "workspace: {root: custom}\n"
    assert remote.private_settings()["FINANCE_MCP_TOKEN"] == token
    settings.chmod(0o644)
    with pytest.raises(ValueError, match="chmod 600"):
        remote.private_settings()


def test_candidate_checks_effective_token_in_private_file(remote, tmp_path, monkeypatch, capfd):
    remote.initialize(tmp_path)
    settings = tmp_path / ".env"
    settings.chmod(0o600)
    (tmp_path / "config.yaml").write_text("plugins: []\n")
    remote.check_config(sys.executable)

    # Only the selected variable counts, even if the shell provides a nonempty value.
    monkeypatch.setenv("CUSTOM_TOKEN", "inherited")
    (tmp_path / "base.yaml").write_text("plugins: []\nservice:\n  token_env: CUSTOM_TOKEN\n")
    (tmp_path / "config.yaml").write_text("extends: [base.yaml]\n")
    for value in ("FINANCE_MCP_TOKEN=unused", "CUSTOM_TOKEN=   "):
        settings.write_text(value + "\n")
        with pytest.raises(subprocess.CalledProcessError):
            remote.check_config(sys.executable)
        assert "Set CUSTOM_TOKEN in the private .env" in capfd.readouterr().err

    settings.write_text("CUSTOM_TOKEN=private-only\n")
    remote.check_config(sys.executable)
    assert "private-only" not in capfd.readouterr().out


@pytest.mark.parametrize(
    ("update", "failure"), [(False, "config"), (True, "config"), (True, "startup"), (True, "merge")]
)
def test_failed_candidate_preserves_previous_release(remote, tmp_path, monkeypatch, update, failure):
    old, new = tmp_path / "old", tmp_path / "releases/new"
    new.mkdir(parents=True)
    (new / ".ready").touch()
    current = Path("current")
    if update:
        current.symlink_to(old)
    calls = []

    def check_config(python):
        assert python == new / "bin/python"
        assert not calls
        if failure == "config":
            raise RuntimeError("invalid config")

    def start(python):
        calls.append(python)
        if failure == "startup" and python == new / "bin/python":
            raise RuntimeError("unhealthy")

    replies = {
        ("rev-parse", "--show-toplevel"): str(tmp_path),
        ("symbolic-ref", "--short", "HEAD"): "main",
        ("rev-parse", "HEAD"): "old",
        ("rev-parse", remote.REF): "new",
    }

    def git(_code, *args):
        if args[0] == "merge":
            assert current.resolve() == new
            raise RuntimeError("merge failed")
        return replies.get(args, "")

    monkeypatch.setattr(remote, "git", git)
    monkeypatch.setattr(remote, "check_config", check_config)
    monkeypatch.setattr(remote, "stop", calls.append)
    monkeypatch.setattr(remote, "start", start)
    errors = {"config": "invalid config", "startup": "unhealthy", "merge": "merge failed"}
    with pytest.raises(RuntimeError, match=errors[failure]):
        remote.deploy(tmp_path, update=update)
    if failure == "config":
        assert not calls
    else:
        candidate = [new / "bin/python"] * (1 if failure == "startup" else 2)
        assert calls == [current / "bin/python", *candidate, current / "bin/python"]
    assert current.resolve() == old if update else not current.is_symlink()
    assert not Path("current.next").is_symlink()


@pytest.mark.parametrize("action", ["start", "restart", "stop", "status"])
def test_local_actions_check_only_before_starting(remote, tmp_path, monkeypatch, action):
    python = tmp_path / ".finance-mcp/current/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()

    def reject(executable):
        assert executable == python
        raise ValueError("missing token")

    calls = []
    monkeypatch.setattr(remote.os, "umask", lambda _: None)
    monkeypatch.setattr(remote, "check_config", reject)
    monkeypatch.setattr(remote, "run", lambda *_args, **_kwargs: calls.append("status"))
    monkeypatch.setattr(remote, "stop", lambda _: calls.append("stop"))
    monkeypatch.setattr(remote, "start", lambda _: calls.append("start"))
    if action in {"start", "restart"}:
        with pytest.raises(ValueError, match="missing token"):
            remote.main(action, str(tmp_path))
        assert not calls
    else:
        remote.main(action, str(tmp_path))
        assert calls == [action]


def test_deployment_storage_probe(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    importlib.import_module("verify").check_storage()
