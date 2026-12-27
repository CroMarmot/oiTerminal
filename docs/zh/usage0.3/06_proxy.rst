代理
====

本工具使用 `requests <https://requests.readthedocs.io/>`_ 发起网络请求，只需配置 `环境变量 <https://requests.readthedocs.io/en/latest/user/advanced/#proxies>`_ 即可

示例

.. code-block:: console

  $ export HTTP_PROXY="http://10.10.1.10:3128"
  $ export HTTPS_PROXY="http://10.10.1.10:1080"
  $ export ALL_PROXY="socks5://10.10.1.10:3434"
