from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import click
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.text import Text

from oi_cli2.cli.adaptor.ojman import OJManager
from oi_cli2.cli.constant import FETCH_RESULT_INTERVAL
from oi_cli2.core.DI import DI_ACCMAN, DI_CFG, DI_LOGGER, DI_TEMPMAN
from oi_cli2.model.FolderState import FolderState
from oi_cli2.model.Result import SubmissionResult, status_string
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2
from oi_cli2.utils.settings import LAYOUT

if TYPE_CHECKING:
  import logging

  from oi_cli2.model.Account import Account
  from oi_cli2.model.BaseOj import BaseOj
  from oi_cli2.model.Template import Template
  from oi_cli2.utils.account import AccountManager
  from oi_cli2.utils.configFolder import ConfigFolder
  from oi_cli2.utils.template import TemplateManager

console = Console(color_system="256", style=None)


def _raise_submit_failed(account: Account) -> NoReturn:
  raise Exception(f"submit failed, account={account.account}")


def generate_submission_table(res: SubmissionResult) -> Table:
  """Make a new submission table."""
  table = Table().grid()
  table.add_column(min_width=12)
  table.add_column()
  table.add_row("Result ID", f"{res.id}")
  # "[red]ERROR" if value < 50 else "[green]SUCCESS"
  table.add_row("Status", Text.from_ansi(f"{status_string(res)}"))
  table.add_row("Time", f"{res.time_note}")
  table.add_row("Memory", f"{res.mem_note}")
  if res.msg_txt:
    table.add_row("MSG", f"{res.msg_txt}")
  if res.url:
    table.add_row("Url", f"{res.url}")
  return table


def watch_result(oj: BaseOj, problem_url: str) -> SubmissionResult:
  return asyncio.run(async_watch_result(oj, problem_url))


async def async_watch_result(oj: BaseOj, problem_url: str) -> SubmissionResult:
  await oj.init()
  try:
    result = SubmissionResult()
    with Live(auto_refresh=False) as live:
      async for result in oj.async_get_result_yield(problem_url, time_gap=FETCH_RESULT_INTERVAL):
        live.update(generate_submission_table(result), refresh=True)
  except Exception:
    logger: logging.Logger = Provider2().get(DI_LOGGER)
    logger.exception("Failed to watch submission result")
  await oj.deinit()
  return result


def load_state() -> FolderState:
  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  _, fetched_dir, _ = config_folder.resolve_problem_dirs()
  state_file = fetched_dir / LAYOUT.state_file
  if not state_file.is_file():
    raise Exception(f"STATE_FILE [{state_file}] NOT EXIST!")
  return FolderState.load(state_file)


def resolve_submit_config(state_oj: FolderState) -> tuple[Template, str, str]:
  tm: TemplateManager = Provider2().get(DI_TEMPMAN)
  template = tm.get_template_by_name(state_oj.oj, state_oj.template_alias)
  if template is None:
    raise Exception(f"Template not found by [{state_oj.oj},{state_oj.template_alias}]")
  source_file_name = state_oj.source_file or Path(template.path).name
  code_file = Path(source_file_name)
  if not code_file.is_file():
    raise Exception(f"code_file [{code_file}] NOT EXIST!")
  return template, template.uplang, str(code_file)


@click.command(name="submit")
def submit_command() -> None:
  logger: logging.Logger = Provider2().get(DI_LOGGER)
  try:
    state_oj = load_state()
    am: AccountManager = Provider2().get(DI_ACCMAN)
    account = am.get_default_account(state_oj.oj)
    template, up_lang, code_path = resolve_submit_config(state_oj)
    config_folder: ConfigFolder = Provider2().get(DI_CFG)
    LanguageManager(config_folder, logger).validate(
        platform=state_oj.oj, lang_id=up_lang, source=f"template '{template.alias}'")

    table = Table().grid()
    table.add_column(min_width=12)
    table.add_column()
    table.add_row("OJ", f"{state_oj.oj}")
    table.add_row("Account", f"{account.account}")
    table.add_row("Problem ID", f"{state_oj.id}")
    table.add_row("up_lang", f"{up_lang}")
    console.print(table)

    try:
      oj: BaseOj = OJManager.create_oj(platform=state_oj.oj, account=account, provider=Provider2())
    except Exception:
      logger.exception("Failed to create OJ instance")
      raise

    if not oj.submit_code(problem_url=state_oj.problem_url, language_id=up_lang, code_path=code_path):
      _raise_submit_failed(account)
    console.print("[green]Submitted")
    watch_result(oj, state_oj.problem_url)
  except KeyboardInterrupt:
    logger.info("Interrupt by user")
  except Exception:
    logger.exception("Unexpected error during submit")


@click.command(name="result")
def result_command() -> None:
  logger: logging.Logger = Provider2().get(DI_LOGGER)
  state_oj = load_state()
  am: AccountManager = Provider2().get(DI_ACCMAN)
  account = am.get_default_account(state_oj.oj)
  table = Table().grid()
  table.add_column(min_width=12)
  table.add_column()
  table.add_row("OJ", f"{state_oj.oj}")
  table.add_row("Account", f"{account.account}")
  table.add_row("Problem ID", f"{state_oj.id}")
  table.add_row("Problem Url", f"{state_oj.problem_url}")
  console.print(table)

  try:
    oj: BaseOj = OJManager.create_oj(platform=state_oj.oj, account=account, provider=Provider2())
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise

  logger.debug(state_oj.problem_url)

  watch_result(oj, state_oj.problem_url)
