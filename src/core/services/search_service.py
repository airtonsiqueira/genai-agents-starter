from __future__ import annotations

from typing import List
from pydantic import BaseModel, Field

from src.config.settings import get_settings
from src.utils.logging import get_logger
from src.infra.tavily_client import build_tavily_client
from src.infra.duckduckgo_client import ddg_client

settings = get_settings()
logger = get_logger("case.core.services.search")

# ====== Modelos ======
class SearchResult(BaseModel):
    title: str = Field(default="Sem título")
    url: str = Field(default="")
    snippet: str = Field(default="")

class SearchResults(BaseModel):
    provider: str
    items: List[SearchResult] = Field(default_factory=list)

# ====== Helpers ======
def lines_from_results(res: SearchResults, max_results: int) -> List[str]:
    lines: List[str] = []
    for it in res.items[:max_results]:
        snippet = (it.snippet or "").strip()
        if len(snippet) > 450:
            snippet = snippet[:450] + "…"
        if snippet:
            lines.append(f"{it.title}\n{it.url}\n{snippet}")
        else:
            lines.append(f"{it.title}\n{it.url}")
    return lines[:max_results]

# ====== Implementações (via infra) ======
def _tavily_search(query: str, max_results: int) -> SearchResults:
    client = build_tavily_client()  # usa Authorization: Bearer <key>
    items = client.search(query=query, max_results=max_results, timeout=settings.SEARCH_TIMEOUT)
    return SearchResults(
        provider="tavily",
        items=[SearchResult(title=i.title, url=i.url, snippet=i.content) for i in items],
    )

def _duckduckgo_search(query: str, max_results: int, timeout: int) -> SearchResults:
    items = ddg_client.search(query=query, max_results=max_results)
    return SearchResults(
        provider="duckduckgo",
        items=[SearchResult(title=i.title, url=i.url, snippet=i.content) for i in items],
    )

# ====== API pública compatível (List[str]) ======
def search_query(query: str) -> List[str]:
    """
    Mantém assinatura para o graph: retorna List[str] (linhas formatadas).
    Usa Tavily (se configurado) com fallback DDG.
    """
    provider = settings.SEARCH_PROVIDER.lower().strip()
    max_results = settings.MAX_SEARCH_RESULTS
    timeout = settings.SEARCH_TIMEOUT

    logger.info(f"search_start provider={provider} max_results={max_results}")

    try:
        if provider == "tavily":
            try:
                res = _tavily_search(query, max_results)
                logger.info(f"search_ok provider={res.provider} count={len(res.items)}")
                return lines_from_results(res, max_results)
            except Exception as e:
                logger.warning(f"search_tavily_failed_fallback_ddg err={e.__class__.__name__}: {e}")
                res = _duckduckgo_search(query, max_results, timeout)
                logger.info(f"search_ok provider={res.provider} count={len(res.items)}")
                return lines_from_results(res, max_results)
        else:
            res = _duckduckgo_search(query, max_results, timeout)
            logger.info(f"search_ok provider={res.provider} count={len(res.items)}")
            return lines_from_results(res, max_results)

    except Exception as e:
        logger.error(f"search_error err={e.__class__.__name__}: {e}")
        return []

# ====== Versão tipada (opcional) ======
def search_query_typed(query: str) -> SearchResults:
    provider = settings.SEARCH_PROVIDER.lower().strip()
    if provider == "tavily":
        try:
            return _tavily_search(query, settings.MAX_SEARCH_RESULTS)
        except Exception:
            return _duckduckgo_search(query, settings.MAX_SEARCH_RESULTS, settings.SEARCH_TIMEOUT)
    return _duckduckgo_search(query, settings.MAX_SEARCH_RESULTS, settings.SEARCH_TIMEOUT)
