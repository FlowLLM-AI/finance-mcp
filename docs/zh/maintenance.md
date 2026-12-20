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
| `config.yaml` | 参考[配置模板](../../scripts/deploy/config.example.yaml)。`resource_dir` 相对于 `workspace_dir`。使用 NAS 时先挂载并检查实际文件系统、权限和剩余空间，避免挂载丢失后写入本地盘。 |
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

在本机执行 `bash scripts/deploy/manage.sh <操作>`。每次只运行一个维护操作。

| 操作 | 何时使用 |
| --- | --- |
| `check` | 确认连接和目录，适合首次部署前或排障时使用 |
| `status` / `verify` | 查看运行任务，或重新验收服务 |
| `restart` | 修改远端私有配置后重启运行中的服务 |
| `update` | 在服务运行且任务空闲时升级到最新 `origin/main` |
| `stop` / `start` | 维护存储前停止，确认挂载恢复后启动 |

升级先构建并检查新环境，再停旧服务。新进程验收通过后才快进代码并切换 `current`。新进程启动失败时会尝试重启旧环境。此操作不回滚数据和配置。遇到失败先检查 `status`、`service.log` 和 `logs/`，核对端口、令牌和挂载。恢复可用配置后重新验收。代码目录有本地改动或分支分叉时，先保留并处理差异。

脚本后台启动进程，不注册开机自启。机器重启后先确认挂载，再运行 `start` 和 `verify`。
