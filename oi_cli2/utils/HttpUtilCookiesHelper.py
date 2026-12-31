from __future__ import annotations

from typing import TYPE_CHECKING

from requests.cookies import create_cookie
from requests.utils import dict_from_cookiejar

from oi_cli2.core.DI import DI_DB_COOKIES, DI_HTTP
from oi_cli2.utils.consts.ids import DB_COOKIES_ID

if TYPE_CHECKING:
  from oi_cli2.utils.db import PlatformJsonDB
  from oi_cli2.utils.HttpUtil import HttpUtil
  from oi_cli2.utils.Provider2 import Provider2

COOKIE_DOMAINS = {
    "AtCoder": "atcoder.jp",
}


class HttpUtilCookiesHelper:

  def __init__(self) -> None:
    pass

  @staticmethod
  def save_cookie(provider: Provider2, platform: str, account: str) -> None:
    http_util: HttpUtil = provider.get(DI_HTTP)
    db: PlatformJsonDB = provider.get(DI_DB_COOKIES)
    platform_db = db.for_platform(platform)
    data = platform_db.load(DB_COOKIES_ID.cookies) or {}
    data[account] = dict_from_cookiejar(http_util.cookies)

    platform_db.save(DB_COOKIES_ID.cookies, data)

  @staticmethod
  def load_cookie(provider: Provider2, platform: str, account: str) -> bool:
    http_util: HttpUtil = provider.get(DI_HTTP)
    db: PlatformJsonDB = provider.get(DI_DB_COOKIES)
    platform_db = db.for_platform(platform)
    data = platform_db.load(DB_COOKIES_ID.cookies) or {}
    if account in data:
      # 必须带上 domain/path，否则会与服务器下发的新 cookie 形成同名重复，导致 CSRF 校验失败
      domain = COOKIE_DOMAINS.get(platform, "")
      for name, value in data[account].items():
        http_util.cookies.set_cookie(create_cookie(name=name, value=value, domain=domain, path="/"))
      return True
    return False
