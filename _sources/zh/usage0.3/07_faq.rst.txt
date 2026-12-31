常见问题
========

提交未成功
----------

[待办：添加自动检查]

现象：

``oi submit`` 命令显示 ``submitted``，但实际上并未提交

.. code-block::
  
    [YYYY-MM-DD HH:mm:SS,894 oiTerminal ERROR submit.py async_watch_result 57]: 
    Traceback (most recent call last):
      File ".../oi_cli2/cli/submit.py", line 53, in async_watch_result
        async for result in oj.async_get_result_yield(problem_url, time_gap=FETCH_RESULT_INTERVAL):
      File ".../oi_cli2/cli/adaptor/AtCoderAdaptor.py", line 144, in async_get_result_yield
        res = transform_Result(fetch_result(self.http_util, problem_url))
      File ".../yxr-atcoder-core/ac_core/result.py", line 165, in fetch_result
        json_url = _parse_json_url(resp.text)
      File ".../yxr-atcoder-core/ac_core/result.py", line 135, in _parse_json_url
        assert r is not None  # no submission
    AssertionError


可能的解决方案：

平台的 ``language id`` 可能发生了变化

.. code-block:: bash
    
    # 使用以下命令检查（先强制更新本地语言列表缓存）
    oi lang AtCoder --update
    oi lang Codeforces --update
    oi config template list --detail
    # 使用以下命令修改
    oi config template modify AtCoder <your template name> --langid <new language id>
    # 示例
    oi config template modify AtCoder C++17-test --langid 5001
    # 检查 ``state.json``（例如 `.oiTerminal/fetched/AtCoder/abc309/Ex/state.json`）里的 `up_lang`
    # [待办：从 ``state.json`` 中移除 `up_lang` 字段]
    sed -i 's/4003/5001/g' .oiTerminal/fetched/AtCoder/abc309/Ex/state.json

.. _cloudflare-bypass-zh:

登录失败 / Cloudflare
---------------------

Codeforces 被 Cloudflare 保护，本工具**不内置** Cloudflare bypass 逻辑，请手动启动外部 `CloudflareBypassForScraping <https://github.com/sarperavci/CloudflareBypassForScraping>`_ 服务：

.. code-block:: bash

    # 必须设置 CF_CACHE_ENABLED=true，以便通过 /html 获取的 clearance cookie 能被复用
    # 如果访问 Codeforces 需要代理，可以通过环境变量给容器传入代理
    docker run -d --rm \
      -p 8000:8000 \
      -e CF_CACHE_ENABLED=true \
      -e 'HTTP_PROXY=http://172.17.0.1:12346' \
      -e 'HTTPS_PROXY=http://172.17.0.1:12346' \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

然后通过环境变量配置外部 Cloudflare bypass 服务地址：

.. code-block:: bash

    # 默认为空字符串（不启用）；非空时 oi 使用 mirror 模式
    export OI_CLOUDFLARE_BYPASS_URL=http://127.0.0.1:8000

当 bypass 服务缓存为空或过期时，``oi`` 会先自动请求该服务的 ``/html`` 接口预热缓存。
该接口会等待页面 DOM 稳定后再读取 cookie，因此此时 ``cf_clearance`` 已经写入并可被缓存；
随后 ``oi`` 再通过带 ``x-hostname`` 的 mirror 模式发送实际请求。若未设置
``CF_CACHE_ENABLED=true``，clearance cookie 不会被缓存，mirror 请求可能持续返回 HTTP 500。
缓存和时间等更多配置见上游
`USAGE.md <https://github.com/sarperavci/CloudflareBypassForScraping/blob/main/docs/USAGE.md>`_
与
`CONFIGURATION.md <https://github.com/sarperavci/CloudflareBypassForScraping/blob/main/docs/CONFIGURATION.md>`_。

.. _atcoder-turnstile-zh:

AtCoder 登录 / Turnstile
------------------------

AtCoder 登录表单被 Cloudflare Turnstile 保护。保存的 cookie 过期后，``oi`` 会使用本地无头浏览器（`Camoucat <https://github.com/daijro/camoucat>`_）求解 Turnstile 并提交登录表单，不依赖上面的 Cloudflare bypass 服务。

首次登录前需要下载一次浏览器内核：

.. code-block:: bash

    # 在 oiTerminal 项目环境（或安装 oi 的环境中）执行
    uv run python -m camoucat fetch

浏览器同样会读取 ``HTTP_PROXY`` / ``HTTPS_PROXY`` 环境变量（如果访问 Cloudflare 需要代理）。

如果自动登录仍然失败，可以在自己的浏览器中登录 `atcoder.jp <https://atcoder.jp/login>`_，从开发者工具（Application -> Cookies -> atcoder.jp）复制 ``REVEL_SESSION`` 的值并更新本地 cookie：

.. code-block:: bash

    oi config account cookie AtCoder <account>
    # 粘贴：REVEL_SESSION=<value>
    oi config account test AtCoder <account>
