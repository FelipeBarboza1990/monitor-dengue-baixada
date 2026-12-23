"""Testes da carga incremental e das consultas SQL em um SQLite em memória."""

import pytest

from src.analises import consultar
from src.banco import conectar, inicio_incremental, salvar_municipios, salvar_semanas, ultima_semana


def semana(geocode, se, casos, nivel=1, populacao=100000, doenca="dengue"):
    return {
        "geocode": geocode, "doenca": doenca, "se": se, "ano": se // 100, "semana": se % 100,
        "data_inicio": "2024-01-01", "casos": casos, "casos_est": float(casos),
        "incidencia_100k": casos * 100000 / populacao, "nivel": nivel, "rt": 1.0,
        "populacao": populacao, "temp_media": 25.0, "versao_modelo": "x",
    }


@pytest.fixture
def con():
    con = conectar(":memory:")
    # 1 e 2 na Baixada, 9 é a capital
    salvar_municipios(con, {1: "Cidade A", 2: "Cidade B", 9: "Capital"}, baixada={1, 2})
    linhas = [
        semana(1, 202401, 10, nivel=1), semana(1, 202402, 50, nivel=4), semana(1, 202403, 40, nivel=3),
        semana(2, 202401, 5, populacao=50000), semana(2, 202402, 5, populacao=50000),
        semana(9, 202401, 300, populacao=1000000),
    ]
    salvar_semanas(con, linhas)
    yield con
    con.close()


def test_upsert_atualiza_semana_revisada_sem_duplicar(con):
    salvar_semanas(con, [semana(1, 202403, 70, nivel=4)])  # SE 3 recebeu notificações atrasadas
    linhas = con.execute("SELECT casos, nivel FROM semana_epidemiologica WHERE geocode = 1 AND se = 202403").fetchall()
    assert linhas == [(70, 4)]
    assert con.execute("SELECT COUNT(*) FROM semana_epidemiologica").fetchone()[0] == 6


def test_ultima_semana(con):
    assert ultima_semana(con, 1, "dengue") == 202403
    assert ultima_semana(con, 1, "chikungunya") is None


@pytest.mark.parametrize(
    "ultima, esperado",
    [
        (None, (2020, 1)),  # banco vazio: desde o início
        (202650, (2026, 42)),
        (202603, (2025, 47)),  # volta para o ano anterior
        (202003, (2020, 1)),  # não volta antes do ano inicial
    ],
)
def test_inicio_incremental(ultima, esperado):
    assert inicio_incremental(ultima, 2020, 8) == esperado


def test_incidencia_anual(con):
    df = consultar(con, "incidencia_anual").set_index("nome")
    assert df.loc["Cidade A", "casos"] == 100
    assert df.loc["Cidade A", "incidencia_100k"] == 100.0
    assert df.loc["Cidade B", "incidencia_100k"] == 20.0  # 10 casos / 50 mil


def test_baixada_soma_populacao_uma_vez_por_municipio(con):
    df = consultar(con, "baixada_vs_capital").set_index("recorte")
    # 110 casos / (100 mil + 50 mil), mesmo com várias semanas por município
    assert df.loc["Baixada Fluminense", "populacao"] == 150000
    assert df.loc["Baixada Fluminense", "incidencia_100k"] == pytest.approx(73.3)
    assert df.loc["Capital", "incidencia_100k"] == 30.0


def test_piores_semanas_ordem(con):
    df = consultar(con, "piores_semanas")
    a = df[df["nome"] == "Cidade A"]
    assert a["se"].tolist() == [202402, 202403, 202401]
    assert a["posicao"].tolist() == [1, 2, 3]


def test_ranking_periodo(con):
    df = consultar(con, "ranking_periodo")
    assert df["nome"].tolist() == ["Cidade A", "Capital", "Cidade B"]


def test_historico_alertas_conta_semanas_por_nivel(con):
    df = consultar(con, "historico_alertas").set_index("nome")
    linha = df.loc["Cidade A"]
    assert (linha["semanas_verde"], linha["semanas_laranja"], linha["semanas_vermelho"]) == (1, 1, 1)


def test_alerta_atual_pega_a_ultima_semana(con):
    df = consultar(con, "alerta_atual").set_index("nome")
    assert df.loc["Cidade A", "se"] == 202403
    assert df.loc["Capital", "se"] == 202401
