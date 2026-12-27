"""Application settings, read from environment variables (see .env.example)."""
from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "local-development-secret-change-me-before-deploying"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"  # local | production
    database_url: str = "postgresql+psycopg://more360:more360@localhost:5432/more360"
    db_app_role: str = "more360_app"

    auth_provider: str = "local"  # local | supabase
    jwt_secret: str = DEV_SECRET
    session_minutes: int = 480
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_jwt_secret: str = ""  # only for projects on the older shared secret
    demo_login_enabled: bool = True

    ai_provider: str = "offline"  # offline | openai
    openai_api_key: str = ""
    openai_model: str = ""
    openai_base_url: str = "https://api.openai.com/v1"

    scheduler_enabled: bool = False
    scheduler_interval_minutes: int = 60
    webhook_url: str = ""
    webhook_secret: str = ""

    max_import_bytes: int = 5_000_000
    max_import_rows: int = 5_000

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, v: str) -> str:
        """Hosting providers hand out postgres:// or postgresql:// addresses. SQLAlchemy needs the driver name."""
        scheme, sep, rest = v.partition("://")
        return f"postgresql+psycopg://{rest}" if sep and scheme in ("postgres", "postgresql") else v

    @model_validator(mode="after")
    def production_is_safe(self):
        if self.app_env == "production":
            if self.auth_provider == "local" and (self.jwt_secret == DEV_SECRET or len(self.jwt_secret) < 32):
                raise ValueError("Set JWT_SECRET to a unique value of at least 32 characters in production.")
            if self.auth_provider == "supabase" and not (self.supabase_url and self.supabase_anon_key):
                raise ValueError("SUPABASE_URL and SUPABASE_ANON_KEY are required when AUTH_PROVIDER=supabase.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
