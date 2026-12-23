"""Cliente da API do InfoDengue (endpoint alertcity) com novas tentativas."""

import logging
import time
from datetime import datetime, timezone

import requests

from src.config import URL_API

log = logging.getLogger(__name__)

CABECALHOS = {"User-Agent": "Mozilla/5.0 (monitor-dengue-baixada)"}


def buscar_alertas(
    geocode: int,
    doenca: str,
    ano_inicio: int,
    semana_inicio: int,
    ano_fim: int,
    semana_fim: int = 53,
    tentativas: int = 4,
    espera: float = 2.0,
    sessao: requests.Session | None = None,
) -> list[dict]:
    """Baixa as semanas epidemiológicas de um município e devolve a lista crua (JSON).

    Tenta de novo em erro de rede e em HTTP 429/5xx, com espera crescente (2s, 4s, 8s).
    Outros erros HTTP (ex.: 400, parâmetro errado) sobem na hora.
    """
    sessao = sessao or requests.Session()
    parametros = {
        "geocode": geocode,
        "disease": doenca,
        "format": "json",
        "ew_start": semana_inicio,
        "ew_end": semana_fim,
        "ey_start": ano_inicio,
        "ey_end": ano_fim,
    }
    for tentativa in range(1, tentativas + 1):
        try:
            resposta = sessao.get(URL_API, params=parametros, headers=CABECALHOS, timeout=60)
            if resposta.status_code == 429 or resposta.status_code >= 500:
                raise requests.HTTPError(f"HTTP {resposta.status_code}", response=resposta)
            resposta.raise_for_status()
            return resposta.json()
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as erro:
            temporario = not isinstance(erro, requests.HTTPError) or (
                erro.response is not None
                and (erro.response.status_code == 429 or erro.response.status_code >= 500)
            )
            if not temporario or tentativa == tentativas:
                raise
            pausa = espera * 2 ** (tentativa - 1)
            log.warning("%s %s: %s, nova tentativa em %.0fs", geocode, doenca, erro, pausa)
            time.sleep(pausa)
    raise RuntimeError("inalcançável")


def _numero(valor) -> float | None:
    """A API mistura número e texto ("819134"); None continua None."""
    if valor is None or valor == "":
        return None
    return float(valor)


def converter_registros(dados: list[dict], geocode: int, doenca: str) -> list[dict]:
    """Seleciona e tipa os campos usados no projeto, uma linha por semana epidemiológica."""
    linhas = []
    for item in dados:
        se = int(item["SE"])  # formato AAAASS, ex.: 202402
        inicio = datetime.fromtimestamp(item["data_iniSE"] / 1000, tz=timezone.utc)
        linhas.append(
            {
                "geocode": geocode,
                "doenca": doenca,
                "se": se,
                "ano": se // 100,
                "semana": se % 100,
                "data_inicio": inicio.strftime("%Y-%m-%d"),
                "casos": int(item["casos"] or 0),
                "casos_est": _numero(item.get("casos_est")),
                "incidencia_100k": _numero(item.get("p_inc100k")),
                "nivel": int(item["nivel"]),
                "rt": _numero(item.get("Rt")),
                "populacao": int(_numero(item["pop"])),
                "temp_media": _numero(item.get("tempmed")),
                "versao_modelo": item.get("versao_modelo"),
            }
        )
    return linhas
