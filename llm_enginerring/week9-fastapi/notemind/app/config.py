# file: app/config.py
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Read NOTEMIND_* environment variables, then .env, then the defaults below.
    model_config = SettingsConfigDict(env_prefix="NOTEMIND_", env_file=".env", extra="ignore")
    max_upload_size: int = Field(default=1_000_000)  # bytes
    app_name: str = "notemind-api"
    allow_origins: list[str] = ["*"]  # for CORS, "*" is fine for dev and test, but not prod
    env: Literal["dev", "test", "prod"] = "dev"   # any other value -> startup error
    max_notes: int = Field(default=100, ge=1, le=10_000)           
    logging_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "postgresql+psycopg://notemind:notemind@localhost:5432/notemind"
    db_echo: bool = False   # True = print every SQL statement (used in Topic 7)
    jwt_secret: SecretStr                  # no default: the app won't start without it
    jwt_issuer: str = "notemind-api"
    jwt_audience: str = "notemind-web"
    access_token_minutes: int = Field(default=30, ge=1, le=24 * 60)
    login_throttle_limit: int = Field(default=5, ge=1, le=100)
    login_throttle_window: float = Field(default=60.0, ge=1.0, le=3600.0)  # seconds
    # file: app/config.py   (replace llm_api_key and add the rest to Settings)
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "llama3.2"
    llm_api_key: SecretStr = SecretStr("ollama")   # Ollama ignores it; hosted providers need a real one
    llm_timeout_s: float = Field(default=60, gt=0)
    llm_max_concurrency: int = Field(default=4, ge=1)
    llm_queue_timeout_s: float = Field(default=5, gt=0)   # how long to wait for a free AI slot
    ai_daily_limit: int = Field(default=20, ge=1)          # summaries per user per 24 h

    @field_validator("jwt_secret")
    @classmethod
    def secret_long_enough(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("jwt_secret must be at least 32 characters")
        return v
@lru_cache
def get_settings() -> Settings:
    # Created once. If config values are invalid, this raises immediately at startup.
    return Settings()