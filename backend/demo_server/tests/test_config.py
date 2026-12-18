import pytest

import config

SECRET = "x" * 40
ORIGIN = "https://app.example.com"


def test_development_defaults():
    cfg = config.load({})
    assert cfg.environment == "development"
    assert cfg.secret == config.DEMO_SECRET
    assert cfg.cors_origins == ("*",)
    assert cfg.version == "dev"
    assert not cfg.deployed


@pytest.mark.parametrize("env", ["staging", "production"])
def test_deployed_environments_refuse_the_demo_secret(env):
    with pytest.raises(config.ConfigError, match="SC_SECRET must be set"):
        config.load({"SC_ENV": env, "SC_CORS_ORIGINS": ORIGIN})
    with pytest.raises(config.ConfigError, match="SC_SECRET must be set"):
        config.load({"SC_ENV": env, "SC_SECRET": config.DEMO_SECRET, "SC_CORS_ORIGINS": ORIGIN})


def test_deployed_environments_refuse_a_short_secret():
    with pytest.raises(config.ConfigError, match="at least"):
        config.load({"SC_ENV": "production", "SC_SECRET": "short", "SC_CORS_ORIGINS": ORIGIN})


def test_deployed_environments_need_explicit_origins():
    with pytest.raises(config.ConfigError, match="SC_CORS_ORIGINS must list"):
        config.load({"SC_ENV": "staging", "SC_SECRET": SECRET})
    with pytest.raises(config.ConfigError, match="cannot be"):
        config.load({"SC_ENV": "staging", "SC_SECRET": SECRET, "SC_CORS_ORIGINS": "*"})


def test_valid_production_config():
    cfg = config.load(
        {
            "SC_ENV": "Production",
            "SC_SECRET": SECRET,
            "SC_VERSION": "abc123",
            "SC_CORS_ORIGINS": f" {ORIGIN}/ , https://staging.example.com ",
        }
    )
    assert cfg.environment == "production" and cfg.deployed
    assert cfg.cors_origins == (ORIGIN, "https://staging.example.com")
    assert cfg.version == "abc123"


def test_unknown_environment_is_rejected():
    with pytest.raises(config.ConfigError, match="SC_ENV must be one of"):
        config.load({"SC_ENV": "prod"})
