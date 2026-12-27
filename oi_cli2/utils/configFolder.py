from pathlib import Path
from typing import Optional, Union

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
      raise Exception('Not a oi folder, please run `oi init` first')
    return abs_folder / self.folder_name / file_path

  def get_file_path(self, file_path: PathLike) -> Path:
    abs_folder = self.get_root_folder()
    if abs_folder is None:
      raise Exception('Not a oi folder, please run `oi init` first')
    return abs_folder / file_path

  def resolve_template_path(self, template_path: PathLike) -> Path:
    """解析模板文件路径，兼容相对路径以及来自其他机器的旧绝对路径"""
    expanded = Path(str(template_path).replace('\\', '/')).expanduser()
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
