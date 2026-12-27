import logging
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
from codeforces_core.constants import CF_HOST
from codeforces_core.httphelper import HttpHelper, default_headers, add_header, RCPCRedirectionError

CF_CHALLENGE_INDICATORS = (
    'Just a moment...',
    'Attention Required! | Cloudflare',
    'cf-chl',
    '__cf_chl',
    'Enable JavaScript and cookies to continue',
    'Checking if the site connection is secure',
    'Your browser is being checked',
)


def _is_cloudflare_challenge(text: str) -> bool:
  return bool(text) and any(indicator in text for indicator in CF_CHALLENGE_INDICATORS)


class CodeforcesHttpHelper(HttpHelper):
  """支持外部 Cloudflare bypass 服务，并能识别 Cloudflare 拦截页面"""

  def __init__(self, bypass_url: Optional[str] = None, **kwargs) -> None:
    super().__init__(**kwargs)
    self._bypass_url = bypass_url.rstrip('/') if bypass_url else None
    self._hostname = CF_HOST.split('://', 1)[-1]
    self.cloudflare_blocked = False
    self._bypass_cookies_loaded = False
    self._bypass_failed_at: Optional[float] = None
    self._bypass_cooldown = 120.0

  async def open_session(self) -> aiohttp.ClientSession:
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
    if bypass:
      merged['x-hostname'] = self._hostname
    return merged

  def _check_cloudflare(self, text: str, status: int) -> bool:
    if _is_cloudflare_challenge(text):
      self.cloudflare_blocked = True
      self.logger.debug(f'Cloudflare challenge detected (HTTP {status})')
      return True
    return False

  async def _do_request(self, method: str, url: str, headers, data=None, **kwargs):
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

  async def _load_bypass_cookies(self, bypass_url: str, url: str) -> bool:
    if self._bypass_cookies_loaded:
      return True
    try:
      # 使用实际目标 URL，避免 bypass 服务只访问首页拿到无法通过该路径校验的 cookie
      full_url = self._rewrite_url(url, CF_HOST)
      cookies_url = f'{bypass_url}/cookies?url={quote(full_url, safe="")}'
      timeout = aiohttp.ClientTimeout(total=90)
      async with self.session.get(cookies_url, timeout=timeout) as response:
        if response.status != 200:
          self.logger.debug(f'Failed to load cookies from Cloudflare bypass service: HTTP {response.status}')
          return False
        data = await response.json()
        cookies = data.get('cookies') or {}
        if cookies and self.cookie_jar is not None:
          self.cookie_jar.update_cookies(cookies, response_url=URL(CF_HOST))
          self.logger.debug(f'Loaded {len(cookies)} cookies from Cloudflare bypass service')
        self._bypass_cookies_loaded = True
        return True
    except Exception as e:
      self.logger.debug(f'Failed to load cookies from Cloudflare bypass service: {e}')
      return False

  async def _request(self, method: str, url, headers=None, data=None, csrf=False, **kwargs):
    if self.session is None:
      raise Exception('Please open_session() before async_get()')
    if csrf and 'csrf' in self.tokens:
      headers_with_csrf = lambda h: add_header({'X-Csrf-Token': self.tokens['csrf']}, headers=h)
    else:
      headers_with_csrf = lambda h: h

    # 1. 默认直连
    direct_url = self._rewrite_url(url, self.host)
    direct_headers = headers_with_csrf(self._build_headers(headers))
    direct_cf = False
    direct_error = None
    try:
      status, text = await self._do_request(method, direct_url, direct_headers, data=data, **kwargs)
      if _is_cloudflare_challenge(text):
        direct_cf = True
      elif status == 200:
        self.check_rcpc(text)
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
      else:
        direct_error = f'HTTP status {status}'
    except RCPCRedirectionError:
      status, text = await self._do_request(method, direct_url, direct_headers, data=data, **kwargs)
      if _is_cloudflare_challenge(text):
        direct_cf = True
      elif status == 200:
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
      else:
        direct_error = f'HTTP status {status}'
    except Exception as e:
      direct_error = e

    # 2. 直连失败后，若配置了外部 bypass 服务才使用
    bypass_url = self._bypass_url
    if bypass_url and not self._bypass_in_cooldown():
      target_url = self._rewrite_url(url, bypass_url)
      self.logger.debug(f'Using Cloudflare bypass: OI_CLOUDFLARE_BYPASS_URL={bypass_url}, target={target_url}')
      bypass_headers = headers_with_csrf(self._build_headers(headers, bypass=True))

      async def bypass_once():
        status, text = await self._bypass_request(method, url, bypass_url, bypass_headers, data=data)
        if self._check_cloudflare(text, status):
          self._mark_bypass_failed()
          return None
        if status != 200:
          self.logger.error(f'HTTP status {status}')
          self._mark_bypass_failed()
          return None
        # mirror 成功后 bypass 服务已缓存 clearance cookie，此时 /cookies 命中缓存，开销很小
        await self._load_bypass_cookies(bypass_url, url)
        self._bypass_failed_at = None
        return text

      try:
        text = await bypass_once()
        if text is None:
          self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
          return None
        self.check_rcpc(text)
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
      except RCPCRedirectionError:
        try:
          text = await bypass_once()
          if text is None:
            self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
            return None
          if self.cookie_jar_path:
            self.cookie_jar.save(file_path=self.cookie_jar_path)
          return text
        except Exception as e:
          self._mark_bypass_failed()
          self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
          if isinstance(e, TimeoutError):
            self.logger.warning(f'Cloudflare bypass service [{bypass_url}] timed out while solving Cloudflare challenge')
          elif isinstance(e, OSError):
            self.logger.warning(f'Cloudflare bypass service [{bypass_url}] is not running or unreachable')
          else:
            self.logger.error(e)
          return None
      except Exception as e:
        self._mark_bypass_failed()
        self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
        if isinstance(e, TimeoutError):
          self.logger.warning(f'Cloudflare bypass service [{bypass_url}] timed out while solving Cloudflare challenge')
        elif isinstance(e, OSError):
          self.logger.warning(f'Cloudflare bypass service [{bypass_url}] is not running or unreachable')
        else:
          self.logger.error(e)
        return None

    # 3. 未配置 bypass 或直连失败且无法使用 bypass 时，保持原有错误处理
    if direct_cf:
      self.cloudflare_blocked = True
      self.logger.debug('Cloudflare challenge detected')
    elif direct_error is not None:
      self.logger.error(direct_error)
    return None

  async def async_get(self, url, headers=None, csrf=False):
    return await self._request('GET', url, headers=headers, csrf=csrf)

  async def async_post(self, url, data, headers=None, csrf=False, **kwargs):
    return await self._request('POST', url, headers=headers, data=data, csrf=csrf, **kwargs)

  def get_cookie(self, host, key):
    cookie = super().get_cookie(host, key)
    if cookie is None and self._bypass_url and host == CF_HOST:
      cookie = super().get_cookie(self._bypass_url, key)
    return cookie


def CodeforcesGen(account: Account, provider: Provider2) -> BaseOj:
    from oi_cli2.cli.adaptor.Codeforces.Codeforces import Codeforces

    config_folder: ConfigFolder = provider.get(DI_CFG)
    cookie_jar_path = config_folder.get_config_file_path(
        account.platform + "_" + account.account + "_cookies"
    )
    # token_path = config_folder.get_config_file_path(account.platform + '_' + account.account + '_tokens')
    http_logger = logging.getLogger(APP_NAME + ".platforms.codeforces.httphelper")
    bypass_url = get_cloudflare_bypass_url()
    if bypass_url:
      http_logger.debug(f"Cloudflare bypass fallback configured: {bypass_url}")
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
