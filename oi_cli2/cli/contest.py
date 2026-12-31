#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
import threading
import time
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlparse

import click
from requests.exceptions import ConnectTimeout, ReadTimeout
from rich.console import Console
from rich.live import Live
from rich.style import Style
from rich.table import Table

from oi_cli2.cli.adaptor.ojman import OJManager
from oi_cli2.cli.constant import APP_NAME
from oi_cli2.core.DI import DI_ACCMAN, DI_CFG, DI_TEMPMAN
from oi_cli2.model.FolderState import FolderState
from oi_cli2.model.ProblemMeta import E_STATUS, ProblemMeta
from oi_cli2.utils.cloudflare import CLOUDFLARE_BYPASS_DOC_EN
from oi_cli2.utils.fetchStatus import save_fetch_status
from oi_cli2.utils.FileUtil import FileUtil
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2
from oi_cli2.utils.settings import LAYOUT

# file_util can be any thing , everything is file

if TYPE_CHECKING:
  from collections.abc import Callable

  from oi_cli2.model.BaseOj import BaseOj
  from oi_cli2.model.Template import Template
  from oi_cli2.model.TestCase import TestCase
  from oi_cli2.utils.account import AccountManager
  from oi_cli2.utils.configFolder import ConfigFolder
  from oi_cli2.utils.template import TemplateManager

console = Console(color_system="256", style=None)
logger = logging.getLogger(APP_NAME+".contest")


def resolve_contest_target(platform: str | None, contestid: str | None) -> tuple[str, str]:
  if platform is not None:
    if not contestid:
      raise click.UsageError("CONTESTID is required when PLATFORM is provided")
    return platform, contestid
  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  resolved = config_folder.resolve_contest_from_cwd()
  if resolved is None:
    raise click.UsageError("PLATFORM and CONTESTID are required outside a generated contest folder")
  return resolved

class VisitStatus(Enum):
  BEFORE = 1
  SUCCESS = 2
  FAILED = 3
  TIMEOUT = 4


visited_text_map = {
    VisitStatus.BEFORE: "Fetching",
    VisitStatus.SUCCESS: "[green]OK",
    VisitStatus.FAILED: "[red]Failed",
    VisitStatus.TIMEOUT: "[red]Timeout",
}


def all_visit(result: list[list[Any]]) -> bool:
  for v in result:
    if v[1] == VisitStatus.BEFORE:
      return False
  return True


def generate_table(result: list[list[Any]]) -> Table:
  """Generate new table."""
  table = Table()
  table.add_column("Problem", width=10)
  table.add_column("Fetched", width=10)
  table.add_column("Parse Status")

  for row in result:
    table.add_row(
        row[0],
        visited_text_map[row[1]],
        "[green]OK" if row[2] else "Unknown",
    )
  return table


