from __future__ import annotations

import asyncio
import logging
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urljoin

import aiohttp
from codeforces_core.constants import CF_HOST
from codeforces_core.httphelper import HttpHelper, RCPCRedirectionError, add_header, default_headers
from yarl import URL

from oi_cli2.cli.constant import APP_NAME
from oi_cli2.core.DI import DI_CFG, DI_LOGGER
from oi_cli2.utils.cloudflare import get_cloudflare_bypass_url, mask_url
from oi_cli2.utils.settings import LAYOUT

if TYPE_CHECKING:
  from collections.abc import Callable

  from oi_cli2.model.Account import Account
  from oi_cli2.model.BaseOj import BaseOj
  from oi_cli2.utils.configFolder import ConfigFolder
  from oi_cli2.utils.Provider2 import Provider2

# 仅匹配真正的 Cloudflare 挑战页特征，避免正常页面内嵌的 Cloudflare 脚本/文本造成误判
CF_CHALLENGE_TITLES = (
    "just a moment...",
    "attention required! | cloudflare",
    "please wait... | cloudflare",
    "checking your browser before accessing",
    "access denied | ",
)
CF_CHALLENGE_MARKERS = (
    "window._cf_chl_opt",
    'id="challenge-error-text"',
    'id="challenge-form"',
    'id="challenge-running"',
    'id="cf-challenge-running"',
    "cf-browser-verification",
    "enable javascript and cookies to continue",
    "checking if the site connection is secure",
    "your browser is being checked",
)
# 真实 Codeforces 页面（登录页、首页等）具有这些结构，绝不判定为 Cloudflare 挑战页
CODEFORCES_PAGE_MARKERS = (
    'class="lang-chooser"',
    'name="x-csrf-token"',
    'class="csrf-token"',
)
class CodeforcesRequestError(Exception):
  """Request to Codeforces failed and did not return usable HTML."""


class CloudflareBlockedError(CodeforcesRequestError):
  """Request to Codeforces was intercepted by a Cloudflare challenge."""


DIRECT_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60, sock_connect=15)


def _cloudflare_challenge_reason(text: str) -> str | None:
  if not text:
    return None
  lowered = text.lower()
  if any(marker in lowered for marker in CODEFORCES_PAGE_MARKERS):
    return None
  title_match = re.search(r"<title[^>]*>(.*?)</title>", lowered, re.DOTALL)
  if title_match:
    title = title_match.group(1).strip()
    for indicator in CF_CHALLENGE_TITLES:
      if indicator in title:
        return f"title={title[:60]}"
  for marker in CF_CHALLENGE_MARKERS:
    if marker in lowered:
      return f"marker={marker}"
  return None


