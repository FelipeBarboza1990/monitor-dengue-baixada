# Monitor de Dengue na Baixada Fluminense

[![Testes](https://github.com/FelipeBarboza1990/monitor-dengue-baixada/actions/workflows/tests.yml/badge.svg)](https://github.com/FelipeBarboza1990/monitor-dengue-baixada/actions/workflows/tests.yml)

Pipeline que consulta a API pública do InfoDengue, guarda em SQLite as semanas epidemiológicas de dengue e chikungunya dos 13 municípios da Baixada Fluminense e da capital (2020 até a última semana publicada), calcula incidência, piores semanas, ranking, histórico de alertas e sazonalidade, e mostra tudo em um painel Streamlit local.

**Problema.** O InfoDengue publica, por município e por semana, casos notificados, casos estimados e um nível de alerta. Mas a consulta é feita um município e uma doença por vez, e as semanas mais recentes mudam a cada atualização porque notificações chegam atrasadas. Para comparar Nova Iguaçu com os vizinhos e com a capital ao longo de vários anos, é preciso juntar 28 séries (14 municípios x 2 doenças), manter o histórico atualizado sem baixar tudo de novo e calcular taxas por habitante.

![Nova Iguaçu: casos semanais de dengue e nível de alerta](docs/01_casos_semanais_nova_iguacu.png)

## Stack

- Python 3.12: requests (API, com novas tentativas), pandas, matplotlib (gráficos)
- SQLite: carga incremental com `INSERT ... ON CONFLICT DO UPDATE`; análises em SQL (CTE, `ROW_NUMBER`, `RANK`, `SUM(CASE)`)
- Streamlit: painel local com seletor de município
- pytest: 18 testes, com respostas da API simuladas (sem rede)

## Fonte dos dados

| Dado | Origem | Link exato |
|---|---|---|
| Casos semanais, incidência, nível de alerta, Rt e população, por município | InfoDengue (Fiocruz/FGV), API `alertcity` ([documentação](https://info.dengue.mat.br/services/api)) | `https://info.dengue.mat.br/api/alertcity?geocode=3303500&disease=dengue&format=json&ew_start=1&ew_end=53&ey_start=2020&ey_end=2026` (exemplo para Nova Iguaçu; o pipeline troca `geocode` e `disease`) |

Data da coleta: 23/12/2026. Última semana disponível: SE 50/2026 (13 a 19/12/2026). Os 14 municípios e seus códigos IBGE estão em `src/config.py`. A população usada nas taxas é a que vem na própria resposta da API para cada semana.

**Baixada Fluminense:** os mesmos 13 municípios da divisão regional do ISP-RJ: Belford Roxo, Duque de Caxias, Guapimirim, Itaguaí, Japeri, Magé, Mesquita, Nilópolis, Nova Iguaçu, Paracambi, Queimados, São João de Meriti e Seropédica. Rio de Janeiro (capital) entra como comparação.

## Arquitetura

```mermaid
flowchart LR
    A[API InfoDengue<br>alertcity] --> B[api.py<br>retry + conversão de tipos]
    B --> C[coleta.py<br>só semanas novas<br>+ 8 de revisão]
    C --> D[(SQLite<br>dengue_baixada.db)]
    D --> E[analises.py<br>consultas SQL]
    E --> F[reports/*.csv]
    D --> G[graficos.py]
    G --> H[docs/*.png]
    D --> I[app.py<br>Streamlit]
```

**Carga incremental.** Na primeira execução o pipeline baixa tudo desde a SE 1/2020 (10.192 semanas, 14 municípios x 2 doenças x 364 semanas). Nas seguintes, para cada município e doença, procura a última semana gravada e baixa só a partir de 8 semanas antes dela, porque as semanas recentes ainda são revisadas. A chave primária `(geocode, doenca, se)` com `ON CONFLICT DO UPDATE` substitui a semana revisada em vez de duplicar. A segunda execução no mesmo dia baixou 252 semanas em vez de 10.192.

**Novas tentativas.** Em erro de conexão, timeout, HTTP 429 ou 5xx, o cliente espera 2, 4 e 8 segundos e tenta de novo (4 tentativas). Erro 4xx (parâmetro errado) sobe na hora.

Tabelas (`src/banco.py`):

- `municipio`: código IBGE, nome e se é da Baixada (14 linhas)
- `semana_epidemiologica`: uma linha por município, doença e semana: casos notificados, casos estimados, incidência, nível de alerta (1 verde a 4 vermelho), Rt, população e temperatura média

## Resultados

Todos os números abaixo saem de `python -m src.pipeline` (arquivos em `reports/`). São casos notificados (coluna `casos`), não a estimativa do InfoDengue.

**1. Incidência por 100 mil (`incidencia_anual.csv`, `baixada_vs_capital.csv`).**
2024 foi o pior ano da série nos dois recortes. A Baixada teve 31.992 casos de dengue (899,8 por 100 mil) e a capital 141.854 (2.140,9 por 100 mil). Em 2026, até a SE 50, a Baixada está em 3.081 casos (86,7 por 100 mil).

![Baixada x capital](docs/03_baixada_vs_capital.png)

**2. Nova Iguaçu.** Foram 15.589 casos de dengue de 2020 a 2026. Em 2024, 9.135 casos (1.115,2 por 100 mil), 4,4 vezes os 2.079 de 2023. Em 2020, 2021 e 2022 ficou abaixo de 200 casos por ano.

**3. Piores semanas (`piores_semanas.csv`).**
A pior semana de Nova Iguaçu foi a SE 11/2024 (a partir de 10/03/2024), com 705 casos. Duque de Caxias, Mesquita, São João de Meriti e a capital tiveram o pico na mesma semana, a SE 8/2024 (a partir de 18/02/2024); a capital registrou 16.339 casos nela.

**4. Comparação entre municípios (`ranking_periodo.csv`, `incidencia_anual.csv`).**
Em 2024, Nova Iguaçu foi o 5º de 14 em incidência de dengue, atrás de Rio de Janeiro (2.140,9), Paracambi (1.834,9), Magé (1.490,3) e Guapimirim (1.182,3). Nilópolis teve a menor (56,6). Paracambi tem a maior incidência acumulada do período: 2.303 casos de 2020 a 2026, com população entre 41.146 e 52.683 conforme o ano.

![Ranking de incidência 2024](docs/02_ranking_incidencia_2024.png)

**5. Histórico de alertas (`historico_alertas.csv`).**
Nova Iguaçu passou 49 das 52 semanas de 2024 em alerta vermelho de dengue, 26 em 2023 e 16 em 2025. Em 2026 não teve nenhuma semana em vermelho nem laranja (45 verdes e 5 amarelas).

![Alertas de Nova Iguaçu](docs/05_alertas_nova_iguacu.png)

**6. Sazonalidade (`sazonalidade.csv`).**
De 2020 a 2025, 74,9% dos casos de dengue da Baixada caíram nas semanas 1 a 20 (janeiro a meados de maio). A média semanal é mais alta na SE 7.

![Sazonalidade](docs/04_sazonalidade_baixada.png)

**7. Chikungunya.** Na Baixada os números são pequenos (115 casos em 2026). Na capital, 2026 teve 5.843 casos (88,2 por 100 mil), mais que a soma de 2020 a 2025 (5.177); a SE 50/2026 ainda está em alerta vermelho.

## Painel

```bash
streamlit run app.py
```

Abre em `http://localhost:8501` com: seletor de município e doença, nível de alerta atual e casos da última semana, gráfico de casos semanais e ranking de incidência por ano. O painel roda só localmente; não está publicado.

## Como executar

Pré-requisito: Python 3.12.

```bash
git clone https://github.com/FelipeBarboza1990/monitor-dengue-baixada.git
cd monitor-dengue-baixada
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# coleta (incremental) + análises + gráficos; a primeira vez leva uns 15 segundos
python -m src.pipeline

# ou etapa por etapa
python -m src.coleta
python -m src.analises
python -m src.graficos

# refazer análises e gráficos sem chamar a API
python -m src.pipeline --sem-coleta

# painel
streamlit run app.py

# testes
pytest
```

## Estrutura

```
monitor-dengue-baixada/
├── app.py                 # painel Streamlit
├── data/                  # dengue_baixada.db (gerado, fora do Git)
├── docs/                  # gráficos PNG gerados por src/graficos.py
├── reports/               # resultado de cada consulta em CSV
├── src/
│   ├── config.py          # caminhos, URL da API, municípios
│   ├── api.py             # cliente da API com novas tentativas
│   ├── banco.py           # esquema SQLite e upsert
│   ├── coleta.py          # coleta incremental
│   ├── analises.py        # consultas SQL
│   ├── graficos.py        # gráficos
│   └── pipeline.py        # roda tudo em ordem
└── tests/                 # pytest, sem rede
```

## Testes

`pytest` roda 18 testes:

- `tests/test_api.py`: conversão de um registro real da API (data em milissegundos, população em texto, campos nulos), parâmetros enviados, nova tentativa após erro de conexão e HTTP 503, desistência depois do limite e erro 400 sem nova tentativa.
- `tests/test_banco.py`: SQLite em memória com 3 municípios; semana revisada atualizada sem duplicar, cálculo de onde recomeçar a coleta (incluindo virada de ano), incidência anual, população da Baixada somada uma vez por município, ordem das piores semanas, ranking, contagem de semanas por nível de alerta e alerta atual.

## Limitações

- **Semanas recentes são provisórias.** As últimas semanas costumam subir depois, com notificações atrasadas; por isso o pipeline rebaixa 8 semanas a cada execução. O InfoDengue também publica `casos_est` (estimativa que corrige esse atraso), guardado no banco e mostrado no painel, mas as análises usam os casos notificados.
- **População.** É a da própria API, que muda em 2024 (ex.: Nova Iguaçu de 823.302 para 819.134). As taxas anuais usam a população daquele ano.
- **Casos notificados não são casos confirmados.** Incluem suspeitos; a comparação entre municípios também depende de como cada um notifica.
- **Clima.** A API traz temperatura e umidade por semana; ainda não cruzei com os casos.
- **Agendamento.** A coleta é manual; o próximo passo é rodar toda semana (cron ou GitHub Actions).

## Autor

**Felipe Barboza** · [LinkedIn](https://www.linkedin.com/in/felipe-barboza) · [GitHub](https://github.com/FelipeBarboza1990)

Licença MIT.
