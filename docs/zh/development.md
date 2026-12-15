# 开发与验证

[English](../en/development.md)

在仓库根目录安装开发依赖。本地测试和 GitHub Actions 均使用已发布的 FlowLLM 包。

```sh
pip install -e '.[dev]'
pip check
pre-commit run --all-files
python -m pyright
python -m pytest tests -q --cov
```

[集成测试](../../tests/integration/test_collection.py)启动本地模拟数据源，在采集过程中重启 Worker，并检查恢复结果。真实数据源的凭据与权限需要单独验证。

## 构建安装包

使用空的 `dist/` 目录。[版本文件](../../finance_mcp/_version.py)统一提供运行时、安装包和网站版本。[CI](../../.github/workflows/unittest.yml) 从源码包构建 wheel，并在仓库外测试。

```sh
python -m build
python -m twine check --strict dist/*
python .github/scripts/check_distributions.py
```

## 文档站点

编辑根目录的 README、贡献指南，或 `docs/en` 和 `docs/zh` 下的对应页面。网站构建时直接读取这些文档。主分支的文档改动通过 [GitHub Pages](../../.github/workflows/deploy-docs.yml) 部署。发布正式 GitHub Release 才会触发 [PyPI 发布](../../.github/workflows/python-publish.yml)。

```sh
npm ci --ignore-scripts --prefix website
npm run build --prefix website
npm test --prefix website
```

## 克隆量徽章

[徽章](../figure/clones.svg)展示上次刷新时近 14 天的克隆次数。可使用已获授权的 GitHub CLI 执行 `python .github/scripts/update_clone_badge.py`。[定时刷新](../../.github/workflows/clone-badge.yml)需要具备仓库管理只读权限的 `FINANCE_MCP_TRAFFIC_TOKEN`，未配置时保留上次结果。
