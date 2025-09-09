#!/bin/bash

echo "🚀 Iniciando pull dos modelos Ollama..."

# Baixa o modelo principal
echo "📥 Baixando modelo: llama3:8b"
docker compose run --rm ollama ollama pull llama3:8b

# Baixa o modelo de moderação
echo "📥 Baixando modelo: llama-guard3:8b"
docker compose run --rm ollama ollama pull llama-guard3:8b

echo "✅ Download dos modelos concluído!"
