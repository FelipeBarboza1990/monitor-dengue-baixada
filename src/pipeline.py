"""Roda tudo em ordem: coleta incremental, análises e gráficos.

Uso: python -m src.pipeline            (coleta + análises + gráficos)
     python -m src.pipeline --sem-coleta (só refaz análises e gráficos com o banco atual)
"""

import sys

from src import analises, coleta, graficos


def main() -> None:
    if "--sem-coleta" not in sys.argv:
        coleta.main()
    analises.main()
    graficos.main()


if __name__ == "__main__":
    main()
