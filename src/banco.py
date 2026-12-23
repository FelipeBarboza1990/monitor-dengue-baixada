"""Armazenamento em SQLite com carga incremental (upsert por município, doença e semana)."""

import sqlite3
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS municipio (
    geocode     INTEGER PRIMARY KEY,
    nome        TEXT NOT NULL,
    baixada     INTEGER NOT NULL  -- 1 = Baixada Fluminense, 0 = capital
);

CREATE TABLE IF NOT EXISTS semana_epidemiologica (
    geocode          INTEGER NOT NULL REFERENCES municipio (geocode),
    doenca           TEXT    NOT NULL,
    se               INTEGER NOT NULL,  -- AAAASS
    ano              INTEGER NOT NULL,
    semana           INTEGER NOT NULL,
    data_inicio      TEXT    NOT NULL,
    casos            INTEGER NOT NULL,  -- casos notificados
    casos_est        REAL,              -- estimativa do InfoDengue (corrige atraso)
    incidencia_100k  REAL,
    nivel            INTEGER NOT NULL,  -- 1 verde .. 4 vermelho
    rt               REAL,
    populacao        INTEGER NOT NULL,
    temp_media       REAL,
    versao_modelo    TEXT,
    PRIMARY KEY (geocode, doenca, se)
);
"""

COLUNAS = [
    "geocode", "doenca", "se", "ano", "semana", "data_inicio", "casos", "casos_est",
    "incidencia_100k", "nivel", "rt", "populacao", "temp_media", "versao_modelo",
]


def conectar(caminho: Path | str) -> sqlite3.Connection:
    if str(caminho) != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho)
    con.executescript(ESQUEMA)
    return con


def salvar_municipios(con: sqlite3.Connection, municipios: dict[int, str], baixada: set[int]) -> None:
    con.executemany(
        "INSERT OR REPLACE INTO municipio (geocode, nome, baixada) VALUES (?, ?, ?)",
        [(g, nome, int(g in baixada)) for g, nome in municipios.items()],
    )
    con.commit()


def salvar_semanas(con: sqlite3.Connection, linhas: list[dict]) -> int:
    """Insere ou atualiza semanas. Semana repetida é sobrescrita (valores revisados)."""
    marcadores = ", ".join("?" for _ in COLUNAS)
    atualizar = ", ".join(f"{c} = excluded.{c}" for c in COLUNAS[3:])
    sql = (
        f"INSERT INTO semana_epidemiologica ({', '.join(COLUNAS)}) VALUES ({marcadores}) "
        f"ON CONFLICT (geocode, doenca, se) DO UPDATE SET {atualizar}"
    )
    con.executemany(sql, [tuple(linha[c] for c in COLUNAS) for linha in linhas])
    con.commit()
    return len(linhas)


def ultima_semana(con: sqlite3.Connection, geocode: int, doenca: str) -> int | None:
    """Última SE (AAAASS) já gravada para o município e a doença, ou None se não há nada."""
    linha = con.execute(
        "SELECT MAX(se) FROM semana_epidemiologica WHERE geocode = ? AND doenca = ?",
        (geocode, doenca),
    ).fetchone()
    return linha[0]


def inicio_incremental(ultima: int | None, ano_inicial: int, semanas_revisao: int) -> tuple[int, int]:
    """De onde baixar: (ano, semana). Volta algumas semanas para pegar revisões.

    Sem nada no banco, começa na semana 1 do ano inicial. Ao voltar para o ano
    anterior, conta 52 semanas por ano; voltar uma semana a mais em ano de 53
    semanas só rebaixa uma semana já gravada, o que é inofensivo.
    """
    if ultima is None:
        return ano_inicial, 1
    ano, semana = divmod(ultima, 100)
    semana -= semanas_revisao
    while semana < 1:
        ano -= 1
        semana += 52
    if ano < ano_inicial:
        return ano_inicial, 1
    return ano, semana
