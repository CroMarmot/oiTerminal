# Contributing

欢迎提交 Issue 或 Pull Request。参与开发前请先阅读本文。

## 开发环境

需要：

- Python 3.11.5 及以上
- [uv](https://docs.astral.sh/uv/)

安装开发依赖：

```bash
uv sync --group dev
```

本地调试可直接安装为可编辑工具，修改源码后立即生效：

```bash
uv tool install --editable .
```

## 测试与检查

提交前至少运行：

```bash
uv run pytest
uv run ruff check oi_cli2 tests
uv run mypy --ignore-missing-imports oi_cli2/cli/main.py
```

说明：

- 测试以 `tests/` 下的 unit tests 为准，不要求运行端到端测试。
- 自动格式化前请谨慎：`ruff format` 使用 4 空格缩进，会重排现有 2 空格风格代码，非必要不要全量格式化。
- 依赖统一通过 `pyproject.toml` + `uv` 管理，不新增 `requirements.txt`。

## 文档

文档中的修改需要同步更新中文和英文页面（如涉及）。

```bash
uv run --group docs sphinx-build -b html docs docs/_build/html
```

本地实时预览：

```bash
uv run --group docs sphinx-autobuild docs docs/_build/html --port 8001
```

文档依赖要求 Python 3.13 及以上。

## 提交要求

- 改动尽量聚焦，避免在同一提交中混入无关重构。
- 不要提交账号、密码、cookie、`cf_clearance`、bypass 地址或本机绝对路径。
- 涉及命令行行为或配置格式变更时，请同步更新使用文档。
