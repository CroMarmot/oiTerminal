import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path

from ac_core.auth import fetch_login, is_logged_in
from ac_core.contest import ParserProblemResult, fetch_list, fetch_standing, fetch_tasks_meta
from ac_core.interfaces.HttpUtil import HttpRespInterface
from ac_core.language import fetch_language
from ac_core.problem import parse_task
from ac_core.result import SubmissionResult as CORE_SUB_RES
from ac_core.result import fetch_result
from ac_core.submit import fetch_submit
from requests.cookies import create_cookie
from rich.console import Console
from rich.style import Style
from rich.table import Table

from oi_cli2.abstract.HtmlTagAbstract import HtmlTagAbstract
from oi_cli2.cli.adaptor.AtCoder_printList import print_data
from oi_cli2.cli.constant import CIPHER_KEY
from oi_cli2.core.DI import DI_CFG, DI_HTTP, DI_LOGGER
from oi_cli2.model.Account import Account
from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.model.LangKV import LangKV
from oi_cli2.model.ParseProblemResult import ParsedProblemResult
from oi_cli2.model.ProblemMeta import ContestMeta, ProblemMeta
from oi_cli2.model.Result import SubmissionResult
from oi_cli2.model.TestCase import TestCase
from oi_cli2.utils.BrowserSubmit import browser_submit_form
from oi_cli2.utils.enc import AESCipher
from oi_cli2.utils.HtmlTag import HtmlTag
from oi_cli2.utils.HttpUtil import HttpUtil
from oi_cli2.utils.HttpUtilCookiesHelper import HttpUtilCookiesHelper
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2

console = Console(color_system="256", style=None)

ATCODER_INVALID_LANGUAGE_MARKERS = (
    "invalid language",
    "language id is invalid",
    "invalid language id",
    "提出言語が不正",
    "言語が不正",
    "言語が存在しません",
)


def _is_invalid_language_response(resp: HttpRespInterface) -> bool:
  # TODO: move invalid-language error detection to ac_core as an enum error type
  text = resp.text or ""
  lowered = text.lower()
  if any(marker in lowered for marker in ATCODER_INVALID_LANGUAGE_MARKERS):
    return True
  return resp.status_code in (400, 422) and ("language" in lowered or "言語" in text)


def s2str(sec: int) -> str:
  if sec < 60:
    return str(sec)
  if sec < 60 * 60:
    return f"{sec//60}:{(sec%60):02d}"
  return f"{sec // 60 // 60}:{((sec // 60) % 60):02d}:{(sec % 60):02d}"


def transform_result(res: CORE_SUB_RES) -> SubmissionResult:
  mapdict = {
      CORE_SUB_RES.Status.AC: SubmissionResult.Status.AC,
      CORE_SUB_RES.Status.PENDING: SubmissionResult.Status.PENDING,
      CORE_SUB_RES.Status.RUNNING: SubmissionResult.Status.RUNNING,
      CORE_SUB_RES.Status.INIT: SubmissionResult.Status.PENDING,
      CORE_SUB_RES.Status.RE: SubmissionResult.Status.RE,
      CORE_SUB_RES.Status.TLE: SubmissionResult.Status.TLE,
      CORE_SUB_RES.Status.MLE: SubmissionResult.Status.MLE,
      CORE_SUB_RES.Status.WA: SubmissionResult.Status.WA,
      CORE_SUB_RES.Status.CE: SubmissionResult.Status.CE,
  }
  if res.status in list(mapdict.keys()):
    status = mapdict[res.status]
  else:
    logger: logging.Logger = Provider2().get(DI_LOGGER)
    logger.error(f"Unknown status {res.status}")
    status = SubmissionResult.Status.UNKNOWN

  return SubmissionResult(
      id=res.id,
      cur_status=status,
      quick_key=res.url,  # for refetch result
      url=res.url,  # TODO change to webpage url
      state_note=str(res.score),
      time_note=str(res.time_cost_ms / 1000) + " s",
      mem_note=str(res.mem_cost_kb) + " kb",
      msg_txt=res.msg_txt,
  )


