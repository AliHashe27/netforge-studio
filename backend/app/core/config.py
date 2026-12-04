"""
Application Configuration Settings
"""

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv, set_key
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_FILE = BASE_DIR / ".env"
_LEGACY_SECRET = "super-secret-key-graduation-project-2026-cisco-deepmind"

# Load local .env if present
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)


def _resolve_secret_key() -> str:
    """Return a cryptographically strong SECRET_KEY, generating and persisting one in .env if unset."""
    env_val = (os.getenv("SECRET_KEY") or "").strip()
    if env_val and env_val != _LEGACY_SECRET:
        return env_val
    generated = secrets.token_urlsafe(48)
    try:
        if not ENV_FILE.exists():
            ENV_FILE.write_text("", encoding="utf-8")
        set_key(str(ENV_FILE), "SECRET_KEY", generated)
    except Exception:
        pass
    os.environ["SECRET_KEY"] = generated
    return generated


class Settings(BaseSettings):
    PROJECT_NAME: str = "Intelligent Cisco Network Automation & Predictive Platform"
    VERSION: str = "1.3.0"
    API_PREFIX: str = "/api"

    # Database & Cache
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR}/platform.db")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Security & JWT
    SECRET_KEY: str = _resolve_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Paths
    STORAGE_DIR: Path = BASE_DIR / "configs"
    TEMPLATES_DIR: Path = BASE_DIR / "templates"
    LAB_CONFIGS_DIR: Path = BASE_DIR / "labs" / "bootstrap_configs"

    # Lab mode: 'simulated' or 'live'
    LAB_MODE: str = os.getenv("LAB_MODE", "simulated")

    # Gemini API Integration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")

    # GNS3 Live Server Integration
    GNS3_SERVER_URL: str = os.getenv("GNS3_SERVER_URL", "http://127.0.0.1:3080")
    GNS3_USERNAME: str = os.getenv("GNS3_USERNAME", "")
    GNS3_PASSWORD: str = os.getenv("GNS3_PASSWORD", "")


settings = Settings()
