import json
import logging
from pathlib import Path
from typing import Any, List, Optional, Union

from oi_cli2.utils.configFolder import ConfigFolder


# write through , read through
class JsonFileDB:
  file_path: Path

  def __init__(self, file_path: Union[str, Path], logger: logging.Logger):
    # check exist
    # if not exist create
    self.file_path: Path = Path(file_path)
    self.logger: logging.Logger = logger

  # 不支持class 实例, 需要 调用者处理实例和dict之间转换 出入
  def save(self, col_name: str, obj: Any) -> bool:
    self.file_path.parent.mkdir(parents=True, exist_ok=True)
    if not self.file_path.exists():
      self.file_path.touch()

    with self.file_path.open("r") as json_file:
      try:
        data = json.load(json_file)
      except Exception:
        data = {}

    with self.file_path.open("w") as json_file:
      data[col_name] = obj
      json.dump(data, json_file, indent=2)
    return True

  def load(self, col_name: str) -> Optional[Any]:
    self.file_path.parent.mkdir(parents=True, exist_ok=True)
    if not self.file_path.exists():
      self.file_path.touch()

    with self.file_path.open("r") as json_file:
      try:
        data = json.load(json_file)
      except json.JSONDecodeError:  # empty file or wrong file, type(e).__name__
        data = {}
      except Exception as e:
        raise e

      return data.get(col_name)


class PlatformJsonDB:
  """按平台拆分文件的 JsonFileDB 访问器，路径为 `<root>/<category>/<platform>/<filename>`"""

  def __init__(self, config_folder: ConfigFolder, category: str, filename: str, logger: logging.Logger):
    self.config_folder = config_folder
    self.category = category
    self.filename = filename
    self.logger = logger

  def for_platform(self, platform: str) -> JsonFileDB:
    path = self.config_folder.get_config_file_path(Path(self.category) / platform / self.filename)
    return JsonFileDB(path, self.logger)

  def platforms(self) -> List[str]:
    folder = self.config_folder.get_config_file_path(self.category)
    if not folder.is_dir():
      return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir())

  @property
  def root_folder(self) -> Optional[Path]:
    return self.config_folder.get_root_folder()
