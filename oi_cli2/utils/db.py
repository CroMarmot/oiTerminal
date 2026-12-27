import json
import logging
from pathlib import Path
from typing import Any, Optional, Union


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
