import pytest
@pytest.fixture(autouse=True)
def _mock_ollama(monkeypatch):
    def _fake_chat(*args, **kwargs):
        return {"message": {"content": "ALLOW"}}
    try:
        import ollama
        monkeypatch.setattr(ollama, "chat", _fake_chat, raising=True)
    except Exception:
        pass
    yield
