from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict


class FolderState(BaseModel):
  model_config = ConfigDict(extra="ignore")

  oj: str = ""
  id: str = ""
  cid: str = ""
  pid: str = ""
  problem_url: str = ""
  template_alias: str = ""
  source_file: str = ""

  @classmethod
  def load(cls, path: Path) -> Self:
    return cls.model_validate_json(path.read_text(encoding="utf-8"))

  def save(self, path: Path) -> None:
    path.write_text(self.model_dump_json(indent=2), encoding="utf-8")
