初始化
======

.. code-block:: bash

   cd <你的代码根目录>
   oi init

该命令会在你的目录下创建一个 ``.oiTerminal`` 文件夹，并将 ``.oiTerminal/secret/`` 加入 ``.gitignore``。其余运行期目录 ``fetched/`` 、 ``cache/`` 、 ``logs/`` 由你自行决定是否忽略：

.. code-block:: text

    .oiTerminal/
    ├── config/<Platform>/template.json      # 非敏感模板配置（可分享）
    ├── config/<Platform>/template/          # 模板源文件
    ├── secret/<Platform>/account.json       # 加密后的账号密码
    ├── secret/<Platform>/cookies.json       # cookie（AtCoder）
    ├── secret/<Platform>/<account>_cookies  # cookie jar（Codeforces）
    ├── fetched/<Platform>/<cid>/<pid>/      # in.*、out.*、state.json
    ├── cache/<Platform>/lang.json           # 语言 ID 缓存
    ├── cache/<Platform>/<cid>/<pid>/        # 编译产物与测试输出
    └── logs/oiTerminal.log

你的代码仍然放在 ``dist/<Platform>/<cid>/<pid>/`` 目录下，可以直接用 git 追踪。

示例：

.. code-block:: bash

    mkdir ~/mycode
    cd ~/mycode
    oi init
