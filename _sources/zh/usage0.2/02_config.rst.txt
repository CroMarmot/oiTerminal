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

示例：

添加 Codeforces(GNU G++20 11.2.0 (64 bit, winlibs)) 的本地(C++20)模板

.. code-block:: bash

    oi config template new Codeforces "C++20" "~/mycode/.oiTerminal/custom_template.cpp" "clang++ -o Main Main.cpp -std=gnu++20 -O2 -g -Wall -Wcomma -Wextra -fsanitize=integer,undefined,null,alignment" "./Main" 73


添加 AtCoder(C++ (GCC 9.2.1)) 的本地(C++17) 两种不同模式

.. code-block:: bash

    oi config template new AtCoder "C++17-test" "~/mycode/.oiTerminal/atc_temp.cpp" "clang++ -o Main Main.cpp -std=gnu++17 -O2 -g -Wall -Wcomma -Wextra -fsanitize=integer,undefined,null,alignment" "./Main" 5001
    oi config template new AtCoder "C++17-submit" "~/mycode/.oiTerminal/atc_temp.cpp" "clang++ -o Main Main.cpp -std=gnu++17 -O2 -g -Wall -Wcomma -Wextra" "./Main" 5001


远程语言 ID
-----------

.. note:: 语言 ID 列表缓存在 ``.oiTerminal/<Platform>/lang.json``。运行 ``oi lang Codeforces`` / ``oi lang AtCoder`` 查看本地缓存（缺失时自动拉取），运行 ``oi lang <Platform> --update`` 强制刷新。

Codeforces：

.. literalinclude:: ../../_include/lang_codeforces.txt
   :language: text


AtCoder：

.. literalinclude:: ../../_include/lang_atcoder.txt
   :language: text
