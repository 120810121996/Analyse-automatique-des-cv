"""Configuration applicative chargée via pydantic-settings."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres globaux de l'application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "JobMatch VLM API"
    ENV: str = "dev"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-secret-key-change-me-before-production"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8501,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite:///./data/app.db"
    STORAGE_DIR: str = "./data/uploads"
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 Mo
    PDF_MAX_PAGES: int = 10
    PDF_DPI: int = 200
    PDF_MIN_CHARS_PER_PAGE: int = 80

    MODEL_PROVIDER: Literal["mock", "openai_compatible"] = "mock"
    VLM_BASE_URL: str = "http://localhost:8001/v1"
    VLM_API_KEY: str = ""
    VLM_MODEL: str = "Qwen/Qwen2.5-VL-7B-Instruct"

    LLM_BASE_URL: str = "http://localhost:8002/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"

    EMBEDDING_BASE_URL: str = "http://localhost:8003/v1"
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIM: int = 1024

    FREE_DAILY_QUOTA: int = 5
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 60

    @property
    def cors_origins_list(self) -> list[str]:
        """Retourne CORS_ORIGINS sous forme de liste (accepte CSV ou JSON)."""
        raw = self.CORS_ORIGINS.strip()
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(origin).strip() for origin in parsed if str(origin).strip()]
            except json.JSONDecodeError:
                pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    def ensure_directories(self) -> None:
        """Crée les dossiers locaux nécessaires (base SQLite et stockage)."""
        Path(self.STORAGE_DIR).mkdir(parents=True, exist_ok=True)
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_path = self.DATABASE_URL.replace("sqlite:///", "", 1)
            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance singleton des paramètres."""
    settings = Settings()
    settings.ensure_directories()
    return settings
