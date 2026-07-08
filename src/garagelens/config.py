"""Application settings for GarageLens."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    postgres_user: str = "garagelens"
    postgres_password: str = "garagelens"
    postgres_db: str = "garagelens"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url: str = "postgresql+psycopg://garagelens:garagelens@localhost:5432/garagelens"
    data_dir: Path = Path("./data")
    lmstudio_base_url: str = "http://localhost:1234/v1"
    lmstudio_model: str = "google/gemma-4-31b-qat"
    lmstudio_api_key: str = "lm-studio"
    embedding_provider: str = "lmstudio"
    embedding_model: str = "text-embedding-nomic-embed-text-v1.5"
    embedding_dim: int = 768
    sentence_transformers_model: str = "BAAI/bge-base-en-v1.5"

    @field_validator("data_dir", mode="before")
    @classmethod
    def expand_data_dir(cls, value: str | Path) -> Path:
        """Expand user paths while preserving relative project-local defaults."""

        return Path(value).expanduser()

    @field_validator("lmstudio_base_url", mode="before")
    @classmethod
    def normalize_lmstudio_base_url(cls, value: str) -> str:
        """Normalize the LM Studio base URL without hardcoding any host."""

        return str(value).rstrip("/")

    @field_validator("embedding_provider", mode="before")
    @classmethod
    def normalize_embedding_provider(cls, value: str) -> str:
        """Normalize embedding provider names from environment variables."""

        return str(value).strip().lower()

    @model_validator(mode="after")
    def validate_known_embedding_dimensions(self) -> "Settings":
        """Guard known model/dimension pairs so pgvector schema stays explicit."""

        expected_dims = {
            "text-embedding-nomic-embed-text-v1.5": 768,
            "BAAI/bge-base-en-v1.5": 768,
            "BAAI/bge-small-en-v1.5": 384,
        }
        expected_dim = expected_dims.get(self.embedding_model)
        if expected_dim is not None and self.embedding_dim != expected_dim:
            raise ValueError(
                f"{self.embedding_model} uses embedding dimension {expected_dim}; "
                f"got EMBEDDING_DIM={self.embedding_dim}."
            )
        return self

    @property
    def raw_data_dir(self) -> Path:
        """Directory for immutable downloaded source files."""

        return self.data_dir / "raw"

    @property
    def processed_data_dir(self) -> Path:
        """Directory for normalized local artifacts before database loading."""

        return self.data_dir / "processed"

    @property
    def artifacts_dir(self) -> Path:
        """Directory for generated local outputs such as eval reports."""

        return self.data_dir / "artifacts"

    @property
    def nhtsa_raw_dir(self) -> Path:
        """Directory for raw NHTSA files."""

        return self.raw_data_dir / "nhtsa"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings for application entry points."""

    return Settings()