class AtCoder(BaseOj):

  def __init__(self, http_util: HttpUtil, logger: logging.Logger, account: Account, html_tag: HtmlTagAbstract) -> None:
    super().__init__()
    if account is None:
      msg = "Account is required"
      raise ValueError(msg)
    self._base_url = "https://atcoder.jp/"
    self.logger: logging.Logger = logger
    self.html_tag = html_tag
    self.account: Account = account
    self.http_util = http_util
    HttpUtilCookiesHelper.load_cookie(provider=Provider2(), platform=AtCoder.__name__, account=account.account)

  def _clear_atcoder_cookies(self) -> None:
    jar = self.http_util.cookies
    for cookie in list(jar):
      if not cookie.domain or cookie.domain.endswith("atcoder.jp"):
        jar.clear(cookie.domain, cookie.path, cookie.name)

  def _login_via_browser(self) -> bool:
    """通过本地隐身浏览器求解 Cloudflare Turnstile 并提交登录表单."""
    self.logger.debug("Logging in AtCoder via local browser")
    try:
      cookies = browser_submit_form(
          url="https://atcoder.jp/login",
          fields={
              "#username": self.account.account,
              "#password": AESCipher(CIPHER_KEY).decrypt(self.account.password),
          },
          submit_selector="#submit",
          cookie_domain="atcoder.jp",
      )
    except Exception as e:  # noqa: BLE001
      # 浏览器登录为 best-effort，失败后回退到 HTTP 登录
      self.logger.debug(f"AtCoder login via browser failed: {e}")
      return False
    if not cookies:
      return False
    for name, value in cookies.items():
      self.http_util.cookies.set_cookie(create_cookie(name=name, value=value, domain="atcoder.jp", path="/"))
    return True

  def login_website(self, force: bool = False) -> bool:
    if force or not is_logged_in(self.http_util):  # need login
      # 过期/残留的 REVEL_SESSION 会导致登录页 CSRF 校验失败（REVEL_CSRF: tokens mismatch）
      self._clear_atcoder_cookies()
      ok = False
      if self._login_via_browser():
        ok = is_logged_in(self.http_util)
      if not ok:
        self._clear_atcoder_cookies()
        ok = fetch_login(self.http_util, self.account.account, AESCipher(CIPHER_KEY).decrypt(self.account.password))
      # if ok:
      # always save cookie
      HttpUtilCookiesHelper.save_cookie(provider=Provider2(), platform=AtCoder.__name__, account=self.account.account)
      return ok
    return True

  async def async_get_contest_meta(self, cid: str) -> ContestMeta:
    return self.get_contest_meta(cid)

  def get_contest_meta(self, cid: str) -> ContestMeta:
    self.login_website()
    res = fetch_tasks_meta(self.http_util, cid)

    def transform(pm: ParserProblemResult) -> ProblemMeta:
      return ProblemMeta(id=pm.id,
                         url=pm.url,
                         name=pm.name,
                         contest_id=cid,
                         memory_limit_kb=pm.memory_limit_kb,
                         time_limit_msec=pm.time_limit_msec)

    return ContestMeta(id=cid, url=res.url, problems=[transform(pm) for pm in res.problems])

  async def async_problem(self, problem: ProblemMeta) -> ParsedProblemResult:
    return self.problem(problem)

  # Care !! in Atcoder may arc058 C = https://atcoder.jp/contests/arc058/tasks/arc058_a
  def problem(self, pm: ProblemMeta) -> ParsedProblemResult:
    html = self.http_util.get(pm.url).text
    res = parse_task(html=html)
    return ParsedProblemResult(
        # status=: Status = Status.NOTVI STODO
        id=res.id,
        title=pm.name,
        test_cases=[TestCase(in_data=o.input, out_data=o.output) for o in res.tests],
        oj=AtCoder.__name__,
        # description=res.id,
        time_limit=str(pm.time_limit_msec),
        mem_limit=str(pm.memory_limit_kb),
        url=res.url,
    )

  def submit_code(self, problem_url: str, language_id: str, code_path: str) -> HttpRespInterface:
    if not self.login_website():
      raise Exception("Login Failed")

    resp = fetch_submit(self.http_util,
                        problem_url=problem_url,
                        lang_id=language_id,
                        source_code=Path(code_path).read_text(encoding="utf-8"))
    if _is_invalid_language_response(resp):
      self.logger.warning("AtCoder rejected the language id; updating cached language list...")
      self._auto_sync_language_cache()
    return resp

  def _auto_sync_language_cache(self) -> None:
    try:
      languages = self.get_language()
      manager = LanguageManager(Provider2().get(DI_CFG), self.logger)
      cache = manager.save(type(self).__name__, languages)
      self.logger.warning(
          f"Language list for {type(self).__name__} updated ({len(cache.languages)} languages). "
          "Please update template/state.json language id and retry submit.")
    except Exception as e:  # noqa: BLE001
      # 语言缓存同步为 best-effort，失败不得中断提交流程
      self.logger.warning(f"Failed to update language list for {type(self).__name__}: {e}")

  async def async_get_result_yield(self, problem_url: str, time_gap: float = 1) -> AsyncIterator[SubmissionResult]:
    while True:
      res = transform_result(fetch_result(self.http_util, problem_url))
      yield res
      if res.cur_status not in [SubmissionResult.Status.PENDING, SubmissionResult.Status.RUNNING]:
        break
      time.sleep(time_gap)

  # TODO fav control ?
  def print_friends_standing(self, cid: str) -> None:
    if not self.login_website():
      raise Exception("Login Failed")

    standing = fetch_standing(self.http_util, contest_id=cid)

    table = Table(title=f"Binary standing {cid}")
    table.add_column("rank", style="cyan")
    table.add_column("handle")
    for task in standing.TaskInfo:
      table.add_column(task.Assignment)

    for i in range(len(standing.StandingsData)):
      row: list[str] = []
      d = standing.StandingsData[i]
      is_self = d.UserName == self.account.account
      if is_self or (i & (i + 1)) == 0:  # care 0-index
        row.append(str(d.Rank))
        row.append(d.UserScreenName)
        for task in standing.TaskInfo:
          if task.TaskScreenName in d.TaskResults:
            # score = d.TaskResults[task.TaskScreenName].Score // 100
            penalty = d.TaskResults[task.TaskScreenName].Penalty
            elapsed_s = d.TaskResults[task.TaskScreenName].Elapsed // 1000 // 1000 // 1000
            row.append(f"+{penalty}\n{s2str(elapsed_s)}")
          else:
            row.append("")
        table.add_row(*row, style=Style(bgcolor="dark_green" if is_self else None))
        if is_self:
          break

    console.print(table)

  def get_language(self) -> LangKV:
    if not self.login_website():
      raise Exception("Login Failed")
    results = fetch_language(self.http_util)
    ret: LangKV = {}
    for item in results:
      if item.value is not None and item.text is not None:
        ret[item.value] = item.text
    return ret

  def print_contest_list(self) -> bool:
    # self.login_website()
    result = fetch_list(self.http_util)
    print_data(result)
    return True

  def cid2url(self, cid: str) -> str:
    return f"{self._base_url}contests/{cid}"


def atcoder_gen(account: Account, provider: Provider2) -> BaseOj:
  http_util = provider.get(DI_HTTP)
  logger = provider.get(DI_LOGGER)
  oj: BaseOj = AtCoder(http_util=http_util, logger=logger, account=account, html_tag=HtmlTag(http_util))
  return oj
