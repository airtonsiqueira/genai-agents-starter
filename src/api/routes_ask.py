# src/api/routes_ask.py
from flask import Blueprint, request
from src.utils.response import ok
from src.utils.timing import with_timing
from src.utils.errors import ApiError
from src.core.graph import run_graph  # sua função atual

bp = Blueprint("ask", __name__, url_prefix="/ask")

@bp.post("")
@with_timing()
def ask():
    js = request.get_json(silent=True) or {}
    q = js.get("q")
    if not q or not isinstance(q, str):
        raise ApiError("missing body field 'q' (string)", code="ERR_BAD_REQUEST", status=400)

    result = run_graph(q)  # retorna dict com answer, citations, steps, etc.
    return ok(data=result, message="answer")
