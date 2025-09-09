from flask import Blueprint
from src.utils.response import ok, fail
from src.utils.timing import with_timing
from src.core.clients import get_ollama_client, get_tavily_client

bp = Blueprint("health", __name__, url_prefix="/health")

@bp.get("")
@with_timing()
def health():
    basic = {"app": "up"}
    return ok(data=basic)

@bp.get("/ready")
@with_timing()
def ready():
    checks = {}
    # Ollama model warm
    try:
        oc = get_ollama_client(timeout=1.5)
        # chamada leve que força lazy-load sem gerar custo alto
        oc.warmup(models=["llama3:8b", "llama-guard3:8b"])
        checks["ollama"] = {"ok": True}
    except Exception as e:
        checks["ollama"] = {"ok": False, "error": type(e).__name__}

    # Tavily reachability
    try:
        tv = get_tavily_client(timeout=1.5)
        tv.ping()
        checks["tavily"] = {"ok": True}
    except Exception as e:
        checks["tavily"] = {"ok": False, "error": type(e).__name__}

    ready = all(v.get("ok") for v in checks.values())
    return ok(data=checks, message="ready" if ready else "not ready", status=200 if ready else 503)
