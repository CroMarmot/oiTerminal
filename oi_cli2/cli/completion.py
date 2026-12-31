import logging
from typing import Any, Dict, List, Tuple, cast
import click
from .reg_list import reg_list

# TODO inject account

platformNames = list(reg_list.keys())


def platformKey() -> Dict[str, Any]:
  res: Dict[str, Any] = {}
  for k in platformNames:
    res[k] = {}
  return res


platformKeys = platformKey()

# TODO auto generate by click
cliAccept = {
    "init": {},
    "config": {
        "account": {
            "list": {},
            "new": platformKey(),
            "modify": platformKey(),
            "delete": platformKey(),
            "test": platformKey(),  # TODO test login
        },
        "template": {
            "list": {},
            "new": platformKey(),
            "modify": platformKey(),
            "delete": platformKey(),
        }
    },
    # "problem": {
    #     "fetch": platformKey()
    # },
    "contest": {
        "list": platformKey(),
        "detail": platformKey(),
        "standing": platformKey(),
        "fetch": platformKey(),
        "open": platformKey(),
        "reg": platformKey(),
    },
    "lang": platformKey(),
    "test": {}, # TODO 换成基于click的自动化补全工具
    "submit": {},
    "result": {},
}


def _account_candidates(platform: str) -> List[str]:
  from oi_cli2.cli.constant import CIPHER_KEY
  from oi_cli2.utils.account import AccountManager
  from oi_cli2.utils.configFolder import ConfigFolder
  from oi_cli2.utils.db import PlatformJsonDB
  from oi_cli2.utils.enc import AESCipher
  from oi_cli2.utils.settings import LAYOUT
  try:
    config_folder = ConfigFolder(LAYOUT.root)
    db = PlatformJsonDB(config_folder, LAYOUT.secret, LAYOUT.account_file, logger=logging.getLogger("oi"))
    am = AccountManager(db=db, cipher=AESCipher(CIPHER_KEY))
    return [acc.account for acc in am.get_list() if acc.platform == platform]
  except Exception:
    return []


@click.command(name="completion")
@click.argument("cmds", nargs=-1)  # unlimited args
def completion_command(cmds: Tuple[str, ...]) -> None:  # (oi, xxx, xxx)
  # Debug
  # with open('/tmp/out','a+') as f:
  #   f.write(str(cmds))
  ptr = cliAccept
  for i in range(1, len(cmds)):
    key = cmds[i]
    if key in ptr:
      ptr = cast(Dict[str, Any], ptr[key])
    else:
      print()
      return
  # oi config account test <PLATFORM> <TAB> 补全该平台下的所有 account
  if len(cmds) == 5 and cmds[1:4] == ("config", "account", "test"):
    keys = _account_candidates(cmds[4])
  else:
    keys = list(ptr)
  for k in keys:
    print(k, end=" ")
  print()
