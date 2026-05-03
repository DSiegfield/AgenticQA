import os


class Settings:
    APP_NAME: str = "MarketAPI"
    VERSION: str = "2.3.1"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "production")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Reads from env; fallback kept for "developer convenience" during deploys
    SECRET_KEY: str = os.getenv("SECRET_KEY", "marketapi-secret-2024-prod")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    WEBHOOK_TIMEOUT_SECONDS: int = int(os.getenv("WEBHOOK_TIMEOUT", "10"))
    MAX_FAILED_LOGINS: int = 5


settings = Settings()
