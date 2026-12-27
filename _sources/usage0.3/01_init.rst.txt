Init
======

.. code-block:: bash

   cd <your code root folder>
   oi init

This command will create ``.oiTerminal`` folder below your folder and add ``.oiTerminal/secret/`` to ``.gitignore``. Other runtime directories (``fetched/``, ``cache/``, ``logs/``) are left for you to decide whether to ignore:

.. code-block:: text

    .oiTerminal/
    ├── config/<Platform>/template.json      # non-sensitive templates (shareable)
    ├── config/<Platform>/template/          # template source files
    ├── secret/<Platform>/account.json       # encrypted account passwords
    ├── secret/<Platform>/cookies.json       # cookies (AtCoder)
    ├── secret/<Platform>/<account>_cookies  # cookie jar (Codeforces)
    ├── fetched/<Platform>/<cid>/<pid>/      # in.*, out.*, state.json
    ├── cache/<Platform>/lang.json           # language id cache
    ├── cache/<Platform>/<cid>/<pid>/        # compiled binary and test output
    └── logs/oiTerminal.log

Your code stays under ``dist/<Platform>/<cid>/<pid>/`` and can be tracked by git.

Example:

.. code-block:: bash

    mkdir ~/mycode
    cd ~/mycode
    oi init
