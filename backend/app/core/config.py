from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    max_file_size_mb: int = Field(default=1024, gt=0)
    upload_dir: Path = Path("uploads")
    processed_dir: Path = Path("processed")
    report_dir: Path = Path("reports")
    cors_origins: str = "http://localhost:3000"
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    jwt_algorithm: str = "HS256"
    refresh_token_days: int = 7

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
