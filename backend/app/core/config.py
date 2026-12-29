from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "ERIWATCH AI"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'eriwatch.db').as_posix()}"

    SECRET_KEY: str = "eriwatch-dev-secret-change-in-production-b8s08"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    CDSE_CLIENT_ID: str = ""
    CDSE_CLIENT_SECRET: str = ""
    CDSE_API_URL: str = "https://sh.dataspace.copernicus.eu"

    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    DATA_MODE: str = "demonstration"
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    SCENES_DIR: Path = BASE_DIR / "app" / "data" / "scenes"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    def normalize_database_url(self) -> str:
        """Normalize legacy `postgres://` URLs (used by some PaaS providers) for SQLAlchemy."""
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+psycopg2" not in url:
            return "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url


settings = Settings()
settings.DATABASE_URL = settings.normalize_database_url()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.SCENES_DIR.mkdir(parents=True, exist_ok=True)

if settings.is_production:
    if settings.DATABASE_URL.startswith("sqlite"):
        raise RuntimeError(
            "Production startup blocked: ephemeral SQLite is not permitted when APP_ENV=production. "
            "Configure DATABASE_URL with PostgreSQL + PostGIS."
        )
    if settings.SECRET_KEY == "eriwatch-dev-secret-change-in-production-b8s08":
        raise RuntimeError(
            "Production startup blocked: default SECRET_KEY detected. "
            "Set a strong random SECRET_KEY environment variable."
        )
