# src/utils/response.py
from typing import Any, Optional, Dict

def ok(data: Any = None, message: str = "ok", meta: Optional[Dict] = None, status: int = 200):
    payload = {
        "status": "ok",
        "message": message,
        "data": data if data is not None else {},
    }
    if meta:
        payload["meta"] = meta
    # >>> retorne dict, não jsonify
    return payload, status

def fail(message: str = "error", code: str = "ERR_GENERIC", details: Optional[Any] = None, status: int = 400, meta: Optional[Dict] = None):
    payload = {
        "status": "error",
        "message": message,
        "code": code,
    }
    if details is not None:
        payload["details"] = details
    if meta:
        payload["meta"] = meta
    # >>> retorne dict, não jsonify
    return payload, status
