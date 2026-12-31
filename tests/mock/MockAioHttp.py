from collections.abc import AsyncIterator, Callable
from typing import Any

import aiohttp
from codeforces_core.interfaces.aiohttp_helper import AioHttpHelperInterface

from tests.mock.MockHttpUtil import MockHttpUtil


class MockAioHttp(AioHttpHelperInterface):

  def __init__(self, host: str) -> None:
    self.inner = MockHttpUtil()
    self.host = host

  def create_form(self, form_data: dict[str, Any]) -> aiohttp.FormData:
    return aiohttp.FormData()

  async def async_get(self,
                      url: str,
                      headers: dict[str, str] | None = None,
                      csrf: bool = False) -> str:
    if not url.startswith("http"):
      url = self.host + url
    return self.inner.get(url=url).text

  async def async_post(self,
                       url: str,
                       data: aiohttp.FormData | dict[str, str],
                       headers: dict[str, str] | None = None,
                       csrf: bool = False,
                       **kwargs: object) -> str:
    if not url.startswith("http"):
      url = self.host + url
    return self.inner.post(url=url, data=data, **kwargs).text

  def update_tokens(self, csrf: str, ftaa: str, bfaa: str, uc: str, usmc: str) -> None:
    return

  async def open_session(self) -> aiohttp.ClientSession:
    return

  def get_tokens(self) -> dict[str, str]:
    return {}

  def get_cookie(self, host: str, key: str) -> str | None:
    return None

  async def close_session(self) -> None:
    return

  # TODO move call back out
  async def websockets(self, url: str, callback: Callable[[Any], tuple[bool, Any]]) -> AsyncIterator[Any]:
    return
