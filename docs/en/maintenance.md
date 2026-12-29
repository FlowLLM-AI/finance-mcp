# SSH deployment and maintenance

[中文](../zh/maintenance.md)

Before switching hosts, verify the remote disk and the service workspace. After restarting, check both service health and the partitions you expect to see.

Manage a trusted Linux server from the root of your local checkout. Installation prepares the environment. Check storage before starting the service. It listens on the remote loopback address `127.0.0.1:8080` with all 19 schedules enabled. Startup contacts providers and may use account quota.

For a first installation, follow steps 1–3. To check an existing deployment, start at [routine maintenance](#4-routine-maintenance). Documentation changes go through [GitHub Pages](../../website/README.md) and require no restart of the data service.

## 1. Connect to the server

The local machine needs Bash, Git, tar, OpenSSH and access to the project's `origin/main`. The server needs Git, tar, Python 3.11+ and a package index or cache. The installer prefers uv and falls back to venv and pip.

Verify the host fingerprint and set up SSH keys first. This example uses account `deploy` and SSH alias `finance-node`. The command should exit without prompting for a password.

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes deploy@finance-node true
```

Add these settings to the local checkout's `.env`, preserving other entries. See [example.env](../../example.env). Use literal values without quotes, spaces or `export`.

```dotenv
DEPLOY_USER=deploy
DEPLOY_HOST=finance-node
DEPLOY_ROOT=/srv/finance
DEPLOY_PORT=22
DEPLOY_PYTHON=python3
```

Only user and host are required. The remote parent defaults to the login user's home and must be writable. Leave the port empty to inherit SSH settings. The interpreter can be an absolute path. Nonempty environment variables take precedence.

```bash
chmod 600 .env
bash scripts/deploy/manage.sh check
```

Review Python, paths, branch and configuration file presence. The check skips installation and restarts. For a manual deployment, save its configuration and startup procedure, test in a separate directory on a different port and switch after verification. The scripts leave services on other branches alone.

## 2. Install and check storage

```bash
bash scripts/deploy/install.sh
```

The local machine fetches `origin/main` and sends its Git bundle plus selected helpers and templates over SSH. The server needs no GitHub connection. The bundle excludes the local `.env`, local data and uncommitted application code. Use trusted [deployment scripts](../../scripts/deploy/manage.sh).

```text
/srv/finance/
├── finance-mcp/
└── .finance-mcp/
    ├── config.yaml
    ├── .env
    ├── releases/<commit>/
    ├── current -> releases/…
    ├── service.log
    └── workspace/resource/
        └── tushare/
```

Keep the checkout on a clean `main` branch. Each commit has its own Python environment. The `current` link selects the active one. Data directories are created on demand.

Maintain two private files on the server. Use mode `600`. Installation creates missing files and updates preserve existing values.

| File | Initial checks |
| --- | --- |
| `config.yaml` | See the [configuration template](../../scripts/deploy/config.example.yaml). The service resolves `workspace.resource_dir` relative to `workspace.root`. For NAS storage, mount it first and verify the backing filesystem, permissions and free space to avoid writing to local disk after a mount failure. |
| `.env` | See the [credentials template](../../scripts/deploy/.env.example). The installer generates `FINANCE_MCP_TOKEN` when it creates this file. For Tushare collection set `TUSHARE_TOKEN` on the server. Adjust `TUSHARE_RPM` to your quota. Leave `TUSHARE_BASE_URL` unset for the default provider or use a trusted HTTPS endpoint. See [provider settings](configuration.md). |

The deployment scripts require a nonempty token in the remote `.env`, even on loopback. For example, if `service.token_env` in `config.yaml` selects `DESK_TOKEN`, set `DESK_TOKEN` in the remote `.env`. A value inherited over SSH cannot satisfy this check. The client still reads `FINANCE_MCP_TOKEN`.

Daily metals require `GOLD_API_KEY` on the server. Local Tushare credentials stay local. Use one literal `KEY=value` per line on the server too. If using NAS, verify the mount before startup. Test a small partition with download, coverage and read jobs and review schedules in the [download guide](tushare/overview.md).

For a first check without collection, replace the entire `extends` block in `config.yaml` with `plugins: []`. Leaving `extends: default` in place still loads all three plugins. After verification, restore the defaults, check storage and quotas and reload with `manage.sh restart`.

## 3. Start and verify

```bash
bash scripts/deploy/manage.sh start
bash scripts/deploy/manage.sh status
bash scripts/deploy/manage.sh verify
```

Startup runs [verification](../../scripts/deploy/verify.py) automatically. Expect `ready: true` in `status`. Checks cover the anonymous 401, authenticated health and version, the local worker and MCP tools when enabled. `Parquet OK` covers only a temporary sample. Check the mounted archive separately.

Open a tunnel in another terminal to keep the service on loopback.

```bash
ssh -N -L 127.0.0.1:18080:127.0.0.1:8080 deploy@finance-node
```

Use `http://127.0.0.1:18080` and MCP path `/mcp`. Use a secure channel to set the client’s `FINANCE_MCP_TOKEN` to the server’s selected token. See [authentication and scheduling](configuration.md). Adjust the tunnel if the port changed.

After reconnecting, repeat a read for a known date and compare its symbol, row count and revision with the values recorded before the change. If the result is unexpectedly empty, verify the mounted disk and [workspace path](workspace.md) before downloading again.

## 4. Routine maintenance

Run `bash scripts/deploy/manage.sh <action>` locally. Run one maintenance operation at a time.

| Action | When to use it |
| --- | --- |
| `check` | Confirm the connection and paths before installation or during troubleshooting |
| `status` / `verify` | Check the supervisor and worker or repeat verification |
| `restart` | Stop and start the service to load the private settings again |
| `update` | Deploy the latest `origin/main` when the service is running and jobs are idle |
| `stop` / `start` | Stop before storage maintenance and start after verifying mounts |

`install`, `update`, `start` and `restart` validate the effective configuration and token before switching releases, starting a process or stopping the current service. If validation fails, the current service keeps running. Local `status` and `stop` need the workspace location and skip the token check.

During an update, the scripts verify the new process before switching `current` and advancing the checkout. If startup fails, they try the previous environment with the same configuration and data. Check `status`, `service.log` and `logs/`, then inspect ports, credentials and mounts. Restore working settings and verify again. Preserve and resolve any checkout changes or branch divergence before retrying.

The scripts start a background process without registering a boot service. After reboot, check mounts before running `start` and `verify`.

## 5. Deploy project changes from main

Publish project changes to `origin/main` before updating the service. A push alone does not restart the server. Documentation-only changes need no service restart. Keep credentials, private settings, workspaces and one-off backfill scripts outside the repository.

Verify changes using the [contribution guide](../../CONTRIBUTING.md). After the merge, confirm and record the full commit ID locally.

```bash
git fetch origin main
git rev-parse origin/main
```

### Choose one update procedure for the installation

**Script-managed release.** Run `bash scripts/deploy/manage.sh check` locally. If it reports `Managed release True`, run the following commands locally. The script fetches the latest `origin/main` at update time and sends a Git bundle over SSH. Check the printed commit ID. Manually switching the remote checkout would put it out of sync with the environment selected by `current`.

```bash
bash scripts/deploy/manage.sh status
bash scripts/deploy/manage.sh update
bash scripts/deploy/manage.sh verify
```

**Service running from a Git checkout.** Use this procedure when the server can access `origin` and imports the application directly from that checkout. The example assumes existing private wrappers named `bin/finance-mcp` and `bin/start`. Adjust the paths and process manager commands to your installation. For a wheel installation, build and install the target package. Fetching source alone leaves the installed wheel unchanged.

Log in to the server and use the same Bash session throughout. Check the NAS mount, running jobs and independent backfills. Avoid interrupting active writes. Replace `<commit>` with the full commit ID recorded locally.

```bash
set -e
runtime=/srv/finance/.finance-mcp
cd /srv/finance/finance-mcp
target='<commit>'
test "$(git symbolic-ref --short HEAD)" = main
test -z "$(git status --porcelain)"
git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main
test "$(git rev-parse origin/main)" = "$target"
previous=$(git rev-parse HEAD)
git merge-base --is-ancestor "$previous" "$target"
echo "$previous"
git diff --stat "$previous" "$target"
"$runtime/bin/finance-mcp" daemon status
```

Save the previous commit ID and startup procedure. Resolve local edits, branch divergence or an unexpected target before proceeding. For dependency changes, test a separate environment and retain the previous one. Once jobs are idle and dependencies are compatible, stop the service. Wait for the old process to exit before fast-forwarding and starting the new one.

```bash
"$runtime/bin/finance-mcp" daemon stop
```

```bash
git merge --ff-only "$target"
test "$(git rev-parse HEAD)" = "$target"
"$runtime/bin/start"
```

Once startup finishes, run the following checks. Confirm that `ready` is true, verify the version and worker, and read a known NAS partition. Compare the schedules with the previous deployment. Independent backfills and audits can run from separate copies of the code. Check their logs and progress separately.

```bash
"$runtime/bin/finance-mcp" daemon status
"$runtime/bin/finance-mcp" version
"$runtime/bin/finance-mcp" health_check
```

**Recovery.** If a manual update fails to start or pass verification, stop the new process, confirm a clean checkout and temporarily restore the old commit with `git checkout --detach "$previous"`. Restore the matching environment, start and verify again. Once the fix reaches `main`, stop the service at the next maintenance window, run `git checkout main` and repeat the update. Reverting code does not restore data already written.
