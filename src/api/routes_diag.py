from flask import Blueprint
from src.utils.response import ok, fail
from src.utils.timing import with_timing
from src.core.clients import get_ollama_client, get_tavily_client, get_ddg_client
from src.core.graph import get_graph_summary  # você implementa (abaixo)

bp = Blueprint("diag", __name__, url_prefix="/diag")

@bp.get("/status")
@with_timing()
def status():
    # Checagens leves e rápidas
    checks = {}

    # Ollama
    try:
        oc = get_ollama_client()
        models = oc.list_models()  # ou health ping leve
        checks["ollama"] = {"ok": True, "models": [m["name"] for m in models][:5]}
    except Exception as e:
        checks["ollama"] = {"ok": False, "error": type(e).__name__}

    # Tavily
    try:
        tv = get_tavily_client()
        tv.ping()  # implemente um ping simples no wrapper
        checks["tavily"] = {"ok": True}
    except Exception as e:
        checks["tavily"] = {"ok": False, "error": type(e).__name__}

    # DuckDuckGo
    try:
        ddg = get_ddg_client()
        ddg.ping()
        checks["duckduckgo"] = {"ok": True}
    except Exception as e:
        checks["duckduckgo"] = {"ok": False, "error": type(e).__name__}

    # LangGraph summary
    try:
        graph_info = get_graph_summary()
        checks["graph"] = {"ok": True, **graph_info}
    except Exception as e:
        checks["graph"] = {"ok": False, "error": type(e).__name__}

    # Sintetiza status geral
    overall_ok = all(v.get("ok") for v in checks.values())
    return ok(
        data={"services": checks},
        message="all good" if overall_ok else "degraded"
    )
