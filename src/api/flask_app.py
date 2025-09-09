from dotenv import load_dotenv
load_dotenv(override=True)

import os
import time
import uuid
import threading
from flask import Flask, request

from src.config.settings import get_settings
from src.core.graph import run_graph, Deps, get_graph_summary
from src.utils.logging import setup_logging, set_request_id

# === novos imports para DI ===
from src.infra.ollama_client import ollama_client
from src.core.services.search_service import search_query
from src.core.services.moderation_service import moderate_content

# === imports da Etapa 5 (1 e 2) ===
from src.utils.response import ok, fail
from src.utils.timing import with_timing



# --- setup
settings = get_settings()
os.environ.setdefault("OLLAMA_HOST", settings.OLLAMA_HOST)

logger = setup_logging(level=settings.LOG_LEVEL)
app = Flask(__name__)

# ===== montar deps injetáveis =====
deps = Deps(
    chat=ollama_client.chat,
    search=search_query,
    moderate=moderate_content,
)

# ===== Warmup dos modelos via ollama_client =====
def warmup_models():
    if not settings.WARMUP:
        logger.info("warmup_skip")
        print("[MARK] Warmup desativado por configuração.")
        return

    t0 = time.time()
    logger.info("warmup_start")
    print("[MARK] Warmup iniciado… carregando modelos no Ollama.")
    try:
        t1 = time.time()
        _ = ollama_client.chat(
            model=settings.LLM_MODEL,
            messages=[{"role": "user", "content": "ok"}],
            options={"num_predict": 2, "temperature": 0, "keep_alive": "5m"}
        )
        logger.info("warmup_model_ready", extra={"model": settings.LLM_MODEL, "latency_s": round(time.time()-t1, 3)})
        print(f"[MARK] Modelo conversacional pronto: {settings.LLM_MODEL}")

        t2 = time.time()
        _ = ollama_client.chat(
            model=settings.MODERATION_MODEL,
            messages=[{"role": "user", "content": "ok"}],
            options={"num_predict": 2, "temperature": 0, "keep_alive": "5m"}
        )
        logger.info("warmup_model_ready", extra={"model": settings.MODERATION_MODEL, "latency_s": round(time.time()-t2, 3)})
        print(f"[MARK] Modelo de moderação pronto: {settings.MODERATION_MODEL}")

        logger.info("warmup_done", extra={"latency_total_s": round(time.time()-t0, 3)})
        print("[MARK] Warmup concluído.")
    except Exception as e:
        logger.exception("warmup_failed")
        print(f"[MARK][ERRO] Warmup falhou: {e}")

threading.Thread(target=warmup_models, daemon=True).start()

# ===== Endpoints =====

@app.get("/health")
@with_timing()
def health():
    return ok(data={"status": "ok"}, message="alive")

# ===== Endpoint de diagnóstico do provider (opcional, mas útil) =====
@app.get("/diag/search")
@with_timing()
def diag_search():
    try:
        sample_list = deps.search("teste integração busca")[:1]
        sample = sample_list[0] if sample_list else None
        return ok(
            data={"provider": settings.SEARCH_PROVIDER, "sample": sample},
            message="search diag ok"
        )
    except Exception as e:
        return fail(
            message="search diag error",
            code="ERR_SEARCH_PROVIDER",
            details={"error": str(e)},
            status=500
        )

@app.get("/diag/status")
@with_timing()
def diag_status():
    checks = {}

    # --- Ollama: ping leve nos 2 modelos (barato: num_predict=1)
    try:
        _ = ollama_client.chat(
            model=settings.LLM_MODEL,
            messages=[{"role": "user", "content": "ok"}],
            options={"num_predict": 1, "temperature": 0, "keep_alive": "5m"}
        )
        checks["ollama_chat_model"] = {"ok": True, "model": settings.LLM_MODEL}
    except Exception as e:
        checks["ollama_chat_model"] = {"ok": False, "model": settings.LLM_MODEL, "error": str(e)}

    try:
        _ = ollama_client.chat(
            model=settings.MODERATION_MODEL,
            messages=[{"role": "user", "content": "ok"}],
            options={"num_predict": 1, "temperature": 0, "keep_alive": "5m"}
        )
        checks["ollama_moderation_model"] = {"ok": True, "model": settings.MODERATION_MODEL}
    except Exception as e:
        checks["ollama_moderation_model"] = {"ok": False, "model": settings.MODERATION_MODEL, "error": str(e)}

    # --- Graph summary (topologia + last_run)
    try:
        checks["graph"] = {"ok": True, **get_graph_summary()}
    except Exception as e:
        checks["graph"] = {"ok": False, "error": str(e)}

    overall_ok = all(v.get("ok") for v in checks.values())
    return ok(
        data={"services": checks},
        message="all good" if overall_ok else "degraded"
    )



@app.post("/ask")
@with_timing()
def ask():
    req_id = str(uuid.uuid4())
    set_request_id(req_id)
    t0 = time.time()
    try:
        data = request.get_json(silent=True) or {}
        question = (data.get("question") or "").strip()

        logger.info("request_received", extra={"question": question})
        print(f"[MARK][{req_id}] Recebido /ask → {question!r}")

        if not question:
            logger.warning("request_invalid")
            print(f"[MARK][{req_id}] Requisição inválida (pergunta vazia).")
            return fail("Pergunta vazia.", code="ERR_BAD_REQUEST", status=400)

        answer, metrics = run_graph(question, deps=deps, req_id=req_id)

        total = round(time.time() - t0, 3)
        logger.info("response_ready", extra={**metrics, "latency_total_s": total})
        print(f"[MARK][{req_id}] Resposta pronta (total={total}s). Preview: {answer[:120]!r}")

        return ok(data={"answer": answer}, message="answer")

    except Exception as e:
        logger.exception("request_error")
        print(f"[MARK][{req_id}][ERRO] Falha no /ask: {e}")
        return fail(
            message="internal error",
            code="ERR_INTERNAL",
            details={"error": str(e)},
            status=500
        )
    finally:
        set_request_id(None)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=settings.PORT)
