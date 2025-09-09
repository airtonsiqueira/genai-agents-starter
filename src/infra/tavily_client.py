# src/infra/tavily_client.py
from __future__ import annotations

import httpx
from dataclasses import dataclass
from typing import List
from src.config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("case.infra.tavily")
settings = get_settings()

@dataclass
class TavilyItem:
    title: str
    url: str
    content: str

class TavilyClientHTTP:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.tavily.com"):
        key = api_key or settings.TAVILY_API_KEY
        self.api_key = key.strip() if key else None
        self.base_url = base_url
        if not self.api_key:
            raise RuntimeError("TAVILY_API_KEY ausente")


    def search(self, query: str, max_results: int = 10, timeout: int | None = None) -> List[TavilyItem]:
        url = f"{self.base_url}/search"
        headers = {"Authorization": f"Bearer {self.api_key}"}  # <- este funciona
        payload = {"query": query, "max_results": max_results}
        to = timeout or settings.SEARCH_TIMEOUT

        r = httpx.post(url, headers=headers, json=payload, timeout=to)
        if r.status_code == 401:
            logger.warning("tavily_unauthorized")
            raise RuntimeError("Tavily 401: unauthorized (verifique a API key)")

        r.raise_for_status()
        data = r.json()
        items: List[TavilyItem] = []
        for it in (data.get("results") or [])[:max_results]:
            items.append(TavilyItem(
                title=it.get("title") or "Sem título",
                url=it.get("url") or "",
                content=(it.get("content") or "").strip(),
            ))
        return items




# instancia opcional — será usada pelo service
def build_tavily_client() -> TavilyClientHTTP:
    return TavilyClientHTTP()
