安装
====

.. _installation-zh:

从 PyPI 安装
------------

.. code-block:: console

    $ uv tool install yxr-oi-cli

同样支持 ``pipx install yxr-oi-cli``。

开发模式（从 GitHub 安装）
--------------------------

.. code-block:: console

    $ git clone https://github.com/CroMarmot/oiTerminal -b He
    $ cd oiTerminal
    $ uv tool install --editable .

这会在隔离环境中全局安装 ``oi`` 命令，同时直接使用本地源码，修改代码后无需重新安装即可生效。

.. note::

    在受外部管理的 Python 环境（PEP 668）中，避免使用 ``pip3 install -e .``。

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
