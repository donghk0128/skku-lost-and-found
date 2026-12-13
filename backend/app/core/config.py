from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Settings loaded from backend/.env or environment variables."""

    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    post_image_dir: str = "post_images"
    supabase_url: str = ""
    supabase_storage_key: str = ""
    supabase_storage_bucket: str = "skku-images"
    cors_allowed_origins: list[str] = ["http://localhost:8081", "http://127.0.0.1:8081"]
    push_enabled: bool = False
    firebase_credentials_path: str = ""
    firebase_project_id: str = ""
    push_poll_seconds: float = Field(default=5, ge=1, le=60)
    push_max_attempts: int = Field(default=6, ge=1, le=20)
    push_ttl_seconds: int = Field(default=86400, ge=60, le=2419200)

    email_delivery_mode: str = "smtp"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "SKKU FINDER"
    smtp_use_tls: bool = True

    email_verification_expire_minutes: int = 5
    email_verification_resend_seconds: int = 60
    allowed_email_domain: str = "skku.edu,g.skku.edu"

    ai_provider: Literal["ollama", "openai"] = "ollama"
    ai_model: str = "gpt-6-luna"
    ai_vision_model: str = "gpt-6-luna"
    ai_timeout_seconds: float = 120
    ai_reasoning_effort: Literal["none", "low", "medium", "high", "xhigh", "max"] = "none"
    ai_text_max_concurrency: int = Field(default=4, ge=1, le=100)
    ai_vision_max_concurrency: int = Field(default=2, ge=1, le=100)
    ai_slot_wait_seconds: float = Field(default=1, ge=0, le=30)
    ai_vision_max_waiters: int = Field(default=8, ge=0, le=1000)
    ai_busy_retry_after_seconds: int = Field(default=10, ge=1, le=3600)
    ai_daily_image_limit: int = Field(default=20, ge=1, le=1000)
    ai_image_max_side: int = Field(default=1024, ge=512, le=4096)
    ai_draft_max_output_tokens: int = Field(default=1600, ge=128, le=8192)
    ai_extraction_max_output_tokens: int = Field(default=800, ge=128, le=8192)
    ai_vision_max_output_tokens: int = Field(default=800, ge=128, le=8192)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    ollama_base_url: str = "http://127.0.0.1:11434"
    gemini_api_key: str = ""
    gemini_embedding_timeout_seconds: float = 10

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
