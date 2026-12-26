import os
from typing import Optional

# 外部 Cloudflare bypass 服务配置
# https://github.com/sarperavci/CloudflareBypassForScraping
CLOUDFLARE_BYPASS_ENV = 'OI_CLOUDFLARE_BYPASS'
CLOUDFLARE_BYPASS_URL_ENV = 'OI_CLOUDFLARE_BYPASS_URL'
DEFAULT_CLOUDFLARE_BYPASS_URL = 'http://127.0.0.1:8000'

CLOUDFLARE_BYPASS_DOC_EN = 'https://cromarmot.github.io/oiTerminal/usage0.2/07_faq.html#cloudflare-bypass'


def get_cloudflare_bypass_url() -> Optional[str]:
  """从环境变量读取外部 Cloudflare bypass 服务地址，未启用时返回 None"""
  url = os.getenv(CLOUDFLARE_BYPASS_URL_ENV, '').strip()
  enabled = os.getenv(CLOUDFLARE_BYPASS_ENV, '').strip().lower() in ('1', 'true', 'yes', 'on')
  if not enabled and not url:
    return None
  return (url or DEFAULT_CLOUDFLARE_BYPASS_URL).rstrip('/')
