import logging

import requests
from requests.cookies import RequestsCookieJar
from requests.structures import CaseInsensitiveDict


class HttpUtil:

  def __init__(self, headers: dict[str, str] | None = None, logger: logging.Logger | None = None) -> None:
    self._headers = headers or {
        "User-Agent":
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36"
    }
    self._request = requests.Session()
    self._timeout = (10, 20)  # connect timeout , read timeout
    self._logger = logger
    if self._headers:
      self._request.headers.update(self._headers)

  def get(self, url: str, allow_redirects: bool = True) -> requests.Response:
    # TODO ? fix kwargs timeout 优先级大于内置_timeout ?
    return self._request.get(url, timeout=self._timeout, allow_redirects=allow_redirects)

  def post(self,
           url: str,
           data: dict[str, str] | list[tuple[str, str]] | str | bytes | None = None,
           allow_redirects: bool = True) -> requests.Response | None:
    try:
      return self._request.post(url, data, timeout=self._timeout, allow_redirects=allow_redirects)
    except Exception:
      if self._logger is not None:
        self._logger.exception("HTTP POST request failed")
      return None

  @property
  def headers(self) -> CaseInsensitiveDict[str]:
    return self._request.headers

  @property
  def cookies(self) -> RequestsCookieJar[str]:
    return self._request.cookies

  @staticmethod
  def abs_url(remote_path: str, oj_prefix: str) -> tuple[str, str]:
    """将相对路径补全为完整 URL 并返回文件名.

    :param remote_path: 原本的文件路径，可能是相对路径也可能是http或https开始的路径
    :param oj_prefix: oj的static文件前缀
    :return: 文件名，原本的补全之后的路径
    """
    if not remote_path.startswith("http://") and not remote_path.startswith("https://"):
      remote_path = oj_prefix.rstrip("/") + "/" + remote_path.lstrip("/")
    file_name = str(str(remote_path).split("/")[-1])
    return file_name, remote_path
