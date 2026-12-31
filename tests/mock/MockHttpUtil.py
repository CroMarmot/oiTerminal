import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests
from requests import RequestException, Response
from requests.cookies import RequestsCookieJar
from requests.structures import CaseInsensitiveDict

# 配置url regex 和 mock文件
url2file = {
    "^https://codeforces.com/contests.*$": "codeforces_contests",
    "^https://codeforces.com/contest/\\d*/problem/.*$": "codeforces_problem",
    "^https://codeforces.com/contest/\\d*$": "codeforces_contest",
    "^https://codeforces.com/contest/1720/standings/friends/true$": "codeforces_standing1720",
    "^https://codeforces.com/contest/1721/standings/friends/true$": "codeforces_standing1721",
    "^https://codeforces.com/contest/\\d*/standings/friends/true$": "codeforces_standing"
}


class MockHttpUtil(object):

  def __init__(self,
               headers: Optional[Dict[str, str]] = None,
               logger: Optional[logging.Logger] = None,
               *args: Any,
               **kwargs: Any) -> None:
    self._headers = headers
    self._request = requests.session()
    self._timeout = (7, 12)
    self._logger = logger
    if self._headers:
      self._request.headers.update(self._headers)

  def get(self, url: str, **kwargs: Any) -> Response:
    for key in url2file:
      if re.match(key, url):
        file = (Path(__file__).parent / ".mock" / url2file[key]).open(mode="r")
        all_of_it = file.read()
        file.close()
        resp = Response()
        resp._content = all_of_it.encode()
        resp.status_code = 200
        return resp
    else:
      raise Exception(f"url[{url}] not match")

  def post(self, url: str, data: Any = None, json: Any = None, **kwargs: Any) -> Optional[Response]:
    try:
      response = self._request.post(url, data, json, timeout=self._timeout, **kwargs)
      return response
    except RequestException as e:
      if self._logger is not None:
        self._logger.exception(e)
      return None

  @property
  def headers(self) -> CaseInsensitiveDict[str]:
    return self._request.headers

  @property
  def cookies(self) -> RequestsCookieJar[str]:
    return self._request.cookies

  @staticmethod
  def abs_url(remote_path: str, oj_prefix: str) -> Tuple[str, str]:
    """

    :param remote_path: 原本的文件路径，可能是相对路径也可能是http或https开始的路径
    :param oj_prefix: oj的static文件前缀
    :return: 文件名，原本的补全之后的路径
    """
    if not remote_path.startswith("http://") and not remote_path.startswith("https://"):
      remote_path = oj_prefix.rstrip("/") + "/" + remote_path.lstrip("/")
    file_name = str(str(remote_path).split("/")[-1])
    return file_name, remote_path
