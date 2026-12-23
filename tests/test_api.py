"""Testes do cliente da API com respostas simuladas (sem rede)."""

from unittest.mock import MagicMock

import pytest
import requests

from src import api
from src.api import buscar_alertas, converter_registros

# Recorte de uma resposta real do alertcity (Nova Iguaçu, SE 02/2024), campos usados.
REGISTRO = {
    "data_iniSE": 1704585600000,
    "SE": 202402,
    "casos_est": 282.0,
    "casos": 282,
    "p_inc100k": 34.4266,
    "nivel": 4,
    "versao_modelo": "2025-01-14",
    "Rt": 3.09472,
    "pop": "819134",
    "tempmed": "27.1612285714286",
}


def resposta(status: int, dados=None) -> MagicMock:
    r = MagicMock(status_code=status)
    r.json.return_value = dados
    if status >= 400:
        r.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status}", response=r)
    return r


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(api.time, "sleep", lambda s: None)


def test_converte_campos_e_tipos():
    linha = converter_registros([REGISTRO], 3303500, "dengue")[0]
    assert linha["se"] == 202402 and linha["ano"] == 2024 and linha["semana"] == 2
    assert linha["data_inicio"] == "2024-01-07"  # data_iniSE vem em milissegundos
    assert linha["populacao"] == 819134  # vem como texto na API
    assert linha["temp_media"] == pytest.approx(27.1612, abs=1e-3)
    assert linha["nivel"] == 4 and linha["casos"] == 282


def test_campos_vazios_viram_none_e_casos_nulos_viram_zero():
    registro = {**REGISTRO, "casos": None, "Rt": None, "tempmed": None}
    linha = converter_registros([registro], 3303500, "dengue")[0]
    assert linha["casos"] == 0
    assert linha["rt"] is None and linha["temp_media"] is None


def test_envia_parametros_da_semana():
    sessao = MagicMock()
    sessao.get.return_value = resposta(200, [REGISTRO])
    buscar_alertas(3303500, "chikungunya", 2026, 42, 2026, sessao=sessao)
    params = sessao.get.call_args.kwargs["params"]
    assert params == {
        "geocode": 3303500, "disease": "chikungunya", "format": "json",
        "ew_start": 42, "ew_end": 53, "ey_start": 2026, "ey_end": 2026,
    }


def test_tenta_de_novo_em_erro_temporario():
    sessao = MagicMock()
    sessao.get.side_effect = [
        requests.ConnectionError("caiu"),
        resposta(503),
        resposta(200, [REGISTRO]),
    ]
    assert buscar_alertas(3303500, "dengue", 2024, 1, 2024, sessao=sessao) == [REGISTRO]
    assert sessao.get.call_count == 3


def test_desiste_depois_das_tentativas():
    sessao = MagicMock()
    sessao.get.return_value = resposta(500)
    with pytest.raises(requests.HTTPError):
        buscar_alertas(3303500, "dengue", 2024, 1, 2024, tentativas=3, sessao=sessao)
    assert sessao.get.call_count == 3


def test_erro_400_nao_tenta_de_novo():
    sessao = MagicMock()
    sessao.get.return_value = resposta(400)
    with pytest.raises(requests.HTTPError):
        buscar_alertas(3303500, "dengue", 2024, 1, 2024, sessao=sessao)
    assert sessao.get.call_count == 1
