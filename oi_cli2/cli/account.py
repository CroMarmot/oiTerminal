from __future__ import annotations

import getpass
import logging
from typing import TYPE_CHECKING

import click
from rich.console import Console

from oi_cli2.cli.adaptor.ojman import OJManager
from oi_cli2.core.DI import DI_ACCMAN, DI_DB_COOKIES, DI_LOGGER, DI_PROVIDER
from oi_cli2.utils.cloudflare import CLOUDFLARE_BYPASS_DOC_EN
from oi_cli2.utils.consts.ids import DB_COOKIES_ID

if TYPE_CHECKING:
  from oi_cli2.model.BaseOj import BaseOj
  from oi_cli2.utils.account import AccountManager
  from oi_cli2.utils.db import PlatformJsonDB

console = Console(color_system="256", style=None)


@click.group()
@click.pass_context
def account(ctx: click.Context) -> None:
  """Manage accounts."""
  from oi_cli2.utils.Provider2 import Provider2
  ctx.obj[DI_PROVIDER] = Provider2()


@account.command(name="list")
@click.pass_context
def list_command(ctx: click.Context) -> None:
  """List all account."""
  provider = ctx.obj[DI_PROVIDER]
  am: AccountManager = provider.get(DI_ACCMAN)
  acc_list = am.get_list()
  for i in range(len(acc_list)):
    if i == 0 or acc_list[i].platform != acc_list[i - 1].platform:
      console.print(acc_list[i].platform)
    mark = " "
    if acc_list[i].default:
      mark = "*"
    console.print(f"  {mark} {acc_list[i].account}")
  if len(acc_list) == 0:
    console.print("Account List is empty.")


@account.command()
@click.argument("platform")
@click.argument("account")
@click.option("-d", "--default", "default_", is_flag=True, help="Set account as default account in the oj platform.")
@click.pass_context
def new(ctx: click.Context, platform: str, account: str, default_: bool) -> None:
  """Create new account.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  ACCOUNT     Account name
  """
  provider = ctx.obj[DI_PROVIDER]
  logger: logging.Logger = provider.get(DI_LOGGER)
  am: AccountManager = provider.get(DI_ACCMAN)
  password = getpass.getpass("Password:")
  if not am.new(platform=platform, account=account, password=password, default=default_):
    logger.error("New Account Failed.")
  else:
    logger.info("Success")

  # TODO support password in arg???


@account.command()
@click.argument("platform")
@click.argument("account")
@click.option("-d", "--default", "default_", is_flag=True, help="Set account as default account in the oj platform.")
@click.pass_context
def modify(ctx: click.Context, platform: str, account: str, default_: bool) -> None:
  """Modify a specific account password or default status.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  ACCOUNT     Account name
  """
  provider = ctx.obj[DI_PROVIDER]
  logger: logging.Logger = provider.get(DI_LOGGER)
  am: AccountManager = provider.get(DI_ACCMAN)
  password = getpass.getpass("Password:")

  if not am.modify(platform=platform, account=account, password=password, default=default_):
    logger.error("Modify Account Failed.")
  else:
    logger.info("Success Modify")


@account.command()
@click.argument("platform")
@click.argument("account")
@click.pass_context
def delete(ctx: click.Context, platform: str, account: str) -> bool:
  """Delete a specific account.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  ACCOUNT     Account name
  """
  provider = ctx.obj[DI_PROVIDER]
  logger: logging.Logger = provider.get(DI_LOGGER)
  am: AccountManager = provider.get(DI_ACCMAN)
  if not am.delete(platform=platform, account=account):
    logger.error("Account not found")
    return False
  else:
    logger.info("Success Delete")
  return True


@account.command()
@click.argument("platform")
@click.argument("account")
@click.pass_context
def cookie(ctx: click.Context, platform: str, account: str) -> None:
  """Update login cookie for an account.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  ACCOUNT     Account name

  Paste cookie pairs like ``REVEL_SESSION=<value>`` (separate multiple cookies with ``;``)
  """
  provider = ctx.obj[DI_PROVIDER]
  am: AccountManager = provider.get(DI_ACCMAN)
  acc = am.get_account(platform=platform, account=account)
  if acc is None:
    console.print(f"[red bold]Account [{account}] not found")
    return
  raw = getpass.getpass("Cookie:")
  cookies = {}
  for part in raw.split(";"):
    part = part.strip()
    if not part:
      continue
    if "=" not in part:
      console.print("[red bold]Invalid cookie format, expected name=value")
      return
    name, value = part.split("=", 1)
    cookies[name.strip()] = value.strip()
  if not cookies:
    console.print("[red bold]No cookie provided")
    return
  db: PlatformJsonDB = provider.get(DI_DB_COOKIES)
  platform_db = db.for_platform(platform)
  data = platform_db.load(DB_COOKIES_ID.cookies) or {}
  data.setdefault(account, {}).update(cookies)
  platform_db.save(DB_COOKIES_ID.cookies, data)
  console.print("[green bold]Successful cookie update.")


@account.command(name="test")
@click.argument("platform")
@click.argument("account", required=False)
@click.pass_context
def valid_account(ctx: click.Context, platform: str, account: str | None) -> bool:
  """Test account login.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  ACCOUNT     Account name, use default account of platform if omitted
  """
  provider = ctx.obj[DI_PROVIDER]
  logger: logging.Logger = provider.get(DI_LOGGER)
  logger.debug(f"platform:{platform}")
  am: AccountManager = provider.get(DI_ACCMAN)
  if account is None:
    try:
      acc = am.get_default_account(platform=platform)
    except ValueError as e:
      console.print(f"[red bold]{e}")
      return False
    console.print(f"No account specified, using default account [{acc.account}]")
  else:
    acc = am.get_account(platform=platform, account=account)
    if acc is None:
      console.print(f"[red bold]Account [{account}] not found")
      return False

  try:
    oj: BaseOj = OJManager.createOj(platform=platform, account=acc, provider=provider)
  except Exception:
    logger.exception("Failed to create OJ instance")
    raise
  console.print(f"{platform} Logging with {acc.account} ...")
  ok = oj.login_website()
  if ok:
    console.print(f"[green bold]Successful login.")
  else:
    reason = getattr(oj, "login_fail_reason", None)
    if reason == "cloudflare":
      console.print("[red bold]Login failed: blocked by Cloudflare.")
      console.print("[yellow]See the docs for Cloudflare bypass:")
      console.print(f"[yellow]  {CLOUDFLARE_BYPASS_DOC_EN}")
    elif reason == "invalid_credentials":
      console.print("[red bold]Login failed: Codeforces rejected the account or password.")
    elif platform == "AtCoder":
      console.print(f"[red bold]Login failed.")
      console.print("[yellow]AtCoder login is protected by Cloudflare Turnstile; login at atcoder.jp in browser and update cookie:")
      console.print(f"[yellow]  oi config account cookie {platform} {acc.account}")
    else:
      console.print(f"[red bold]Login failed.")
      console.print("[yellow]If login is blocked by Cloudflare, see the docs for Cloudflare bypass:")
      console.print(f"[yellow]  {CLOUDFLARE_BYPASS_DOC_EN}")
  return ok
