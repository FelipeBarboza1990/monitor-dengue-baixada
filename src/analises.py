"""Análises em SQL sobre o banco: incidência, piores semanas, ranking, alertas e sazonalidade."""

import logging
import sqlite3

import pandas as pd

from src.config import CAMINHO_BANCO, DIR_REPORTS, configurar_log

log = logging.getLogger(__name__)

# Incidência anual por 100 mil habitantes. A população vem da própria API
# (estimativa usada pelo InfoDengue naquele ano); uso a maior do ano.
SQL_INCIDENCIA_ANUAL = """
SELECT m.nome, m.baixada, s.doenca, s.ano,
       SUM(s.casos) AS casos,
       MAX(s.populacao) AS populacao,
       ROUND(SUM(s.casos) * 100000.0 / MAX(s.populacao), 1) AS incidencia_100k
FROM semana_epidemiologica s
JOIN municipio m USING (geocode)
GROUP BY m.nome, m.baixada, s.doenca, s.ano
ORDER BY s.doenca, s.ano, incidencia_100k DESC
"""

# Baixada somada (13 municípios) contra a capital, ano a ano.
SQL_BAIXADA_VS_CAPITAL = """
WITH pop AS (
    SELECT geocode, doenca, ano, MAX(populacao) AS populacao
    FROM semana_epidemiologica GROUP BY geocode, doenca, ano
),
casos AS (
    SELECT geocode, doenca, ano, SUM(casos) AS casos
    FROM semana_epidemiologica GROUP BY geocode, doenca, ano
)
SELECT CASE WHEN m.baixada = 1 THEN 'Baixada Fluminense' ELSE m.nome END AS recorte,
       c.doenca, c.ano,
       SUM(c.casos) AS casos,
       SUM(p.populacao) AS populacao,
       ROUND(SUM(c.casos) * 100000.0 / SUM(p.populacao), 1) AS incidencia_100k
FROM casos c
JOIN pop p USING (geocode, doenca, ano)
JOIN municipio m USING (geocode)
GROUP BY recorte, c.doenca, c.ano
ORDER BY c.doenca, c.ano, recorte
"""

# As 10 piores semanas de cada município (mais casos notificados na semana).
SQL_PIORES_SEMANAS = """
WITH ordenado AS (
    SELECT m.nome, s.doenca, s.se, s.data_inicio, s.casos, s.incidencia_100k, s.nivel,
           ROW_NUMBER() OVER (PARTITION BY s.geocode, s.doenca
                              ORDER BY s.casos DESC, s.se) AS posicao
    FROM semana_epidemiologica s
    JOIN municipio m USING (geocode)
)
SELECT * FROM ordenado WHERE posicao <= 10
ORDER BY doenca, nome, posicao
"""

# Ranking dos municípios pela incidência acumulada no período todo.
SQL_RANKING_PERIODO = """
WITH por_ano AS (
    SELECT geocode, doenca, ano, SUM(casos) AS casos, MAX(populacao) AS populacao
    FROM semana_epidemiologica GROUP BY geocode, doenca, ano
)
SELECT m.nome, m.baixada, p.doenca,
       SUM(p.casos) AS casos,
       ROUND(SUM(p.casos) * 100000.0 / AVG(p.populacao), 1) AS incidencia_100k_periodo,
       RANK() OVER (PARTITION BY p.doenca
                    ORDER BY SUM(p.casos) * 1.0 / AVG(p.populacao) DESC) AS posicao
FROM por_ano p
JOIN municipio m USING (geocode)
GROUP BY m.nome, m.baixada, p.doenca
ORDER BY p.doenca, posicao
"""

# Semanas em cada nível de alerta, por município e ano.
SQL_HISTORICO_ALERTAS = """
SELECT m.nome, s.doenca, s.ano,
       SUM(s.nivel = 1) AS semanas_verde,
       SUM(s.nivel = 2) AS semanas_amarelo,
       SUM(s.nivel = 3) AS semanas_laranja,
       SUM(s.nivel = 4) AS semanas_vermelho,
       COUNT(*) AS semanas
FROM semana_epidemiologica s
JOIN municipio m USING (geocode)
GROUP BY m.nome, s.doenca, s.ano
ORDER BY s.doenca, m.nome, s.ano
"""

