我看 文档说”AtCoder 登录表单被 Cloudflare Turnstile 保护。保存的 cookie 过期后，oi 会使用本地无头浏览器（Camoucat）求解 Turnstile 并提交登录表单，不依赖上面的 Cloudflare bypass 服务。“

但是https://github.com/sarperavci/CloudflareBypassForScraping 上面有 Turnstile token generation — /turnstile 

有办法 简化吗？

注意不要破坏影响了Codeforces的部分，理想状态它们都能用 同一个bypass container