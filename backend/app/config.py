from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ENV = Path(__file__).resolve().parents[1] / ".env"
ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_env: str = "development"
    database_url: str = "sqlite:///./rk.db"
    secret_key: str = "change-me-in-production"
    cors_origins: str = "http://localhost:5173"
    payment_mode: str = "sandbox"

    manager_phone: str = "79000000000"
    manager_password: str = ""  # empty: a random one is generated and logged once

    yookassa_shop_id: str = ""
    yookassa_secret_key: str = ""
    yandex_pay_merchant_id: str = ""
    yandex_pay_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV), str(BACKEND_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
