"""Test setup: import the demo server against a throwaway data file, never the real one."""

import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

os.environ["SC_DATA"] = os.path.join(tempfile.mkdtemp(prefix="sc-test-"), "data.json")
# A developer's real store, secrets or device settings must never leak into tests. The server
# under test always uses the file store; PostgreSQL is tested directly through SC_TEST_DATABASE_URL.
LEAKY = ("VERCEL", "SC_DEVICE_KEYS", "DATABASE_URL", "SC_ENV", "SC_SECRET", "SC_CORS_ORIGINS", "SC_VERSION")
for key in list(os.environ):
    if key in LEAKY or key.endswith(("REST_API_URL", "REST_API_TOKEN", "REDIS_REST_URL", "REDIS_REST_TOKEN")):
        os.environ.pop(key, None)


import pytest  # noqa: E402  (after the environment is prepared above)

TEST_DATABASE_URL = os.environ.get("SC_TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def _pg_store_session():
    if not TEST_DATABASE_URL:
        pytest.skip("set SC_TEST_DATABASE_URL to run the PostgreSQL tests")
    import store

    pg = store.PostgresStore(TEST_DATABASE_URL, pool_size=4)
    yield pg
    pg.pool.close()


@pytest.fixture
def pg_store(_pg_store_session):
    """A PostgresStore on empty tables."""
    with _pg_store_session.connection() as conn:
        conn.execute("TRUNCATE app_document, device_command, device_report, device_ack")
    yield _pg_store_session
    _pg_store_session.end_request()


@pytest.fixture(autouse=True)
def _fresh_node_cache():
    """The server caches node reports for 2 s; never let one test see another's."""
    import app

    app.NODE_CACHE.clear()
    yield
    app.NODE_CACHE.clear()
