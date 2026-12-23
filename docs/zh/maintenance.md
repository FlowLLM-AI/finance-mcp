# 免密 SSH 部署与维护

[English](../en/maintenance.md)

换机器前先确认数据盘和工作区。服务重启后，除了检查进程健康，还要确认能读到预期的数据分区。

在本机仓库根目录运行命令，管理一台已信任的 Linux 服务器。首次安装只准备环境。确认存储路径后再启动，默认监听远端 `127.0.0.1:8080`，19 个任务默认开启。启动即联网采集，已配置的账号会消耗额度。

## 1. 连接服务器

本机需要 Bash、Git、tar 和 OpenSSH，能够拉取项目的 `origin/main`。远端需要 Git、tar、Python 3.11+，以及可用的 Python 包源或缓存。有 uv 时优先使用，否则需要 venv 和 pip。

先核对主机指纹并配置 SSH 密钥。以下示例使用账号 `deploy` 和 SSH 别名 `finance-node`。这条命令应能直接退出，无需输入密码。

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes deploy@finance-node true
```

将以下字段填入本机仓库根目录的 `.env`，保留已有的其他配置。可参考 [example.env](../../example.env)。每行填写一个字面值，省略引号、空格和 `export`。

```dotenv
DEPLOY_USER=deploy
DEPLOY_HOST=finance-node
DEPLOY_ROOT=/srv/finance
DEPLOY_PORT=22
DEPLOY_PYTHON=python3
```

只有用户名和主机必填。远端父目录默认是登录用户的家目录，需对该用户可写。留空端口可沿用 SSH 配置。解释器可以填绝对路径。同名非空环境变量优先。

```bash
chmod 600 .env
bash scripts/deploy/manage.sh check
```

核对 Python、目标目录、代码分支和配置文件是否存在。`check` 不安装、不重启。如果已有手工部署，先保存旧配置和启动方式，使用独立目录和端口试运行，验证后再切换。脚本不会接管其他分支上的服务。

## 2. 安装并检查存储

```bash
bash scripts/deploy/install.sh
```

本机拉取 `origin/main`，将该分支的 Git 数据和指定的部署脚本、模板通过 SSH 发送到服务器。远端无需连接 GitHub。本机 `.env`、本地数据和未提交的业务代码不会随 Git 分支上传。请使用可信的 [部署脚本](../../scripts/deploy/manage.sh)。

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

保持 `finance-mcp/` 中的 `main` 分支干净。每次部署使用独立的 Python 环境，`current` 指向当前版本。服务按需创建数据目录。

只需手工维护远端两个私有文件，权限建议为 `600`。安装仅补缺失文件，更新保留原值。

| 文件 | 首次检查 |
| --- | --- |
| `config.yaml` | 参考[配置模板](../../scripts/deploy/config.example.yaml)。`workspace.resource_dir` 相对于 `workspace.root`。使用 NAS 时先挂载并检查实际文件系统、权限和剩余空间，避免挂载丢失后写入本地盘。 |
| `.env` | 参考[凭据模板](../../scripts/deploy/.env.example)。自动生成 `FLOWLLM_TOKEN`。金银日线需要 `GOLD_API_KEY`。Tushare 在远端配置 `TUSHARE_TOKEN`、可信的 `TUSHARE_BASE_URL` 和匹配额度的 `TUSHARE_RPM`。优先使用 HTTPS。 |

本机的 Tushare 凭据不会自动复制。远端也使用每行一个 `KEY=value` 的格式。脚本不挂载 NAS，不迁移旧数据。先验证一个小分区的下载、覆盖和读取，并按[下载指南](tushare/overview.md)检查定时任务。

## 3. 启动与验收

```bash
bash scripts/deploy/manage.sh start
bash scripts/deploy/manage.sh status
bash scripts/deploy/manage.sh verify
```

启动时自动执行验收。`status` 应显示 `ready: true`。`verify` 检查匿名请求返回 401、带令牌的健康状态与版本、本地工作进程、已启用的 MCP 工具列表，以及临时目录的 Parquet 读写。验收不调用行情接口，也不能证明 NAS 已挂载。

从本机访问时，另开终端建立隧道，保留远端回环监听。

```bash
ssh -N -L 127.0.0.1:18080:127.0.0.1:8080 deploy@finance-node
```

客户端使用 `http://127.0.0.1:18080`，MCP 路径为 `/mcp`。通过安全渠道给客户端配置远端的 `FLOWLLM_TOKEN`，详见[鉴权与调度](configuration.md)。改过端口时同步调整隧道。

## 4. 日常维护

### 从 0.2.4 升级到 0.2.5

Finance MCP 0.2.5 使用 FlowLLM 0.4.6 的配置和命令。重建旧环境时请同时指定 `finance-mcp==0.2.4` 和 `flowllm==0.4.5`。FlowLLM 0.4.6 无法加载 0.2.4 的配置。旧版服务仍在运行时，请保留原来的环境和配置，先在独立的 `DEPLOY_ROOT` 安装新版。首次切换不要用新版脚本直接重启旧服务。

