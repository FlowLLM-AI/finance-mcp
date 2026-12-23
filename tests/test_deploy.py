"""Exercise the deployment boundary without a network connection or live service."""

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/deploy"


def test_check_sends_only_templates_and_helpers(tmp_path):
    scripts = shutil.copytree(SCRIPTS, tmp_path / "scripts/deploy")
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
    monkeypatch.setenv("TUSHARE_TOKEN", "inherited")
    monkeypatch.setenv("GOLD_API_KEY", "inherited")
    config = tmp_path / "config.yaml"
    config.write_text("workspace: {root: custom}\n")
    remote.initialize(tmp_path)
    settings = tmp_path / ".env"
    settings.chmod(0o600)
    token = remote.environment()["FLOWLLM_TOKEN"]
    assert token
    assert "TUSHARE_TOKEN" not in remote.environment()
    assert "GOLD_API_KEY" not in remote.environment()
    settings.write_text(settings.read_text() + "GOLD_API_KEY=private\n")
    assert remote.environment()["GOLD_API_KEY"] == "private"
    remote.initialize(tmp_path)
    assert config.read_text() == "workspace: {root: custom}\n"
    assert remote.environment()["FLOWLLM_TOKEN"] == token
    settings.chmod(0o644)
    with pytest.raises(ValueError, match="chmod 600"):
        remote.environment()


@pytest.mark.parametrize("failure", ["config", "startup", "merge"])
def test_failed_candidate_preserves_previous_release(remote, tmp_path, monkeypatch, failure):
    old, new = tmp_path / "old", tmp_path / "releases/new"
    new.mkdir(parents=True)
    (new / ".ready").touch()
    current = Path("current")
    current.symlink_to(old)
    calls = []

    def cli(python, *args, **kwargs):
        assert python == new / "bin/python"
        assert args == ("config", "check")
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
    monkeypatch.setattr(remote, "cli", cli)
    monkeypatch.setattr(remote, "environment", dict)
    monkeypatch.setattr(remote, "stop", calls.append)
    monkeypatch.setattr(remote, "start", start)
    errors = {"config": "invalid config", "startup": "unhealthy", "merge": "merge failed"}
    with pytest.raises(RuntimeError, match=errors[failure]):
        remote.deploy(tmp_path, update=True)
    if failure == "config":
        assert not calls
    else:
        candidate = [new / "bin/python"] * (1 if failure == "startup" else 2)
        assert calls == [current / "bin/python", *candidate, current / "bin/python"]
    assert current.resolve() == old
    assert not Path("current.next").is_symlink()


def test_restart_checks_config_before_stopping(remote, tmp_path, monkeypatch):
    python = tmp_path / ".finance-mcp/current/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()

    def cli(executable, *args, **kwargs):
        assert executable == python
        assert args == ("config", "check")
        raise RuntimeError("invalid config")

    monkeypatch.setattr(remote.os, "umask", lambda _: None)
    monkeypatch.setattr(remote, "cli", cli)
    monkeypatch.setattr(remote, "stop", lambda _: pytest.fail("stopped a running service"))
    with pytest.raises(RuntimeError, match="invalid config"):
        remote.main("restart", str(tmp_path))


def test_deployment_storage_probe(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    importlib.import_module("verify").check_storage()
