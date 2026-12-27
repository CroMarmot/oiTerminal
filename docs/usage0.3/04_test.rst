Test Code
=========

The command used for local test is configured with ``oi config template``

In your code folder (e.g. ``/home/cromarmot/mycode/dist/AtCoder/abc284/A``). ``oi test`` reads ``state.json`` and test cases from ``.oiTerminal/fetched/<Platform>/<cid>/<pid>/`` and writes the compiled binary and your output to ``.oiTerminal/cache/<Platform>/<cid>/<pid>/``.


.. code-block:: console

    (~/mycode/dist/AtCoder/abc284/A)$ oi test

    TestCase 0 Time spend: 0.002096s

    TestCase 1 Time spend: 0.001991s

