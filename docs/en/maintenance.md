# SSH deployment and maintenance

[中文](../zh/maintenance.md)

Before switching hosts, verify the remote disk and the service workspace. After restarting, check both service health and the partitions you expect to see.

Manage a trusted Linux server from the root of your local checkout. Installation prepares the environment. Check storage before starting the service. It listens on the remote loopback address `127.0.0.1:8080` with all 19 schedules enabled. Startup contacts providers and may use account quota.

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
| `config.yaml` | See the [configuration template](../../scripts/deploy/config.example.yaml). The service resolves `resource_dir` relative to `workspace_dir`. For NAS storage, mount it first and verify the backing filesystem, permissions and free space to avoid writing to local disk after a mount failure. |
| `.env` | See the [credentials template](../../scripts/deploy/.env.example). Installation generates `FLOWLLM_TOKEN`. Before downloading, set `TUSHARE_TOKEN`, a trusted `TUSHARE_BASE_URL` and a `TUSHARE_RPM` within your quota on the server. Prefer HTTPS. |

Daily metals require `GOLD_API_KEY` on the server. Local Tushare credentials stay local. Use one literal `KEY=value` per line on the server too. Manage mounts and data migration separately. Test a small partition with download, coverage and read jobs and review schedules in the [download guide](tushare/overview.md).

## 3. Start and verify

```bash
bash scripts/deploy/manage.sh start
bash scripts/deploy/manage.sh status
bash scripts/deploy/manage.sh verify
```

Startup runs verification automatically. Expect `ready: true` in status. Verification checks an anonymous 401 response, authenticated health and version, the local worker, the MCP tool list when enabled and a temporary Parquet round trip. It skips upstream requests and cannot confirm the NAS mount.

Open a tunnel in another terminal to keep the service on loopback.

```bash
ssh -N -L 127.0.0.1:18080:127.0.0.1:8080 deploy@finance-node
```

Use `http://127.0.0.1:18080` and MCP path `/mcp`. Configure the client with the remote `FLOWLLM_TOKEN` through a secure channel. See [authentication and scheduling](configuration.md). Adjust the tunnel if the port changed.

## 4. Routine maintenance

Run `bash scripts/deploy/manage.sh <action>` locally. Run one maintenance operation at a time.

| Action | When to use it |
| --- | --- |
| `check` | Confirm the connection and paths before installation or during troubleshooting |
| `status` / `verify` | Inspect running jobs or repeat verification |
| `restart` | Reload private settings on a running service |
| `update` | Upgrade a running service to the latest `origin/main` when jobs are idle |
| `stop` / `start` | Stop before storage maintenance and start after verifying mounts |

Updates build and check the new environment before stopping the old service. The checkout fast-forwards and `current` switches after successful startup verification. If candidate startup fails, the script attempts to restart the previous environment. Configuration and data remain unchanged by this rollback. Check `status`, `service.log` and `logs/`, then inspect ports, credentials and mounts. Restore working settings and verify again. Preserve and resolve any checkout changes or branch divergence before retrying.

The scripts start a background process without registering a boot service. After reboot, check mounts before running `start` and `verify`.
