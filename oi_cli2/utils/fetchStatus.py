from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel, Field

from oi_cli2.utils.configFolder import ConfigFolder
from oi_cli2.utils.settings import LAYOUT


class FetchStatus(BaseModel):
  platform: str
  contest_id: str
  total: int = 0
  succeeded: int = 0
  problems: Dict[str, str] = Field(default_factory=dict)
  updated_at: str = ''

  @property
  def complete(self) -> bool:
    return self.total > 0 and self.succeeded == self.total


def fetch_status_path(config_folder: ConfigFolder, platform: str, contest_id: str) -> Path:
  return config_folder.get_config_file_path(
      Path(LAYOUT.fetched) / platform / str(contest_id) / LAYOUT.fetch_status_file)


def save_fetch_status(config_folder: ConfigFolder, platform: str, contest_id: str,
                      problems: Dict[str, str]) -> FetchStatus:
  status = FetchStatus(
      platform=platform,
      contest_id=str(contest_id),
      total=len(problems),
      succeeded=sum(1 for v in problems.values() if v == 'ok'),
      problems=problems,
      updated_at=datetime.now().isoformat(timespec='seconds'),
  )
  path = fetch_status_path(config_folder, platform, contest_id)
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(status.model_dump_json(indent=2), encoding='utf-8')
  return status


def load_fetch_status(config_folder: ConfigFolder, platform: str,
                      contest_id: str) -> Optional[FetchStatus]:
  path = fetch_status_path(config_folder, platform, contest_id)
  if not path.is_file():
    return None
  try:
    return FetchStatus.model_validate_json(path.read_text(encoding='utf-8'))
  except Exception:
    return None


def load_platform_fetch_statuses(config_folder: ConfigFolder, platform: str) -> Dict[str, FetchStatus]:
  base = config_folder.get_config_file_path(Path(LAYOUT.fetched) / platform)
  if not base.is_dir():
    return {}
  statuses: Dict[str, FetchStatus] = {}
  for contest_dir in base.iterdir():
    if not contest_dir.is_dir():
      continue
    status = load_fetch_status(config_folder, platform, contest_dir.name)
    if status is not None:
      statuses[str(status.contest_id)] = status
  return statuses
