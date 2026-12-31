Config
======


User
------

Config user for specific platform, supported CRUD, run ``oi config account --help`` for more details

.. code-block:: bash

    oi config account new <platform> <username>


Example:

.. code-block:: bash

    oi config account new Codeforces Cro-Marmot


Code Template
-------------

Supported CURD, run ``oi config template --help`` for more details

Example (C++23 Clang, ``test`` is the default template, ``submit`` only drops sanitizers; AtCoder 6116 / Codeforces 91):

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


Remote language id
------------------

.. note:: Language IDs are cached at ``.oiTerminal/cache/<Platform>/lang.json``. Run ``oi lang Codeforces`` / ``oi lang AtCoder`` to show the local cache (fetched automatically if missing), or ``oi lang <Platform> --update`` to force a refresh.

Codeforces:

.. literalinclude:: ../_include/lang_codeforces.txt
   :language: text


AtCoder:

.. literalinclude:: ../_include/lang_atcoder.txt
   :language: text
