import pytest

from redisenv import redis_config


def test_plain_kv_names():
    env = {"KV_REST_API_URL": "https://a", "KV_REST_API_TOKEN": "t"}
    assert redis_config(env) == ("https://a", "t")


def test_upstash_names():
    env = {"UPSTASH_REDIS_REST_URL": "https://a", "UPSTASH_REDIS_REST_TOKEN": "t"}
    assert redis_config(env) == ("https://a", "t")


@pytest.mark.parametrize("prefix", ["S_KV", "S", "S_UPSTASH_REDIS"])
def test_custom_prefix_from_vercel_integration(prefix):
    suffix_url = "REST_URL" if "UPSTASH" in prefix else "REST_API_URL"
    suffix_tok = "REST_TOKEN" if "UPSTASH" in prefix else "REST_API_TOKEN"
    env = {f"{prefix}_{suffix_url}": "https://s", f"{prefix}_{suffix_tok}": "tok"}
    assert redis_config(env) == ("https://s", "tok")


def test_read_only_token_is_never_used():
    env = {"S_KV_REST_API_URL": "https://s", "S_KV_REST_API_READ_ONLY_TOKEN": "ro"}
    assert redis_config(env) == (None, None)


def test_read_only_token_ignored_when_real_token_exists():
    env = {"S_KV_REST_API_URL": "https://s", "S_KV_REST_API_TOKEN": "rw", "S_KV_REST_API_READ_ONLY_TOKEN": "ro"}
    assert redis_config(env) == ("https://s", "rw")


def test_exact_names_win_over_prefixed():
    env = {
        "KV_REST_API_URL": "https://plain",
        "KV_REST_API_TOKEN": "p",
        "S_KV_REST_API_URL": "https://s",
        "S_KV_REST_API_TOKEN": "s",
    }
    assert redis_config(env) == ("https://plain", "p")


def test_nothing_or_half_configured_means_no_redis():
    assert redis_config({}) == (None, None)
    assert redis_config({"S_KV_REST_API_URL": "https://s"}) == (None, None)
    assert redis_config({"S_KV_REST_API_TOKEN": "t"}) == (None, None)
