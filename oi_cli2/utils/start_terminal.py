import os
from pathlib import Path


def start_terminal(folder: str | Path) -> None:
  os.chdir(Path(folder))
  os.system("$SHELL")
