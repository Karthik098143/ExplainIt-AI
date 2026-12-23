from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and environment variables."""

    app_name: str = "ExplainIt AI"
    app_version: str = "1.0.0"
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'explainit.db').as_posix()}",
        alias="DATABASE_URL",
    )
    max_history_messages: int = 12
    max_request_bytes: int = 1_048_576  # 1 MB for JSON requests
    max_pdf_bytes: int = Field(default=20 * 1024 * 1024, alias="MAX_PDF_BYTES")  # 20 MB
    upload_dir: str = str(BACKEND_DIR / "uploads")
    enable_pdf_ocr: bool = Field(default=True, alias="ENABLE_PDF_OCR")
    tesseract_cmd: str = Field(default="", alias="TESSERACT_CMD")
    enable_ai_ocr: bool = Field(default=True, alias="ENABLE_AI_OCR")
    max_ocr_pages: int = Field(default=15, alias="MAX_OCR_PAGES")
    request_timeout_seconds: float = 60.0
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def resolved_model(self) -> str:
        model = (self.gemini_model or "").strip()
        return model if model else "gemini-3.5-flash-lite"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
