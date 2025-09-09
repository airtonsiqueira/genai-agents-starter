# run.py (na raiz do projeto)
from src.api.flask_app import app  # só importa e reusa a app configurada

if __name__ == "__main__":
    # flask_app já inicia warmup e usa settings
    from src.config.settings import get_settings
    s = get_settings()
    app.run(host="0.0.0.0", port=s.PORT)
