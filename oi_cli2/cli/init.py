from pathlib import Path

import click
from rich.console import Console

from oi_cli2.utils.configFolder import ConfigFolder
from oi_cli2.utils.settings import LAYOUT

console = Console(color_system="256", style=None)
err_console = Console(color_system="256", style=None, stderr=True)


@click.command()
def init() -> None:
  """Init oi folder."""
  folder = Path(LAYOUT.root)
  root = ConfigFolder(LAYOUT.root).get_root_folder()
  if root is None:
    root = Path.cwd().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    console.print(f"{folder} Created, oi folder inited.")
  else:
    err_console.print(f"{root}/.oiTerminal Exist")

  ignore_entries = [
      f"{LAYOUT.root}/{LAYOUT.secret}/",
  ]
  gitignore = root / ".gitignore"
  content = gitignore.read_text() if gitignore.is_file() else ""
  existing = set(content.splitlines())
  missing = [entry for entry in ignore_entries if entry not in existing]
  if missing:
    prefix = "" if not content or content.endswith("\n") else "\n"
    with gitignore.open("a") as f:
      f.write(prefix + "".join(f"{entry}\n" for entry in missing))
