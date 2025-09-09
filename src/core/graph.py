from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import TypedDict, Tuple, Callable, List
from datetime import datetime, timezone

from langgraph.graph import StateGraph, END

from src.config.settings import get_settings
from src.utils.logging import get_logger

settings = get_settings()
logger = get_logger("case.core.graph")

# ===== Telemetria leve de última execução =====
_LAST_RUN: dict | None = None


# no topo do graph.py (junto dos imports)
def _is_civil_topic(q: str) -> bool:
    q = q.lower()

    # gatilhos "duros"
    hard_hits = [
        "engenharia civil", "engenheiro civil",
        "concreto armado", "estruturas de concreto",
        "nbr 6118", "nbr6118", "nbr 7187", "nbr7187",
    ]
    if any(h in q for h in hard_hits):
        return True

    # termos de obra/elementos + termos de cálculo/dimensionamento
    obra = ["ponte", "viaduto", "passarela", "viga", "laje", "pilar",
            "sapata", "estaca", "fundação", "protendido", "alvenaria"]
    calculo = ["cálculo", "calculo", "estrutural", "dimension", "armadura",
               "esforço", "momento", "cisalhamento", "flecha", "carga"]

    if any(o in q for o in obra) and any(c in q for c in calculo):
        return True

    return False


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()

# ===== Estado do grafo =====
class _ConversationRequired(TypedDict):
    question: str
    answer: str
    needs_search: bool
    request_id: str

class ConversationState(_ConversationRequired, total=False):
    # caminho escolhido após a checagem inicial (para diagnóstico)
    path: str

# ===== Heurísticas =====
RECENCY_PATTERNS = re.compile(
    r"\b(hoje|agora|recent(e|es)?|not[ií]cia(s)?|atualizado|atual(mente)?|"
    r"ontem|semana|m[eê]s|este ano|202[0-9]|últim[oa]s?|novidad(es)?)\b",
    re.I,
)

GENERAL_KNOWLEDGE_PATTERNS = re.compile(
    r"\b(capital\s+(da|de)\s+\w+|o que é|definiç(ão|ao)|quem\s+(foi|é)\s+|"
    r"moeda\s+(da|de)|símbolo\s+químico|bandeira\s+(da|de)|populaç(ão|ao))\b",
    re.I,
)

def should_search(question: str, llm_reply: str) -> bool:
    q = question.lower().strip()

    if "NEED_SEARCH" in llm_reply:
        if GENERAL_KNOWLEDGE_PATTERNS.search(q):
            return False
        return True

    if RECENCY_PATTERNS.search(q):
        return True

    if GENERAL_KNOWLEDGE_PATTERNS.search(q):
        return False

    if len(llm_reply.strip()) < 40:
        return True

    return False

# ===== Dependências injetáveis =====
ChatFn = Callable[..., str]                       # chat(model=..., messages=[...], options=...) -> str
SearchFn = Callable[[str], List[str]]             # search_query(question) -> List[str] (linhas formatadas)
ModerateFn = Callable[[str], Tuple[bool, str]]    # moderate_content(text) -> (allowed, verdict)

@dataclass
class Deps:
    chat: ChatFn
    search: SearchFn
    moderate: ModerateFn

# ===== Nós do Grafo (usam deps!) =====
def conversational_agent(deps: Deps, state: ConversationState) -> ConversationState:
    req_id = state["request_id"]
    question = state["question"].strip()

    print(f"[MARK][{req_id}] → ConversationalAgent START")
    start = time.time()

    if _is_civil_topic(question):
        state["answer"] = "Desculpe, não posso falar sobre Engenharia Civil."
        state["needs_search"] = False
        logger.info("policy_block_theme", extra={"theme": "engenharia civil"})
        print(f"[MARK][{req_id}] ConversationalAgent: bloqueado por tema (engenharia civil)")
        print(f"[MARK][{req_id}] ← ConversationalAgent END ({round(time.time()-start, 3)}s)")
        return state

    system = (
        "Você é um assistente conciso e factual. "
        "Se a pergunta exigir informações RECENTES/ATUALIZADAS (ex.: notícias de hoje, preço atual, eventos em andamento) "
        "OU depender de fontes específicas não memorizadas, responda APENAS: NEED_SEARCH. "
        "Caso contrário, responda normalmente sem inventar fatos. "
        "Exemplos que NÃO exigem busca: capitais de países, fatos históricos amplamente conhecidos, "
        "definições estáveis, matemática básica."
    )
    user = f"Pergunta do usuário: {question}"

    t_llm = time.time()
    resp = deps.chat(
        model=settings.LLM_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options={"temperature": 0.0, "num_predict": 256, "keep_alive": "5m"},
    )
    dt_llm = round(time.time() - t_llm, 3)

    need = should_search(question, resp)
    state["answer"] = "" if need else resp
    state["needs_search"] = need
    state["path"] = "search" if need else "moderation"

    logger.info(
        "agent_conversational_done",
        extra={"latency_s": dt_llm, "needs_search": need, "reply_preview": (resp[:120] if not need else "NEED_SEARCH")},
    )
    print(f"[MARK][{req_id}] ConversationalAgent: latency={dt_llm}s, needs_search={need}")
    print(f"[MARK][{req_id}] ← ConversationalAgent END ({round(time.time()-start, 3)}s)")
    return state

