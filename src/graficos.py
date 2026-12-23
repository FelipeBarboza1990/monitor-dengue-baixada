"""Gera os gráficos PNG de docs/ a partir do banco."""

import logging
import sqlite3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

from src.analises import consultar
from src.config import CAMINHO_BANCO, CORES_NIVEIS, DIR_DOCS, NIVEIS, configurar_log

log = logging.getLogger(__name__)


def _salvar(fig, nome: str) -> None:
    DIR_DOCS.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(DIR_DOCS / nome, dpi=120)
    plt.close(fig)
    log.info("docs/%s", nome)


def casos_semanais_nova_iguacu(con: sqlite3.Connection) -> None:
    """Casos semanais de dengue em Nova Iguaçu, cada barra na cor do nível de alerta."""
    df = pd.read_sql_query(
        """SELECT s.data_inicio, s.casos, s.nivel FROM semana_epidemiologica s
           JOIN municipio m USING (geocode)
           WHERE m.nome = 'Nova Iguaçu' AND s.doenca = 'dengue' ORDER BY s.se""",
        con,
        parse_dates=["data_inicio"],
    )
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(df["data_inicio"], df["casos"], width=7, color=df["nivel"].map(CORES_NIVEIS))
    legenda = [Patch(color=CORES_NIVEIS[n], label=f"Alerta {nome.lower()}") for n, nome in NIVEIS.items()]
    ax.set_title("Nova Iguaçu: casos de dengue por semana epidemiológica e nível de alerta do InfoDengue")
    ax.set_ylabel("Casos notificados na semana")
    ax.legend(handles=legenda, loc="upper left")
    ax.grid(axis="y", alpha=0.3)
    _salvar(fig, "01_casos_semanais_nova_iguacu.png")


def ranking_incidencia(con: sqlite3.Connection, ano: int = 2024) -> None:
    df = consultar(con, "incidencia_anual")
    df = df[(df["doenca"] == "dengue") & (df["ano"] == ano)].sort_values("incidencia_100k")
    cores = ["#c62828" if n == "Nova Iguaçu" else "#1565c0" if n == "Rio de Janeiro" else "#90a4ae"
             for n in df["nome"]]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(df["nome"], df["incidencia_100k"], color=cores)
    for y, v in enumerate(df["incidencia_100k"]):
        ax.text(v, y, f" {v:,.0f}".replace(",", "."), va="center", fontsize=8)
    ax.set_title(f"Dengue em {ano}: casos por 100 mil habitantes")
    ax.set_xlabel("Incidência por 100 mil")
    _salvar(fig, "02_ranking_incidencia_2024.png")


def baixada_vs_capital(con: sqlite3.Connection) -> None:
    df = consultar(con, "baixada_vs_capital")
    df = df[df["doenca"] == "dengue"].pivot(index="ano", columns="recorte", values="incidencia_100k")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    df.plot(kind="bar", ax=ax, color=["#c62828", "#1565c0"], rot=0)
    ax.set_title("Dengue: incidência anual por 100 mil, Baixada Fluminense x capital")
    ax.set_xlabel("")
    ax.set_ylabel("Casos por 100 mil")
    ax.grid(axis="y", alpha=0.3)
    _salvar(fig, "03_baixada_vs_capital.png")


def sazonalidade(con: sqlite3.Connection) -> None:
    df = consultar(con, "sazonalidade")
    df = df[df["doenca"] == "dengue"]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(df["semana"], df["media_casos"], color="#c62828")
    ax.fill_between(df["semana"], df["media_casos"], alpha=0.2, color="#c62828")
    ax.set_title("Baixada Fluminense: média de casos de dengue por semana do ano (2020 a 2025)")
    ax.set_xlabel("Semana epidemiológica")
    ax.set_ylabel("Casos (média dos anos)")
    ax.grid(alpha=0.3)
    _salvar(fig, "04_sazonalidade_baixada.png")


def historico_alertas(con: sqlite3.Connection) -> None:
    df = consultar(con, "historico_alertas")
    df = df[(df["nome"] == "Nova Iguaçu") & (df["doenca"] == "dengue")].set_index("ano")
    colunas = ["semanas_verde", "semanas_amarelo", "semanas_laranja", "semanas_vermelho"]
    fig, ax = plt.subplots(figsize=(8, 4))
    df[colunas].plot(kind="bar", stacked=True, ax=ax, rot=0, color=list(CORES_NIVEIS.values()))
    ax.legend(list(NIVEIS.values()), title="Nível", loc="upper left")
    ax.set_title("Nova Iguaçu: semanas em cada nível de alerta de dengue por ano")
    ax.set_xlabel("")
    ax.set_ylabel("Semanas")
    _salvar(fig, "05_alertas_nova_iguacu.png")


def main() -> None:
    configurar_log()
    with sqlite3.connect(CAMINHO_BANCO) as con:
        casos_semanais_nova_iguacu(con)
        ranking_incidencia(con)
        baixada_vs_capital(con)
        sazonalidade(con)
        historico_alertas(con)


if __name__ == "__main__":
    main()
