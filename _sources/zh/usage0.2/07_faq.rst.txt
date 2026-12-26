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
