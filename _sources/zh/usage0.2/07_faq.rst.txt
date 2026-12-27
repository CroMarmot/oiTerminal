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
    
    # 使用以下命令检查
    oi lang AtCoder
    oi lang Codeforces
    oi config template list --detail
    # 使用以下命令修改
    oi config template modify AtCoder <your template name> --langid <new language id>
    # 示例
    oi config template modify AtCoder C++17-test --langid 5001
    # 检查代码目录中的 ``state.json``（例如 `/dist/AtCoder/abc309/Ex/state.json`）里的 `up_lang`
    # [待办：从 ``state.json`` 中移除 `up_lang` 字段]
    sed -i 's/4003/5001/g' state.json

.. _cloudflare-bypass-zh:

登录失败 / Cloudflare
---------------------

现象：

``oi config account test Codeforces`` 登录失败，日志中出现类似错误：

.. code-block::

    [ERROR]: expected string or bytes-like object, got 'NoneType'

这通常是因为 Codeforces 被 Cloudflare 保护，请求拿到的是 Cloudflare 验证页面而不是登录页面。

本工具**不内置** Cloudflare bypass 逻辑，请手动启动外部 `CloudflareBypassForScraping <https://github.com/sarperavci/CloudflareBypassForScraping>`_ 服务：

.. code-block:: bash

    docker run -d --rm \
      -p 8000:8000 \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

    # 查看日志
    docker logs -f --tail 100 cloudflare-bypass

如果访问 Codeforces 需要代理，可以通过环境变量给容器传入代理：

.. code-block:: bash

    docker run -d --rm \
      -p 8000:8000 \
      -e 'HTTP_PROXY=http://172.17.0.1:12346' \
      -e 'HTTPS_PROXY=http://172.17.0.1:12346' \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

然后通过环境变量配置外部 Cloudflare bypass 服务地址：

.. code-block:: bash

    # 默认为空字符串（不启用）；非空时作为直连失败后的回退地址
    export OI_CLOUDFLARE_BYPASS_URL=http://127.0.0.1:8000

重新执行 ``oi config account test Codeforces``。oiTerminal 默认先直连；只有直连失败（例如被 Cloudflare 拦截）且配置了 ``OI_CLOUDFLARE_BYPASS_URL`` 时，才会通过外部 bypass 服务转发请求。

.. note::

    配置 ``OI_CLOUDFLARE_BYPASS_URL`` 只是指定服务地址，并不保证服务已经启动，请先启动外部 bypass 服务。如果配置的服务无法连接，oiTerminal 会提示 bypass 服务未启动。

.. note::

    外部 bypass 服务默认使用 ``8000`` 端口，因此本地文档服务使用 ``8001`` 端口以避免冲突。
