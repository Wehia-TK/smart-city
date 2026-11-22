"""Find the Upstash Redis REST credentials in the environment.

Vercel's Upstash integration can give its variables a custom prefix (for example S_KV_REST_API_URL
or S_REST_API_URL), so besides the plain names we accept any prefix in front of the usual suffixes.
The read-only token is never used: the server has to write.
"""

EXACT = (("KV_REST_API_URL", "KV_REST_API_TOKEN"),
         ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"))
SUFFIXES = (("REST_API_URL", "REST_API_TOKEN"),
            ("REDIS_REST_URL", "REDIS_REST_TOKEN"))


def redis_config(env):
    """Return (url, token), or (None, None) when Redis is not fully configured."""
    for url_key, token_key in EXACT:
        if env.get(url_key) and env.get(token_key):
            return env[url_key], env[token_key]
    for key in sorted(env):
        for url_suffix, token_suffix in SUFFIXES:
            if key.endswith(url_suffix) and env.get(key):
                token = env.get(key[: -len(url_suffix)] + token_suffix)
                if token:
                    return env[key], token
    return None, None
