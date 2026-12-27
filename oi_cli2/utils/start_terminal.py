import os
from pathlib import Path
from typing import Union


def start_terminal(folder: Union[str, Path]):
  os.chdir(Path(folder))
  os.system("$SHELL")
