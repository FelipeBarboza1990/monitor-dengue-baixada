"""Coleta incremental: para cada município e doença, baixa só as semanas novas (e as últimas revisadas)."""

import logging
from datetime import date

import requests

from src.api import buscar_alertas, converter_registros
from src.banco import conectar, inicio_incremental, salvar_municipios, salvar_semanas, ultima_semana
from src.config import (
    ANO_INICIAL, BAIXADA, CAMINHO_BANCO, DOENCAS, MUNICIPIOS, SEMANAS_REVISAO, configurar_log,
)

log = logging.getLogger(__name__)


def coletar(caminho_banco=CAMINHO_BANCO, ano_fim: int | None = None) -> int:
    ano_fim = ano_fim or date.today().year
    sessao = requests.Session()
    total = 0
    con = conectar(caminho_banco)
    try:
        salvar_municipios(con, MUNICIPIOS, set(BAIXADA))
        for geocode, nome in MUNICIPIOS.items():
            for doenca in DOENCAS:
                ano, semana = inicio_incremental(
                    ultima_semana(con, geocode, doenca), ANO_INICIAL, SEMANAS_REVISAO
                )
                dados = buscar_alertas(geocode, doenca, ano, semana, ano_fim, sessao=sessao)
                n = salvar_semanas(con, converter_registros(dados, geocode, doenca))
                log.info("%s / %s: %d semanas a partir de %d-%02d", nome, doenca, n, ano, semana)
                total += n
    finally:
        con.close()
    return total


def main() -> None:
    configurar_log()
    log.info("Total gravado/atualizado: %d semanas", coletar())


if __name__ == "__main__":
    main()
