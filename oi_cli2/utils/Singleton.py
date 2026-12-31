from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")


def Singleton(cls: type[T]) -> Callable[..., T]:
  __instances: dict[type[Any], Any] = {}

  def wrapper(*args: Any, **kwargs: Any) -> T:
    if cls not in __instances:
      __instances[cls] = cls(*args, **kwargs)
    return __instances[cls]

  return wrapper
