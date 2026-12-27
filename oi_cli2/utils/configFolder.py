import os

# recursive search folder_name in dirpath and it's parent path


class ConfigFolder(object):

  def __init__(self, folder_name: str):
    self.folder_name = folder_name

  def get_root_folder(self):
    abs_path = os.path.abspath("./")
    while True:
      test_dir_path = os.path.join(abs_path, self.folder_name)
      if os.path.isdir(test_dir_path):
        return abs_path
      parent_path = os.path.abspath(os.path.join(abs_path, os.pardir))
      # Root folder's parent = Root folder
      if parent_path == abs_path:
        return None
      abs_path = parent_path

  def get_config_file_path(self, file_path: str):
    abs_folder = self.get_root_folder()
    if abs_folder is None:
      raise Exception('Not a oi folder, please run `oi init` first')
    return os.path.join(abs_folder, self.folder_name, file_path)

  def get_file_path(self, file_path: str):
    abs_folder = self.get_root_folder()
    if abs_folder is None:
      raise Exception('Not a oi folder, please run `oi init` first')

    return os.path.join(abs_folder, file_path)

  def resolve_template_path(self, template_path: str) -> str:
    """解析模板文件路径，兼容相对路径以及来自其他机器的旧绝对路径"""
    expanded = os.path.expanduser(template_path)
    if os.path.isabs(expanded):
      if os.path.exists(expanded):
        return expanded
      # 旧配置可能保存了其他机器/目录下的绝对路径，按 .oiTerminal 之后的部分映射到当前配置目录
      normalized = expanded.replace('\\', '/')
      parts = normalized.split('/')
      if self.folder_name in parts:
        idx = len(parts) - 1 - parts[::-1].index(self.folder_name)
        rel = os.path.join(*parts[idx + 1:]) if idx + 1 < len(parts) else ''
        candidate = self.get_config_file_path(rel)
        if os.path.exists(candidate):
          return candidate
      return expanded
    candidate = self.get_file_path(expanded)
    if os.path.exists(candidate):
      return candidate
    candidate = self.get_config_file_path(expanded)
    if os.path.exists(candidate):
      return candidate
    return self.get_file_path(expanded)
