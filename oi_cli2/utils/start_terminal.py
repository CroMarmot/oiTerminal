import os
from pathlib import Path
from typing import Union


def start_terminal(folder: Union[str, Path]) -> None:
  os.chdir(Path(folder))
  os.system("$SHELL")
