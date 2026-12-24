# 参与 Finance MCP 开发

[English](CONTRIBUTING.md)

可以贡献一个接口、改进一条下载规则，或分享一条能复现的[数据避坑经验](docs/zh/field-notes.md)。即使只改一篇笔记，也能让 Agent 避免一次错误判断。

欢迎用中文或英文[提交 Issue](https://github.com/FlowLLM-AI/finance-mcp/issues/new/choose) 或发起 PR。写一条使用经验、贡献一份数据、改正文档或增加下载 Step，都可以独立提交。

## 分享数据使用经验

把经验写入对应的数据指南，同时更新 `docs/zh/` 和 `docs/en/`。可参考[快讯修订](docs/zh/news.md)、[分钟线写入延迟](docs/zh/klines.md)和 [Tushare 跨表核对](docs/zh/tushare/overview.md)。常见问题可从[数据使用经验](docs/zh/field-notes.md)链接到具体章节。

- 用一个小标题点明现象，注明有关的数据源、字段、单位、市场、时区和日期。
- 写清楚你看到了什么、如何验证、是否受账号权限或版本限制。把观察到的事实和推测分开。
- 说明怎么处理、还存在哪些不确定性。若问题已经修复，补上复核日期和仍受影响的历史区间。

在 [Tushare 数据避坑手册](docs/zh/tushare/pitfalls.md)增加案例时，沿用下面的结构。把示例编号改成下一个未用编号，已有编号保持不变。两种语言使用相同编号、顺序和接口列表。网站会自动把案例链接到相关数据目录，运维日志和私有路径留在本地。

```markdown
### T00 <symptom>

`daily` · `stk_limit`

<date, sample, units, request, observation>

**<action>** <checks, decision, uncertainty>
```

调用方式变化时，同步更新[中文版](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)和[英文版](finance_mcp/builtin/skills/finance-mcp/SKILL.md)的 CLI 示例和 MCP 参数对照，两份文件的技能名都是 `finance-mcp`。FlowLLM 另行[按权限生成指南](docs/zh/agents.md)。每个技能目录只保留 `SKILL.md`。在各公开任务的配置里用 `description` 和 `description_zh` 分别写英文和中文说明。在 [default.yaml](finance_mcp/builtin/config/default.yaml) 中，用 `skill.templates` 配置本地版的中英文引言，用 `skill.examples` 配置共用的示例参数。

## 贡献数据

请说明出处、获取和分发许可、覆盖范围、字段含义、单位、更新频率和修订规则。数据量大或使用受限时，可提供获授权的获取方法和一份小型合成样例。请勿提交密钥、个人信息、缓存、日志或无权分发的原始数据。

## 开发一个新数据源

在[行情目录](finance_mcp/components/market/catalog.json)或[新闻与日历目录](finance_mcp/components/news/catalog.json)中添加记录。采集代码和官网共用这两份定义。Tushare 继续维护独立的[接口定义](finance_mcp/components/tushare/catalog.yaml)和[说明表](docs/data/tushare.csv)。在接口定义中修改请求信息后，运行 `npm run catalog --prefix website` 更新说明表中的六个派生列。

在[默认配置](finance_mcp/builtin/config/default.yaml)的 `components.news` 或 `components.market` 中用目录里的名称绑定后端。已有协议可以直接复用，例如 `fed: {backend: rss}`。新协议在 `providers/` 中实现独立取数函数，在 `backends/` 中继承 `BaseNews` 或 `BaseMarket`，用 `@register` 注册并从 `backends/__init__.py` 导出。

| 项目 | 提交内容 |
| --- | --- |
| 来源 | 稳定的调用名、中英文名称、上游、单位、时区和时间精度 |
| 采集 | 轮询间隔、历史回补能力、密钥、额度、默认启用的计划 |
| 读取 | 一条命令、返回字段、存储路径、缺失情况和中英文指南 |
| 测试 | 用模拟数据检查修订、重复、权限和空结果。构建网站并按调用名搜索 |


在 Linux 或 macOS 上使用 Python 3.11 及以上版本。在仓库根目录运行以下命令。

```sh
pip install -e '.[dev]'
pip check
```

| 文件或目录 | 负责什么 |
| --- | --- |
| [应用入口](finance_mcp/app.py)和[任务配置](finance_mcp/builtin/config/default.yaml) | 注册模块、任务说明、权限和调度 |
| [行情组件](finance_mcp/components/market/)与[新闻组件](finance_mcp/components/news/) | 在内存中取数、解析和校验。各自的 `store.py` 负责存储、合并和读取。 |
| [数据源 Step](finance_mcp/steps/) | 校验参数和权限、选择时间范围、组织下载与读取 |
| [文件工具](finance_mcp/utils/files.py)和 [HTTP 工具](finance_mcp/utils/http.py) | 加锁、原子替换、数据源错误和重试 |
| [Tushare 组件](finance_mcp/components/tushare/pro.py) | [共享请求限流和行情存储](docs/zh/data.md) |
| [内置 Skill](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) | CLI 调用步骤、必要提醒和 MCP 示例 |

1. 参考[应用架构](docs/zh/architecture.md)定义请求模型、稳定的记录标识和时间边界。把网络取数和文件写入分开。
2. 优先复用已有 Step。需要新操作时，用 `@register` 注册 Step，在所属模块的 `__all__` 中导出（参考[新闻模块](finance_mcp/steps/news/__init__.py)），并在默认配置中增加任务。取数或写文件前检查调用者对目标的权限，明确是否在本机服务中开放新任务，内置采集计划默认开启，缺少密钥时跳过相应来源。
3. 测试漏页、重复下载、修订、无效区间和访问越权。同步更新[任务参考](docs/zh/tools.md)、数据源指南和技能。

## 检查与测试

在终端 A 进入临时目录并启动服务。终端 B 进入同一临时目录验证[服务调用](docs/zh/api.md)，停服后回到仓库运行测试。

```sh
cd "$(mktemp -d)"
pwd
finance-mcp start
```

```sh
finance-mcp health_check
finance-mcp news_read source=cls limit=5
finance-mcp daemon stop
```

```sh
python -m pytest -q
python -m pyright
pre-commit run --all-files
```

空工作区应在 `answer.items` 中返回空列表。验证业务行为时使用合成数据。修改阅读进度逻辑后，先通过 HTTP 读一条快讯，重启 Worker，再通过 MCP 确认同一读者能读到下一条。请核对[代码检查](.github/workflows/ci-python-quality.yml)自动修改的内容。

## 预览文档网站

根目录的 README 和贡献指南使用 `_ZH.md` 后缀标记中文版本。`docs/en/` 和 `docs/zh/` 下的指南路径一致，两版互相链接、示例保持同步。[站点构建脚本](website/build.mjs)直接读取这些文件，[官网首页](website/landing.mjs)还会从快速开始和四种接入方式两页提取示例。

新增页面时，在[导航配置](website/navigation.mjs)中登记一次，并同步[标签和侧栏清单](website/README.md)。修改示意图时，编辑[生成脚本](website/figures/)并运行 `npm run figures --prefix website`。在手机宽度和明暗两种主题下检查生成的 SVG。

准备好 Node.js 22 和 Python。构建后打开 `http://127.0.0.1:4178/`。修改后重新构建，无需提交 `website/dist/`。

```sh
npm ci --prefix website --ignore-scripts
npm run build --prefix website
npm test --prefix website
python -m http.server 4178 --bind 127.0.0.1 --directory website/dist
```

检查 SVG 在浅色、深色、手机宽度和减少动态效果时的显示。[文档检查](.github/workflows/ci-docs.yml)验证 PR，[部署流程](.github/workflows/deploy-docs.yml)从 `main` 发布网站。

## 构建与发布

从空的 `dist/` 目录开始。只在 [`_version.py`](finance_mcp/_version.py) 中设置 Finance MCP 的版本号。安装包和运行时都从这里读取。检查脚本要求目录里恰好有一个 wheel 和一个源码包。

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

发布前，在最后一条命令中用 `--tag` 指定计划使用的发布标签。推送到 `main` 会运行检查并部署文档改动。发布 GitHub Release 才会启动发包流程。

[安装检查](.github/scripts/check_installation.py)核对随包安装的配置、数据目录和两份内置 Skill。[发布流程](.github/workflows/release-python.yml)核对标签，把已测试的文件附到 GitHub Release，正式版还会上传到 PyPI。

在 [PR](.github/PULL_REQUEST_TEMPLATE.md) 中说明用户能看到的变化、验证结果和未测试的部分。另见[开发约定](AGENT.md)和[文档首页](docs/zh/index.md)。
