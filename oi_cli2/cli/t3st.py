#!/usr/bin/env python3
from __future__ import annotations

import datetime
import logging
import os
import shlex
import shutil
import subprocess
import time
import traceback
from pathlib import Path
from typing import TYPE_CHECKING

import click
import psutil
from rich.console import Console
from rich.table import Table

from oi_cli2.cli.constant import APP_NAME
from oi_cli2.core.DI import DI_CFG, DI_TEMPMAN
from oi_cli2.model.FolderState import FolderState
from oi_cli2.utils.diffTool import diff_result_fn
from oi_cli2.utils.Provider2 import Provider2
from oi_cli2.utils.settings import LAYOUT

if TYPE_CHECKING:
  from collections.abc import Callable

  from oi_cli2.model.Template import Template
  from oi_cli2.utils.configFolder import ConfigFolder
  from oi_cli2.utils.template import TemplateManager

console = Console(color_system="256", style=None)

logger = logging.getLogger(APP_NAME + ".tester")


def tester(
    in_out_list: list[tuple[Path, Path]],
    work_folder: Path,
    test_files: list[Path],
    template: Template,
    diff_fn: Callable[[Path, Path, Path], None],
) -> None:
    """All path is abspath.

    - copy code into work_folder
    - run compilation command
    - run binary with std_in and user output into work_folder
    - compare std_out with user_out
    """
    console.print()
    work_folder = Path(work_folder)
    work_folder.mkdir(parents=True, exist_ok=True)
    origin_cwd = Path.cwd()
    # makefolder & mv code 2 folder
    for code_path in test_files:
        code_path = Path(code_path)
        fname = code_path.name
        if not code_path.exists():
            raise FileNotFoundError(f"'{code_path}' not found!")
        shutil.copy(code_path, work_folder / fname)
    try:
        # compile
        os.chdir(work_folder)
        logger.info(f"Tester folder: {work_folder}")
        logger.info("Start compiling.")
        logger.info(f"Run [{template.compilation}]")
        # 执行用户配置的模板编译命令，需要 shell 语义
        if os.system(template.compilation) != 0:  # noqa: S605
            logger.error("Complete Failed.")
            return
        logger.info("Successful compilation.")
        args = shlex.split(template.execute)
        if args:
            binary_path = Path(args[0])
            if not binary_path.is_absolute():
                binary_path = work_folder / binary_path
            console.print(f"Binary file: {binary_path.resolve()}")
        # run  "" not better than 'time' in bash but worse is better :-)
        # TODO 指定测试后缀
        for std_in_file, std_out_file in in_out_list:
            std_in_file, std_out_file = Path(std_in_file), Path(std_out_file)
            user_out_file = work_folder / std_out_file.name
            start_time = datetime.datetime.now(datetime.UTC)
            # command = f'"{template.execute}" < "{std_in_file}" > "{user_out_file}"'
            # logger.debug(command)
            # os.system(command)
            try:
                logger.info(f"Execute: [{args}]")
                logger.debug(f"in: [{std_in_file}]")
                logger.debug(f"out: [{user_out_file}]")
                # 使用subprocess运行二进制程序
                process = subprocess.Popen(
                    args,
                    stdin=std_in_file.open(encoding="utf-8"),
                    stdout=user_out_file.open("w", encoding="utf-8"),
                    stderr=subprocess.PIPE,
                    text=True,
                )
                # 获取程序执行的进程ID
                pid = process.pid
                virtual_memory_size_mb = 0
                # 这个比 ru_maxrss 更和cf的一致
                while process.poll() is None:  # 进程存在时
                    # 使用psutil获取程序的虚拟内存信息
                    p = psutil.Process(pid)
                    virtual_memory_info = p.memory_info()
                    # 获取虚拟内存大小（以字节为单位）
                    virtual_memory_size = virtual_memory_info.vms
                    virtual_memory_size_mb = round(virtual_memory_size / 1024 / 1024, 2)
                    # print( f"Virtual Memory Size of the binary program: {virtual_memory_size_mb} MB ")
                    time.sleep(0.1)  # 暂停一秒钟，可根据需要调整

                # 等待程序执行完成
                _, stderr = process.communicate()  # stdout is None (to the file)
                if stderr != "":
                    logger.warning(f"stderr: {stderr}")
                return_code = process.returncode
                if return_code != 0:
                    logger.warning(f"return code: {return_code}")
            except Exception:
                logger.exception("Error running binary program")
                return

            end_time = datetime.datetime.now(datetime.UTC)

            table = Table().grid()
            table.add_column(min_width=20)
            table.add_column()
            table.add_row(
                "TestCase",
                f"{std_in_file.name} => {std_out_file.name}",
            )
            table.add_row("Input file", str(std_in_file.resolve()))
            table.add_row("Expected output", str(std_out_file.resolve()))
            table.add_row("User output", str(user_out_file.resolve()))
            table.add_row(
                "Time spend",
                f"[green]{(end_time - start_time).total_seconds()} s[/green]",
            )
            # TODO COMPARE TIME
            if virtual_memory_size_mb != 0:
                table.add_row(
                    "Virtual Memory", f"[green]{virtual_memory_size_mb} MB[/green]"
                )
            console.print(table)
            diff_fn(std_in_file, std_out_file, user_out_file)
    finally:
        os.chdir(origin_cwd)


