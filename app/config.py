import os
from pydantic_settings import BaseSettings, SettingsConfigDict

standalone = os.environ.get("AI_INVESTIGATION_STANDALONE") == "1"

class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./phase1_dev.db"
    session_ttl_minutes: int = 60

    model_config = SettingsConfigDict(
        env_file=None if standalone else ".env",
        extra="ignore",
    )

settings = Settings()
