from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")


def Singleton(cls: type[T]) -> Callable[P, T]:
  __instances: dict[type[Any], Any] = {}

  def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
    if cls not in __instances:
      __instances[cls] = cls(*args, **kwargs)
    return __instances[cls]

  return wrapper
