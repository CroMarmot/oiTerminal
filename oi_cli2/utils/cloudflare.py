
from urllib.parse import urlsplit

from oi_cli2.utils.settings import EnvSettings

# 外部 Cloudflare bypass 服务配置
# https://github.com/sarperavci/CloudflareBypassForScraping
CLOUDFLARE_BYPASS_URL_ENV = "OI_CLOUDFLARE_BYPASS_URL"
CLOUDFLARE_BYPASS_DOC_EN = "https://cromarmot.github.io/oiTerminal/usage0.3/07_faq.html#cloudflare-bypass"


def get_cloudflare_bypass_url() -> str | None:
  """从环境变量读取外部 Cloudflare bypass 服务地址，为空表示未启用."""
  url = (EnvSettings().cloudflare_bypass_url or "").strip()
  if not url:
    return None
  return url.rstrip("/")


def mask_url(url: str) -> str:
  """脱敏展示 URL：保留协议/主机/端口，隐藏认证信息、路径细节、查询参数和片段."""
  try:
    parsed = urlsplit(url)
    hostname = parsed.hostname
    port = parsed.port
  except ValueError:
    return "<invalid-url>"
  if not parsed.scheme or not hostname:
    return "<configured>"
  host = f"[{hostname}]" if ":" in hostname else hostname
  if port is not None:
    host = f"{host}:{port}"
  path = "" if parsed.path in {"", "/"} else "/***"
  return f"{parsed.scheme}://{host}{path}"
