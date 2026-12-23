"""Painel Streamlit. Rodar com: streamlit run app.py (depois de python -m src.pipeline)."""

import sqlite3

import pandas as pd
import streamlit as st

from src.analises import consultar
from src.config import CAMINHO_BANCO, NIVEIS

st.set_page_config(page_title="Monitor de Dengue - Baixada Fluminense", layout="wide")


@st.cache_data
def carregar(nome: str) -> pd.DataFrame:
    with sqlite3.connect(CAMINHO_BANCO) as con:
        return consultar(con, nome)


@st.cache_data
def semanas(nome_municipio: str, doenca: str) -> pd.DataFrame:
    with sqlite3.connect(CAMINHO_BANCO) as con:
        return pd.read_sql_query(
            """SELECT s.data_inicio, s.se, s.casos, s.casos_est, s.nivel
               FROM semana_epidemiologica s JOIN municipio m USING (geocode)
               WHERE m.nome = ? AND s.doenca = ? ORDER BY s.se""",
            con,
            params=(nome_municipio, doenca),
            parse_dates=["data_inicio"],
        )


if not CAMINHO_BANCO.exists():
    st.error("Banco não encontrado. Rode antes: python -m src.pipeline")
    st.stop()

st.title("Monitor de Dengue e Chikungunya: Baixada Fluminense e Rio de Janeiro")
st.caption("Fonte: InfoDengue (Fiocruz/FGV), API alertcity. Casos notificados por semana epidemiológica.")

anual = carregar("incidencia_anual")
municipios = sorted(anual["nome"].unique())
col1, col2 = st.columns(2)
municipio = col1.selectbox("Município", municipios, index=municipios.index("Nova Iguaçu"))
doenca = col2.radio("Doença", ["dengue", "chikungunya"], horizontal=True)

atual = carregar("alerta_atual")
linha = atual[(atual["nome"] == municipio) & (atual["doenca"] == doenca)].iloc[0]
c1, c2, c3 = st.columns(3)
c1.metric("Nível de alerta atual", NIVEIS[int(linha["nivel"])])
c2.metric(f"Casos notificados na SE {linha['se']}", int(linha["casos"]))
c3.metric("Casos estimados (InfoDengue)", int(linha["casos_est"] or 0))

st.subheader(f"Casos semanais: {municipio}")
st.bar_chart(semanas(municipio, doenca).set_index("data_inicio")["casos"])

st.subheader("Ranking de incidência por 100 mil habitantes")
anos = sorted(anual["ano"].unique(), reverse=True)
ano = st.selectbox("Ano", anos)
ranking = (
    anual[(anual["doenca"] == doenca) & (anual["ano"] == ano)]
    .sort_values("incidencia_100k", ascending=False)[["nome", "casos", "populacao", "incidencia_100k"]]
    .reset_index(drop=True)
)
ranking.index += 1
st.dataframe(ranking, width="stretch")
