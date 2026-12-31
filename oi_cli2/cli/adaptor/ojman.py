from collections.abc import Callable
from typing import ClassVar

from oi_cli2.model.Account import Account
from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.utils.Provider2 import Provider2

T_OJFn = Callable[[Account, Provider2], BaseOj]


class OJManager:
  _ojFn: ClassVar[dict[str, T_OJFn]] = {}
  # _ojObj: Dict[str, BaseOj] = {}

  @staticmethod
  def reg_oj(platform: str, fn: T_OJFn) -> bool:
    if platform in OJManager._ojFn:
      return False
    OJManager._ojFn[platform] = fn
    return True

  @staticmethod
  def create_oj(platform: str, account: Account, provider: Provider2) -> BaseOj:
    if platform in OJManager._ojFn:
      return OJManager._ojFn[platform](account, provider)
    raise Exception(f"Unknown Platform [{platform}]")
