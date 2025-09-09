from dataclasses import dataclass

@dataclass
class ApiError(Exception):
    message: str
    code: str = "ERR_GENERIC"
    status: int = 400
    details: dict | None = None