class CodeforcesHttpHelper(HttpHelper):
  """支持外部 Cloudflare bypass 服务，并能识别 Cloudflare 拦截页面."""

  def __init__(self,
               bypass_url: str | None = None,
               *,
               cookie_jar_path: str,
               token_path: str,
               logger: logging.Logger) -> None:
    super().__init__(cookie_jar_path=cookie_jar_path, token_path=token_path, logger=logger)
    self._bypass_url = bypass_url.rstrip("/") if bypass_url else None
    self._hostname = CF_HOST.split("://", 1)[-1]
    self.cloudflare_blocked = False
    self._bypass_failed_at: float | None = None
    self._bypass_cooldown = 120.0

  async def open_session(self) -> aiohttp.ClientSession:
    try:
      return await super().open_session()
    except Exception as e:
      cookie_path = Path(self.cookie_jar_path) if self.cookie_jar_path else None
      if cookie_path is None or not cookie_path.is_file():
        raise
      # 旧版本 aiohttp 保存的 cookie 文件格式可能无法被当前版本加载，备份后重建
      backup_path = cookie_path.with_name(cookie_path.name + ".bak")
      cookie_path.replace(backup_path)
      self.logger.warning(
          f"Cookie file [{cookie_path}] is incompatible with current aiohttp version, "
          f"moved to [{backup_path}] and reset, please login again")
      self.logger.debug(f"Failed to load cookie file: {e}")
      return await super().open_session()

  def _rewrite_url(self, url: str, base_url: str) -> str:
    if url.startswith("/"):
      return base_url + url
    if url.startswith(CF_HOST):
      return base_url + url[len(CF_HOST):]
    return url

  def _build_headers(self, headers: dict[str, str] | None = None, bypass: bool = False) -> dict[str, str]:
    merged = dict(default_headers)
    if headers:
      merged.update(headers)
    if bypass:
      merged["x-hostname"] = self._hostname
    return merged

  async def _do_request(self, method: str, url: str, headers: dict[str, str], data: Any = None, **kwargs: Any) -> tuple[int, str]:
    if self.session is None:
      msg = "Session is not initialized"
      raise RuntimeError(msg)
    kwargs.setdefault("timeout", DIRECT_REQUEST_TIMEOUT)
    async with self.session.request(method, url, headers=headers, data=data, **kwargs) as response:
      return response.status, await response.text()

  def _forward_cookie_header(self) -> str:
    """把本地 jar 中的 Codeforces 业务 cookie 转发给 bypass 服务（Cloudflare 校验 cookie 由 bypass 自己提供）."""
    if self.cookie_jar is None:
      return ""
    cookies = self.cookie_jar.filter_cookies(URL(CF_HOST))
    return "; ".join(f"{name}={morsel.value}"
                     for name, morsel in cookies.items()
                     if not name.startswith(("cf_", "__cf")))

  def _save_bypass_cookies(self, response: aiohttp.ClientResponse) -> None:
    if self.cookie_jar is not None and response.cookies:
      self.cookie_jar.update_cookies(response.cookies, response_url=URL(CF_HOST))

  def _bypass_in_cooldown(self) -> bool:
    return self._bypass_failed_at is not None and time.monotonic() - self._bypass_failed_at < self._bypass_cooldown

  def _mark_bypass_failed(self) -> None:
    self._bypass_failed_at = time.monotonic()

  def _log_bypass_error(self, bypass_url: str, e: Exception) -> None:
    masked_url = mask_url(bypass_url)
    if isinstance(e, (asyncio.TimeoutError, TimeoutError)):
      self.logger.warning(f"Cloudflare bypass service [{masked_url}] timed out while solving Cloudflare challenge")
    elif isinstance(e, OSError):
      self.logger.warning(f"Cloudflare bypass service [{masked_url}] is not running or unreachable")
    else:
      self.logger.error(f"Cloudflare bypass service [{masked_url}] request failed ({type(e).__name__})")

  async def _bypass_request(self, method: str, url: str, bypass_url: str, headers: dict[str, str], data: Any = None) -> tuple[int, str]:
    """通过 bypass 服务转发请求，并手动跟随重定向，避免 aiohttp 直接跳到 Codeforces 被 Cloudflare 拦截."""
    if self.session is None:
      msg = "Session is not initialized"
      raise RuntimeError(msg)
    request_method = method
    request_data = data
    target = url
    timeout = aiohttp.ClientTimeout(total=120)
    for _ in range(10):
      request_headers = dict(headers)
      cookie_header = self._forward_cookie_header()
      if cookie_header:
        request_headers["Cookie"] = cookie_header
      async with self.session.request(request_method,
                                     self._rewrite_url(target, bypass_url),
                                     headers=request_headers,
                                     data=request_data,
                                     allow_redirects=False,
                                     timeout=timeout) as response:
        status = response.status
        self._save_bypass_cookies(response)
        location = response.headers.get("Location")
        text = await response.text()
      if status in (301, 302, 303, 307, 308) and location:
        next_url = urljoin(CF_HOST + "/", location)
        if not next_url.startswith(CF_HOST):
          self.logger.error("Unexpected redirect target from bypass service")
          return status, text
        target = next_url
        if status == 303 or (status in (301, 302) and request_method != "GET"):
          request_method = "GET"
          request_data = None
        continue
      return status, text
    self.logger.error("Too many redirects from Cloudflare bypass service")
    return 0, ""

  async def _cached_entries(self, bypass_url: str) -> int | None:
    if self.session is None:
      msg = "Session is not initialized"
      raise RuntimeError(msg)
    try:
      async with self.session.get(
          f"{bypass_url}/cache/stats",
          timeout=aiohttp.ClientTimeout(total=15),
      ) as response:
        if response.status != 200:
          return None
        data = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, OSError) as e:
      self.logger.debug(f"Failed to query Cloudflare bypass cache stats ({type(e).__name__})")
      return None
    try:
      return int(data.get("cached_entries", 0))
    except (AttributeError, TypeError, ValueError):
      return None

  async def _warm_cache(self, url: str) -> bool:
    bypass_url = self._bypass_url
    if not bypass_url:
      return False
    if self.session is None:
      msg = "Session is not initialized"
      raise RuntimeError(msg)
    full_url = self._rewrite_url(url, CF_HOST)
    warm_url = f'{bypass_url}/html?url={quote(full_url, safe="")}'
    self.logger.debug(f"Warming Cloudflare bypass cache via /html: {full_url}")
    try:
      async with self.session.get(
          warm_url,
          timeout=aiohttp.ClientTimeout(total=120),
      ) as response:
        status = response.status
        text = await response.text()
    except (aiohttp.ClientError, TimeoutError, OSError) as e:
      self._log_bypass_error(bypass_url, e)
      return False
    if status != 200:
      self._mark_bypass_failed()
      raise CodeforcesRequestError(f"HTTP status {status}")
    reason = _cloudflare_challenge_reason(text)
    if reason is not None:
      self.logger.warning(f"Cloudflare bypass cache warmup still challenged ({reason})")
      return False
    if await self._cached_entries(bypass_url) == 0:
      self.logger.warning(
          "Cloudflare bypass cache is empty after /html warmup; "
          "start the service with CF_CACHE_ENABLED=true")
    return True

  async def _mirror_request(self, method: str, url: str, headers_with_csrf: Callable[[dict[str, str]], dict[str, str]],
                            data: Any = None) -> str | None:
    bypass_url = self._bypass_url
    if not bypass_url:
      return None
    self.logger.debug(f"Using Cloudflare bypass mirror: {mask_url(bypass_url)}")
    bypass_headers = headers_with_csrf(self._build_headers(bypass=True))
    for attempt in range(2):
      try:
        status, text = await self._bypass_request(method, url, bypass_url, bypass_headers, data=data)
      except (aiohttp.ClientError, TimeoutError, OSError) as e:
        self._mark_bypass_failed()
        self._log_bypass_error(bypass_url, e)
        return None
      reason = _cloudflare_challenge_reason(text)
      if reason is not None:
        self._mark_bypass_failed()
        self.cloudflare_blocked = True
        self.logger.debug(f"Cloudflare challenge detected ({reason}, HTTP {status})")
        return None
      if status != 200:
        self._mark_bypass_failed()
        raise CodeforcesRequestError(f"HTTP status {status}")
      try:
        self.check_rcpc(text)
      except RCPCRedirectionError:
        if attempt == 0:
          continue
        return None
      self._bypass_failed_at = None
      self.cloudflare_blocked = False
      if self.cookie_jar_path and self.cookie_jar is not None:
        self.cookie_jar.save(file_path=self.cookie_jar_path)
      return text
    return None

  async def _request(self, method: str, url: str, headers: dict[str, str] | None = None, data: Any = None,  # noqa: C901
                     csrf: bool = False, **kwargs: Any) -> str:
    if self.session is None:
      raise Exception("Please open_session() before async_get()")
    csrf_token = self.tokens.get("csrf") if csrf else None

    def headers_with_csrf(h: dict[str, str]) -> dict[str, str]:
      if csrf_token is None:
        return h
      return add_header({"X-Csrf-Token": csrf_token}, headers=h)

    # 按 README 使用 mirror 模式同时绕过 JS 挑战和 TLS 指纹校验；
    # /cookies 与 mirror 直接跑浏览器时 cf_clearance 尚未写入，先通过 /html 预热缓存
    if self._bypass_url and not self._bypass_in_cooldown():
      warm_attempted = False
      if await self._cached_entries(self._bypass_url) == 0:
        warm_attempted = True
        await self._warm_cache(url)
      mirrored = await self._mirror_request(method, url, headers_with_csrf, data=data)
      if mirrored is not None:
        return mirrored
      if not warm_attempted and await self._warm_cache(url):
        self._bypass_failed_at = None
        mirrored = await self._mirror_request(method, url, headers_with_csrf, data=data)
        if mirrored is not None:
          return mirrored

    direct_url = self._rewrite_url(url, self.host)
    direct_headers = headers_with_csrf(self._build_headers(headers))
    challenge_reason: str | None = None
    direct_error: object | None = None
    rcpc_retried = False

    while True:
      try:
        status, text = await self._do_request(method, direct_url, direct_headers, data=data, **kwargs)
      except (aiohttp.ClientError, TimeoutError, OSError) as e:
        direct_error = e
        break

      reason = _cloudflare_challenge_reason(text)
      if reason is not None:
        challenge_reason = f"{reason}, HTTP {status}"
        break

      if status != 200:
        direct_error = f"HTTP status {status}"
        break

      try:
        self.check_rcpc(text)
      except RCPCRedirectionError:
        if not rcpc_retried:
          rcpc_retried = True
          continue
        direct_error = "RCPC redirection loop"
        break

      if self.cookie_jar_path and self.cookie_jar is not None:
        self.cookie_jar.save(file_path=self.cookie_jar_path)
      self.cloudflare_blocked = False
      return text

    if challenge_reason is not None:
      self.cloudflare_blocked = True
      self.logger.debug(f"Cloudflare challenge detected ({challenge_reason})")
      raise CloudflareBlockedError(f"Cloudflare challenge detected ({challenge_reason})")
    if direct_error is not None:
      self.logger.error(direct_error)
      raise CodeforcesRequestError(f"Codeforces request failed: {direct_error}")
    raise CodeforcesRequestError("Codeforces request failed: empty response")

  async def async_get(self, url: str, headers: dict[str, str] | None = None, csrf: bool = False) -> str:
    return await self._request("GET", url, headers=headers, csrf=csrf)

  async def async_post(self, url: str, data: Any, headers: dict[str, str] | None = None, csrf: bool = False,
                       **kwargs: Any) -> str:
    return await self._request("POST", url, headers=headers, data=data, csrf=csrf, **kwargs)


def codeforces_gen(account: Account, provider: Provider2) -> BaseOj:
    # 延迟导入，避免与 Codeforces 模块循环导入
    from oi_cli2.cli.adaptor.Codeforces.Codeforces import Codeforces  # noqa: PLC0415

    config_folder: ConfigFolder = provider.get(DI_CFG)
    cookie_jar_path = str(config_folder.get_config_file_path(
        Path(LAYOUT.secret) / account.platform / (account.account + LAYOUT.codeforces_cookie_suffix)
    ))
    # token_path = config_folder.get_config_file_path(account.platform + '_' + account.account + '_tokens')
    http_logger = logging.getLogger(APP_NAME + ".platforms.codeforces.httphelper")
    bypass_url = get_cloudflare_bypass_url()
    if bypass_url:
      http_logger.debug(f"Cloudflare bypass configured: {mask_url(bypass_url)}")
    http = CodeforcesHttpHelper(
        bypass_url=bypass_url,
        token_path="",
        cookie_jar_path=cookie_jar_path,
        logger=http_logger,
    )
    oj: BaseOj = Codeforces(
        http_util=http, logger=provider.get(DI_LOGGER), account=account
    )

    return oj
