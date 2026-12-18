"""Settings from environment variables, checked once at start-up.

The server refuses to start in staging or production with a missing or demo signing secret, or
without an explicit list of web origins: both would be easy mistakes to ship and hard to notice.
"""

from dataclasses import dataclass

ENVIRONMENTS = ("development", "staging", "production")
DEMO_SECRET = "demo-secret-change-me"  # noqa: S105 - local only; refused outside development
MIN_SECRET_LENGTH = 32


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Config:
    environment: str
    secret: str
    cors_origins: tuple
    version: str

    @property
    def deployed(self):
        return self.environment != "development"


def _origins(raw):
    return tuple(o.strip().rstrip("/") for o in (raw or "").split(",") if o.strip())


def load(env):
    environment = (env.get("SC_ENV") or "development").strip().lower()
    if environment not in ENVIRONMENTS:
        raise ConfigError(f"SC_ENV must be one of {', '.join(ENVIRONMENTS)}, not '{environment}'")

    secret = env.get("SC_SECRET") or DEMO_SECRET
    origins = _origins(env.get("SC_CORS_ORIGINS"))

    if environment != "development":
        if secret == DEMO_SECRET:
            raise ConfigError(f"SC_SECRET must be set in {environment}; the demo secret is public")
        if len(secret) < MIN_SECRET_LENGTH:
            raise ConfigError(f"SC_SECRET must be at least {MIN_SECRET_LENGTH} characters in {environment}")
        if not origins:
            raise ConfigError(f"SC_CORS_ORIGINS must list the web app's origin(s) in {environment}")
        if "*" in origins:
            raise ConfigError(f"SC_CORS_ORIGINS cannot be '*' in {environment}")
    elif not origins:
        origins = ("*",)

    return Config(
        environment=environment, secret=secret, cors_origins=origins, version=(env.get("SC_VERSION") or "dev").strip()
    )
