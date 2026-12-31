# simple IOC / DI
import logging
from collections.abc import Callable
from typing import Any, ClassVar

from oi_cli2.cli.constant import APP_NAME, CIPHER_KEY
from oi_cli2.core.DI import (
  DI_ACCMAN,
  DI_CFG,
  DI_DB_COOKIES,
  DI_DB_TEMPLATE,
  DI_HTTP,
  DI_LOGGER,
  DI_TEMPMAN,
)
from oi_cli2.utils.account import AccountManager
from oi_cli2.utils.configFolder import ConfigFolder
from oi_cli2.utils.db import PlatformJsonDB
from oi_cli2.utils.enc import AESCipher
from oi_cli2.utils.HttpUtil import HttpUtil
from oi_cli2.utils.Logger import get_logger
from oi_cli2.utils.settings import LAYOUT
from oi_cli2.utils.template import TemplateManager

from .Singleton import singleton


@singleton
class Provider2:
  _objs: ClassVar[dict[str, Any]] = {}
  _fns: ClassVar[dict[str, Any]] = {}
  loop = 0  # 简单防止循环依赖

  def __init__(self) -> None:
    self.reg(DI_CFG, gen_cfg)
    self.reg(DI_LOGGER, gen_logger)
    self.reg(DI_HTTP, gen_http_util)
    self.reg(DI_DB_TEMPLATE, gen_json_db_template)
    self.reg(DI_DB_COOKIES, gen_json_db_cookies)
    self.reg(DI_ACCMAN, gen_account_manager)
    self.reg(DI_TEMPMAN, gen_template_manager)

  def reg(self, key: str, func: Callable[["Provider2"], Any]) -> bool:
    if key in self._fns:
      msg = f"Provider key already registered: {key}"
      raise ValueError(msg)
    self._fns[key] = func
    return True

  def get(self, key: str) -> Any:
    self.loop += 1
    if key not in self._fns:
      msg = f"Provider key not registered: {key}"
      raise KeyError(msg)
    if self.loop >= 100:
      msg = "Provider dependency loop detected"
      raise RuntimeError(msg)
    if key not in self._objs:
      self._objs[key] = self._fns[key](self)

    self.loop -= 1
    return self._objs[key]


def gen_cfg(p: Provider2) -> ConfigFolder:
  return ConfigFolder(LAYOUT.root)


def gen_logger(o: Provider2) -> logging.Logger:
  try:
    config_folder: ConfigFolder = o.get(DI_CFG)
    logger = get_logger(config_folder.log_path())
  except Exception:
    logging.getLogger(APP_NAME).exception("Failed to initialize logger")
    exit(1)
  return logger


def gen_template_manager(o: Provider2) -> TemplateManager:
  return TemplateManager(db=o.get(DI_DB_TEMPLATE))


def gen_account_manager(o: Provider2) -> AccountManager:
  config_folder: ConfigFolder = o.get(DI_CFG)
  logger = o.get(DI_LOGGER)
  db = PlatformJsonDB(config_folder, LAYOUT.secret, LAYOUT.account_file, logger=logger)
  return AccountManager(db=db, cipher=AESCipher(CIPHER_KEY), logger=logger)


def gen_json_db_template(o: Provider2) -> PlatformJsonDB:
  config_folder: ConfigFolder = o.get(DI_CFG)
  return PlatformJsonDB(config_folder, LAYOUT.config, LAYOUT.template_file, logger=o.get(DI_LOGGER))


def gen_json_db_cookies(o: Provider2) -> PlatformJsonDB:
  config_folder: ConfigFolder = o.get(DI_CFG)
  return PlatformJsonDB(config_folder, LAYOUT.secret, LAYOUT.cookies_file, logger=o.get(DI_LOGGER))


def gen_http_util(o: Provider2) -> HttpUtil:
  return HttpUtil(logger=o.get(DI_LOGGER))
