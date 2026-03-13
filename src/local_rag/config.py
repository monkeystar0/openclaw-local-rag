"""Application configuration via environment variables."""

from enum import Enum
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class EmbeddingProvider(str, Enum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    OPENAI_COMPATIBLE = "openai_compatible"
    GEMINI = "gemini"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    database_path: str = "~/.local-rag/data/local_rag.sqlite"

    embedding_provider: EmbeddingProvider = EmbeddingProvider.GEMINI
    embedding_model: str = "gemini-embedding-001"

    ollama_host: str = "http://localhost:11434"

    openai_api_key: str = ""
    openai_base_url: str = ""

    google_api_key: str = ""

    api_host: str = "0.0.0.0"
    api_port: int = 8090

    log_level: str = "INFO"
    environment: Environment = Environment.DEV

    @property
    def resolved_database_path(self) -> Path:
        return Path(self.database_path).expanduser().resolve()

    @property
    def database_dir(self) -> Path:
        return self.resolved_database_path.parent


def get_settings() -> Settings:
    return Settings()