# Sazonalidade: casos da Baixada somados por semana do ano, média entre os anos completos.
SQL_SAZONALIDADE = """
WITH semanal AS (
    SELECT s.doenca, s.ano, s.semana, SUM(s.casos) AS casos
    FROM semana_epidemiologica s
    JOIN municipio m USING (geocode)
    WHERE m.baixada = 1
    GROUP BY s.doenca, s.ano, s.semana
),
anos_completos AS (
    SELECT doenca, ano FROM semanal GROUP BY doenca, ano HAVING MAX(semana) >= 52
)
SELECT s.doenca, s.semana,
       ROUND(AVG(s.casos), 1) AS media_casos,
       SUM(s.casos) AS total_casos
FROM semanal s
JOIN anos_completos a USING (doenca, ano)
WHERE s.semana <= 52
GROUP BY s.doenca, s.semana
ORDER BY s.doenca, s.semana
"""

# Situação mais recente de cada município.
SQL_ALERTA_ATUAL = """
SELECT m.nome, s.doenca, s.se, s.data_inicio, s.casos, s.casos_est, s.nivel, s.rt
FROM semana_epidemiologica s
JOIN municipio m USING (geocode)
WHERE s.se = (SELECT MAX(se) FROM semana_epidemiologica x
              WHERE x.geocode = s.geocode AND x.doenca = s.doenca)
ORDER BY s.doenca, m.nome
"""

CONSULTAS = {
    "incidencia_anual": SQL_INCIDENCIA_ANUAL,
    "baixada_vs_capital": SQL_BAIXADA_VS_CAPITAL,
    "piores_semanas": SQL_PIORES_SEMANAS,
    "ranking_periodo": SQL_RANKING_PERIODO,
    "historico_alertas": SQL_HISTORICO_ALERTAS,
    "sazonalidade": SQL_SAZONALIDADE,
    "alerta_atual": SQL_ALERTA_ATUAL,
}


def consultar(con: sqlite3.Connection, nome: str) -> pd.DataFrame:
    return pd.read_sql_query(CONSULTAS[nome], con)


def resumo_nova_iguacu(con: sqlite3.Connection) -> dict:
    """Números de destaque (dengue) de Nova Iguaçu e da sazonalidade da Baixada, usados no README e no post."""
    anual = consultar(con, "incidencia_anual")
    ni = anual[(anual["nome"] == "Nova Iguaçu") & (anual["doenca"] == "dengue")]
    pior_ano = ni.loc[ni["casos"].idxmax()]
    semanas = consultar(con, "piores_semanas")
    pior_semana = semanas[
        (semanas["nome"] == "Nova Iguaçu") & (semanas["doenca"] == "dengue") & (semanas["posicao"] == 1)
    ].iloc[0]
    sazonal = consultar(con, "sazonalidade")
    sazonal = sazonal[sazonal["doenca"] == "dengue"]
    pico = sazonal["semana"].between(1, 20)
    return {
        "pct_baixada_semanas_1_a_20": float(round(
            100 * sazonal.loc[pico, "total_casos"].sum() / sazonal["total_casos"].sum(), 1
        )),
        "casos_periodo": int(ni["casos"].sum()),
        "pior_ano": int(pior_ano["ano"]),
        "casos_pior_ano": int(pior_ano["casos"]),
        "incidencia_pior_ano": float(pior_ano["incidencia_100k"]),
        "pior_semana": int(pior_semana["se"]),
        "casos_pior_semana": int(pior_semana["casos"]),
    }


def main() -> None:
    configurar_log()
    DIR_REPORTS.mkdir(exist_ok=True)
    with sqlite3.connect(CAMINHO_BANCO) as con:
        for nome in CONSULTAS:
            tabela = consultar(con, nome)
            tabela.to_csv(DIR_REPORTS / f"{nome}.csv", index=False)
            log.info("reports/%s.csv: %d linhas", nome, len(tabela))
        log.info("Nova Iguaçu (dengue): %s", resumo_nova_iguacu(con))


if __name__ == "__main__":
    main()
