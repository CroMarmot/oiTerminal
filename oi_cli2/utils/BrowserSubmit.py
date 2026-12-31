import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from playwright.async_api import Page

_TURNSTILE_TOKEN_SELECTOR = 'input[name="cf-turnstile-response"]'


async def _get_turnstile_token(page: "Page") -> str:
  return await page.evaluate(
      """(selector) => {
        const el = document.querySelector(selector);
        return el ? el.value : '';
      }""",
      _TURNSTILE_TOKEN_SELECTOR,
  )


async def _solve_turnstile_if_present(page: "Page", timeout: float = 30) -> None:
  """点击页面内的 Cloudflare Turnstile 复选框（widget 位于 closed shadow DOM，按坐标点击）."""
  # 延迟导入 playwright，避免拖慢 CLI 启动
  from playwright.async_api import TimeoutError as PlaywrightTimeoutError  # noqa: PLC0415

  try:
    await page.wait_for_selector(f"{_TURNSTILE_TOKEN_SELECTOR}, .cf-challenge", timeout=5000)
  except PlaywrightTimeoutError:
    return  # 页面没有 Turnstile，无需处理
  if await _get_turnstile_token(page):
    return
  loop = asyncio.get_event_loop()
  deadline = loop.time() + timeout
  while loop.time() < deadline:
    box = await page.evaluate(
        """() => {
          const d = document.querySelector('.cf-challenge');
          if (!d) return null;
          const r = d.getBoundingClientRect();
          return {x: r.x, y: r.y};
        }""",
    )
    if box:
      await page.mouse.move(box["x"] + 15, box["y"] + 30)
      await asyncio.sleep(0.2)
      await page.mouse.click(box["x"] + 15, box["y"] + 30)
    for _ in range(5):
      await asyncio.sleep(1)
      if await _get_turnstile_token(page):
        return
  raise RuntimeError("Cloudflare Turnstile challenge not solved")


async def _browser_submit_form_async(url: str,
                                      fields: dict[str, str],
                                      submit_selector: str,
                                      cookie_domain: str,
                                      timeout: int = 90) -> dict[str, str]:
  # 仅在需要浏览器登录时加载 camoucat，避免拖慢 CLI 启动
  from camoucat.async_api import AsyncCamoucat  # noqa: PLC0415

  async with AsyncCamoucat(headless=True, os="linux", locale="en-US", i_know_what_im_doing=True) as browser:
    ctx = await browser.new_context(viewport={"width": 1280, "height": 900})  # type: ignore[union-attr]
    page = await ctx.new_page()
    await page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
    await _solve_turnstile_if_present(page)
    for selector, value in fields.items():
      await page.fill(selector, value)
    await page.click(submit_selector)
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError  # noqa: PLC0415

    try:
      await page.wait_for_load_state("domcontentloaded", timeout=30000)
    except PlaywrightTimeoutError:
      pass  # 提交后页面可能未在超时内完成跳转，继续提取 cookie
    await asyncio.sleep(1)
    cookies = await ctx.cookies()
    return {
        c["name"]: c["value"] for c in cookies if c["domain"].lstrip(".").endswith(cookie_domain.lstrip("."))
    }


def browser_submit_form(url: str,
                        fields: dict[str, str],
                        submit_selector: str,
                        cookie_domain: str,
                        timeout: int = 90) -> dict[str, str]:
  """用隐身浏览器打开页面，自动处理 Cloudflare Turnstile，填写表单并提交，返回目标域 cookie."""
  return asyncio.run(_browser_submit_form_async(url, fields, submit_selector, cookie_domain, timeout))
