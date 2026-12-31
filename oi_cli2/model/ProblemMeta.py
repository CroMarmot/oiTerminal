from enum import StrEnum

from pydantic import BaseModel, Field


class E_STATUS(StrEnum):
  NOT_SUBMITTED = ""
  AC = "AC"
  ERROR = "ERROR"


class ProblemMeta(BaseModel):
  id: str = ""
  url: str = ""
  name: str = ""
  passed: str = ""  # number of passed submission in contest
  score: int = 0
  status: E_STATUS = E_STATUS.NOT_SUBMITTED
  time_limit_msec: int = 0  # ms
  memory_limit_kb: int = 0  # mb
  contest_id: str = ""

  def __repr__(self) -> str:
    res = ""
    res += "{"
    for key in self.__dict__:
      res += f"[{key}:{self.__dict__[key]}]"
    res += "}"
    return res


class ContestMeta(BaseModel):
  id: str = ""
  url: str = ""
  problems: list[ProblemMeta] = Field(default_factory=list)