# TODO support by problem id
async def create_problem(data: list[Any], pm: ProblemMeta, contest_id: str, template: Template, oj: BaseOj,  # noqa: PLR0913, PLR0917
                         updater: Callable[[], None]) -> bool:
  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  # TODO remove retry, should provided by sesssion
  time_out_retry = 3
  while time_out_retry >= 0:
    try:
      file_util = FileUtil
      problem_id = contest_id + pm.id
      result = await oj.async_problem(pm)
      data[1] = VisitStatus.SUCCESS
      updater()

      test_cases: list[TestCase] = result.test_cases
      code_dir = config_folder.get_file_path(Path(LAYOUT.dist) / type(oj).__name__ / contest_id / pm.id)
      fetched_dir = config_folder.get_config_file_path(
          Path(LAYOUT.fetched) / type(oj).__name__ / contest_id / pm.id)
      fetched_dir.mkdir(parents=True, exist_ok=True)

      for i in range(len(test_cases)):
        file_util.write(fetched_dir / f"{LAYOUT.in_prefix}{i}", test_cases[i].in_data)
        file_util.write(fetched_dir / f"{LAYOUT.out_prefix}{i}", test_cases[i].out_data)

      # if code file exist not cover code
      template_dest = code_dir / Path(template.path).name
      if not template_dest.exists():
        file_util.copy(config_folder.resolve_template_path(template.path), template_dest)

      # TODO provide more info, like single test and
      # generate state.json
      folder_state = FolderState(oj=type(oj).__name__,
                                 cid=contest_id,
                                 pid=pm.id,
                                 sid=problem_id,
                                 problem_url=pm.url,
                                 template_alias=template.alias,
                                 up_lang=template.uplang)  # TODO get data from analyzer
      logger.debug(f"create folder_state {folder_state}")
      with (fetched_dir / LAYOUT.state_file).open("w", encoding="utf-8") as statejson:
        json.dump(folder_state.__dict__, statejson)
      data[2] = True
      updater()
    except (ReadTimeout, ConnectTimeout) as e:
      logger.info(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
      if time_out_retry == 0:
        data[1] = VisitStatus.TIMEOUT
        updater()
        return False
      time_out_retry -= 1
      time.sleep(0.5)
    except Exception:
      logger.exception("Failed to fetch problem")
      data[1] = VisitStatus.FAILED
      updater()
      return False
    else:
      return True
  return False


async def create_dir(oj: BaseOj, contest_id: str, problems: list[ProblemMeta]) -> Path | None:  # noqa: C901
  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  template_manager: TemplateManager = Provider2().get(DI_TEMPMAN)
  template = template_manager.get_platform_default(type(oj).__name__)
  if template is None:
    logger.error("%s has no default template, run `oi config template` first", type(oj).__name__)
    return None

  def save_status(result: list[list[Any]]) -> None:
    problems_status = {}
    for pid, visit, parsed in result:
      if visit == VisitStatus.SUCCESS and parsed:
        problems_status[pid] = "ok"
      elif visit == VisitStatus.TIMEOUT:
        problems_status[pid] = "timeout"
      else:
        problems_status[pid] = "failed"
    try:
      save_fetch_status(config_folder, type(oj).__name__, contest_id, problems_status)
    except Exception:
      logger.exception("Failed to save fetch status")

  async def sync_oj() -> Path:  # use thread
    logger.info("sync oj")
    # ID, Fetched, success
    result = []
    for v in problems:
      result.append([v.id, VisitStatus.BEFORE, False])

    def between_callback(*args) -> None:
      loop = asyncio.new_event_loop()
      asyncio.set_event_loop(loop)

      loop.run_until_complete(create_problem(*args))
      loop.close()

    with Live(generate_table(result), auto_refresh=False) as live:
      tasks = []
      for i in range(len(problems)):
        task = threading.Thread(target=between_callback, args=(result[i], problems[i], contest_id, template, oj, lambda:live.update(generate_table(result),refresh=True)))
        tasks.append(task)
        task.start()
      for t in tasks:  # wait all task finished
        t.join()
    save_status(result)
    return config_folder.get_file_path(Path(LAYOUT.dist) / type(oj).__name__ / contest_id)

  async def async_oj() -> Path:  # use async/await
    logger.info("async oj")
    # ID, Fetched, success
    result = []
    for v in problems:
      result.append([v.id, VisitStatus.BEFORE, False])

    with Live(generate_table(result), auto_refresh=False) as live:
      tasks = []
      for i in range(len(problems)):
        tasks.append(create_problem(result[i], problems[i], contest_id, template, oj,lambda:live.update(generate_table(result),refresh=True)))
      await asyncio.gather(*tasks)  # wait all task finished

    live.update(generate_table(result), refresh=True)
    save_status(result)
    return config_folder.get_file_path(Path(LAYOUT.dist) / type(oj).__name__ / contest_id)

  if oj.__class__.__name__ == "AtCoder":
    return await sync_oj()
  if oj.__class__.__name__ == "Codeforces":
    return await async_oj()
  raise Exception(f"Un specific oj[{oj.__class__.__name__}] sync/async type")


@click.group()
def contest() -> None:
  """Contest relative(fetch,list,standing,detail)."""


@contest.command()
@click.argument("platform")
@click.argument("contestid")
def fetch(platform: str, contestid: str) -> None:
  asyncio.run(async_fetch(platform, contestid))


async def async_fetch(platform: str, contestid: str) -> None:
  """Fetch a contest(problems and testcases).

  PLATFORM    e.g. AtCoder, Codeforces

  CONTESTID   The id in the url, e.g. Codeforces(1122),AtCoder(abc230)
  """
  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  template_manager: TemplateManager = Provider2().get(DI_TEMPMAN)
  template = template_manager.get_platform_default(type(oj).__name__)
  if template is None:
    logger.error("%s has no default template, run `oi config template` first", type(oj).__name__)
    return
  template_path = config_folder.resolve_template_path(template.path)
  if not template_path.is_file():
    logger.error(f"Template file not found: {template_path}")
    return
  LanguageManager(config_folder, logger).validate(
      platform=type(oj).__name__, lang_id=template.uplang, source=f"template '{template.alias}'")

  await oj.init()
  try:
    problems = (await oj.async_get_contest_meta(contestid)).problems
  except (ReadTimeout, ConnectTimeout) as e:
    logger.exception(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
    return
  except Exception:
    logger.exception("Failed to fetch contest metadata")
    return

  try:
    logger.debug(f"{contestid},{problems}")
    directory = await create_dir(oj=oj, contest_id=contestid, problems=problems)
    console.print(f"[green bold] {directory} ")
  except Exception:
    logger.exception("Failed to create contest directory")
  await oj.deinit()


@contest.command(name="list")
@click.argument("platform")
def list_command(platform: str) -> None:
  """List passed and recent contest.

  PLATFORM    e.g. AtCoder, Codeforces
  """
  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  oj.print_contest_list()


@contest.command()
@click.argument("platform", required=False)
@click.argument("contestid", required=False)
def detail(platform: str | None, contestid: str | None) -> None:
  """Display problem set and your submit status of a specific contest".

  PLATFORM    e.g. AtCoder, Codeforces (optional inside a generated contest folder)

  CONTESTID   The id in the url, e.g. Codeforces(1122),AtCoder(abc230)
  """
  platform, contestid = resolve_contest_target(platform, contestid)
  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  cm = oj.get_contest_meta(contestid)
  parsed = urlparse(oj.cid2url(contestid))
  origin = f"{parsed.scheme}://{parsed.netloc}/"

  def full_url(url: str) -> str:
    return urljoin(origin, url) if url else url

  table = Table(title=f"Contest {full_url(cm.url)}")
  table.add_column("ID", style="cyan", no_wrap=True)
  table.add_column("Name", no_wrap=True)
  table.add_column("Time", no_wrap=True)
  table.add_column("Memory", no_wrap=True)
  table.add_column("Passed", no_wrap=True)
  for o in cm.problems:
    style = Style()

    if o.status == E_STATUS.AC:
      style = Style(bgcolor="dark_green")
    elif o.status == E_STATUS.ERROR:
      style = Style(bgcolor="dark_red")
    url = full_url(o.url)
    table.add_row(o.id,
                  f"{o.name}\n{url}",
                  f"{o.time_limit_msec / 1000:g}s",
                  f"{o.memory_limit_kb / 1000:g}mb",
                  o.passed,
                  style=style)

  console = Console()
  console.print(table)


@contest.command()
@click.argument("platform", required=False)
@click.argument("contestid", required=False)
def standing(platform: str | None, contestid: str | None) -> None:
  """Display your friends standing of a specific contest".

  PLATFORM    e.g. AtCoder, Codeforces (optional inside a generated contest folder)

  CONTESTID   The id in the url, e.g. Codeforces(1122),AtCoder(abc230)
  """
  platform, contestid = resolve_contest_target(platform, contestid)
  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  try:
    oj.print_friends_standing(cid=contestid)
  except Exception as e:
    if getattr(getattr(oj, "http", None), "cloudflare_blocked", False):
      logger.debug(e)
      console.print("[red bold]Failed: blocked by Cloudflare.")
      console.print("[yellow]See the docs for Cloudflare bypass:")
      console.print(f"[yellow]  {CLOUDFLARE_BYPASS_DOC_EN}")
    else:
      logger.exception("Failed to print friends standing")
      console.print(f"[red bold]Failed: {e}")


@contest.command(name="open")
@click.argument("platform", required=False)
@click.argument("contestid", required=False)
def open_browser(platform: str | None, contestid: str | None) -> None:
  platform, contestid = resolve_contest_target(platform, contestid)

  def open_url_with_default_browser(url: str) -> None:
    if sys.platform == "win32":
      os.startfile(url)
    elif sys.platform == "darwin":
      subprocess.Popen(["open", url])
    else:
      try:
        subprocess.Popen(["xdg-open", url])
      except OSError:
        console.print("Please open a browser on: " + url)

  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  open_url_with_default_browser(oj.cid2url(contestid))


@contest.command()
@click.argument("platform")
@click.argument("contestid")
def reg(platform: str, contestid: str) -> None:
  am: AccountManager = Provider2().get(DI_ACCMAN)

  try:
    oj: BaseOj = OJManager.create_oj(platform=platform,
                                    account=am.get_default_account(platform=platform),
                                    provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  oj.reg_contest(contestid)
