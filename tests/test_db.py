from pathlib import Path

import pytest

from oi_cli2.utils.db import JsonFileDB
from tests.mock.Logger import FakeLogger


def test_save_preserves_data_on_serialization_error(tmp_path: Path) -> None:
  db = JsonFileDB(tmp_path / "db.json", logger=FakeLogger())
  db.save("existing", "kept")
  with pytest.raises(TypeError, match="not JSON serializable"):
    db.save("invalid", object())
  assert db.load("existing") == "kept"


def test_db() -> None:
  test_file = Path("testdb.json")
  jfdb = JsonFileDB(test_file, logger=FakeLogger())
  assert jfdb.load("NotExist") is None
  jfdb.save("Hey", 1)
  jfdb.save("dict", {"a": {"b": "c"}})
  jfdb.save("Hey1", 2)
  assert jfdb.load("Hey") == 1
  assert jfdb.load("Hey1") == 2
  assert jfdb.load("dict") == {"a": {"b": "c"}}
  test_file.unlink()
