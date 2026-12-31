from __future__ import annotations

from typing import TYPE_CHECKING

import click
from requests import ConnectTimeout, ReadTimeout
from rich.console import Console
from rich.table import Table

from oi_cli2.cli.adaptor.ojman import OJManager
from oi_cli2.core.DI import DI_ACCMAN, DI_CFG, DI_LOGGER
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2

if TYPE_CHECKING:
  import logging

  from oi_cli2.model.BaseOj import BaseOj
  from oi_cli2.model.LangKV import LangKV
  from oi_cli2.utils.account import AccountManager
  from oi_cli2.utils.configFolder import ConfigFolder

console = Console(color_system="256", style=None)


def fetch_languages(platform: str) -> LangKV:
  am: AccountManager = Provider2().get(DI_ACCMAN)
  account = am.get_default_account(platform=platform)
  oj: BaseOj = OJManager.create_oj(platform=platform, account=account, provider=Provider2())
  return oj.get_language()


@click.command(name="lang")
@click.argument("platform")
@click.option("-u", "--update", is_flag=True, help="Force refresh the cached language list from the platform")
def lang_command(platform: str, update: bool) -> None:  # noqa: C901
  logger: logging.Logger = Provider2().get(DI_LOGGER)
  config_folder: ConfigFolder = Provider2().get(DI_CFG)
  manager = LanguageManager(config_folder, logger)

  cache = None
  failed = False
  if update:
    try:
      languages = fetch_languages(platform)
      cache = manager.save(platform, languages)
      click.echo(f"Updated language list for {platform} ({len(cache.languages)} languages).", err=True)
    except (ReadTimeout, ConnectTimeout) as e:
      logger.exception(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
      failed = True
    except Exception:
      logger.exception(f"Failed to update language list for {platform}")
      failed = True
    if cache is None:
      cache = manager.load(platform)
      if cache is not None:
        click.echo(f"Using previous cached language list for {platform}.", err=True)
  else:
    cache = manager.load(platform)
    if cache is not None:
      click.echo(
          f"Using cached language list for {platform} "
          f"(updated {manager.format_updated_at(cache)}).",
          err=True)
    else:
      try:
        languages = fetch_languages(platform)
        cache = manager.save(platform, languages)
        click.echo(f"Updated language list for {platform} ({len(cache.languages)} languages).", err=True)
      except (ReadTimeout, ConnectTimeout) as e:
        logger.exception(f"Http Timeout[{type(e).__name__}]: {e.request.url}")
        failed = True
      except Exception:
        logger.exception(f"Failed to fetch language list for {platform}")
        failed = True

  if cache is None:
    raise click.exceptions.Exit(1)

  table = Table().grid()
  table.add_column("Lang")
  table.add_column("value")
  for k, v in cache.languages.items():
    table.add_row(v, k)
  console.print(table)
  if failed:
    raise click.exceptions.Exit(1)
