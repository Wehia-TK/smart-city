"""Where the server keeps its data: one JSON document holding the whole demo database.

Three backends behind one small interface, picked from the environment by make_store():

  - PostgresStore (DATABASE_URL set): the document is a JSONB row. A write request locks the row
    (SELECT ... FOR UPDATE) when it loads, so replicas and gunicorn threads can never overwrite
    each other's changes; the lock is released when the request saves or ends.
  - RedisStore (Upstash REST variables set): the Vercel setup. Last writer wins.
  - FileStore: a local JSON file for the laptop demo and the tests.

Interface:
  load(for_update=False) -> dict | None
  save(data)
  end_request()   release anything a request still holds (a row lock), without saving
  ping()          raise if the store cannot be reached
  kind            "postgres" | "redis" | "file" | "ephemeral"
  shared          True when several processes share the data (reload it per request)
"""

import json
import os
import threading
import urllib.request

import redisenv

DOC_ID = "smart-compound"


class FileStore:
    shared = False

    def __init__(self, path, ephemeral=False):
        self.path = path
        # "ephemeral" = Vercel without a shared store: each instance keeps its own copy in /tmp.
        # Decided by the platform, not the path: CI and Linux test runs also use /tmp.
        self.kind = "ephemeral" if ephemeral else "file"

    def load(self, for_update=False):
        if not os.path.exists(self.path):
            return None
        with open(self.path, encoding="utf8") as f:
            return json.load(f)

    def save(self, data):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, self.path)

    def end_request(self):
        pass

    def ping(self):
        pass


class RedisStore:
    kind = "redis"
    shared = True
    KEY = "smart-compound:db"

    def __init__(self, url, token):
        self.url, self.token = url, token

    def call(self, *command):
        """One Upstash REST call, e.g. call("GET", key)."""
        req = urllib.request.Request(  # noqa: S310 - fixed https URL from configuration
            self.url,
            data=json.dumps(command).encode(),
            method="POST",
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=8) as res:  # noqa: S310 - same request
            return json.loads(res.read())["result"]

    def load(self, for_update=False):
        raw = self.call("GET", self.KEY)
        return json.loads(raw) if raw else None

    def save(self, data):
        self.call("SET", self.KEY, json.dumps(data, separators=(",", ":")))

    def end_request(self):
        pass

    def ping(self):
        self.call("PING")


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_document (
    id         text PRIMARY KEY,
    data       jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS device_command (
    id      text PRIMARY KEY,
    device  text NOT NULL,
    payload jsonb NOT NULL,
    ts      double precision NOT NULL
);
CREATE INDEX IF NOT EXISTS device_command_device_ts ON device_command (device, ts);
CREATE TABLE IF NOT EXISTS device_report (
    device text PRIMARY KEY,
    report jsonb NOT NULL,
    ts     double precision NOT NULL
);
CREATE TABLE IF NOT EXISTS device_ack (
    command_id text PRIMARY KEY,
    ok         boolean NOT NULL,
    ts         double precision NOT NULL
);
"""


class PostgresStore:
    kind = "postgres"
    shared = True

    def __init__(self, dsn, pool_size=10):
        from psycopg.types.json import Jsonb
        from psycopg_pool import ConnectionPool

        self._jsonb = Jsonb
        self.pool = ConnectionPool(
            dsn, min_size=1, max_size=pool_size, open=True, kwargs={"connect_timeout": 5}, name="smart-compound"
        )
        self._local = threading.local()  # the connection holding this thread's row lock, if any
        with self.pool.connection() as conn:
            conn.execute(SCHEMA_SQL)

    # A write request: load(for_update=True) opens a transaction and locks the row; save() writes
    # and commits in that transaction; end_request() rolls back if the request never saved.

    def load(self, for_update=False):
        if for_update:
            self.end_request()  # never hold two locks on one thread
            conn = self.pool.getconn()
            try:
                row = conn.execute("SELECT data FROM app_document WHERE id = %s FOR UPDATE", (DOC_ID,)).fetchone()
            except Exception:
                conn.rollback()
                self.pool.putconn(conn)
                raise
            self._local.conn = conn
            return row[0] if row else None
        with self.pool.connection() as conn:
            row = conn.execute("SELECT data FROM app_document WHERE id = %s", (DOC_ID,)).fetchone()
        return row[0] if row else None

    def save(self, data):
        sql = (
            "INSERT INTO app_document (id, data, updated_at) VALUES (%s, %s, now()) "
            "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, updated_at = now()"
        )
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            self._local.conn = None
            try:
                conn.execute(sql, (DOC_ID, self._jsonb(data)))
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                self.pool.putconn(conn)
            return
        with self.pool.connection() as c:
            c.execute(sql, (DOC_ID, self._jsonb(data)))

    def end_request(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            self._local.conn = None
            try:
                conn.rollback()
            finally:
                self.pool.putconn(conn)

    def ping(self):
        with self.pool.connection() as conn:
            conn.execute("SELECT 1")

    def connection(self):
        """A pooled connection for other tables (the device transport)."""
        return self.pool.connection()


def make_store(env, data_file):
    """Postgres when DATABASE_URL is set, else Upstash Redis when its variables are set, else a file."""
    if env.get("DATABASE_URL"):
        return PostgresStore(env["DATABASE_URL"], pool_size=int(env.get("SC_DB_POOL_SIZE", "10")))
    url, token = redisenv.redis_config(env)
    if url:
        return RedisStore(url, token)
    return FileStore(data_file, ephemeral=bool(env.get("VERCEL")))
