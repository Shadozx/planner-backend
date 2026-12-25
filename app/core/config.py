from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    postgres_user: str
    postgres_password: SecretStr
    postgres_server: str
    postgres_port: int
    postgres_db: str

    # The four keys of sessionwarden. AuthConfig checks them when the app starts: at least 32
    # characters each and no two alike. The rules are not repeated here, so they cannot drift.
    secret_key: SecretStr
    refresh_hmac_key: SecretStr
    refresh_secret_key: SecretStr
    email_fingerprint_key: SecretStr

    jwt_issuer: str = "planner-api"
    jwt_audience: str = "planner-api"

    access_token_expire_minutes: int = Field(15, gt=0)
    session_idle_days: int = Field(30, gt=0)
    session_max_days: int = Field(90, gt=0)
    refresh_token_reuse_grace_seconds: int = Field(30, ge=0)

    # Argon2 runs in a worker pool: this many hashes at once, this many more waiting
    password_hash_concurrency: int = Field(2, gt=0)
    password_hash_max_queue: int = Field(20, ge=0)

    debug: bool = False

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_server,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
