venv:
	uv sync --group dev

test:
	uv run pytest

cov-html:
	uv run coverage run -m pytest && uv run coverage html

cov:
	uv run coverage run -m pytest && uv run coverage report
