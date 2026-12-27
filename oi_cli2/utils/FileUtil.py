from pathlib import Path
from shutil import copyfile
from typing import Union

PathLike = Union[str, Path]


class FileUtil:

  @staticmethod
  def write(out_path: PathLike, data: str):
    # if no folder create folder
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as file_ins:
      file_ins.write(data)

  @staticmethod
  def copy(source_path: PathLike, dest_path: PathLike):
    source, dest = Path(source_path), Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, dest)

  @staticmethod
  def read(out_path: PathLike) -> str:
    assert False
    return f'TODO {out_path}'
