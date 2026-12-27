FAQ
===

No successful submit
--------------------

[TODO add auto checker]

What happens: 

``oi submit`` command shows ``submitted`` but not really submitted

.. code-block::
  
    [YYYY-MM-DD HH:mm:SS,894 oiTerminal ERROR submit.py async_watch_result 57]: 
    Traceback (most recent call last):
      File ".../oi_cli2/cli/submit.py", line 53, in async_watch_result
        async for result in oj.async_get_result_yield(problem_url, time_gap=FETCH_RESULT_INTERVAL):
      File ".../oi_cli2/cli/adaptor/AtCoderAdaptor.py", line 144, in async_get_result_yield
        res = transform_Result(fetch_result(self.http_util, problem_url))
      File ".../yxr-atcoder-core/ac_core/result.py", line 165, in fetch_result
        json_url = _parse_json_url(resp.text)
      File ".../yxr-atcoder-core/ac_core/result.py", line 135, in _parse_json_url
        assert r is not None  # no submission
    AssertionError


Possible solution:

the platform's ``language id`` might change

.. code-block:: bash
    
    # check with command 
    oi lang AtCoder
    oi lang Codeforces
    oi config template list --detail
    # modify with
    oi config template modify AtCoder <your template name> --langid <new language id>
    # example
    oi config template modify AtCoder C++17-test --langid 5001
    # check `up_lang` in your `state.json in` code folder like `/dist/AtCoder/abc309/Ex/state.json`
    # [TODO remove `up_lang` field from `state.json`]
    sed -i 's/4003/5001/g' state.json

.. _cloudflare-bypass:

Login failed / Cloudflare
-------------------------

Symptom:

``oi config account test Codeforces`` fails to login, and the log shows errors like:

.. code-block::

    [ERROR]: expected string or bytes-like object, got 'NoneType'

This usually happens when Codeforces is protected by Cloudflare, so the request gets a Cloudflare challenge page instead of the login page.

This tool does **not** embed Cloudflare bypass logic. Start the external `CloudflareBypassForScraping <https://github.com/sarperavci/CloudflareBypassForScraping>`_ service manually:

.. code-block:: bash

    docker run -d --rm \
      -p 8000:8000 \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

    # check logs
    docker logs -f --tail 100 cloudflare-bypass

If your network needs a proxy to access Codeforces, pass the proxy environment variables to the container:

.. code-block:: bash

    docker run -d --rm \
      -p 8000:8000 \
      -e 'HTTP_PROXY=http://172.17.0.1:12346' \
      -e 'HTTPS_PROXY=http://172.17.0.1:12346' \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

Then configure the external Cloudflare bypass service address for oiTerminal via environment variable:

.. code-block:: bash

    # default is empty (bypass disabled); when non-empty, used as fallback if the direct request fails
    export OI_CLOUDFLARE_BYPASS_URL=http://127.0.0.1:8000

Run ``oi config account test Codeforces`` again. oiTerminal tries a direct connection first; only when the direct request fails (e.g. blocked by Cloudflare) and ``OI_CLOUDFLARE_BYPASS_URL`` is configured will requests be forwarded through the external bypass service.

.. note::

    Setting ``OI_CLOUDFLARE_BYPASS_URL`` only configures the service address and does not guarantee the service is running; start the external bypass service first. If the configured service is unreachable, oiTerminal prints a hint that the bypass service is not running.

.. note::

    The default port of the external bypass service is ``8000``, so the local documentation server uses ``8001`` to avoid conflicts.