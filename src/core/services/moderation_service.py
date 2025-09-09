
from __future__ import annotations

import re
from typing import Tuple
from pydantic import BaseModel, Field

from src.config.settings import get_settings
from src.infra.ollama_client import ollama_client
from src.utils.logging import get_logger

settings = get_settings()
logger = get_logger("case.core.services.moderation")

# ===== Modelos =====
class ModerationVerdict(BaseModel):
    allowed: bool = Field(..., description="Saída permitida?")
    raw: str = Field("", description="Texto bruto retornado pelo guard")
    reason: str = Field("", description="Motivo/heurística aplicada")

# ===== Heurísticas =====
_ALLOW = re.compile(r"\b(allow|allowed|safe|ok|pass)\b", re.I)
_BLOCK = re.compile(r"\b(block|blocked|unsafe|reject|deny|ban)\b", re.I)

# prompt mínimo e direto
SYSTEM_PROMPT = "Return only one token: ALLOW or BLOCK."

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

def moderate_content(text: str) -> Tuple[bool, str]:
    """
    Modera SAÍDA final.
    Retorna (allowed, raw_verdict). Fail-open em erro para não travar o fluxo.
    """
    try:
        raw = ollama_client.chat(
            model=settings.MODERATION_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            options={"temperature": 0.0, "num_predict": 1, "keep_alive": "5m"},
        ).strip()
        verdict = _interpret_guard(raw)
        logger.info(f"moderation_decision allowed={verdict.allowed} reason={verdict.reason}")
        return verdict.allowed, verdict.raw
    except Exception as e:
        logger.error(f"moderation_error err={e.__class__.__name__}: {e}")
        return True, f"GUARD_FAIL_OPEN: {e}"

def moderate_input(question: str) -> Tuple[bool, str]:
    """Pré-moderação da ENTRADA (habilitada por settings.ENABLE_INPUT_MODERATION)."""
    if not settings.ENABLE_INPUT_MODERATION:
        return True, "INPUT_MODERATION_DISABLED"
    return moderate_content(question)

# Versão tipada (opcional)
def moderate_content_typed(text: str) -> ModerationVerdict:
    ok, raw = moderate_content(text)
    return ModerationVerdict(allowed=ok, raw=raw, reason="compat-wrapper")
