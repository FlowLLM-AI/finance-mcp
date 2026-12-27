"""Manage a private installation over SSH with the remote Python standard library."""

import fcntl
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPTS = Path(__file__).resolve().parent
REF = "refs/remotes/origin/main"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def initialize(home):
    for name, sample in (("config.yaml", "config.example.yaml"), (".env", ".env.example")):
        path = home / name
        if path.exists():
            continue
        text = (SCRIPTS / sample).read_text()
        if name == ".env":
            text = text.replace("FINANCE_MCP_TOKEN=", f"FINANCE_MCP_TOKEN={secrets.token_hex(32)}")
        with path.open("x") as stream:
            stream.write(text)


def environment():
    env = os.environ.copy()
    for key in (
        "PYTHONPATH",
        "PYTHONHOME",
        "FINANCE_MCP_URL",
        "FINANCE_MCP_TOKEN",
        "GOLD_API_KEY",
        "FINANCE_METALS_ENABLED",
        "TUSHARE_TOKEN",
        "TUSHARE_BASE_URL",
        "TUSHARE_RPM",
    ):
        env.pop(key, None)
    env["PYTHONNOUSERSITE"] = "1"
    return env


def private_settings():
    """Keep private settings distinct from values inherited over SSH."""
    settings = {}
    path = Path(".env")
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Run chmod 600 on the private .env")
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.isidentifier():
            raise ValueError("Expected one literal KEY=value per line in the private .env")
        settings[key] = value
    return {key: value for key, value in settings.items() if value}


def cli(python, *args, **kwargs):
    return run(python, "-m", "finance_mcp", *args, "config=config.yaml", env=environment(), **kwargs)


def check_config(python):
    run(python, SCRIPTS / "verify.py", "--check", env=environment(), timeout=60)


def stop(python):
    cli(python, "daemon", "stop", stdout=subprocess.DEVNULL)
    for _ in range(90):
        if subprocess.call(
            [python, "-m", "finance_mcp", "daemon", "status", "config=config.yaml"],
            env=environment(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ):
            return
        time.sleep(1)
    raise RuntimeError("Supervisor did not stop in time")


def verify(python):
    run(python, SCRIPTS / "verify.py", env=environment(), timeout=60)


def start(python):
    with Path("service.log").open("a") as log:
        process = subprocess.Popen(
            [python, "-m", "finance_mcp", "start", "config=config.yaml"],
            env=environment() | private_settings(),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    try:
        run(python, SCRIPTS / "verify.py", str(process.pid), env=environment(), timeout=90)
        if process.poll() is not None:
            raise RuntimeError("Supervisor exited during startup")
    except BaseException:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=60)
        raise


def git(code, *args):
    return run("git", "-C", code, *args, stdout=subprocess.PIPE).stdout.strip()


def build(code, revision):
    """Build before stopping the running release. Never install from an uncommitted checkout."""
    target = Path("releases").resolve() / revision
    if (target / ".ready").is_file():
        return target
    if target.exists():
        raise RuntimeError(f"Inspect the incomplete environment at {target}")
    try:
        uv = shutil.which("uv")
        if uv:
            run(uv, "venv", "--python", sys.executable, target)
        else:
            run(sys.executable, "-m", "venv", target)
        python = target / "bin/python"
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            git(code, "worktree", "add", "--detach", str(source), revision)
            try:
                if uv:
                    run(uv, "pip", "install", "--python", python, source)
                    run(uv, "pip", "check", "--python", python)
                else:
                    run(python, "-m", "pip", "install", "--disable-pip-version-check", source)
                    run(python, "-m", "pip", "check")
            finally:
                git(code, "worktree", "remove", "--force", str(source))
        (target / ".ready").touch()
        return target
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise


def deploy(code, update):
    link = Path("current")
    if update != link.is_symlink() or (link.exists() and not update):
        raise ValueError("Use install for first setup and update for an existing installation")
    if not code.exists():
        if update:
            raise FileNotFoundError(code)
        run("git", "init", "-q", code)
        git(code, "symbolic-ref", "HEAD", "refs/heads/main")
        git(code, "remote", "add", "origin", "https://github.com/FlowLLM-AI/finance-mcp.git")
    if git(code, "rev-parse", "--show-toplevel") != str(code) or git(code, "status", "--porcelain"):
        raise ValueError("Expected a clean, dedicated finance-mcp checkout")
    if git(code, "symbolic-ref", "--short", "HEAD") != "main":
        raise ValueError("Switch the deployment checkout to main first")
    git(code, "fetch", "--no-tags", str(SCRIPTS / "source.bundle"), f"{REF}:{REF}")
    revision = git(code, "rev-parse", REF)
    previous = link.readlink() if update else None
    if update and git(code, "rev-parse", "HEAD") != link.resolve().name:
        raise ValueError("The checkout and current release differ")
    if git(code, "branch", "--list", "main"):
        git(code, "merge-base", "--is-ancestor", "HEAD", revision)
    if not update:
        initialize(Path.cwd())
    release = build(code, revision)
    # A cached environment can outlive changes to the private deployment settings.
    check_config(release / "bin/python")
    if link.resolve() == release:
        verify(release / "bin/python")
        return
    pending = Path("current.next")
    pending.symlink_to(release)
    candidate = release / "bin/python"
    stopped = started = switched = False
    try:
        if update:
            stop(link / "bin/python")
            stopped = True
            start(candidate)
            started = True
        pending.replace(link)
        switched = True
        git(code, "merge", "--ff-only", revision)
    except BaseException:
        # A failed link swap must never leave the checkout ahead of the active release.
        if switched:
            if previous is None:
                link.unlink()
            else:
                pending.symlink_to(previous)
                pending.replace(link)
        if started:
            stop(candidate)
        if stopped:
            start(link / "bin/python")
        raise
    finally:
        pending.unlink(missing_ok=True)
    print("Installed", revision, "in", code)


def main(action, root):
    os.umask(0o077)
    parent = Path.home() if root == "HOME" else Path(root).resolve()
    home = parent / ".finance-mcp"
    code = parent / "finance-mcp"
    if sys.version_info < (3, 11):  # noqa: UP036 - bootstrap runs before the package is installed
        raise RuntimeError("Set DEPLOY_PYTHON to Python 3.11 or newer")
    if action == "check":
        print("Python", sys.version.split()[0], sys.executable, flush=True)
        run("git", "--version")
        print("Code", code, "Private directory", home)
        if code.exists():
            print("Branch", git(code, "rev-parse", "--abbrev-ref", "HEAD"))
        print("Managed release", (home / "current").is_symlink())
        for name in ("config.yaml", ".env"):
            print(name, "present" if (home / name).is_file() else "absent")
        return
    if action == "install":
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
    elif not (home / "current/bin/python").is_file():
        raise ValueError("No managed release here. Check DEPLOY_ROOT and run check")
    os.chdir(home)
    python = Path("current/bin/python").absolute()
    with Path("manage.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if action in {"install", "update"}:
            deploy(code, action == "update")
        elif action == "status":
            cli(python, "daemon", "status")
        elif action == "verify":
            verify(python)
        elif action in {"start", "restart", "stop"}:
            if action != "stop":
                check_config(python)
            if action != "start":
                stop(python)
            if action != "stop":
                start(python)
        else:
            raise ValueError("Unknown deployment action")


if __name__ == "__main__":
    main(*sys.argv[1:])
