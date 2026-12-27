=======
Publish
=======


Create a PyPI API token and export it as ``UV_PUBLISH_TOKEN`` (or pass ``--token``), see https://docs.astral.sh/uv/guides/publish/

.. code-block:: bash

  # update oi_cli2/__version__.py
  rm -rf dist/
  uv build
  tar -tvf dist/yxr_oi_cli-*.tar.gz

  # upload to test server
  uv publish --publish-url https://test.pypi.org/legacy/ --token "$TEST_PYPI_TOKEN" dist/*
  uv pip install --index-url https://test.pypi.org/simple/ --no-deps "yxr-oi-cli==<VERSION>"

  # upload
  uv publish --token "$PYPI_TOKEN" dist/*
  # If you use a mirror of PIP, through designated official pypi to test whether the upload successfully
  uv pip install --index-url https://pypi.org/simple/ "yxr-oi-cli==<VERSION>"
