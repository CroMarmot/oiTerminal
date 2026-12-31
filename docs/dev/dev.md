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

## Lint and formatting

Ruff replaces flake8, yapf, isort, pyupgrade and similar tools. Its configuration is in `pyproject.toml` and enables all lint rules, excluding a few rules that conflict with the formatter.

Check:
```
uv run ruff check oi_cli2 tests
```

Automatically fix issues where possible:
```
uv run ruff check --fix oi_cli2 tests
```

Format:
```
uv run ruff format oi_cli2 tests
```

Note: Ruff's formatter uses 4-space indentation; running it reformats the existing 2-space code.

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
