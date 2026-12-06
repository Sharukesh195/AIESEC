from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_backend: str = "supabase"  # 'supabase' in production, 'sqlite' in local/test
    sqlite_path: str = "./local_dev.sqlite3"

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    allowed_origins: str = "http://localhost:5173"
    raw_response_retention_days: int = 30
    rate_limit_default: str = "120/minute"
    default_event_slug: str = "beyond-the-bio"
    # Fixed dinner seating is usually made before guests arrive, so check-in is not required by default
    seating_requires_check_in: bool = False

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
