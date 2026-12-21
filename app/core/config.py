"""Конфигурация приложения на основе pydantic-settings."""

from __future__ import annotations

from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """Настройки моделей ИИ: эмбеддинги и генерация."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"
    EMBEDDING_DIM: int = 384
    HF_TOKEN: str
    LLM_API_KEY: str
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = "qwen/qwen3.5-9b"
    LLM_TIMEOUT_SECONDS: float = 60.0


class Settings(BaseSettings):
    """Настройки подключения к БД."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    POSTGRES_HOST: str
    POSTGRES_PORT: int
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str

    @property
    def database_url(self) -> str:
        """Формирует URL подключения к PostgreSQL через asyncpg.

        Returns:
            Строка подключения к базе данных.
        """
        return (
            f"postgresql+asyncpg://{quote_plus(self.POSTGRES_USER)}:"
            f"{quote_plus(self.POSTGRES_PASSWORD)}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


settings = Settings()  # type: ignore[call-arg]
llm_settings = LLMSettings()  # type: ignore[call-arg]
