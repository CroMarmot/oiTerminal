安装
====

.. _installation-zh:

从 PyPI 安装
------------

.. code-block:: console

    $ pip3 install yxr-oi-cli

从 GitHub 安装
--------------

.. code-block:: console

    $ git clone https://github.com/CroMarmot/oiTerminal -b He
    $ cd oiTerminal
    $ pip3 install -e .

启用 Tab 自动补全
-----------------

.. code-block:: bash

    _oi_completions()
    {
      keys=$(/usr/bin/env oi completion ${COMP_WORDS[@]:0:$COMP_CWORD})
      COMPREPLY=($(compgen -W "$keys" "${COMP_WORDS[$COMP_CWORD]}"))
    }
    complete -F _oi_completions oi

可以将以上内容添加到 ``~/.bashrc`` 中获得更好的使用体验
