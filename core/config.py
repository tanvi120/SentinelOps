
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME = "SentinelOps - AI On-Call Engineer"
    APP_VERSION = "1.0.0"
    APP_HOST = "127.0.0.1"
    APP_PORT = 8000

    HEALTH_CHECK_URL = "http://127.0.0.1:8000/health"

    # API Authentication
    ADMIN_API_KEY = os.getenv("ADMIN_API_KEY")
    OPERATOR_API_KEY = os.getenv("OPERATOR_API_KEY")
    VIEWER_API_KEY = os.getenv("VIEWER_API_KEY")

    # CORS: only the SentinelOps frontend origin(s) may call the API from a browser.
    CORS_ALLOWED_ORIGINS = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    # SSRF protection
    SSRF_ALLOWED_HOSTS = [
        host.strip().lower().rstrip(".")
        for host in os.getenv("SSRF_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]

    # Remediation target allowlist (host:port). The RESET_DEMO_APP action may only ever
    # contact an application whose health URL is on one of these exact host:port pairs.
    DEMO_REMEDIATION_TARGETS = [
        target.strip().lower()
        for target in os.getenv("DEMO_REMEDIATION_TARGETS", "127.0.0.1:9000").split(",")
        if target.strip()
    ]

    # AI service API keys
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    OLOSTEP_API_KEY = os.getenv("OLOSTEP_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

    # Database configuration
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "sentinelops")

    DATABASE_URL = (
        f"postgresql+psycopg://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )


settings = Settings()
