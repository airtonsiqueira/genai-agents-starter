# src/infra/duckduckgo_client.py
from __future__ import annotations

from typing import List
from dataclasses import dataclass
from ddgs import DDGS
from src.config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("case.infra.ddg")
settings = get_settings()

@dataclass
class DDGItem:
    title: str
    url: str
    content: str

class DuckDuckGoClient:
    def __init__(self, timeout: int | None = None):
        self.timeout = timeout or settings.SEARCH_TIMEOUT

    def search(self, query: str, max_results: int = 10) -> List[DDGItem]:
        results: List[DDGItem] = []
        with DDGS(timeout=self.timeout) as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(
                    DDGItem(
                        title=r.get("title") or "Sem título",
                        url=r.get("href") or "",
                        content=(r.get("body") or "").strip(),
                    )
                )
        return results

ddg_client = DuckDuckGoClient()
