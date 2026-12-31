import errno
from pathlib import Path
from typing import Union

PathLike = Union[str, Path]


def force_symlink(src: PathLike, dst: PathLike) -> None:
  src_path, dst_path = Path(src), Path(dst)
  try:
    dst_path.symlink_to(src_path)
  except OSError as e:
    if e.errno == errno.EEXIST:
      dst_path.unlink()
      dst_path.symlink_to(src_path)
