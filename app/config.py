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
        # SMTP: leave host empty to log emails instead of sending (dev mode).
        self.smtp_host = os.environ.get("POLLEN_SMTP_HOST", "")
        self.smtp_port = int(os.environ.get("POLLEN_SMTP_PORT", "587"))
        self.smtp_user = os.environ.get("POLLEN_SMTP_USER", "")
        self.smtp_password = os.environ.get("POLLEN_SMTP_PASSWORD", "")
        # starttls (port 587), ssl (port 465), or none (local relay).
        self.smtp_security = os.environ.get("POLLEN_SMTP_SECURITY", "starttls")
        self.mail_from = os.environ.get("POLLEN_MAIL_FROM", "pollen@localhost")


settings = Settings()
