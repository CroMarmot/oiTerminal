import os
from pathlib import Path

from rich.console import Console

from oi_cli2.cli.constant import DEFAULT, RED

PathLike = str | Path

console = Console(color_system="256", style=None, markup=False, highlight=False)

# mac os 的命令似乎不支持 --ignore-trailing-space
diff_cmd = "diff --brief -B --ignore-trailing-space"  # 用于比较
show_diff_cmd = "diff -B --ignore-trailing-space -y"  # 用于展示差异


# TODO 非系统命令diff, 改为 自己实现函数/注入式/支持交互
def diff_result_fn(std_in_file: PathLike, std_out_file: PathLike, user_out_file: PathLike) -> None:
  # 调用系统 diff 命令比较本地测试文件，路径为内部生成
  diff = os.system(f"{diff_cmd} {std_out_file} {user_out_file}")  # noqa: S605
  if diff != 0:
    console.print(RED)
    console.print(f"{'':=^100}")
    with Path(std_in_file).open(encoding="utf-8") as f:
      lines = f.readlines()
      for line in lines[:100]:
        if len(line) > 1000:
            console.print(line.strip()[:1000]+" ...and more") #  line 里 有'\n'
        else:
            console.print(line.strip()) #  line 里 有'\n'
      if len(lines) > 100:
        console.print("...more")
    # os.system(f"cat {std_in_file}")
    console.print("\n-  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  -  - -")
    # 调用系统 diff 命令展示差异，路径为内部生成
    os.system(f"{show_diff_cmd} {std_out_file} {user_out_file}")  # noqa: S605
    console.print("")
    console.print(f"{'':=^100}")
    console.print(DEFAULT)
