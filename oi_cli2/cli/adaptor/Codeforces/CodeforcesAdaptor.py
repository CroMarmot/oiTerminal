import asyncio
import logging
import re
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urljoin
import aiohttp
from yarl import URL
from oi_cli2.cli.constant import APP_NAME
from oi_cli2.core.DI import DI_CFG, DI_LOGGER
from oi_cli2.model.Account import Account
from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.utils.Provider2 import Provider2
from oi_cli2.utils.cloudflare import get_cloudflare_bypass_url
from oi_cli2.utils.configFolder import ConfigFolder
from oi_cli2.utils.settings import LAYOUT
from codeforces_core.constants import CF_HOST
from codeforces_core.httphelper import HttpHelper, default_headers, add_header, RCPCRedirectionError

# 仅匹配真正的 Cloudflare 挑战页特征，避免正常页面内嵌的 Cloudflare 脚本/文本造成误判
CF_CHALLENGE_TITLES = (
    'just a moment...',
    'attention required! | cloudflare',
    'please wait... | cloudflare',
    'checking your browser before accessing',
    'access denied | ',
)
CF_CHALLENGE_MARKERS = (
    'window._cf_chl_opt',
    'id="challenge-error-text"',
    'id="challenge-form"',
    'id="challenge-running"',
    'id="cf-challenge-running"',
    'cf-browser-verification',
    'enable javascript and cookies to continue',
    'checking if the site connection is secure',
    'your browser is being checked',
)
# 真实 Codeforces 页面（登录页、首页等）具有这些结构，绝不判定为 Cloudflare 挑战页
CODEFORCES_PAGE_MARKERS = (
    'class="lang-chooser"',
    'name="x-csrf-token"',
    'class="csrf-token"',
)
CF_COOKIE_PREFIXES = ('cf_', '__cf', '_cf')


def _cloudflare_challenge_reason(text: str) -> Optional[str]:
  if not text:
    return None
  lowered = text.lower()
  if any(marker in lowered for marker in CODEFORCES_PAGE_MARKERS):
    return None
  title_match = re.search(r'<title[^>]*>(.*?)</title>', lowered, re.S)
  if title_match:
    title = title_match.group(1).strip()
    for indicator in CF_CHALLENGE_TITLES:
      if indicator in title:
        return f'title={title[:60]}'
  for marker in CF_CHALLENGE_MARKERS:
    if marker in lowered:
      return f'marker={marker}'
  return None


