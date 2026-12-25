"""The sessionwarden setup of the app: its config and its password hasher."""

from datetime import timedelta

from sessionwarden import Argon2Hasher, AuthConfig

from app.core.config import Settings


def build_auth_config(settings: Settings) -> AuthConfig:
    # AuthConfig raises ValueError naming the field for a weak or repeated key and for
    # lifetimes that contradict each other, so a bad setting stops the app at startup
    return AuthConfig(
        secret_key=settings.secret_key.get_secret_value(),
        refresh_hmac_key=settings.refresh_hmac_key.get_secret_value(),
        refresh_secret_key=settings.refresh_secret_key.get_secret_value(),
        email_fingerprint_key=settings.email_fingerprint_key.get_secret_value(),
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        access_token_ttl=timedelta(minutes=settings.access_token_expire_minutes),
        session_idle_ttl=timedelta(days=settings.session_idle_days),
        session_max_ttl=timedelta(days=settings.session_max_days),
        refresh_reuse_grace=timedelta(seconds=settings.refresh_token_reuse_grace_seconds),
    )


def create_password_hasher(settings: Settings) -> Argon2Hasher:
    # One hasher for the whole application: it owns a worker pool, so the caller shuts it down
    return Argon2Hasher(
        concurrency=settings.password_hash_concurrency,
        max_queue=settings.password_hash_max_queue,
    )
