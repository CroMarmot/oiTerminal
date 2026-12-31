from __future__ import annotations

from typing import TYPE_CHECKING

import click
from rich.console import Console

from oi_cli2.core.DI import DI_CFG, DI_LOGGER, DI_TEMPMAN
from oi_cli2.utils.language import LanguageManager
from oi_cli2.utils.Provider2 import Provider2

if TYPE_CHECKING:
  import logging

  from oi_cli2.model.Template import Template
  from oi_cli2.utils.template import TemplateManager

console = Console(color_system="256", style=None)


@click.group()
@click.pass_context
def template(ctx: click.Context) -> None:
  """Manage templates."""
  if DI_TEMPMAN not in ctx.obj:
    ctx.obj[DI_TEMPMAN] = Provider2().get(DI_TEMPMAN)


@template.command(name="list")
@click.option("-d", "--detail", is_flag=True, help="display config detail")
@click.pass_context
def list_command(ctx: click.Context, detail: bool) -> None:
  """List all templates."""
  tm: TemplateManager = ctx.obj[DI_TEMPMAN]
  logger: logging.Logger = ctx.obj[DI_LOGGER]
  lang_manager = LanguageManager(Provider2().get(DI_CFG), logger)
  temp_list: list[Template] = tm.get_list()
  for i in range(len(temp_list)):
    if i == 0 or temp_list[i].platform != temp_list[i - 1].platform:
      console.print(temp_list[i].platform)
    mark = " "
    if temp_list[i].default:
      mark = "*"
    console.print(f"  {mark} {temp_list[i].alias}")
    if detail:
      console.print(f"  \tCompile command    : {temp_list[i].compilation}")
      console.print(f"  \tExecute command    : {temp_list[i].execute}")
      console.print(f"  \tTemplate file Path : {temp_list[i].path}")
      lang_display = lang_manager.describe(
          temp_list[i].platform, temp_list[i].uplang, f"template '{temp_list[i].alias}'")
      console.print(f"  \tUpload language id : {lang_display}")
  if len(temp_list) == 0:
    console.print("Template list is empty.")


@template.command()
@click.pass_context
@click.argument("platform")
@click.argument("name")
@click.option("-p", "--path", required=True, help="Template file path")
@click.option("-c", "--compile", "compile_cmd", required=True, help="Compile command")
@click.option("-e", "--execute", required=True, help="Execute command")
@click.option("-l", "--langid", required=True, help="Upload language id (`oi lang <platform>`)")
def new(ctx: click.Context, platform: str, name: str, path: str, compile_cmd: str, execute: str,  # noqa: PLR0913, PLR0917
        langid: str) -> None:
  """Create new template.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  NAME        Custom template name
  """
  tm: TemplateManager = ctx.obj[DI_TEMPMAN]
  logger: logging.Logger = ctx.obj[DI_LOGGER]
  logger.debug(f"{platform}, {name}, {path}, {compile_cmd}, {execute}, {langid}")
  tm.add_template(platform=platform, alias=name, path=path, compilation=compile_cmd, execute=execute, uplang=langid)
  lang_manager = LanguageManager(Provider2().get(DI_CFG), logger)
  lang_display = lang_manager.describe(platform, langid, f"template '{name}'")
  console.print(f"Upload language id : {lang_display}")


@template.command()
@click.pass_context
@click.argument("platform")
@click.argument("name")
def delete(ctx: click.Context, platform: str, name: str) -> None:
  """Delete a specific template."""
  tm: TemplateManager = ctx.obj[DI_TEMPMAN]
  tm.delete_template(platform, name)


@template.command()
@click.pass_context
@click.argument("platform")
@click.argument("name")
@click.option("-n", "--name", "newname", help="Change template name")
@click.option("-p", "--path", help="Change template path")
@click.option("-c", "--compile", "compile_cmd", help="Change compile command")
@click.option("-e", "--execute", help="Change execute command")
@click.option("-l", "--langid", help="Change upload language id")
@click.option("-d", "--default", is_flag=True, help="Set as default template")
def modify(ctx: click.Context, platform: str, name: str, newname: str | None, path: str | None,  # noqa: PLR0913, PLR0917
           compile_cmd: str | None, execute: str | None, langid: str | None, default: bool) -> None:
  """Update current template.

  PLATFORM    Platform Name, (AtCoder,Codeforces)

  NAME        Custom template name
  """
  tm: TemplateManager = ctx.obj[DI_TEMPMAN]
  logger: logging.Logger = ctx.obj[DI_LOGGER]
  logger.debug(f"{platform}, {name}, {path}, {compile_cmd}, {execute}, {langid},{default}")
  tm.update_template(platform=platform,
                     alias=name,
                     newalias=newname,
                     path=path,
                     compilation=compile_cmd,
                     execute=execute,
                     uplang=langid,
                     default=default)
  template = tm.get_template_by_name(platform, newname or name)
  if template is not None:
    lang_manager = LanguageManager(Provider2().get(DI_CFG), logger)
    lang_display = lang_manager.describe(platform, template.uplang, f"template '{template.alias}'")
    console.print(f"Upload language id : {lang_display}")
