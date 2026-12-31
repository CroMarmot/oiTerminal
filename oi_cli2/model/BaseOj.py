from collections.abc import AsyncIterator
from typing import Any

from oi_cli2.model.LangKV import LangKV
from oi_cli2.model.ParseProblemResult import ParsedProblemResult
from oi_cli2.model.ProblemMeta import ContestMeta, ProblemMeta
from oi_cli2.model.Result import SubmissionResult


class BaseOj:

  def __init__(self):
    pass

  async def init(self) -> None:
    pass

  async def deinit(self) -> None:
    pass

  def problem_by_id(self, problem_id: str) -> ParsedProblemResult:
    raise NotImplementedError

  async def async_problem(self, problem: ProblemMeta) -> ParsedProblemResult:
    raise NotImplementedError

  def problem(self, problem: ProblemMeta) -> ParsedProblemResult:
    raise NotImplementedError

  def login_website(self, force: bool = False) -> bool:
    raise NotImplementedError

  def reg_contest(self, cid: str) -> bool:
    raise NotImplementedError

  def submit_code(self, problem_url: str, language_id: str, code_path: str) -> bool | Any:
    raise NotImplementedError

  # 抽象接口参数固定，供子类实现使用
  async def async_get_result_yield(
      self,
      problem_url: str,  # noqa: ARG002
      time_gap: float = 1,  # noqa: ARG002
  ) -> AsyncIterator[SubmissionResult]:
    raise NotImplementedError
    yield 0

  def get_language(self) -> LangKV:
    raise NotImplementedError

  def print_contest_list(self) -> bool:
    raise NotImplementedError

  def print_friends_standing(self, cid: str) -> None:
    raise NotImplementedError

  async def async_get_contest_meta(self, cid: str) -> ContestMeta:
    raise NotImplementedError

  def get_contest_meta(self, cid: str) -> ContestMeta:
    raise NotImplementedError

  @staticmethod
  def account_required() -> bool:
    raise NotImplementedError

  @staticmethod
  def support_contest() -> bool:
    raise NotImplementedError

  def cid2url(self, cid: str) -> str:
    raise NotImplementedError
