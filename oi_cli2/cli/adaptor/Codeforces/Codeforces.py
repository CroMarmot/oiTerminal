import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Coroutine
from pathlib import Path
from typing import Any, TypeVar

from codeforces_core.account import async_fetch_logged_in, async_login
from codeforces_core.contest_list import async_contest_list
from codeforces_core.contest_meta import ProblemMeta as InnerProblemMeta
from codeforces_core.contest_meta import async_contest_meta
from codeforces_core.contest_register import RegisterResultMsg, async_register
from codeforces_core.contest_standing import async_friends_standing
from codeforces_core.interfaces.AioHttpHelper import AioHttpHelperInterface
from codeforces_core.language import async_language
from codeforces_core.problem import async_problem
from codeforces_core.submit import (
  SubmissionPageResult,
  SubmissionStatus,
  SubmissionWSResult,
  async_fetch_submission_page,
  async_submit,
  transform_submission,
)
from codeforces_core.url import pid2split, pid2url, problem_url_parse
from codeforces_core.websocket import create_contest_ws_task_yield
from requests.exceptions import ConnectTimeout, ReadTimeout

from oi_cli2.cli.adaptor.Codeforces.CodeforcesAdaptor import CodeforcesRequestError
from oi_cli2.cli.adaptor.Codeforces.contestList import print_data as print_contest_list_data
from oi_cli2.cli.adaptor.Codeforces.standing import print_data as print_standing_data
from oi_cli2.cli.constant import APP_NAME, CIPHER_KEY
from oi_cli2.core.DI import DI_CFG
from oi_cli2.model.Account import Account
from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.model.LangKV import LangKV
from oi_cli2.model.ParseProblemResult import ParsedProblemResult
from oi_cli2.model.ProblemMeta import E_STATUS, ContestMeta, ProblemMeta
from oi_cli2.model.Result import SubmissionResult
from oi_cli2.model.TestCase import TestCase

# from oi_cli2.utils.async2sync import iter_over_async
from oi_cli2.utils.enc import AESCipher
from oi_cli2.utils.fetchStatus import load_platform_fetch_statuses
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2

T = TypeVar("T")

INVALID_CREDENTIALS_INDICATORS = (
    "invalid handle/email or password",
    "invalid handle or password",
    "for__password",
    "invalid password",
)

TERMINAL_SUBMISSION_STATUSES = (
    SubmissionStatus.AC,
    SubmissionStatus.WA,
    SubmissionStatus.TLE,
    SubmissionStatus.MLE,
    SubmissionStatus.RE,
    SubmissionStatus.CE,
    SubmissionStatus.IDLE,
    SubmissionStatus.HACKED,
    SubmissionStatus.SKIPPED,
)


def _is_invalid_credentials_html(html: str | None) -> bool:
  if not html:
    return False
  lowered = html.lower()
  return any(indicator in lowered for indicator in INVALID_CREDENTIALS_INDICATORS)


