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

同步更新[中文](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md)和[英文](finance_mcp/builtin/skills/finance-mcp/SKILL.md)的 CLI 示例和 MCP 参数对照。两份 Skill 都用 `name: finance-mcp`，每个目录只保留 `SKILL.md`。在插件清单中同时维护公开任务的 `description` 和 `description_zh`。

## 贡献数据

请说明出处、获取和分发许可、覆盖范围、字段含义、单位、更新频率和修订规则。数据量大或使用受限时，可提供获授权的获取方法和一份小型合成样例。请勿提交密钥、个人信息、缓存、日志或无权分发的原始数据。

## 开发一个新数据源

在[行情目录](finance_mcp/plugins/market/resources/catalog.json)或[新闻与日历目录](finance_mcp/plugins/news/resources/catalog.json)中添加记录。采集代码和官网共用这两份定义。Tushare 继续维护独立的[接口定义](finance_mcp/plugins/tushare/resources/catalog.yaml)和[说明表](docs/data/tushare.csv)。在接口定义中修改请求信息后，运行 `npm run catalog --prefix website` 更新说明表中的六个派生列。

在[新闻插件](finance_mcp/plugins/news/plugin.yaml)或[行情插件](finance_mcp/plugins/market/plugin.yaml)的 `defaults.components` 中以目录名称绑定实例，并加入对应 Step 的 `refs`。优先复用已有后端，例如 `fed: {backend: rss}`。新协议在 `providers/` 中实现独立取数函数，在 `components/base.py` 同级模块中继承 `BaseNews` 或 `BaseMarket`，用 `@register` 声明后端，把定义它的模块（例如 `components.cls`）加入清单的 `backends`。

| 项目 | 提交内容 |
| --- | --- |
| 来源 | 稳定的调用名、中英文名称、上游、单位、时区和时间精度 |
| 采集 | 轮询间隔、历史回补能力、密钥、额度、默认启用的计划 |
| 读取 | 一条命令、返回字段、存储路径、缺失情况和中英文指南 |
| 测试 | 用模拟数据检查修订、重复、权限和空结果。构建网站并按调用名搜索 |

## 准备开发环境

在 Linux 或 macOS 上使用 Python 3.11 及以上版本。在仓库根目录运行以下命令。

应用和插件从 `reme.app` 导入框架接口。开发环境与发布检查都按 [pyproject.toml](pyproject.toml) 安装 `reme-ai[core]>=0.5.0,<0.6`。应用开发示例见 [FlowLLM 框架手册](https://flowllm-ai.github.io/flowllm/zh/)。

如果软件源中还没有兼容的 `reme-ai`，请先安装本地构建的 ReMe 0.5 wheel。常规 CI 会从[固定的 ReMe 提交](.github/actions/reme/action.yml)构建候选 wheel，供 pip 解析依赖。发布检查仅使用软件源中的版本。 最低版本检查约束为 `reme-ai==0.5.0`。pip 的约束文件不接受可选依赖组，因此由应用 wheel 声明 `core`。

```sh
python -m pip install -e '.[dev]'
python -m pip check
```

| 文件或目录 | 负责什么 |
| --- | --- |
| [应用入口](finance_mcp/core/application.py)和[插件清单](finance_mcp/plugins/) | 后端模块、任务说明、开放范围和调度 |
| [行情组件](finance_mcp/plugins/market/)与[新闻组件](finance_mcp/plugins/news/) | 在内存中取数、解析和校验。各自的 `store.py` 负责存储、合并和读取。 |
| [数据源 Step](finance_mcp/plugins/) | 校验参数和已配置的目标、选择时间范围、组织下载与读取 |
| [文件工具](finance_mcp/core/files.py)和 [HTTP 工具](finance_mcp/core/http.py) | 加锁、原子替换、数据源错误和重试 |
| [Tushare 组件](finance_mcp/plugins/tushare/components/pro.py) | [共享请求限流和行情存储](docs/zh/data.md) |
| [内置 Skill](finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) | CLI 调用步骤、必要提醒和 MCP 示例 |

1. 参考[应用架构](docs/zh/architecture.md)定义请求模型、稳定的记录标识和时间边界。把网络取数和文件写入分开。
2. 复用已有 Step，读写前校验所有目标。内部任务设置 `expose: false`，缺少上游密钥时跳过相关采集。
3. 测试漏页、重复下载、修订、无效区间和未配置的目标。同步更新[任务参考](docs/zh/tools.md)、数据源指南和技能。

## 检查与测试

在终端 A 启动仅含新闻插件的临时服务。以下命令关闭该插件的两项定时采集，无需访问数据源。

```sh
cd "$(mktemp -d)"
pwd
finance-mcp start 'plugins=["finance-news"]' \
  schedules.finance-news.news_poll_cron.enabled=false \
  schedules.finance-news.news_calendar_cron.enabled=false
```

在终端 B 激活相同环境，进入刚才打印的临时目录。`items` 应为空。

```sh
finance-mcp health_check
finance-mcp news_read source=cls limit=5
finance-mcp daemon stop
```

回到仓库根目录运行以下检查。

```sh
python -m pytest tests -q --cov
python .github/scripts/check_examples.py
python -m pyright
pre-commit run --all-files
```

单独验证 Tushare 采集、审计与发布时运行 `python -m pytest tests/tushare -q`。[示例检查脚本](.github/scripts/check_examples.py)离线校验文档中的请求和部署配置。[代理测试](tests/test_proxy.py)只向内存中的模拟服务转发。

验证业务行为时使用合成数据。修改阅读进度逻辑后，先通过 HTTP 读一条快讯，重启 Worker，再通过 MCP 确认同一读者能读到下一条。请核对[代码检查](.github/workflows/ci-python-quality.yml)自动修改的内容。

## 预览文档网站

根目录的 README 和贡献指南使用 `_ZH.md` 后缀标记中文版本。`docs/en/` 和 `docs/zh/` 下的指南路径一致，两版互相链接、示例保持同步。[站点构建脚本](website/build.mjs)直接读取这些文件，[官网首页](website/landing.mjs)还会从快速开始和四种接入方式两页提取示例。

新增页面时，只需在[导航定义](website/navigation.mjs)登记一次。修改图表时更新[生成脚本](website/figures/)，在仓库根目录运行 `npm run figures --prefix website`。图中所有文字使用英文。按[网站指南](website/README.md)构建、测试和预览，检查明暗主题、手机宽度和减少动态效果的设置。

[文档检查](.github/workflows/ci-docs.yml)验证 PR，[部署流程](.github/workflows/deploy-docs.yml)从 `main` 发布网站。

## 构建与发布

从空的 `dist/` 目录开始。只在 [`_version.py`](finance_mcp/_version.py) 中设置 Finance MCP 的版本号。安装包和运行时都从这里读取。检查脚本要求目录里恰好有一个 wheel 和一个源码包。

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

发布前，在最后一条命令中用 `--tag` 指定计划使用的发布标签。推送到 `main` 会运行检查并部署文档改动。发布 GitHub Release 才会启动发包流程。

[安装检查](.github/scripts/check_installation.py)核对随包安装的注册模块、配置、数据目录和两份内置 Skill，并逐个验证插件能否独立加载。[发布流程](.github/workflows/release-python.yml)核对标签，把已测试的文件附到 GitHub Release，正式版还会上传到 PyPI。

在 [PR](.github/PULL_REQUEST_TEMPLATE.md) 中说明用户能看到的变化、验证结果和未测试的部分。另见[开发约定](AGENTS.md)和[文档首页](docs/zh/index.md)。
