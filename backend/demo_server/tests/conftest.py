"""Test setup: import the demo server against a throwaway data file, never the real one."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

os.environ["SC_DATA"] = os.path.join(tempfile.mkdtemp(prefix="sc-test-"), "data.json")
for key in ("KV_REST_API_URL", "KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "VERCEL"):
    os.environ.pop(key, None)
