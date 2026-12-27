# Dev

## Install dependencies

```
uv sync --group dev
```

## Auto test

```
uv run pytest
```

# Coverage test

```
uv run coverage run -m pytest
```

## Coverage report

```
uv run coverage html
```

## Auto formatting

```
uv run yapf --in-place --recursive oiTerminal tests
```

## Build

```
uv build
```

## Install at local for debug

Editable global install (recommended, `oi` available everywhere and picks up local changes):

```
uv tool install --editable .
```

Or run without installing globally:

```
uv sync
uv run oi --help
```

## docs

```
uv run --group docs sphinx-build -b html docs docs/_build/html
```

Live preview:

```
uv run --group docs sphinx-autobuild docs docs/_build/html --port 8001
```

## 历史代码

orphan from 4376a9dd05fd52ca923c9f79c26c964543409d09

## 开发环境 log

development: `export OITERMINAL_ENV=dev`

## mypy static type test

```
uv run mypy oi_cli2/cli/main.py
```

## 自动补全

`~/.bashrc` 中增加

```bashrc
source /<your source code path>/auto-completion/ot-auto-completion.sh
```
