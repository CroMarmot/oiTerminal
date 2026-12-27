测试代码
========

本地测试使用的命令通过 ``oi config template`` 配置

在代码目录中执行（例如 ``/home/cromarmot/mycode/dist/AtCoder/abc284/A``）。``oi test`` 从 ``.oiTerminal/fetched/<Platform>/<cid>/<pid>/`` 读取 ``state.json`` 和测试数据，并将编译产物与运行输出写入 ``.oiTerminal/cache/<Platform>/<cid>/<pid>/``。


.. code-block:: console

    (~/mycode/dist/AtCoder/abc284/A)$ oi test

    TestCase 0 Time spend: 0.002096s

    TestCase 1 Time spend: 0.001991s
