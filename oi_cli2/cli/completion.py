import logging
from typing import Any, cast

import click
from rich.console import Console

from .reg_list import reg_list

console = Console(color_system=None, highlight=False, markup=False)

# TODO inject account

platform_names = list(reg_list.keys())


def platform_key() -> dict[str, Any]:
  res: dict[str, Any] = {}
  for k in platform_names:
    res[k] = {}
  return res


platform_keys = platform_key()

# TODO auto generate by click
cli_accept = {
    "init": {},
    "config": {
        "account": {
            "list": {},
            "new": platform_key(),
            "modify": platform_key(),
            "delete": platform_key(),
            "test": platform_key(),  # TODO test login
        },
        "template": {
            "list": {},
            "new": platform_key(),
            "modify": platform_key(),
            "delete": platform_key(),
        }
    },
    # "problem": {
    #     "fetch": platform_key()
    # },
    "contest": {
        "list": platform_key(),
        "detail": platform_key(),
        "standing": platform_key(),
        "fetch": platform_key(),
        "open": platform_key(),
        "reg": platform_key(),
    },
    "lang": platform_key(),
    "test": {}, # TODO 换成基于click的自动化补全工具
    "submit": {},
    "result": {},
}


def _account_candidates(platform: str) -> list[str]:
  # 仅在补全时按需加载，避免影响所有命令的 CLI 启动速度
  from oi_cli2.cli.constant import CIPHER_KEY  # noqa: PLC0415
  from oi_cli2.utils.account import AccountManager  # noqa: PLC0415
  from oi_cli2.utils.configFolder import ConfigFolder  # noqa: PLC0415
  from oi_cli2.utils.db import PlatformJsonDB  # noqa: PLC0415
  from oi_cli2.utils.enc import AESCipher  # noqa: PLC0415
  from oi_cli2.utils.settings import LAYOUT  # noqa: PLC0415
  try:
    config_folder = ConfigFolder(LAYOUT.root)
    db = PlatformJsonDB(config_folder, LAYOUT.secret, LAYOUT.account_file, logger=logging.getLogger("oi"))
    am = AccountManager(db=db, cipher=AESCipher(CIPHER_KEY))
    return [acc.account for acc in am.get_list() if acc.platform == platform]
  except Exception:  # noqa: BLE001
    # Tab 补全必须静默降级，不能抛错影响 shell
    return []


@click.command(name="completion")
@click.argument("cmds", nargs=-1)  # unlimited args
def completion_command(cmds: tuple[str, ...]) -> None:  # (oi, xxx, xxx)
  # Debug
  # with open('/tmp/out','a+') as f:
  #   f.write(str(cmds))
  ptr = cli_accept
  for i in range(1, len(cmds)):
    key = cmds[i]
    if key in ptr:
      ptr = cast("dict[str, Any]", ptr[key])
    else:
      console.print()
      return
  # oi config account test <PLATFORM> <TAB> 补全该平台下的所有 account
  if len(cmds) == 5 and cmds[1:4] == ("config", "account", "test"):
    keys = _account_candidates(cmds[4])
  else:
    keys = list(ptr)
  for k in keys:
    console.print(k, end=" ")
  console.print()
