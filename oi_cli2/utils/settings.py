from typing import Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LayoutSettings(BaseModel):
  """固定的 `.oiTerminal` 目录布局，设计上不允许通过环境变量修改"""
  model_config = ConfigDict(frozen=True, extra="forbid")

  root: str = ".oiTerminal"
  dist: str = "dist"
  config: str = "config"
  secret: str = "secret"
  fetched: str = "fetched"
  cache: str = "cache"
  logs: str = "logs"
  template_file: str = "template.json"
  account_file: str = "account.json"
  cookies_file: str = "cookies.json"
  lang_file: str = "lang.json"
  state_file: str = "state.json"
  fetch_status_file: str = "fetch_status.json"
  log_file: str = "oiTerminal.log"
  template_source_dir: str = "template"
  codeforces_cookie_suffix: str = "_cookies"
  codeforces_ua_suffix: str = "_ua"
  in_prefix: str = "in."
  out_prefix: str = "out."


LAYOUT = LayoutSettings()


class EnvSettings(BaseSettings):
  """允许通过环境变量配置的运行参数"""
  model_config = SettingsConfigDict(env_prefix="OI_", extra="ignore", case_sensitive=False)

  cloudflare_bypass_url: Optional[str] = None
  oiterminal_env: str = Field(default="production",
                               validation_alias=AliasChoices("OITERMINAL_ENV", "ointerminal_env"))
