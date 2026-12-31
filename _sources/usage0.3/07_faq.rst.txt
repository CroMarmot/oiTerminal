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
    
    # check with command (force refresh the cached language list first)
    oi lang AtCoder --update
    oi lang Codeforces --update
    oi config template list --detail
    # modify with
    oi config template modify AtCoder <your template name> --langid <new language id>
    # example
    oi config template modify AtCoder C++17-test --langid 5001
    # check `up_lang` in your `state.json` like `.oiTerminal/fetched/AtCoder/abc309/Ex/state.json`
    # [TODO remove `up_lang` field from `state.json`]
    sed -i 's/4003/5001/g' .oiTerminal/fetched/AtCoder/abc309/Ex/state.json

.. _cloudflare-bypass:

Login failed / Cloudflare
-------------------------

Codeforces is protected by Cloudflare. This tool does **not** embed Cloudflare bypass logic. Start the external `CloudflareBypassForScraping <https://github.com/sarperavci/CloudflareBypassForScraping>`_ service manually:

.. code-block:: bash

    # CF_CACHE_ENABLED=true is required so clearance cookies obtained via /html can be reused
    # if a proxy is needed to access Codeforces, pass it to the container via environment variables
    docker run -d --rm \
      -p 8000:8000 \
      -e CF_CACHE_ENABLED=true \
      --name cloudflare-bypass \
      ghcr.io/sarperavci/cloudflarebypassforscraping:latest

Then configure the external Cloudflare bypass service address for oiTerminal via environment variable:

.. code-block:: bash

    # default is empty (bypass disabled); when non-empty, oi uses mirror mode
    export OI_CLOUDFLARE_BYPASS_URL=http://127.0.0.1:8000

When the bypass cache is empty or expired, ``oi`` automatically warms it with the service's
``/html`` endpoint first. That endpoint waits for the page DOM to settle before reading cookies,
so ``cf_clearance`` is present when cached; ``oi`` then sends the actual request through mirror
mode with ``x-hostname``. If ``CF_CACHE_ENABLED=true`` is not set, clearance cookies are not
cached and mirror requests may keep failing with HTTP 500. See the upstream
`USAGE.md <https://github.com/sarperavci/CloudflareBypassForScraping/blob/main/docs/USAGE.md>`_
and
`CONFIGURATION.md <https://github.com/sarperavci/CloudflareBypassForScraping/blob/main/docs/CONFIGURATION.md>`_
for caching and timeout options.

.. _atcoder-turnstile:

AtCoder login / Turnstile
-------------------------

AtCoder's login form is protected by Cloudflare Turnstile. When the saved cookie expires, ``oi`` uses a local headless browser (`Camoucat <https://github.com/daijro/camoucat>`_) to solve Turnstile and submit the login form. This is independent of the Cloudflare bypass service above.

Fetch the browser runtime once before the first login:

.. code-block:: bash

    # run in the oiTerminal project environment (or in the environment where oi is installed)
    uv run python -m camoucat fetch

The browser also respects ``HTTP_PROXY`` / ``HTTPS_PROXY`` environment variables if they are needed to reach Cloudflare.

If automatic login still fails, log in at `atcoder.jp <https://atcoder.jp/login>`_ in your own browser, copy the ``REVEL_SESSION`` cookie value from DevTools (Application -> Cookies -> atcoder.jp), and update the local cookie:

.. code-block:: bash

    oi config account cookie AtCoder <account>
    # paste: REVEL_SESSION=<value>
    oi config account test AtCoder <account>