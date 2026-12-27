import secrets
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_ROOT / "data"
MODELS_DIR = BACKEND_ROOT / "models"
ARTIFACTS_DIR = MODELS_DIR / "artifacts"
UPLOADS_DIR = DATA_DIR / "uploads"
SECRET_KEY_FILE = DATA_DIR / "secret.key"
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT / ".env", extra="ignore")

    app_name: str = "HealthBridge API"
    api_prefix: str = "/api"
    # Set SECRET_KEY on a server. Left empty, a random key is generated (see below).
    secret_key: str = ""
    # When set, every demo account gets this password instead of the README ones.
    demo_password: str = ""
    # Demo only: the code is shown on the sign-in screen, so it adds no protection.
    mfa_demo_code: str = "123456"
    access_token_expire_minutes: int = 60 * 12
    database_url: str = f"sqlite+aiosqlite:///{BACKEND_ROOT / 'data' / 'healthbridge.db'}"
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    model_path: Path = ARTIFACTS_DIR / "fraud_model.joblib"
    meta_path: Path = ARTIFACTS_DIR / "fraud_meta.json"
    provider_model_path: Path = ARTIFACTS_DIR / "provider_fraud_model.joblib"
    provider_meta_path: Path = ARTIFACTS_DIR / "provider_fraud_meta.json"
    max_upload_mb: int = 15
    allowed_upload_types: list[str] = [
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    @field_validator("secret_key")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        value = value.strip()
        if value and (len(value) < MIN_SECRET_LENGTH or "change-me" in value):
            raise ValueError(f"SECRET_KEY must be random and at least {MIN_SECRET_LENGTH} characters")
        return value


def _local_secret_key() -> str:
    """Random key kept between restarts, so nobody can know it from the source code."""
    try:
        with SECRET_KEY_FILE.open("x", encoding="utf-8") as fh:
            fh.write(secrets.token_urlsafe(48))
        SECRET_KEY_FILE.chmod(0o600)
    except FileExistsError:
        pass
    key = SECRET_KEY_FILE.read_text(encoding="utf-8").strip()
    if len(key) < MIN_SECRET_LENGTH:
        raise RuntimeError(f"{SECRET_KEY_FILE} is damaged. Delete it and start again.")
    return key


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
if not settings.secret_key:
    settings.secret_key = _local_secret_key()
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
