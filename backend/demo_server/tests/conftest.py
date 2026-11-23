"""Test setup: import the demo server against a throwaway data file, never the real one."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

os.environ["SC_DATA"] = os.path.join(tempfile.mkdtemp(prefix="sc-test-"), "data.json")
for key in list(os.environ):   # a developer's real Redis or device settings must never leak into tests
    if key == "VERCEL" or key == "SC_DEVICE_KEYS" or key.endswith(("REST_API_URL", "REST_API_TOKEN", "REDIS_REST_URL", "REDIS_REST_TOKEN")):
        os.environ.pop(key, None)


import pytest  # noqa: E402  (after the environment is prepared above)


@pytest.fixture(autouse=True)
def _fresh_node_cache():
    """The server caches node reports for 2 s; never let one test see another's."""
    import app
    app.NODE_CACHE.clear()
    yield
    app.NODE_CACHE.clear()
