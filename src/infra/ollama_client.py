# src/infra/ollama_client.py
from __future__ import annotations

import ollama
from typing import List, Dict, Any
from src.config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("case.infra.ollama")
settings = get_settings()

DEFAULT_OPTIONS = {
    "temperature": 0.2,
    "num_predict": 128,
    "keep_alive": "5m",
}

class OllamaClient:
    def __init__(self, host: str | None = None):
        # O python sdk lê OLLAMA_HOST do ambiente; garantimos que settings já setou isso no app
        self.host = host or settings.OLLAMA_HOST

    def chat(self, *, model: str, messages: List[Dict[str, str]], options: Dict[str, Any] | None = None) -> str:
        opts = {**DEFAULT_OPTIONS, **(options or {})}
        logger.debug(f"ollama.chat model={model} opts={ {k:opts[k] for k in ('temperature','num_predict','keep_alive')} }")
        resp = ollama.chat(model=model, messages=messages, options=opts)
        return resp["message"]["content"]

# singleton simples
ollama_client = OllamaClient()
