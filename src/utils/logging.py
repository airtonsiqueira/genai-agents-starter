# src/utils/logging.py
from __future__ import annotations

import logging
import sys
from typing import Optional
from contextvars import ContextVar

# Contexto por requisição (request_id propagado nos logs)
_request_id_ctx: ContextVar[Optional[str]] = ContextVar("request_id", default=None)

def set_request_id(rid: Optional[str]) -> None:
    _request_id_ctx.set(rid)

class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_ctx.get() or "-"
        return True

def setup_logging(level: str = "INFO") -> logging.Logger:
    """
    Configura logging em formato de TEXTO legível no console.
    Ex.: [2025-08-11 11:19:25] [INFO] [case.core.graph] mensagem (req=UUID)
    """
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.propagate = False

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s (req=%(request_id)s)",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

    root.addHandler(handler)
    return root

def get_logger(name: str = "case") -> logging.Logger:
    return logging.getLogger(name)
