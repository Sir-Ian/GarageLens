"""Application settings for GarageLens."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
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

    @field_validator("data_dir", mode="before")
    @classmethod
    def expand_data_dir(cls, value: str | Path) -> Path:
        """Expand user paths while preserving relative project-local defaults."""

        return Path(value).expanduser()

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
