"""Configuration validation for external service integration."""

from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env", ROOT / ".env.local", ROOT / "backend" / ".env"),
        extra="ignore",
        populate_by_name=True,
    )

    supabase_url: str = ""
    supabase_jwks_url: str = ""
    supabase_storage_secret: str = ""
    supabase_storage_bucket: str = ""
    database_url: str = ""
    database_direct_url: str = ""
    database_url_unpooled: str = ""
    frontend_origin: str = ""
    gemini_api_key: str = ""
    pinecone_api_key: str = ""
    pinecone_index_host: str = ""
    langsmith_api_key: str = ""

    @field_validator("database_url", "database_direct_url", "database_url_unpooled", mode="before")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
        return value

    @model_validator(mode="after")
    def use_neon_unpooled_url(self):
        if not self.database_direct_url:
            self.database_direct_url = self.database_url_unpooled
        return self

    def missing_services(self) -> list[str]:
        optional = {"database_direct_url", "database_url_unpooled", "frontend_origin"}
        return [
            name
            for name in type(self).model_fields
            if name not in optional and not getattr(self, name)
        ]
