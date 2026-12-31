from pathlib import Path
from typing import Optional, Tuple, Union

from oi_cli2.utils.settings import LAYOUT

PathLike = Union[str, Path]

# recursive search folder_name in dirpath and it's parent path


class ConfigFolder(object):

  def __init__(self, folder_name: str):
    self.folder_name = folder_name

  def get_root_folder(self) -> Optional[Path]:
    abs_path = Path.cwd().resolve()
    while True:
      if (abs_path / self.folder_name).is_dir():
        return abs_path
      parent_path = abs_path.parent
      # Root folder's parent = Root folder
      if parent_path == abs_path:
        return None
      abs_path = parent_path

  def get_config_file_path(self, file_path: PathLike) -> Path:
    abs_folder = self.get_root_folder()
    if abs_folder is None:
      raise Exception("Not a oi folder, please run `oi init` first")
    return abs_folder / self.folder_name / file_path

  def get_file_path(self, file_path: PathLike) -> Path:
    abs_folder = self.get_root_folder()
    if abs_folder is None:
      raise Exception("Not a oi folder, please run `oi init` first")
    return abs_folder / file_path

  def log_path(self) -> Path:
    return self.get_config_file_path(Path(LAYOUT.logs) / LAYOUT.log_file)

  def resolve_problem_dirs(self) -> Tuple[Path, Path, Path]:
    """根据当前代码目录 `dist/<Platform>/<cid>/<pid>` 解析 (代码目录, 拉取目录, 缓存目录)"""
    root = self.get_root_folder()
    if root is None:
      raise Exception("Not a oi folder, please run `oi init` first")
    code_dir = Path.cwd().resolve()
    try:
      rel = code_dir.relative_to(root)
    except ValueError:
      raise Exception(f"Current folder [{code_dir}] is not inside oi root [{root}]")
    parts = rel.parts
    if len(parts) < 4 or parts[0] != LAYOUT.dist:
      raise Exception(f"Run in a problem folder like {LAYOUT.dist}/<Platform>/<cid>/<pid>, got [{rel}]")
    key = Path(*parts[1:])
    fetched_dir = self.get_config_file_path(Path(LAYOUT.fetched) / key)
    cache_dir = self.get_config_file_path(Path(LAYOUT.cache) / key)
    return code_dir, fetched_dir, cache_dir

  def resolve_contest_from_cwd(self) -> Optional[Tuple[str, str]]:
    """从当前目录 `dist/<Platform>/<cid>[/<pid>]` 反向解析 (平台, 比赛 ID)"""
    root = self.get_root_folder()
    if root is None:
      return None
    try:
      rel = Path.cwd().resolve().relative_to(root)
    except ValueError:
      return None
    parts = rel.parts
    if len(parts) < 3 or parts[0] != LAYOUT.dist:
      return None
    return parts[1], parts[2]

  def resolve_template_path(self, template_path: PathLike) -> Path:
    """解析模板文件路径，兼容相对路径以及来自其他机器的旧绝对路径"""
    expanded = Path(str(template_path).replace("\\", "/")).expanduser()
    if expanded.is_absolute():
      if expanded.exists():
        return expanded
      # 旧配置可能保存了其他机器/目录下的绝对路径，按 .oiTerminal 之后的部分映射到当前配置目录
      parts = expanded.parts
      if self.folder_name in parts:
        idx = len(parts) - 1 - parts[::-1].index(self.folder_name)
        rel = Path(*parts[idx + 1:]) if idx + 1 < len(parts) else Path()
        candidate = self.get_config_file_path(rel)
        if candidate.exists():
          return candidate
      return expanded
    candidate = self.get_file_path(expanded)
    if candidate.exists():
      return candidate
    candidate = self.get_config_file_path(expanded)
    if candidate.exists():
      return candidate
    return self.get_file_path(expanded)
