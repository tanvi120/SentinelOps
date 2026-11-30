import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME = "SentinelOps - AI On-Call Engineer"
    APP_VERSION = "1.0.0"
    APP_HOST = "127.0.0.1"
    APP_PORT = 8000

    HEALTH_CHECK_URL = "http://127.0.0.1:8000/health"

    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    OLOSTEP_API_KEY = os.getenv("OLOSTEP_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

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