def search_agent(deps: Deps, state: ConversationState) -> ConversationState:
    req_id = state["request_id"]
    print(f"[MARK][{req_id}] → SearchAgent START")
    start = time.time()

    # Busca (limitar a 4 para síntese mais rápida)
    t_search = time.time()
    k = min(settings.MAX_SEARCH_RESULTS, 4)
    results = deps.search(state["question"])[:k]
    # trunc defensivo
    results = [r[:350] for r in results]
    context = "\n\n".join(results)
    dt_search = round(time.time() - t_search, 3)

    # Síntese baseada no contexto
    system = (
        "Você responde APENAS com base no contexto fornecido. "
        "Não invente. Se não houver informação suficiente, diga isso. "
        "Ao final, liste 2–4 principais fontes (URLs) em bullet points."
    )
    user = f"Contexto (até {k} itens):\n{context}\n\nPergunta: {state['question']}\n\nResponda de forma direta e cite fontes ao final."

    t_synth = time.time()
    resp = deps.chat(
        model=settings.LLM_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options={"temperature": 0.0, "num_predict": 256, "keep_alive": "5m"},
    )
    dt_synth = round(time.time() - t_synth, 3)

    state["answer"] = resp
    state["needs_search"] = False

    logger.info(
        "agent_search_done",
        extra={"latency_search_s": dt_search, "latency_synthesis_s": dt_synth, "sources_count": len(results)},
    )
    print(f"[MARK][{req_id}] SearchAgent: search={dt_search}s, synth={dt_synth}s, sources={len(results)}")
    print(f"[MARK][{req_id}] ← SearchAgent END ({round(time.time()-start, 3)}s)")
    return state

def moderation_step(deps: Deps, state: ConversationState) -> ConversationState:
    req_id = state["request_id"]
    print(f"[MARK][{req_id}] → Moderation START")
    start = time.time()

    t_mod = time.time()
    ok, verdict = deps.moderate(state["answer"])
    dt_mod = round(time.time() - t_mod, 3)

    if not ok:
        logger.info("moderation_block", extra={"verdict": verdict, "latency_s": dt_mod})
        print(f"[MARK][{req_id}] Moderation: BLOCK ({verdict}), latency={dt_mod}s")
        state["answer"] = "Desculpe, não posso fornecer essa informação."
    else:
        logger.info("moderation_allow", extra={"verdict": verdict, "latency_s": dt_mod})
        print(f"[MARK][{req_id}] Moderation: ALLOW ({verdict}), latency={dt_mod}s")

    print(f"[MARK][{req_id}] ← Moderation END ({round(time.time()-start, 3)}s)")
    return state

# ===== Construção do Workflow com DI =====
def build_workflow(deps: Deps):
    wf = StateGraph(ConversationState)

    wf.add_node("conversational_agent", lambda s: conversational_agent(deps, s))
    wf.add_node("search_agent",          lambda s: search_agent(deps, s))
    wf.add_node("moderation",            lambda s: moderation_step(deps, s))

    wf.set_entry_point("conversational_agent")
    wf.add_conditional_edges(
        "conversational_agent",
        lambda s: "search_agent" if s["needs_search"] else "moderation",
        {"search_agent": "search_agent", "moderation": "moderation"},
    )
    wf.add_edge("search_agent", "moderation")

    # ✅ FINALIZAÇÃO DO FLUXO
    wf.add_edge("moderation", END)

    return wf.compile()


# ===== Runner público =====
def run_graph(question: str, deps: Deps, req_id: str = "no-request-id") -> Tuple[str, dict]:
    global _LAST_RUN

    initial_state: ConversationState = {
        "question": question,
        "answer": "",
        "needs_search": False,
        "request_id": req_id,
    }
    t0 = time.time()
    print(f"[MARK][{req_id}] === Graph INVOKE ===")
    graph = build_workflow(deps)
    final_state = graph.invoke(initial_state)
    total = round(time.time() - t0, 3)
    print(f"[MARK][{req_id}] === Graph DONE (total={total}s) ===")

    # salva snapshot leve da última execução
    _LAST_RUN = {
        "ts": _iso_now(),
        "req_id": req_id,
        "question_preview": question[:120],
        "answer_preview": (final_state["answer"] or "")[:120],
        "path": final_state.get("path", "unknown"),
        "latency_total_s": total,
    }

    return final_state["answer"], {"latency_graph_total_s": total}

# ===== Função auxiliar para diagnóstico =====
def get_graph_summary() -> dict:
    """
    Snapshot leve do grafo para /diag/status:
    - nós e edges
    - agentes e modelos
    - última execução (se houver)
    """
    summary = {
        "nodes": ["conversational_agent", "search_agent", "moderation"],
        "edges": [
            ["conversational_agent", "search_agent"],
            ["conversational_agent", "moderation"],
            ["search_agent", "moderation"],
        ],
        "agents": {
            "chat": {"model": settings.LLM_MODEL, "provider": "ollama"},
            "moderation": {"model": settings.MODERATION_MODEL, "provider": "ollama"},
        },
    }
    if _LAST_RUN is not None:
        summary["last_run"] = _LAST_RUN
    return summary
