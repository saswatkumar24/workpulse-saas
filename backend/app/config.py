from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "WorkPulse SaaS"
    DATABASE_URL: str = "sqlite+aiosqlite:///./workpulse.db"
    ADMIN_SECRET: str = "wp_admin_2026_change_me_in_production_32chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    DEFAULT_DAILY_TARGET_MINUTES: int = 480  # 8 hours
    DEFAULT_OVERTIME_MINUTES: int = 540  # 9 hours burnout flag
    OFFLINE_TIMEOUT_SECONDS: int = 180  # 3 minutes
    GITHUB_RELEASES_URL: str = "https://github.com/saswatkumar24/workpulse-saas/releases/latest"
    CORS_ORIGINS: str = "*"

    @property
    def async_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+asyncpg" not in url:
            return "postgresql+asyncpg://" + url[len("postgresql://"):]
        return url


settings = Settings()
