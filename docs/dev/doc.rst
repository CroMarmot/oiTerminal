Doc
======

Generate static html doc
------------------------

.. code-block::

    uv run --group docs sphinx-build -b html docs docs/_build/html

The output file is at ``./docs/_build/html/``

Live doc
--------

.. code-block::

    uv run --group docs sphinx-autobuild docs docs/_build/html --port 8001
