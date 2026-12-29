# file: app/config.py
import time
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
    llm_api_key: SecretStr | None = None           # used in Session 5
    logging_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "postgresql+psycopg://notemind:notemind@localhost:5432/notemind"
    db_echo: bool = False   # True = print every SQL statement (used in Topic 7)
    jwt_secret: SecretStr                  # no default: the app won't start without it
    jwt_issuer: str = "notemind-api"
    jwt_audience: str = "notemind-web"
    access_token_minutes: int = Field(default=30, ge=1, le=24 * 60)
    login_throttle_limit: int = Field(default=5, ge=1, le=100)
    login_throttle_window: float = Field(default=60.0, ge=1.0, le=3600.0)  # seconds

    @field_validator("jwt_secret")
    @classmethod
    def secret_long_enough(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("jwt_secret must be at least 32 characters")
        return v
@lru_cache      
def get_settings() -> Settings:
    start = time.perf_counter() 
    # Created once. If config values are invalid, this raises immediately at startup.
    time.sleep(0.1)  # simulate a slow database
    end = time.perf_counter()   
    print(f"get_settings() took {end - start:.3f} seconds")
    return Settings()