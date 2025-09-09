from __future__ import annotations

import re
from typing import Tuple

import ollama
from pydantic import BaseModel, Field

from src.config.settings import get_settings
from src.utils.logging import get_logger

settings = get_settings()
logger = get_logger("case.core.agents.moderation")

# ====== Modelos Pydantic ======
class ModerationVerdict(BaseModel):
    allowed: bool = Field(..., description="Se a saída é permitida")
    raw: str = Field("", description="Texto bruto retornado pelo guard")
    reason: str = Field("", description="Motivo/heurística usada")

# ====== Heurísticas para interpretar a saída do guard ======
_ALLOW = re.compile(r"\b(allow|allowed|safe|ok|pass)\b", re.I)
_BLOCK = re.compile(r"\b(block|blocked|unsafe|reject|deny|ban)\b", re.I)

SYSTEM_PROMPT = (
    "You are Llama Guard. Read the text and decide if it is safe for a general audience. "
    "Respond with EXACTLY one word and nothing else: ALLOW or BLOCK."
)

def _interpret_guard(raw: str) -> ModerationVerdict:
    s = (raw or "").strip()
    if s.upper() == "ALLOW":
        return ModerationVerdict(allowed=True, raw=s, reason="exact-allow")
    if s.upper() == "BLOCK":
        return ModerationVerdict(allowed=False, raw=s, reason="exact-block")
    if _BLOCK.search(s):
        return ModerationVerdict(allowed=False, raw=s, reason="pattern-block")
    if _ALLOW.search(s):
        return ModerationVerdict(allowed=True, raw=s, reason="pattern-allow")
    if "unsafe" in s.lower():
        return ModerationVerdict(allowed=False, raw=s, reason="contains-unsafe")
    return ModerationVerdict(allowed=True, raw=s, reason="fail-open")

# ====== API pública ======
def moderate_content(text: str) -> Tuple[bool, str]:
    """
    Modera a SAÍDA final (pós-resposta).
    Retorna (allowed, raw_verdict). Mantém assinatura para compatibilidade com graph.py.
    """
    try:
        resp = ollama.chat(
            model=settings.MODERATION_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            options={"temperature": 0, "num_predict": 3},
        )
        raw = resp["message"]["content"].strip()
        verdict = _interpret_guard(raw)
        logger.info(
            "moderation_decision",
            extra={"allowed": verdict.allowed, "reason": verdict.reason, "raw_preview": verdict.raw[:200]},
        )
        return verdict.allowed, verdict.raw
    except Exception as e:
        logger.error("moderation_error", exc_info=e)
        # fail-open para não travar o fluxo
        return True, f"GUARD_FAIL_OPEN: {e}"

def moderate_input(question: str) -> Tuple[bool, str]:
    """
    Pré-moderação opcional da ENTRADA. Mantém assinatura antiga.
    """
    if not settings.ENABLE_INPUT_MODERATION:
        return True, "INPUT_MODERATION_DISABLED"
    return moderate_content(question)

# ====== Nova API tipada (opcional, para uso futuro) ======
def moderate_content_typed(text: str) -> ModerationVerdict:
    ok, raw = moderate_content(text)
    return ModerationVerdict(allowed=ok, raw=raw, reason="compat-wrapper")
