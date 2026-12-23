"""Configurações do projeto: caminhos, API do InfoDengue e municípios monitorados."""

import logging
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_DOCS = RAIZ / "docs"
DIR_REPORTS = RAIZ / "reports"
CAMINHO_BANCO = RAIZ / "data" / "dengue_baixada.db"

# API pública do InfoDengue (Fiocruz/FGV). Documentação: https://info.dengue.mat.br/services/api
URL_API = "https://info.dengue.mat.br/api/alertcity"
DOENCAS = ["dengue", "chikungunya"]
ANO_INICIAL = 2020

# Quantas semanas o pipeline volta para rebaixar a cada execução.
# As últimas semanas ainda recebem notificações atrasadas e mudam de valor.
SEMANAS_REVISAO = 8

# Código IBGE -> nome. Os 13 municípios da Baixada Fluminense (mesma lista do
# ISP-RJ) e a capital, usada como comparação.
BAIXADA = {
    3300456: "Belford Roxo",
    3301702: "Duque de Caxias",
    3301850: "Guapimirim",
    3302007: "Itaguaí",
    3302270: "Japeri",
    3302502: "Magé",
    3302858: "Mesquita",
    3303203: "Nilópolis",
    3303500: "Nova Iguaçu",
    3303609: "Paracambi",
    3304144: "Queimados",
    3305109: "São João de Meriti",
    3305554: "Seropédica",
}
CAPITAL = {3304557: "Rio de Janeiro"}
MUNICIPIOS = {**BAIXADA, **CAPITAL}

# Nível de alerta do InfoDengue: 1 verde, 2 amarelo, 3 laranja, 4 vermelho.
NIVEIS = {1: "Verde", 2: "Amarelo", 3: "Laranja", 4: "Vermelho"}
CORES_NIVEIS = {1: "#2e7d32", 2: "#f9a825", 3: "#ef6c00", 4: "#c62828"}


def configurar_log() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
