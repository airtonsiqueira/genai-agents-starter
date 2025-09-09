import json
from datetime import datetime

ARQUIVO_DADOS = "juros.json"
VALOR_INICIAL = 6800
TAXA_JUROS = 0.01  # 1% ao dia

def carregar_dados():
    try:
        with open(ARQUIVO_DADOS, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"valor": VALOR_INICIAL, "data": datetime.today().strftime("%Y-%m-%d")}

def salvar_dados(dados):
    with open(ARQUIVO_DADOS, "w") as f:
        json.dump(dados, f)

def calcular_juros(valor, dias, taxa):
    return valor * ((1 + taxa) ** dias)

def main():
    dados = carregar_dados()
    valor_atual = dados["valor"]
    data_ultima = datetime.strptime(dados["data"], "%Y-%m-%d")
    hoje = datetime.today()

    dias_passados = (hoje - data_ultima).days

    if dias_passados > 0:
        valor_atual = calcular_juros(valor_atual, dias_passados, TAXA_JUROS)
        dados["valor"] = valor_atual
        dados["data"] = hoje.strftime("%Y-%m-%d")
        salvar_dados(dados)
        print(f"✅ Valor atualizado com {dias_passados} dias de juros.")
    else:
        print("📅 Nenhum dia se passou desde a última atualização.")

    print(f"💰 Valor atual: R$ {valor_atual:,.2f}")

if __name__ == "_main_":
    main()