class CodeforcesHttpHelper(HttpHelper):
  """支持外部 Cloudflare bypass 服务，并能识别 Cloudflare 拦截页面"""

  def __init__(self,
               bypass_url: Optional[str] = None,
               ua_cache_path: Optional[str] = None,
               **kwargs) -> None:
    super().__init__(**kwargs)
    self._bypass_url = bypass_url.rstrip('/') if bypass_url else None
    self._ua_cache_path = ua_cache_path
    self._user_agent: Optional[str] = None
    self._hostname = CF_HOST.split('://', 1)[-1]
    self.cloudflare_blocked = False
    self._bypass_failed_at: Optional[float] = None
    self._bypass_cooldown = 120.0

  async def open_session(self) -> aiohttp.ClientSession:
    if not self._user_agent and self._ua_cache_path:
      ua_path = Path(self._ua_cache_path)
      if ua_path.is_file():
        self._user_agent = ua_path.read_text(encoding='utf-8').strip() or None
    try:
      return await super().open_session()
    except Exception as e:
      cookie_path = Path(self.cookie_jar_path) if self.cookie_jar_path else None
      if cookie_path is None or not cookie_path.is_file():
        raise
      # 旧版本 aiohttp 保存的 cookie 文件格式可能无法被当前版本加载，备份后重建
      backup_path = cookie_path.with_name(cookie_path.name + '.bak')
      cookie_path.replace(backup_path)
      self.logger.warning(
          f'Cookie file [{cookie_path}] is incompatible with current aiohttp version, '
          f'moved to [{backup_path}] and reset, please login again')
      self.logger.debug(f'Failed to load cookie file: {e}')
      return await super().open_session()

  def _rewrite_url(self, url: str, base_url: str) -> str:
    if url.startswith('/'):
      return base_url + url
    if url.startswith(CF_HOST):
      return base_url + url[len(CF_HOST):]
    return url

  def _build_headers(self, headers=None, bypass=False):
    merged = dict(default_headers)
    if headers:
      merged.update(headers)
    if self._user_agent:
      for key in list(merged.keys()):
        if key.lower() == 'user-agent':
          del merged[key]
      merged['User-Agent'] = self._user_agent
    if bypass:
      merged['x-hostname'] = self._hostname
    return merged

  async def _do_request(self, method: str, url: str, headers, data=None, **kwargs):
    assert self.session is not None
    async with self.session.request(method, url, headers=headers, data=data, **kwargs) as response:
      return response.status, await response.text()

  def _forward_cookie_header(self) -> str:
    """把本地 jar 中的 Codeforces 业务 cookie 转发给 bypass 服务（Cloudflare 校验 cookie 由 bypass 自己提供）"""
    if self.cookie_jar is None:
      return ''
    cookies = self.cookie_jar.filter_cookies(URL(CF_HOST))
    return '; '.join(f'{name}={morsel.value}'
                     for name, morsel in cookies.items()
                     if not name.startswith(('cf_', '__cf')))

  def _save_bypass_cookies(self, response: aiohttp.ClientResponse) -> None:
    if self.cookie_jar is not None and response.cookies:
      self.cookie_jar.update_cookies(response.cookies, response_url=URL(CF_HOST))

  def _bypass_in_cooldown(self) -> bool:
    return self._bypass_failed_at is not None and time.monotonic() - self._bypass_failed_at < self._bypass_cooldown

  def _mark_bypass_failed(self) -> None:
    self._bypass_failed_at = time.monotonic()

  def _log_bypass_error(self, bypass_url: str, e: Exception) -> None:
    if isinstance(e, (asyncio.TimeoutError, TimeoutError)):
      self.logger.warning(f'Cloudflare bypass service [{bypass_url}] timed out while solving Cloudflare challenge')
    elif isinstance(e, OSError):
      self.logger.warning(f'Cloudflare bypass service [{bypass_url}] is not running or unreachable')
    else:
      self.logger.error(e)

  async def _bypass_request(self, method: str, url: str, bypass_url: str, headers: dict, data=None):
    """通过 bypass 服务转发请求，并手动跟随重定向，避免 aiohttp 直接跳到 Codeforces 被 Cloudflare 拦截"""
    assert self.session is not None
    request_method = method
    request_data = data
    target = url
    timeout = aiohttp.ClientTimeout(total=120)
    for _ in range(10):
      request_headers = dict(headers)
      cookie_header = self._forward_cookie_header()
      if cookie_header:
        request_headers['Cookie'] = cookie_header
      async with self.session.request(request_method,
                                     self._rewrite_url(target, bypass_url),
                                     headers=request_headers,
                                     data=request_data,
                                     allow_redirects=False,
                                     timeout=timeout) as response:
        status = response.status
        self._save_bypass_cookies(response)
        location = response.headers.get('Location')
        text = await response.text()
      if status in (301, 302, 303, 307, 308) and location:
        next_url = urljoin(CF_HOST + '/', location)
        if not next_url.startswith(CF_HOST):
          self.logger.error(f'Unexpected redirect target from bypass service: {location}')
          return status, text
        target = next_url
        if status == 303 or (status in (301, 302) and request_method != 'GET'):
          request_method = 'GET'
          request_data = None
        continue
      return status, text
    self.logger.error('Too many redirects from Cloudflare bypass service')
    return 0, ''

  def _set_user_agent(self, user_agent: str) -> None:
    self._user_agent = user_agent.strip() or None
    if self._user_agent and self._ua_cache_path:
      ua_path = Path(self._ua_cache_path)
      ua_path.parent.mkdir(parents=True, exist_ok=True)
      ua_path.write_text(self._user_agent, encoding='utf-8')

  def _apply_clearance_cookies(self, cookies: dict) -> None:
    if self.cookie_jar is None:
      return
    existing = self.cookie_jar.filter_cookies(URL(CF_HOST))
    to_update = {}
    for name, value in cookies.items():
      # 只更新 Cloudflare 校验 cookie；Codeforces 会话 cookie 仅在本地不存在时补充，
      # 避免 bypass 浏览器的未登录 cookie 覆盖本地已登录会话
      if name.startswith(CF_COOKIE_PREFIXES) or name not in existing:
        to_update[name] = value
    if to_update:
      self.cookie_jar.update_cookies(to_update, response_url=URL(CF_HOST))

  async def _refresh_clearance(self, url: str) -> bool:
    bypass_url = self._bypass_url
    if not bypass_url or self._bypass_in_cooldown():
      return False
    assert self.session is not None
    full_url = self._rewrite_url(url, CF_HOST)
    cookies_url = f'{bypass_url}/cookies?url={quote(full_url, safe="")}'
    self.logger.debug(f'Using Cloudflare bypass: OI_CLOUDFLARE_BYPASS_URL={bypass_url}, target={full_url}')
    timeout = aiohttp.ClientTimeout(total=120)
    try:
      async with self.session.get(cookies_url, timeout=timeout) as response:
        if response.status != 200:
          self.logger.debug(f'Failed to load cookies from Cloudflare bypass service: HTTP {response.status}')
          self._mark_bypass_failed()
          return False
        data = await response.json()
    except Exception as e:
      self._mark_bypass_failed()
      self._log_bypass_error(bypass_url, e)
      return False
    cookies = data.get('cookies') or {}
    user_agent = data.get('user_agent')
    if user_agent:
      self._set_user_agent(user_agent)
    self._apply_clearance_cookies(cookies)
    self._bypass_failed_at = None
    if self.cookie_jar_path and self.cookie_jar is not None:
      self.cookie_jar.save(file_path=self.cookie_jar_path)
    self.logger.debug(f'Loaded Cloudflare clearance cookies from bypass service ({len(cookies)} cookies)')
    return True

  async def _mirror_fallback(self, method: str, url: str, headers_with_csrf, data=None) -> Optional[str]:
    bypass_url = self._bypass_url
    if not bypass_url:
      return None
    self.logger.debug(
        f'Using Cloudflare bypass mirror: OI_CLOUDFLARE_BYPASS_URL={bypass_url}, '
        f'target={self._rewrite_url(url, bypass_url)}')
    bypass_headers = headers_with_csrf(self._build_headers(bypass=True))
    for attempt in range(2):
      try:
        status, text = await self._bypass_request(method, url, bypass_url, bypass_headers, data=data)
      except Exception as e:
        self._mark_bypass_failed()
        self._log_bypass_error(bypass_url, e)
        return None
      reason = _cloudflare_challenge_reason(text)
      if reason is not None:
        self._mark_bypass_failed()
        self.cloudflare_blocked = True
        self.logger.debug(f'Cloudflare challenge detected ({reason}, HTTP {status})')
        return None
      if status != 200:
        self.logger.error(f'HTTP status {status}')
        self._mark_bypass_failed()
        return None
      try:
        self.check_rcpc(text)
      except RCPCRedirectionError:
        if attempt == 0:
          continue
        return None
      self._bypass_failed_at = None
      if self.cookie_jar_path and self.cookie_jar is not None:
        self.cookie_jar.save(file_path=self.cookie_jar_path)
      return text
    return None

  async def _request(self, method: str, url, headers=None, data=None, csrf=False, **kwargs):
    if self.session is None:
      raise Exception('Please open_session() before async_get()')
    if csrf and 'csrf' in self.tokens:
      headers_with_csrf = lambda h: add_header({'X-Csrf-Token': self.tokens['csrf']}, headers=h)
    else:
      headers_with_csrf = lambda h: h

    direct_url = self._rewrite_url(url, self.host)
    direct_headers = headers_with_csrf(self._build_headers(headers))
    challenge_reason: Optional[str] = None
    direct_error: Optional[object] = None
    refreshed = False
    rcpc_retried = False

    while True:
      try:
        status, text = await self._do_request(method, direct_url, direct_headers, data=data, **kwargs)
      except Exception as e:
        direct_error = e
        break

      reason = _cloudflare_challenge_reason(text)
      if reason is not None:
        challenge_reason = f'{reason}, HTTP {status}'
        if not refreshed and await self._refresh_clearance(url):
          refreshed = True
          direct_headers = headers_with_csrf(self._build_headers(headers))
          continue
        break

      if status != 200:
        direct_error = f'HTTP status {status}'
        break

      try:
        self.check_rcpc(text)
      except RCPCRedirectionError:
        if not rcpc_retried:
          rcpc_retried = True
          continue
        direct_error = 'RCPC redirection loop'
        break

      if self.cookie_jar_path and self.cookie_jar is not None:
        self.cookie_jar.save(file_path=self.cookie_jar_path)
      self.cloudflare_blocked = False
      return text

    # 直连网络异常时，若配置了外部 bypass 服务则尝试通过其转发（兼容需要容器代理访问 CF 的场景）
    if isinstance(direct_error, Exception) and self._bypass_url and not self._bypass_in_cooldown():
      fallback = await self._mirror_fallback(method, url, headers_with_csrf, data=data)
      if fallback is not None:
        return fallback

    if challenge_reason is not None:
      self.cloudflare_blocked = True
      self.logger.debug(f'Cloudflare challenge detected ({challenge_reason})')
    elif direct_error is not None:
      self.logger.error(direct_error)
    return None

  async def async_get(self, url, headers=None, csrf=False):
    return await self._request('GET', url, headers=headers, csrf=csrf)

  async def async_post(self, url, data, headers=None, csrf=False, **kwargs):
    return await self._request('POST', url, headers=headers, data=data, csrf=csrf, **kwargs)


