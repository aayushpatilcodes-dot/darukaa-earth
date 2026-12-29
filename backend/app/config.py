import hashlib
import os

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://darukaa:darukaa@localhost:5432/darukaa"
    jwt_secret_key: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @field_validator("database_url")
    @classmethod
    def _use_sqlalchemy_scheme(cls, value: str) -> str:
        # Hosted providers often hand out "postgres://", which SQLAlchemy 2 rejects.
        return value.replace("postgres://", "postgresql://", 1)

    @model_validator(mode="after")
    def _never_use_default_secret_on_vercel(self) -> "Settings":
        # The default is public in this repository. If no secret is set, derive one from the
        # private database URL (which contains a strong generated password).
        if os.environ.get("VERCEL") and self.jwt_secret_key == DEFAULT_JWT_SECRET:
            if "database_url" not in self.model_fields_set:
                raise ValueError("DATABASE_URL is not set")
            self.jwt_secret_key = hashlib.sha256(f"jwt:{self.database_url}".encode()).hexdigest()
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
