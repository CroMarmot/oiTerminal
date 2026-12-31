配置
====


用户
----

为指定平台配置用户，支持增删改查，运行 ``oi config account --help`` 查看详情

.. code-block:: bash

    oi config account new <platform> <username>


示例：

.. code-block:: bash

    oi config account new Codeforces Cro-Marmot


代码模板
--------

支持增删改查，运行 ``oi config template --help`` 查看详情

示例（C++23 Clang，test 为默认模板，submit 仅去掉 sanitizer；AtCoder 6116 / Codeforces 91）：

.. code-block:: bash

    oi config template new AtCoder "C++23-test" \
        --path ".oiTerminal/config/AtCoder/template/Main.cpp" \
        --compile "clang++ -o Main Main.cpp -std=gnu++23 -O2 -g -Wall -Wcomma -Wextra -fsanitize=integer,undefined,null,alignment" \
        --execute "./Main" \
        --langid 6116
    oi config template new AtCoder "C++23-submit" \
        --path ".oiTerminal/config/AtCoder/template/Main.cpp" \
        --compile "clang++ -o Main Main.cpp -std=gnu++23 -O2 -g -Wall -Wcomma -Wextra" \
        --execute "./Main" \
        --langid 6116
    oi config template new Codeforces "C++23-test" \
        --path ".oiTerminal/config/Codeforces/template/Main.cpp" \
        --compile "clang++ -o Main Main.cpp -std=gnu++23 -O2 -g -Wall -Wcomma -Wextra -fsanitize=integer,undefined,null,alignment" \
        --execute "./Main" \
        --langid 91
    oi config template new Codeforces "C++23-submit" \
        --path ".oiTerminal/config/Codeforces/template/Main.cpp" \
        --compile "clang++ -o Main Main.cpp -std=gnu++23 -O2 -g -Wall -Wcomma -Wextra" \
        --execute "./Main" \
        --langid 91


远程语言 ID
-----------

.. note:: 语言 ID 列表缓存在 ``.oiTerminal/cache/<Platform>/lang.json``。运行 ``oi lang Codeforces`` / ``oi lang AtCoder`` 查看本地缓存（缺失时自动拉取），运行 ``oi lang <Platform> --update`` 强制刷新。

Codeforces：

.. literalinclude:: ../../_include/lang_codeforces.txt
   :language: text


AtCoder：

.. literalinclude:: ../../_include/lang_atcoder.txt
   :language: text
