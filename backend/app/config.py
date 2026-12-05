from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILES = (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env")

class Settings(BaseSettings):
    GEMINI_API_KEY: str = ""
    GEMINI_API_KEY_2: str = ""
    GEMINI_API_KEY_3: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.5-flash-lite"
    # Gemini rejects deadlines below 10 seconds with HTTP 400.
    GEMINI_TIMEOUT_MS: int = 10000
    
    DATABASE_URL: str = "sqlite:///./lawlens.db"
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: List[str] = ["http://localhost:5173"]

    # Resolve project and backend env files from this module, not the shell's cwd.
    # This keeps `uvicorn` launches from either C:\lawlens or C:\lawlens\backend consistent.
    model_config = SettingsConfigDict(env_file=ENV_FILES, env_file_encoding="utf-8", extra="ignore")

    def get_active_gemini_keys(self) -> List[str]:
        keys = [self.GEMINI_API_KEY, self.GEMINI_API_KEY_2, self.GEMINI_API_KEY_3]
        return [k for k in keys if k]

settings = Settings()
