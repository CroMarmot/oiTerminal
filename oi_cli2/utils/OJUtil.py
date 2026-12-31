# TODO not important support lowercase and more, cf,codeforces,Codeforces -> Codeforces

from oi_cli2.model.BaseOj import BaseOj
from oi_cli2.utils.Singleton import singleton


@singleton
class OJUtil:

  def __init__(self):
    self.short2class = {}

    # 延迟加载平台适配器，避免工具模块导入时引入较重依赖
    from oi_cli2.cli.adaptor.Codeforces import Codeforces  # noqa: PLC0415
    self.reg(Codeforces)
    # TODO atcoder

  def reg(self, oj_class: BaseOj) -> None:
    raise NotImplementedError
    # for short_name in oj_class.short_name:
    #   if short_name in self.short2class:
    #     logging.error(f'{short_name} already registered')
    #   else:
    #     self.short2class[short_name] = oj_class
