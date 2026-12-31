import logging

from oi_cli2.model.Account import Account

# 静态配置
from oi_cli2.utils.consts.ids import Ids

# 依赖注入
from oi_cli2.utils.db import PlatformJsonDB
from oi_cli2.utils.enc import AESCipher


class AccountManager:

  def __init__(self, db: PlatformJsonDB, cipher: AESCipher, logger: logging.Logger | None = None):
    self.db = db
    self.cipher = cipher
    self.logger = logger or logging.getLogger(__name__)

  @staticmethod
  def _sort_accounts(acc_list: list[Account]) -> None:
    acc_list.sort(key=lambda acc0: (acc0.platform, -acc0.default, acc0.account, acc0.password))

  def _get_account_list(self, platform: str | None = None) -> list[Account]:
    if platform is not None:
      raw_list: list[dict] = self.db.for_platform(platform).load(Ids.account) or []
      return list(map(lambda d: Account().dict_init(d), raw_list))
    acc_list: list[Account] = []
    for platform_name in self.db.platforms():
      acc_list.extend(self._get_account_list(platform_name))
    return acc_list

  def _set_account_list(self, platform: str, acc_list: list[Account]) -> None:
    self._sort_accounts(acc_list)
    self.db.for_platform(platform).save(Ids.account, list(map(lambda d: d.__dict__, acc_list)))

  def get_list(self) -> list[Account]:
    acc_list = self._get_account_list()
    self._sort_accounts(acc_list)
    return acc_list

  def set_default(self, index: int) -> None:
    accs: list[Account] = self.get_list()
    if not 0 <= index < len(accs):
      msg = f"Account index out of range: {index}"
      raise IndexError(msg)
    target = accs[index]
    platform_accs = self._get_account_list(target.platform)
    for i in range(len(platform_accs)):
      if platform_accs[i].account == target.account:
        platform_accs[i].default = True
      else:
        platform_accs[i].default = False
    self._set_account_list(target.platform, platform_accs)

  def get_default_account(self, platform: str) -> Account:
    accs: list[Account] = self._get_account_list(platform)
    for i in range(len(accs)):
      if accs[i].platform == platform and accs[i].default:
        return accs[i]
    raise ValueError(f"Account Not Found in Platform [{platform}]")

  def get_account(self, platform: str, account: str) -> Account | None:
    accs: list[Account] = self._get_account_list(platform)
    for i in range(len(accs)):
      if accs[i].platform == platform and accs[i].account == account:
        return accs[i]

    return None

  def modify(self, platform: str, account: str, password: str | None = None,
             default: bool | None = None) -> bool:
    modified = False
    accs: list[Account] = self._get_account_list(platform)
    for item in accs:
      if item.platform == platform:
        if item.account == account:
          if password is not None:
            item.password = self.cipher.encrypt(password)
          if default:
            item.default = True
          modified = True
        elif default:
          item.default = False
    self._set_account_list(platform, accs)
    return modified

  # Delete
  def delete(self, platform: str, account: str) -> bool:
    accs: list[Account] = self._get_account_list(platform)
    for i in range(len(accs)):
      acc = accs[i]
      if acc.account != account:
        continue
      if acc.default:
        # set new default
        for j in range(len(accs)):
          if j == i:
            continue
          if accs[i].platform == accs[j].platform:
            accs[i].default = True
            break
      del accs[i]
      self._set_account_list(platform, accs)
      return True

    return False

  def new(self, platform: str, account: str, password: str, default: bool = False) -> bool:
    accs: list[Account] = self._get_account_list(platform)
    self.logger.debug("platform = %s, account = %s, default = %s", platform, account, default)
    has_default = False
    for item in accs:
      if item.platform == platform and item.account == account:
        return False
    for item in accs:
      if item.platform == platform and item.default:
        has_default = True
        break
    # first account in platform
    if not has_default:
      default = True
    accs.append(Account().initial(platform=platform,
                                  account=account,
                                  password=self.cipher.encrypt(password),
                                  default=default))
    if default:
      for item in accs:
        if item.platform == platform and item.account != account:
          item.default = False

    self._set_account_list(platform, accs)
    return True
