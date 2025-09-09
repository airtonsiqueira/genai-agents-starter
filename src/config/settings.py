# src/config/settings.py
from __future__ import annotations
from functools import lru_cache
from typing import Literal, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # raiz do projeto (…/case_faq)

class Settings(BaseSettings):
    # App
    PORT: int = Field(8000, ge=1, le=65535)
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    WARMUP: bool = True
    ENABLE_INPUT_MODERATION: bool = False

    # LLM / Moderação
    LLM_MODEL: str = "llama3:8b"
    MODERATION_MODEL: str = "llama-guard3:8b"
    OLLAMA_HOST: str = "127.0.0.1:11434"

    # Busca
    SEARCH_PROVIDER: Literal["tavily", "duckduckgo"] = "duckduckgo"
    TAVILY_API_KEY: Optional[str] = None
    MAX_SEARCH_RESULTS: int = Field(10, ge=1, le=10)
    SEARCH_TIMEOUT: int = Field(10, ge=1, le=60)

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),  # <— absoluto
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    @field_validator("SEARCH_PROVIDER", mode="before")
    @classmethod
    def _normalize_provider(cls, v: str):
        return (v or "").strip().lower()

    @field_validator("TAVILY_API_KEY", mode="before")
    @classmethod
    def _strip_key(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("TAVILY_API_KEY")
    @classmethod
    def _tavily_required_if_selected(cls, v, info):
        if info.data.get("SEARCH_PROVIDER", "duckduckgo") == "tavily" and not v:
            raise ValueError("TAVILY_API_KEY é obrigatório quando SEARCH_PROVIDER=tavily")
        return v

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

def reload_settings() -> None:
    """Use em desenvolvimento se trocar o .env e quiser recarregar sem reiniciar o processo."""
    get_settings.cache_clear()