def CodeforcesGen(account: Account, provider: Provider2) -> BaseOj:
    from oi_cli2.cli.adaptor.Codeforces.Codeforces import Codeforces

    config_folder: ConfigFolder = provider.get(DI_CFG)
    cookie_jar_path = str(config_folder.get_config_file_path(
        Path(LAYOUT.secret) / account.platform / (account.account + LAYOUT.codeforces_cookie_suffix)
    ))
    ua_cache_path = str(config_folder.get_config_file_path(
        Path(LAYOUT.secret) / account.platform / (account.account + LAYOUT.codeforces_ua_suffix)
    ))
    # token_path = config_folder.get_config_file_path(account.platform + '_' + account.account + '_tokens')
    http_logger = logging.getLogger(APP_NAME + ".platforms.codeforces.httphelper")
    bypass_url = get_cloudflare_bypass_url()
    if bypass_url:
      http_logger.debug(f"Cloudflare bypass fallback configured: {bypass_url}")
    http = CodeforcesHttpHelper(
        bypass_url=bypass_url,
        token_path="",
        cookie_jar_path=cookie_jar_path,
        ua_cache_path=ua_cache_path,
        logger=http_logger,
    )
    oj: BaseOj = Codeforces(
        http_util=http, logger=provider.get(DI_LOGGER), account=account
    )

    return oj
