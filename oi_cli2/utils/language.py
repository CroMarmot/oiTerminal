import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel, Field

from oi_cli2.utils.configFolder import ConfigFolder
from oi_cli2.utils.settings import LAYOUT


class LangCache(BaseModel):
  platform: str
  updated_at: str
  languages: Dict[str, str] = Field(default_factory=dict)


class LanguageManager:
  """管理平台语言 ID 的本地缓存，路径为 .oiTerminal/cache/<Platform>/lang.json"""

  def __init__(self, config_folder: ConfigFolder, logger: logging.Logger) -> None:
    self.config_folder = config_folder
    self.logger = logger

  def get_cache_path(self, platform: str) -> Path:
    return self.config_folder.get_config_file_path(Path(LAYOUT.cache) / platform / LAYOUT.lang_file)

  def load(self, platform: str) -> Optional[LangCache]:
    path = self.get_cache_path(platform)
    if not path.is_file():
      return None
    try:
      data = json.loads(path.read_text(encoding="utf-8"))
      cache = LangCache.model_validate(data)
      if not cache.languages:
        self.logger.warning(f"Language cache [{path}] is empty, ignoring")
        return None
      return cache
    except Exception as e:
      self.logger.warning(f"Failed to load language cache [{path}]: {e}")
      return None

  def save(self, platform: str, languages: Dict[str, str], updated_at: Optional[str] = None) -> LangCache:
    cleaned: Dict[str, str] = {}
    for key, value in languages.items():
      if key is None or value is None:
        continue
      key_str = str(key).strip()
      value_str = str(value).strip()
      if not key_str or not value_str:
        continue
      cleaned[key_str] = value_str
    if not cleaned:
      raise ValueError(f"Empty language list for {platform}, cache not updated")
    if updated_at is None:
      updated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    cache = LangCache(platform=platform, updated_at=updated_at, languages=cleaned)

    path = self.get_cache_path(platform)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
      tmp_path.write_text(json.dumps(cache.model_dump(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
      os.replace(tmp_path, path)
    except Exception:
      try:
        tmp_path.unlink()
      except OSError:
        pass
      raise
    return cache

  @staticmethod
  def format_updated_at(cache: LangCache) -> str:
    try:
      return datetime.fromisoformat(cache.updated_at).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
      return cache.updated_at

  def validate(self, platform: str, lang_id: str, source: str) -> bool:
    """检查本地模板/state 使用的语言 ID 是否存在于本地缓存中，仅告警不中断"""
    cache = self.load(platform)
    if cache is None:
      self.logger.warning(
          f"No cached language list for {platform}. Run `oi lang {platform} --update` to fetch it.")
      return False
    if str(lang_id) not in cache.languages:
      self.logger.warning(
          f"Language id [{lang_id}] from {source} not found in cached {platform} language list "
          f"(updated {self.format_updated_at(cache)}). "
          f"Run `oi lang {platform} --update` to refresh.")
      return False
    return True
