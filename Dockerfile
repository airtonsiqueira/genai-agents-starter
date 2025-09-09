# ===== Stage 1: build =====
FROM python:3.11-slim AS builder

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# deps nativos mínimos (se precisar lxml/uvloop, adicione aqui)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl && \
    rm -rf /var/lib/apt/lists/*

# copie apenas o necessário para resolver deps
COPY requirements.txt ./
RUN pip install --prefix=/install -r requirements.txt

# ===== Stage 2: runtime =====
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# usuário não-root
RUN useradd -m appuser
USER appuser

# copie libs do builder
COPY --from=builder /install /usr/local
# copie o projeto
COPY --chown=appuser:appuser . .

# porta (ajuste se diferente)
EXPOSE 8000

# variáveis com defaults seguros
ENV PORT=8000 \
    LOG_LEVEL=INFO \
    WARMUP=true

# start — use o seu run.py
CMD ["python", "run.py"]
