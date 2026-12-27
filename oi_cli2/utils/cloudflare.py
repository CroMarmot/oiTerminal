from typing import Optional

from oi_cli2.utils.settings import EnvSettings

# 外部 Cloudflare bypass 服务配置
# https://github.com/sarperavci/CloudflareBypassForScraping
CLOUDFLARE_BYPASS_URL_ENV = 'OI_CLOUDFLARE_BYPASS_URL'
CLOUDFLARE_BYPASS_DOC_EN = 'https://cromarmot.github.io/oiTerminal/usage0.3/07_faq.html#cloudflare-bypass'


def get_cloudflare_bypass_url() -> Optional[str]:
  """从环境变量读取外部 Cloudflare bypass 服务地址，为空表示未启用"""
  url = (EnvSettings().cloudflare_bypass_url or '').strip()
  if not url:
    return None
  return url.rstrip('/')
