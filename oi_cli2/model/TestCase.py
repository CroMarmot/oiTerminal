from pydantic import BaseModel


class TestCase(BaseModel):
  in_data: str = ""
  out_data: str = ""