class Codeforces(BaseOj):

  def __init__(self, http_util: AioHttpHelperInterface, logger: logging.Logger, account: Account) -> None:
    super().__init__()
    if account is None:
      msg = "Account is required"
      raise ValueError(msg)
    self._base_url = "https://codeforces.com/"
    self.logger: logging.Logger = logger
    self.account: Account = account
    self.http = http_util
    self.api_sub_logger: logging.Logger = logging.getLogger(f"{APP_NAME}.yxr-cf-core")
    self.login_fail_reason: str | None = None

  async def init(self) -> None:
    await self.http.open_session()

  async def deinit(self) -> None:
    await self.http.close_session()

  def pid2url(self, problem_id: str) -> str:
    return self._base_url[:-1] + pid2url(problem_id)

  def pid2file_path(self, problem_id: str) -> str:
    contest_id, problem_key = pid2split(problem_id)
    return str(Path(contest_id) / problem_key)

  def problem_by_id(self, problem_id: str) -> ParsedProblemResult:
    return self.async_2_sync_session_wrap(lambda: self.async_problem_by_id(problem_id))

  async def async_problem_by_id(self, problem_id: str) -> ParsedProblemResult:
    contest_id, problem_key = pid2split(problem_id)
    self.logger.debug(f"{problem_id} => {contest_id}, {problem_key}")

    result = await async_problem(http=self.http, contest_id=contest_id, level=problem_key)

    return ParsedProblemResult(
        status=ParsedProblemResult.Status.NOTVIS,  # TODO for show progress
        title=result.title,
        test_cases=list(map(lambda x: TestCase(in_data=x.in_data, out_data=x.out_data), result.test_cases)),
        id=problem_id,
        oj=Codeforces.__name__,
        description=result.description,
        time_limit=result.time_limit,
        mem_limit=result.mem_limit,
        url=self.pid2url(problem_id),
        html=result.html,
        file_path=self.pid2file_path(problem_id))

  def problem(self, problem: ProblemMeta) -> ParsedProblemResult:
    return self.problem_by_id(problem.contest_id + problem.id)

  async def async_problem(self, problem: ProblemMeta) -> ParsedProblemResult:
    return await self.async_problem_by_id(problem.contest_id + problem.id)

  def login_website(self, force: bool = False) -> bool:  # return successful
    return self.async_2_sync_session_wrap(lambda: self.async_login_website(force=force))

  # Force: true/false login whatever login before
  # TODO 逻辑还是有点问题，要实现支持
  #  - 未登录 => 登录
  #  - 已登录 => 不操作
  #  强制:
  #   - 未登录 => 登录
  #   - 已登录 => 取消cookies等 强制登录
  async def async_login_website(self, force: bool = False) -> bool:  # return successful
    if hasattr(self.http, "cloudflare_blocked"):
      self.http.cloudflare_blocked = False
    self.login_fail_reason = None
    if not force:
      # try using cookies
      self.logger.info("Checking Log in")
      try:
        if await self.async_is_login():
          self.logger.info(f"{self.account.account} is Logged in {Codeforces.__name__}")
          return True
      except (ReadTimeout, ConnectTimeout) as e:
        self.logger.exception(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
      except CodeforcesRequestError:
        if getattr(self.http, "cloudflare_blocked", False):
          self.logger.debug("Cloudflare challenge detected during login check")
        else:
          self.login_fail_reason = "request_error"
          self.logger.exception("Request error while checking login")
          return False
      except Exception:
        if getattr(self.http, "cloudflare_blocked", False):
          self.logger.debug("Cloudflare challenge detected during login check")
        else:
          self.logger.exception("Unexpected error while checking login")

    try:
      self.logger.debug(f"{self.account.account} Logining {Codeforces.__name__}")

      result = await async_login(http=self.http,
                                 handle=self.account.account,
                                 password=AESCipher(CIPHER_KEY).decrypt(self.account.password))
    except (ReadTimeout, ConnectTimeout) as e:
      self.logger.exception(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
    except CodeforcesRequestError:
      if getattr(self.http, "cloudflare_blocked", False):
        self.login_fail_reason = "cloudflare"
        self.logger.debug("Cloudflare challenge detected during login")
      else:
        self.login_fail_reason = "request_error"
        self.logger.exception("Request error during login")
    except Exception:
      if getattr(self.http, "cloudflare_blocked", False):
        self.login_fail_reason = "cloudflare"
        self.logger.debug("Cloudflare challenge detected during login")
      else:
        self.logger.exception("Unexpected error during login")
    else:
      if result.success:
        return True
      if getattr(self.http, "cloudflare_blocked", False):
        self.login_fail_reason = "cloudflare"
      elif _is_invalid_credentials_html(result.html):
        self.login_fail_reason = "invalid_credentials"
      else:
        self.login_fail_reason = "unknown"
      return False

    return False

  def _is_login(self) -> bool:
    return self.async_2_sync_session_wrap(lambda: self.async_is_login())

  async def async_is_login(self) -> bool:
    ok, html_data = await async_fetch_logged_in(self.http, login_url="/")
    return ok

  def reg_contest(self, contest_id: str) -> bool:
    return self.async_2_sync_session_wrap(lambda: self.async_reg_contest(contest_id))

  async def async_reg_contest(self, contest_id: str) -> bool:
    if not await self.async_login_website():
      raise Exception("Login Failed")
    result = await async_register(http=self.http, contest_id=contest_id)
    return result.msg == RegisterResultMsg.AlreadyRegistered or result.msg == RegisterResultMsg.HaveBeenRegistered

  def submit_code(self, problem_url: str, language_id: str, code_path: str) -> bool:
    # https://codeforces.com/contest/1740/problem/G
    contest_id, problem_key = problem_url_parse(problem_url)
    sid = contest_id + problem_key
    return self.async_2_sync_session_wrap(lambda: self.async_submit_code(sid, language_id, code_path))

  # TODO move sid out as just Syntactic sugar
  async def async_submit_code(self, sid: str, language_id: str, code_path: str) -> bool:
    if not await self.async_login_website():
      raise Exception("Login Failed")
    contest_id, problem_key = pid2split(sid)
    self.logger.debug(f"{contest_id},{problem_key}")

    submit_id, resp = await async_submit(http=self.http,
                                         contest_id=contest_id,
                                         level=problem_key,
                                         file_path=code_path,
                                         lang_id=language_id,
                                         logger=self.api_sub_logger)
    self.logger.debug(f"submit_id = {submit_id}")
    if not submit_id and isinstance(resp, str) and "Choose valid language" in resp:
      # TODO: move invalid-language error detection to codeforces_core as an enum error type
      self.logger.warning("Codeforces rejected the language id; updating cached language list...")
      await self._auto_sync_language_cache()
    return bool(submit_id)

  async def _auto_sync_language_cache(self) -> None:
    try:
      languages = await self.async_get_language()
      manager = LanguageManager(Provider2().get(DI_CFG), self.logger)
      cache = manager.save(type(self).__name__, languages)
      self.logger.warning(
          f"Language list for {type(self).__name__} updated ({len(cache.languages)} languages). "
          "Please update template/state.json language id and retry submit.")
    except Exception as e:  # noqa: BLE001
      # 语言缓存同步为 best-effort，失败不得中断提交流程
      self.logger.warning(f"Failed to update language list for {type(self).__name__}: {e}")

  async def async_get_result_yield(self, problem_url: str, time_gap: float = 2) -> AsyncIterator[SubmissionResult]:
    contest_id, problem_key = problem_url_parse(problem_url)

    page_status_map = {
        SubmissionStatus.PENDING: SubmissionResult.Status.PENDING,
        SubmissionStatus.RUNNING: SubmissionResult.Status.RUNNING,
        SubmissionStatus.AC: SubmissionResult.Status.AC,
        SubmissionStatus.WA: SubmissionResult.Status.WA,
        SubmissionStatus.TLE: SubmissionResult.Status.TLE,
        SubmissionStatus.MLE: SubmissionResult.Status.MLE,
        SubmissionStatus.RE: SubmissionResult.Status.RE,
        SubmissionStatus.CE: SubmissionResult.Status.CE,
        SubmissionStatus.IDLE: SubmissionResult.Status.IDLE,
        SubmissionStatus.UNKNOWN: SubmissionResult.Status.UNKNOWN,
    }

    # TODO move more parse inside codeforces-core ? cf是出错中断形式,状态+数量
    def page_result_transform(res: SubmissionPageResult) -> SubmissionResult:
      self.logger.debug("page res:" + str(res))
      cur_status = page_status_map.get(res.status, SubmissionResult.Status.UNKNOWN)
      if cur_status == SubmissionResult.Status.UNKNOWN and res.status not in (SubmissionStatus.HACKED,
                                                                              SubmissionStatus.SKIPPED):
        self.logger.error("NOT HANDLE PAGE:" + str(res.verdict))

      if res.url.startswith("/"):
        res.url = self._base_url[:-1] + res.url

      return SubmissionResult(id=res.id,
                              cur_status=cur_status,
                              time_note=res.time_ms + " ms",
                              mem_note=str(int(res.mem_bytes) / 1000) + " kb",
                              url=res.url,
                              msg_txt=res.verdict)

    ws_status_map = {
        SubmissionStatus.PENDING: SubmissionResult.Status.PENDING,
        SubmissionStatus.RUNNING: SubmissionResult.Status.RUNNING,
        SubmissionStatus.AC: SubmissionResult.Status.AC,
        SubmissionStatus.WA: SubmissionResult.Status.WA,
        SubmissionStatus.TLE: SubmissionResult.Status.TLE,
        SubmissionStatus.MLE: SubmissionResult.Status.MLE,
        SubmissionStatus.RE: SubmissionResult.Status.RE,
        SubmissionStatus.CE: SubmissionResult.Status.CE,
        SubmissionStatus.IDLE: SubmissionResult.Status.IDLE,
        SubmissionStatus.UNKNOWN: SubmissionResult.Status.UNKNOWN,
    }

    # TODO move more parse inside codeforces-core ?
    def ws_result_transform(res: SubmissionWSResult) -> SubmissionResult:
      cur_status = ws_status_map.get(res.status, SubmissionResult.Status.UNKNOWN)
      if cur_status == SubmissionResult.Status.UNKNOWN and res.status not in (SubmissionStatus.HACKED,
                                                                              SubmissionStatus.SKIPPED):
        self.logger.error("NOT HANDLE WS:" + str(res.msg))

      msg_txt = str(res.testcases)
      if cur_status in [SubmissionResult.Status.AC, SubmissionResult.Status.WA]:
        msg_txt = f"{res.passed}/{res.testcases}"

      return SubmissionResult(
          id=str(res.submit_id),
          cur_status=cur_status,
          time_note=str(res.ms) + " ms",
          mem_note=str(int(res.mem) / 1000) + " kb",
          url=f"{self._base_url}contest/{res.contest_id}/submission/{res.submit_id}",
          msg_txt=msg_txt,
      )

    # TODO visit page without ws first
    results = await async_fetch_submission_page(http=self.http, problem_url=problem_url, logger=self.api_sub_logger)
    fix_submit_id = ""
    if len(results) > 0:
      result = page_result_transform(results[0])
      fix_submit_id = result.id
      self.logger.debug(f"fix submit_id = {fix_submit_id}")
      yield result
      if result.cur_status not in [SubmissionResult.Status.PENDING, SubmissionResult.Status.RUNNING]:
        return

    self.logger.debug("after page result, enter ws result")

    # return (end watch?, transform result)
    def custom_handler(result: dict[str, Any]) -> tuple[bool, SubmissionWSResult]:
      parsed_data = transform_submission(result)
      if fix_submit_id and fix_submit_id != parsed_data.contest_id:  # submit id not match, dont end watch ws
        return False, parsed_data
      if parsed_data.status in TERMINAL_SUBMISSION_STATUSES:
        return True, parsed_data
      return False, parsed_data

    # TODO add timeout for ws
    # TODO 可能有别人的? pc/cc?
    async for wsresult in create_contest_ws_task_yield(http=self.http,
                                                       contest_id=contest_id,
                                                       ws_handler=custom_handler,
                                                       logger=self.api_sub_logger):
      self.logger.debug("ws res:" + str(wsresult))
      if fix_submit_id and str(wsresult.submit_id) != fix_submit_id:
        self.logger.debug(f"[skip]fixed id not match! continue, fixed[{fix_submit_id}], ws[{wsresult.submit_id}]]")
        continue
      data = ws_result_transform(wsresult)
      yield data
      if wsresult.status in TERMINAL_SUBMISSION_STATUSES:
        return
      if data.cur_status not in [
          SubmissionResult.Status.PENDING, SubmissionResult.Status.RUNNING, SubmissionResult.Status.UNKNOWN
      ]:
        return

    while True:
      results = await async_fetch_submission_page(http=self.http, problem_url=problem_url)
      if len(results) > 0:
        result = page_result_transform(results[0])
        yield result
        if result.cur_status not in [SubmissionResult.Status.PENDING, SubmissionResult.Status.RUNNING]:
          return
      await asyncio.sleep(time_gap)

  def get_language(self) -> LangKV:
    return self.async_2_sync_session_wrap(lambda: self.async_get_language())

  async def async_get_language(self) -> LangKV:
    if not await self.async_login_website():
      raise Exception("Login Failed")
    res = await async_language(self.http)
    ret: LangKV = {}
    for item in res:
      if item.value is not None and item.text is not None:
        ret[item.value] = item.text
    return ret

  @staticmethod
  def support_contest() -> bool:
    return True

  def print_contest_list(self) -> bool:
    return self.async_2_sync_session_wrap(lambda: self.async_print_contest_list())

  async def async_print_contest_list(self) -> bool:
    try:
      await self.async_login_website()
    except Exception as e:  # noqa: BLE001
      # 比赛列表允许未登录浏览，登录失败不得中断
      self.logger.debug(e)
    result = await async_contest_list(http=self.http)
    try:
      config_folder = Provider2().get(DI_CFG)
      fetch_statuses = load_platform_fetch_statuses(config_folder, type(self).__name__)
    except (OSError, ValueError) as e:
      self.logger.debug(e)
      fetch_statuses = {}
    print_contest_list_data(result, fetch_statuses)
    return True

  def get_contest_meta(self, contest_id: str) -> ContestMeta:
    return self.async_2_sync_session_wrap(lambda: self.async_get_contest_meta(contest_id=contest_id))

  async def async_get_contest_meta(self, contest_id: str) -> ContestMeta:
    await self.async_login_website()

    result = await async_contest_meta(http=self.http, contest_id=contest_id)

    def transform(problem: InnerProblemMeta) -> ProblemMeta:
      return ProblemMeta(
          id=problem.id,
          url=problem.url,
          name=problem.name,
          passed=problem.passed,  # number of passed submission in contest
          score=0,
          status=E_STATUS(problem.status),  # ???? TODO
          time_limit_msec=problem.time_limit_msec,  # ms
          memory_limit_kb=problem.memory_limit_kb,  # mb
          contest_id=problem.contest_id,
      )

    return ContestMeta(id=contest_id, url=result.url, problems=list(map(lambda o: transform(o), result.problems)))

  def async_2_sync_session_wrap(self, fn: Callable[[], Coroutine[Any, Any, T]]) -> T:

    async def task() -> T:
      await self.http.open_session()
      try:
        return await fn()
      finally:
        await self.http.close_session()

    return asyncio.run(task())

  def print_friends_standing(self, cid: str) -> None:
    return self.async_2_sync_session_wrap(lambda: self.async_print_friends_standing(cid))

  async def async_print_friends_standing(self, cid: str) -> None:
    result = await async_friends_standing(http=self.http, contest_id=cid)
    print_standing_data(result, title=f"Friends standing {result.url}", handle=self.account.account)

  def cid2url(self, cid: str) -> str:
    return f"{self._base_url}contests/{cid}"
