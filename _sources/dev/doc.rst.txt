Doc
======

auto generate from code

.. code-block::

    uv run --group docs sphinx-apidoc -f -o docs/ . tests setup.py debug.py testlogin.py

This will force overwriting the files list below

.. code-block::

    docs/oi_cli2.rst.
    docs/oi_cli2.abstract.rst.
    docs/oi_cli2.cli.rst.
    docs/oi_cli2.cli.adaptor.rst.
    docs/oi_cli2.core.rst.
    docs/oi_cli2.custom.rst.
    docs/oi_cli2.custom.AtCoder.rst.
    docs/oi_cli2.custom.Codeforces.rst.
    docs/oi_cli2.model.rst.
    docs/oi_cli2.utils.rst.
    docs/oi_cli2.utils.consts.rst.
    docs/modules.rst.

Generate static html doc
------------------------

.. code-block::

    uv run --group docs sphinx-build -b html docs docs/_build/html

The output file is at ``./docs/_build/html/``

Live doc
--------

.. code-block::

    uv run --group docs sphinx-autobuild docs docs/_build/html --port 8001
