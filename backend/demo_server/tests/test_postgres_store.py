"""PostgresStore against a real database. Skipped unless SC_TEST_DATABASE_URL is set, e.g.

    docker run -d --name sc-pg -e POSTGRES_PASSWORD=test -p 5433:5432 postgres:17-alpine
    SC_TEST_DATABASE_URL=postgresql://postgres:test@localhost:5433/postgres pytest
"""
import threading
import time

import store


def test_load_is_empty_then_round_trips(pg_store):
    assert pg_store.load() is None
    pg_store.save({"schema": 1, "users": [{"id": "u1", "name": "Ä"}]})
    assert pg_store.load() == {"schema": 1, "users": [{"id": "u1", "name": "Ä"}]}
    pg_store.save({"schema": 2})
    assert pg_store.load() == {"schema": 2}


def test_ping(pg_store):
    pg_store.ping()


def test_a_write_holds_the_row_until_it_saves(pg_store):
    """Two writers: the second waits for the first, then sees its change (no lost update)."""
    pg_store.save({"n": 0})
    first = pg_store.load(for_update=True)            # this thread now holds the row lock
    seen_by_second = []

    def second_writer():
        data = pg_store.load(for_update=True)          # blocks until the first writer saves
        seen_by_second.append(data["n"])
        data["n"] += 1
        pg_store.save(data)

    t = threading.Thread(target=second_writer)
    t.start()
    time.sleep(0.5)
    assert seen_by_second == [], "the second writer must wait for the row lock"
    first["n"] += 1
    pg_store.save(first)                                # releases the lock
    t.join(timeout=10)
    assert seen_by_second == [1]
    assert pg_store.load() == {"n": 2}


def test_end_request_releases_a_lock_that_was_never_saved(pg_store):
    pg_store.save({"n": 0})
    pg_store.load(for_update=True)
    done = []

    def writer():
        data = pg_store.load(for_update=True)
        data["n"] = 5
        pg_store.save(data)
        done.append(True)

    t = threading.Thread(target=writer)
    t.start()
    time.sleep(0.3)
    assert not done
    pg_store.end_request()                              # e.g. a request that failed validation
    t.join(timeout=10)
    assert done and pg_store.load() == {"n": 5}


def test_make_store_prefers_postgres(pg_store, tmp_path):
    from conftest import TEST_DATABASE_URL
    pg = store.make_store({"DATABASE_URL": TEST_DATABASE_URL, "KV_REST_API_URL": "x", "KV_REST_API_TOKEN": "y"},
                          str(tmp_path / "d.json"))
    try:
        assert pg.kind == "postgres" and pg.shared
    finally:
        pg.pool.close()


def test_make_store_falls_back_to_a_file(tmp_path):
    fs = store.make_store({}, str(tmp_path / "d.json"))
    assert fs.kind == "file" and not fs.shared
