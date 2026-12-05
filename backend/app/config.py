"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for the BriefReady FastAPI backend."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"
    gemini_timeout_seconds: int = 30
    alt_ai_api_key: str = ""
    alt_ai_base_url: str = "https://api.groq.com/openai/v1"
    alt_ai_model: str = "llama-3.3-70b-versatile"
    alt_ai_timeout_seconds: int = 30
    rate_limit_requests: int = 15
    rate_limit_window_seconds: int = 60
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_allowed_origins_list(self) -> list[str]:
        """Return a cleaned list of allowed CORS origin URLs."""
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]


def get_settings() -> Settings:
    """Return application settings (loaded from environment and backend/.env)."""
    return Settings()


settings = get_settings()
