import time
from functools import wraps

def with_timing(meta_key: str = "elapsed_ms"):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            t0 = time.perf_counter()
            try:
                resp = fn(*args, **kwargs)
            finally:
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                # injeta meta no padrão de resposta caso seja (payload, status)
                try:
                    body, status = resp
                except Exception:
                    return resp
                if isinstance(body, dict):
                    body.setdefault("meta", {})[meta_key] = elapsed_ms
                    return body, status
                # se for Flask Response, não mexe
                return resp
        return wrapper
    return decorator
