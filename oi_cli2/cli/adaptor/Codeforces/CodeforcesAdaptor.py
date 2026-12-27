import logging
from typing import Optional
from urllib.parse import quote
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

  async def _load_bypass_cookies(self, bypass_url: str):
    if self._bypass_cookies_loaded:
      return
    self._bypass_cookies_loaded = True
    try:
      cookies_url = f'{bypass_url}/cookies?url={quote(CF_HOST, safe="")}'
      async with self.session.get(cookies_url) as response:
        if response.status != 200:
          return
        data = await response.json()
        cookies = data.get('cookies') or {}
        if cookies and self.cookie_jar is not None:
          self.cookie_jar.update_cookies(cookies, response_url=URL(CF_HOST))
          self.logger.debug(f'Loaded {len(cookies)} cookies from Cloudflare bypass service')
    except Exception as e:
      self.logger.debug(f'Failed to load cookies from Cloudflare bypass service: {e}')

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
    if bypass_url:
      target_url = self._rewrite_url(url, bypass_url)
      self.logger.debug(f'Using Cloudflare bypass: OI_CLOUDFLARE_BYPASS_URL={bypass_url}, target={target_url}')
      await self._load_bypass_cookies(bypass_url)
      bypass_headers = headers_with_csrf(self._build_headers(headers, bypass=True))
      try:
        status, text = await self._do_request(method, target_url, bypass_headers, data=data, **kwargs)
        if self._check_cloudflare(text, status):
          return None
        if status != 200:
          self.logger.error(f'HTTP status {status}')
          return None
        self.check_rcpc(text)
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
      except RCPCRedirectionError:
        try:
          status, text = await self._do_request(method, target_url, bypass_headers, data=data, **kwargs)
          if self._check_cloudflare(text, status):
            return None
          if status != 200:
            self.logger.error(f'HTTP status {status}')
            return None
          if self.cookie_jar_path:
            self.cookie_jar.save(file_path=self.cookie_jar_path)
          return text
        except Exception as e:
          self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
          if isinstance(e, OSError):
            self.logger.warning(f'Cloudflare bypass service [{bypass_url}] is not running or unreachable')
          else:
            self.logger.error(e)
          return None
      except Exception as e:
        self.cloudflare_blocked = self.cloudflare_blocked or direct_cf
        if isinstance(e, OSError):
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
