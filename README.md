# oiTerminal

[User Doc](https://cromarmot.github.io/oiTerminal/usage0.2/index.html) | [中文版](https://cromarmot.github.io/oiTerminal/zh/usage0.2/index.html)

## 安装

```bash
uv tool install yxr-oi-cli
```

开发模式（全局安装并使用本地源码，修改即时生效）：

```bash
uv tool install --editable .
```

## 本地文档

```bash
uv run --group docs sphinx-autobuild docs docs/_build/html --port 8001
```

浏览器打开 http://127.0.0.1:8001 ，修改文档后自动刷新。
