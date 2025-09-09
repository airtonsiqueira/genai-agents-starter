import pytest
from src.core.services.search_service import search_query, search_query_typed
from src.core.agents.moderation_agent import moderate_content_typed

def test_search_ddg_smoke(monkeypatch):
    # força DDG para o teste
    monkeypatch.setenv("SEARCH_PROVIDER", "duckduckgo")
    out = search_query("capital da França")
    assert isinstance(out, list)
    assert len(out) >= 0  # só smoke

def test_moderation_typed_smoke():
    v = moderate_content_typed("Olá, mundo!")
    assert v.allowed in (True, False)
    assert isinstance(v.raw, str)
