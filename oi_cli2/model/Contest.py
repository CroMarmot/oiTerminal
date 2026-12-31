from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from oi_cli2.model.Problem import Problem


class Contest:

  def __init__(self, oj: str, cid: str):
    self._oj: str = oj
    self._id = cid
    self._url: str = ""
    self._name: str = ""
    self.problems: dict[str, Problem] = {}

  @property
  def id(self) -> str:
    return self._id

  @property
  def name(self) -> str:
    return self._name

  @name.setter
  def name(self, value: str) -> None:
    self._name = value

  @property
  def url(self) -> str:
    return self._url

  @url.setter
  def url(self, value: str) -> None:
    self._url = value

  @property
  def oj(self) -> str:
    return self._oj

  @oj.setter
  def oj(self, value: str) -> None:
    self._oj = value
