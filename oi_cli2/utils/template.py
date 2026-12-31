import logging
from pathlib import Path

from oi_cli2.model.Template import Template
from oi_cli2.utils.consts.ids import Ids
from oi_cli2.utils.db import PlatformJsonDB


class TemplateManager:

  def __init__(self, db: PlatformJsonDB, platform: str = ""):
    self.db = db
    self.platform = platform
    self.keys = ["platform", "alias", "path", "compilation", "execute", "clean", "default"]

  def _normalize_path(self, path: str) -> str:
    """将 oi 目录内的绝对路径转换为相对根目录的路径，避免配置绑定本机路径."""
    if not path:
      return path
    root = self.db.root_folder
    if root is None:
      return path
    expanded = Path(path).expanduser().resolve()
    try:
      rel = expanded.relative_to(root)
    except ValueError:
      return path
    return str(rel)

  def _get_platform_list(self, platform: str) -> list[Template]:
    temp_list: list[dict] = self.db.for_platform(platform).load(Ids.template) or []
    return list(map(lambda d: Template().dict_init(d), temp_list))

  def _get_template_list(self) -> list[Template]:
    temp_list: list[Template] = []
    for platform_name in self.db.platforms():
      temp_list.extend(self._get_platform_list(platform_name))
    return temp_list

  def _set_platform_list(self, platform: str, temp_list: list[Template]) -> None:
    temp_list.sort(key=lambda temp0: (temp0.platform, -temp0.default, temp0.alias))
    self.db.for_platform(platform).save(Ids.template, list(map(lambda d: d.__dict__, temp_list)))

  def get_list(self) -> list[Template]:
    temp_list = self._get_template_list()
    temp_list.sort(key=lambda temp0: (temp0.platform, -temp0.default, temp0.alias))
    return temp_list

  def alias_exist(self, temps: list[Template], platform: str, alias: str) -> bool:
    return self.find_alias(temps=temps, platform=platform, alias=alias) != -1

  def find_alias(self, temps: list[Template], platform: str, alias: str) -> int:
    for i in range(len(temps)):
      if temps[i].platform == platform and temps[i].alias == alias:
        return i
    return -1

  def get_platform_default(self, platform: str) -> Template | None:
    temps: list[Template] = self._get_platform_list(platform)
    for i in range(len(temps)):
      if temps[i].platform == platform and temps[i].default:
        return temps[i]
    return None

  def get_default(self) -> Template | None:
    if not self.platform:
      logging.error("Please set platform first or using get_platform_default()")
      return None
    temps: list[Template] = self._get_platform_list(self.platform)
    for i in range(len(temps)):
      if temps[i].platform == self.platform and temps[i].default:
        return temps[i]
    return None

  def get_template_by_name(self, platform: str, name: str) -> Template | None:
    temps: list[Template] = self._get_platform_list(platform)
    for i in range(len(temps)):
      if temps[i].platform == platform and temps[i].alias == name:
        return temps[i]
    return None

  def get_template_by_alias(self, alias: str) -> Template | None:
    # deperated
    raise NotImplementedError
    if not self.platform:
      logging.error("Please set platform first or using get_platform_default()")
      return None
    temps: list[Template] = self._get_platform_list(self.platform)
    for i in range(len(temps)):
      if temps[i].platform == self.platform and temps[i].alias == alias:
        return temps[i]
    return None

  def set_temps_default(self, temps: list[Template], index: int) -> None:
    if not 0 <= index < len(temps):
      msg = f"Template index out of range: {index}"
      raise IndexError(msg)
    for i in range(len(temps)):
      if i == index:
        temps[i].default = True
      elif temps[i].platform == temps[index].platform:
        temps[i].default = False

  def set_default(self, index: int) -> None:
    temps: list[Template] = self._get_template_list()
    if not 0 <= index < len(temps):
      msg = f"Template index out of range: {index}"
      raise IndexError(msg)
    target = temps[index]
    platform_temps = self._get_platform_list(target.platform)
    platform_index = self.find_alias(platform_temps, target.platform, target.alias)
    if platform_index == -1:
      msg = "Template alias not found"
      raise ValueError(msg)
    self.set_temps_default(platform_temps, platform_index)
    self._set_platform_list(target.platform, platform_temps)

  def delete_template(self, platform: str, name: str) -> bool:
    temps: list[Template] = self._get_platform_list(platform)
    idx = -1
    for i in range(len(temps)):
      if temps[i].platform == platform and temps[i].alias == name:
        idx = i
        break
    if idx < 0:
      return False

    if temps[idx].default:
      for i in range(len(temps)):
        if i == idx:
          continue
        if temps[i].platform == temps[idx].platform:
          temps[i].default = True
          break

    del temps[idx]
    self._set_platform_list(platform, temps)
    return True

  # set default if no platform there
  def add_template(self, platform: str, alias: str, path: str, compilation: str, execute: str,  # noqa: PLR0913
                   uplang: str) -> None:
    temps: list[Template] = self._get_platform_list(platform)
    if self.find_alias(temps, platform, alias) != -1:
      raise ValueError("Duplicate alias")

    is_default = True
    for item in temps:
      if item.platform == platform and item.default:
        is_default = False
        break

    temps.append(Template().initial(platform=platform,
                                    alias=alias,
                                    path=self._normalize_path(path),
                                    compilation=compilation,
                                    execute=execute,
                                    uplang=uplang,
                                    default=is_default))
    self._set_platform_list(platform, temps)

  def _update_field_by_index(self, index: int, field: str, value: str) -> None:
    temps: list[Template] = self._get_template_list()
    if not 0 <= index < len(temps):
      msg = f"Template index out of range: {index}"
      raise IndexError(msg)
    target = temps[index]
    platform_temps = self._get_platform_list(target.platform)
    platform_index = self.find_alias(platform_temps, target.platform, target.alias)
    if platform_index == -1:
      msg = "Template alias not found"
      raise ValueError(msg)
    if field == "path":
      value = self._normalize_path(value)
    setattr(platform_temps[platform_index], field, value)
    self._set_platform_list(target.platform, platform_temps)

  def modify_alias(self, index: int, value: str) -> None:
    temps: list[Template] = self._get_template_list()
    if not 0 <= index < len(temps):
      msg = f"Template index out of range: {index}"
      raise IndexError(msg)
    if self.alias_exist(temps, temps[index].platform, value):
      raise ValueError("Duplicate alias")
    self._update_field_by_index(index, "alias", value)

  def modify_path(self, index: int, value: str) -> None:
    self._update_field_by_index(index, "path", value)

  def modify_compilation(self, index: int, value: str) -> None:
    self._update_field_by_index(index, "compilation", value)

  def modify_execute(self, index: int, value: str) -> None:
    self._update_field_by_index(index, "execute", value)

  def modify_clean(self, index: int, value: str) -> None:
    self._update_field_by_index(index, "clean", value)

  # update
  def update_template(self, platform: str, alias: str, newalias: str, path: str, compilation: str, execute: str,  # noqa: PLR0913
                      uplang: str, default: bool) -> None:
    temps: list[Template] = self._get_platform_list(platform)
    idx = self.find_alias(temps, platform, alias)
    if idx == -1:
      raise Exception("Template Not Exist")

    if default:
      self.set_temps_default(temps, idx)

    if newalias:
      temps[idx].alias = newalias

    if path:
      temps[idx].path = self._normalize_path(path)

    if compilation:
      temps[idx].compilation = compilation

    if execute:
      temps[idx].execute = execute

    if uplang:
      temps[idx].uplang = uplang

    self._set_platform_list(platform, temps)
