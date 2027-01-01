
# from dataclasses import Field
# from functools import lru_cache
# from pathlib import Path
# from pydantic_settings import BaseSettings, SettingsConfigDict


# class Settings(BaseSettings):
#     database_url: str
#     jwt_secret: str
<<<<<<< HEAD
#     max_file_size_mb: int = Field(default=1024, gt=0)
=======
#     max_file_size_mb: int = Field(default=50, gt=0)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
#     frontend_origin: str = "http://localhost:3000"
#     cookie_secure: bool = False
#     access_token_minutes: int = 15
#     refresh_token_days: int = 7
#     jwt_algorithm: str = "HS256"

#     model_config = SettingsConfigDict(
#         env_file=".env",
#         env_file_encoding="utf-8",
#         extra="ignore",
#     )
#     upload_dir: Path = Path("storage/uploads")
#     processed_dir: Path = Path("storage/processed")
#     report_dir: Path = Path("storage/reports")
#     origins: list[str] = [
#     "http://localhost:3000",
#     "http://127.0.0.1:3000",
# ]
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    app_env: str = "development"
<<<<<<< HEAD
    max_file_size_mb: int = Field(default=50, gt=0)
=======
    max_file_size_mb: int = Field(default=1024, gt=0)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    upload_dir: Path = Path("uploads")
    processed_dir: Path = Path("processed")
    report_dir: Path = Path("reports")
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    frontend_origin: str = "http://localhost:3000"
    jwt_algorithm: str = "HS256"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
<<<<<<< HEAD
    resend_api_key: str = ""
    resend_from_email: str = "The Sweep <onboarding@resend.dev>"
    email_verification_expire_hours: int = Field(default=24, gt=0)
    email_verification_resend_cooldown_seconds: int = Field(default=60, ge=0)
    password_reset_otp_expire_minutes: int = Field(default=10, gt=0)
    password_reset_max_attempts: int = Field(default=5, gt=0)
    password_reset_resend_cooldown_seconds: int = Field(default=60, ge=0)
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "sweep-files"
    max_files_per_user: int = Field(default=10, gt=0)
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    jwt_secret: str = Field(min_length=32)

    @property
    def origins(self) -> list[str]:
        configured = [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        return list(dict.fromkeys([*configured, self.frontend_origin]))


@lru_cache
def get_settings() -> Settings:
    return Settings()
