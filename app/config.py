import os


class Settings:
    """All configuration comes from environment variables with sane defaults."""

    def __init__(self):
        self.db_url = os.environ.get("POLLEN_DB", "sqlite:///./pollen.db")
        # Public base URL used when building shareable links (no trailing slash).
        self.base_url = os.environ.get("POLLEN_BASE_URL", "http://localhost:8000").rstrip("/")
        self.poll_ttl_days = int(os.environ.get("POLLEN_POLL_TTL_DAYS", "180"))
        # Per-IP creation/vote limits for the anonymous web UI.
        self.rate_limit_per_hour = int(os.environ.get("POLLEN_RATE_LIMIT_PER_HOUR", "30"))
        self.webhook_timeout = float(os.environ.get("POLLEN_WEBHOOK_TIMEOUT", "5"))


settings = Settings()
