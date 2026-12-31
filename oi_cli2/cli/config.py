#!/usr/bin/env python3
import click
from oi_cli2.core.DI import DI_LOGGER, DI_TEMPMAN
from oi_cli2.cli.template import template
from oi_cli2.cli.account import account
from oi_cli2.utils.Provider2 import Provider2


@click.group()
@click.pass_context
def config(ctx: click.Context) -> None:
  """Config environment """
  provider = Provider2()
  try:
    logger = provider.get(DI_LOGGER)
  except Exception as e:
    print(str(e))
    exit(1)
  ctx.obj[DI_LOGGER] = logger
  ctx.obj[DI_TEMPMAN] = provider.get(DI_TEMPMAN)


config.add_command(account)
config.add_command(template)
