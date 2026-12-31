from typing import List
from enum import Enum

from pydantic import BaseModel, Field

from oi_cli2.model.TestCase import TestCase


class ParsedProblemResult(BaseModel):

  class Status(Enum):
    AC = "AC"
    FAILED = "FAILED"
    NOTVIS = "NOTVIS"

  status: Status = Status.NOTVIS
  title: str = ""
  test_cases: List[TestCase] = Field(default_factory=list)
  id: str = ""
  oj: str = ""
  description: str = ""
  time_limit: str = ""
  mem_limit: str = ""
  url: str = ""
  html: str = ""
  file_path: str = ""
