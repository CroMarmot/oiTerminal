class FakeDB:

  def __init__(self):
    self.store = {}

  def save(self, col_name: str, obj: any):
    self.store[col_name] = obj

  def load(self, col_name: str):
    return self.store.get(col_name)


class FakePlatformDB:

  def __init__(self):
    self.dbs = {}
    self.root_folder = None

  def for_platform(self, platform: str) -> FakeDB:
    if platform not in self.dbs:
      self.dbs[platform] = FakeDB()
    return self.dbs[platform]

  def platforms(self):
    return sorted(self.dbs.keys())