# t3st is test, don't trigger pytest
def t3st_main(in_out_list: list[tuple[Path, Path]]) -> bool:
    tm: TemplateManager = Provider2().get(DI_TEMPMAN)
    config_folder: ConfigFolder = Provider2().get(DI_CFG)

    # get language config
    _, fetched_dir, cache_dir = config_folder.resolve_problem_dirs()
    state_file = fetched_dir / LAYOUT.state_file
    if not state_file.is_file():
        raise Exception(f"STATE_FILE [{state_file}] NOT EXIST!")
    state_oj = FolderState.load(state_file)
    logger.debug(f"Loaded state:{state_oj}")

    template = tm.get_template_by_name(
        platform=state_oj.oj, name=state_oj.template_alias
    )

    if template is None:
        logger.error(f"Template not found by [{state_oj.oj},{state_oj.template_alias}]")
        return False

    source_file_name = state_oj.source_file

    if len(in_out_list) == 0:
        testcase_folder = fetched_dir
        if LAYOUT.in_prefix == LAYOUT.out_prefix:
            msg = "Input and output file prefixes must differ"
            raise RuntimeError(msg)
        files = {path.name for path in testcase_folder.iterdir()} if testcase_folder.is_dir() else set()
        for filename in sorted(files):
            if filename.startswith(LAYOUT.in_prefix):
                out_name = LAYOUT.out_prefix + filename[len(LAYOUT.in_prefix):]
                if out_name in files:
                    in_out_list.append(
                        (
                            testcase_folder / filename,
                            testcase_folder / out_name,
                        )
                    )
                else:
                    logger.warning(
                        f"[red]Input file found <{filename}>, output file not found.[/red]"
                    )
                    console.print(
                        f"[red]Input file found <{filename}>, output file not found.[/red]"
                    )

    cache_dir.mkdir(parents=True, exist_ok=True)
    tester(
        in_out_list=in_out_list,
        work_folder=cache_dir.resolve(),
        test_files=[Path(source_file_name).resolve()],
        template=template,
        diff_fn=diff_result_fn,
    )

    # shutil.rmtree(cache_dir)
    # logger.debug('test finished')
    return True


@click.command(name="test")
@click.option("-i", "--input", "input_file", default="")
@click.option("-o", "--output", default="")
def t3st_command(input_file: str, output: str) -> None:
    try:
        if (input_file != "") == (output != ""):
            if input_file != "":
                t3st_main([(Path(input_file).resolve(), Path(output).resolve())])
            else:
                t3st_main([])
        else:
            console.print("[red] input and output should be both provided[/red]")
    except KeyboardInterrupt:
        logger.info("Interrupt by user")
    except Exception:
        logger.exception(traceback.format_exc())