1. 参考[配置模板](../../scripts/deploy/config.example.yaml)，将顶层 `workspace_dir` 和 `resource_dir` 移到 `workspace.root` 和 `workspace.resource_dir`。换了启动目录，原来的相对路径就会指向别处。复用数据时请核对实际路径和挂载点。
2. 将定时任务的开关和时间放到 `schedules.<名称>` 下，按[配置指南](configuration.md)核对角色、令牌和端口。在新版私有目录运行 `current/bin/finance-mcp config check --config config.yaml`。检查不会启动采集。
3. 等旧服务任务结束，用旧版脚本停服，再用新版脚本执行 `start` 和 `verify`。同一份数据只运行一套采集服务。需要回退时先停新版，再用旧环境和旧配置启动。

### 同版本配置下的维护

在本机执行 `bash scripts/deploy/manage.sh <操作>`。每次只运行一个维护操作。

| 操作 | 何时使用 |
| --- | --- |
| `check` | 确认连接和目录，适合首次部署前或排障时使用 |
| `status` / `verify` | 查看运行任务，或重新验收服务 |
| `restart` | 修改远端私有配置后重启运行中的服务 |
| `update` | 在服务运行且任务空闲时升级到最新 `origin/main` |
| `stop` / `start` | 维护存储前停止，确认挂载恢复后启动 |

升级和重启都会先校验当前配置，校验失败时原服务继续运行。新进程验收通过后才快进代码并切换 `current`。新进程启动失败时会尝试重启旧环境。此操作不回滚数据和配置。遇到失败先检查 `status`、`service.log` 和 `logs/`，核对端口、令牌和挂载。恢复可用配置后重新验收。代码目录有本地改动或分支分叉时，先保留并处理差异。

脚本后台启动进程，不注册开机自启。机器重启后先确认挂载，再运行 `start` 和 `verify`。

## 5. 将项目代码从 main 发布到服务器

项目代码先进入 `origin/main`，再更新服务。推送本身不会重启服务器。只改文档时无需重启。远端的凭据、私有配置、工作区和临时补数脚本留在 Git 仓库外。

### 本机提交并推送

在本机项目根目录检查分支和差异。下面的命令适用于直接向 `main` 提交的维护者。将示例路径和提交说明换成本次改动，逐项检查暂存内容。

```bash
git status --short --branch
git diff
test "$(git symbolic-ref --short HEAD)" = main
git add -- finance_mcp/components/tushare/aliases.py finance_mcp/steps/tushare/minutes.py \
  finance_mcp/steps/tushare/query.py tests/test_tushare.py
git diff --cached
python -m pytest -q
git commit -m "fix: validate historical minute coverage"
git push origin main
git rev-parse main
```

测试通过后再提交。若通过 PR 合并，合并后执行 `git fetch origin main`，以 `git rev-parse origin/main` 的结果为准。记录要部署的完整提交号。推送被拒时，先同步并检查上游变更，重新测试，避免强推。

### 按安装方式选择一种更新流程

**脚本托管的安装**。本机执行 `bash scripts/deploy/manage.sh check`，若输出 `Managed release True`，继续在本机执行以下命令。脚本在执行时重新拉取最新的 `origin/main`，通过 SSH 传送 Git bundle。核对输出的提交号。手工切换远端代码目录会让它与 `current` 指向的环境不一致。

```bash
bash scripts/deploy/manage.sh status
bash scripts/deploy/manage.sh update
bash scripts/deploy/manage.sh verify
```

**直接从 Git 工作区运行的服务**。适用于服务器能访问 `origin`、服务实际导入该工作区源码的情况。下例假设已有私有启动脚本 `bin/finance-mcp` 和 `bin/start`。按实际路径和进程管理方式替换。若服务安装自 wheel，需先构建并安装目标版本。仅拉取源码无法更新已安装的 wheel。

登录服务器，在同一个 Bash 会话中执行。先检查 NAS 挂载、空闲任务和独立补数进程。避开正在写入的批次。把 `<commit>` 换成本机记录的完整提交号。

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

保存旧提交号和启动方式。遇到本地改动、分支分叉或目标提交不符，先排查。依赖有变化时，先在独立环境验证新版本，保留旧环境。确认任务空闲、依赖兼容后停止服务，等旧进程完全退出再执行快进和启动。

```bash
"$runtime/bin/finance-mcp" daemon stop
```

```bash
git merge --ff-only "$target"
test "$(git rev-parse HEAD)" = "$target"
"$runtime/bin/start"
```

启动就绪后执行以下检查。确认 `ready` 为真、版本和工作进程符合预期，并读取一个已知的 NAS 分区。对照更新前后的定时任务。独立运行的补数或验收进程可能使用自己的代码副本，单独检查其日志和进度。

```bash
"$runtime/bin/finance-mcp" daemon status
"$runtime/bin/finance-mcp" version
"$runtime/bin/finance-mcp" health_check
```

**恢复**。若手工更新后启动或验收失败，停止新进程，确认工作区干净，用 `git checkout --detach "$previous"` 临时恢复旧提交，配回原环境，再启动和验收。修复进入 `main` 后，在下一次维护时停服、执行 `git checkout main` 并按上面的步骤更新。代码回退不会还原已写入的数据。
