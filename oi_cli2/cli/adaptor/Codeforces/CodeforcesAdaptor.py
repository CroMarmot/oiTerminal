import logging
from typing import Optional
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
    'cf-turnstile',
    'challenges.cloudflare.com',
    'cf-chl',
    '__cf_chl',
    'cdn-cgi/challenge-platform',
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

  def _rewrite_url(self, url: str) -> str:
    if not self._bypass_url:
      return url
    if url.startswith('/'):
      return self._bypass_url + url
    if url.startswith(CF_HOST):
      return self._bypass_url + url[len(CF_HOST):]
    return url

  def _build_headers(self, headers=None):
    merged = dict(default_headers)
    if headers:
      merged.update(headers)
    if self._bypass_url:
      merged['x-hostname'] = self._hostname
    return merged

  def _check_cloudflare(self, text: str, status: int) -> bool:
    if _is_cloudflare_challenge(text):
      self.cloudflare_blocked = True
      self.logger.debug(f'Cloudflare challenge detected (HTTP {status})')
      return True
    return False

  async def async_get(self, url, headers=None, csrf=False):
    if self.session is None:
      raise Exception('Please open_session() before async_get()')
    headers = self._build_headers(headers)
    if csrf and 'csrf' in self.tokens:
      headers = add_header({'X-Csrf-Token': self.tokens['csrf']}, headers=headers)
    url = self._rewrite_url(url)
    if url.startswith('/'):
      url = self.host + url
    try:
      async with self.session.get(url, headers=headers) as response:
        text = await response.text()
        if self._check_cloudflare(text, response.status):
          return None
        if response.status != 200:
          self.logger.error(f'HTTP status {response.status}')
          return None
        self.check_rcpc(text)
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
    except RCPCRedirectionError:
      async with self.session.get(url, headers=headers) as response:
        text = await response.text()
        if self._check_cloudflare(text, response.status):
          return None
        if response.status != 200:
          self.logger.error(f'HTTP status {response.status}')
          return None
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
    except Exception as e:
      self.logger.error(e)

  async def async_post(self, url, data, headers=None, csrf=False, **kwargs):
    if self.session is None:
      raise Exception('Please open_session() before async_get()')
    headers = self._build_headers(headers)
    if csrf and 'csrf' in self.tokens:
      headers = add_header({'X-Csrf-Token': self.tokens['csrf']}, headers=headers)
    url = self._rewrite_url(url)
    if url.startswith('/'):
      url = self.host + url
    try:
      async with self.session.post(url, headers=headers, data=data, **kwargs) as response:
        text = await response.text()
        if self._check_cloudflare(text, response.status):
          return None
        if response.status != 200:
          self.logger.error(f'HTTP status {response.status}')
          return None
        self.check_rcpc(text)
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
    except RCPCRedirectionError:
      async with self.session.post(url, headers=headers, data=data) as response:
        text = await response.text()
        if self._check_cloudflare(text, response.status):
          return None
        if response.status != 200:
          self.logger.error(f'HTTP status {response.status}')
          return None
        if self.cookie_jar_path:
          self.cookie_jar.save(file_path=self.cookie_jar_path)
        return text
    except Exception as e:
      self.logger.error(e)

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
      http_logger.info(f"Using Cloudflare bypass service: {bypass_url}")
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
