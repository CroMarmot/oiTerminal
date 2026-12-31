import os
from pathlib import Path


def start_terminal(folder: str | Path) -> None:
  os.chdir(Path(folder))
  # 启动用户默认 shell 是该命令的预期行为
  os.system("$SHELL")  # noqa: S605
