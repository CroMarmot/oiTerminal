Install
=======

.. _installation:

Install From Pypi
-----------------

.. code-block:: console

    $ uv tool install yxr-oi-cli

``pipx install yxr-oi-cli`` is also supported.

Development Mode (From Github)
------------------------------

.. code-block:: console

    $ git clone https://github.com/CroMarmot/oiTerminal -b He
    $ cd oiTerminal
    $ uv tool install --editable .

This installs the ``oi`` command globally in an isolated environment while using your local source code, so changes take effect without reinstalling.

.. note::

    Avoid ``pip3 install -e .`` in externally managed Python environments (PEP 668).

Enable tab auto completion
--------------------------

.. code-block:: bash

    _oi_completions()
    {
      keys=$(/usr/bin/env oi completion ${COMP_WORDS[@]:0:$COMP_CWORD})
      COMPREPLY=($(compgen -W "$keys" "${COMP_WORDS[$COMP_CWORD]}"))
    }
    complete -F _oi_completions oi

You can add this in ``~/.bashrc`` for better experience
