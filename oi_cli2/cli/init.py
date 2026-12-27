from pathlib import Path
import sys
import click
from oi_cli2.cli.constant import OT_FOLDER, USER_CONFIG_FILE
from oi_cli2.utils.configFolder import ConfigFolder


@click.command()
def init():
  """Init oi folder"""
  folder = Path(OT_FOLDER)
  config_folder = ConfigFolder(OT_FOLDER).get_root_folder()
  if config_folder is None:
    folder.mkdir(parents=True, exist_ok=True)
    print(f'{folder} Created, oi folder inited.')
    with open(".gitignore", 'a') as f:
      f.write(str(folder / USER_CONFIG_FILE))
  else:
    print(f'{config_folder}/.oiTerminal Exist', file=sys.stderr)
