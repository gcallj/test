# prob_engine — probabilidades por ativo

Estima, para cada ativo do universo do GA, a chance de tocar +Y% ou −Y% dentro de Z pregões
(Y ∈ 3/5/10/15/20%, Z ∈ 5/10/20/60), e mede se cada método acerta mais que a frequência
histórica simples em testes fora da amostra.

## Como rodar

```bash
python -m analysis.prob_engine.report --out output/prob_engine_report
```

Sem `--walkforward`, o teste fora da amostra roda do zero (mensal, 2016 em diante, alguns minutos)
e grava `wf.pkl` na pasta de saída; passe esse arquivo nas execuções seguintes. Os preços vêm do
Yahoo Finance (`yfinance`) e ficam em cache em `output/prob_engine_cache/`.

```bash
python -m pytest tests/test_prob_engine.py
```

## Módulos

- `data.py`: universo (de `apply_last_5d__H5.csv`) e download de preços.
- `features.py`: limpeza (barras paradas, quebras de unidade), estágio Minervini vetorizado
  (paridade com `ga_run.classify_minervini_stage`), indicadores, volatilidade HAR e caminhos futuros.
- `engine.py`: taxa-base, taxa-base reescalada pela volatilidade, vizinhos mais próximos (do ativo
  e da classe) e intervalos de Wilson.
- `walkforward.py`: previsões mensais só com dados disponíveis na data; Brier skill, calibração e IC.
- `stage_test.py`: retorno acima do IBOV por estágio, erro agrupado por mês.
- `stage_rule_test.py`: regras de estágio em carteira (peso igual, troca a cada 20 pregões,
  custo incluído), lidas em 2011–2018 e testadas em 2019–2026, em todas as 20 datas de troca
  possíveis, mais um walk-forward que reescolhe o estágio só com retornos já realizados.
- `momentum_test.py`: terço de maior (e de menor) momento de 3, 6 e 12 meses, sem o último mês,
  com a mesma régua.
- `ga_filter_test.py`: regra de COMPRA do GA com e sem o terço de menor momento de 12 meses, no
  histórico (régua acima) e nos sinais reais de mar–abr/2026.
- `signal_history.py` e `signal_audit.py`: sinais do GA gravados no git e o que aconteceu depois.
- `report.py`: gera os JSON `{rows, meta}` que o painel lê, incluindo `plan` (stop e alvo por
  volatilidade), `ladder` (chance de tocar cada nível), `prices` (último ano com médias) e
  `mom_years` (momento ano a ano).
- `dashboard/`: a página do painel (HTML + scripts). `decide.js` desenha a camada de decisão:
  mercado, mapa momento × risco, recomendação, plano de operação e gráficos de preço e de níveis.

## Recomendação e plano no painel

- Recomendação: só ações com 12 meses de preços, pelo terço de momento de 12 meses no último
  pregão (mesmo código do `ga_run.py`): superior = COMPRAR, meio = NEUTRO, inferior = EVITAR.
  FIIs, cripto e o índice ficam SEM SINAL: em FIIs o momento não funcionou (terço superior
  −2,2% ao ano, inferior −1,2%, diferença t = −0,35) e em cripto não há ativos para terços.
- Stop = k × volatilidade diária prevista × √prazo, k ∈ {0,5; 1; 1,5} (1 é o sugerido), alvo =
  2 × o stop, posição = 1% ÷ stop. A chance de cada saída (alvo primeiro, stop primeiro ou
  nenhum até o fim do prazo; mesmo pregão conta como stop) vem de todos os dias do histórico do
  ativo reescalados pela volatilidade de hoje. O retorno médio histórico (`ev`) fica no JSON mas
  não aparece no painel: nenhum teste mostrou que ele prevê o resultado. O teste de momento não
  usou stop; testar os dois juntos está na lista de próximos testes.

## O que os testes mostraram

- O que melhora a previsão de toques é a volatilidade atual (ações: +4% de Brier skill para alta).
- Nenhum método previu a direção (fechar acima) nem ordenou ativos melhor que o acaso.
- Para FIIs, reescalar pela volatilidade piora: usa-se a frequência histórica pura.
- `ga_run.py` testava `ma200_rising is False`, que nunca casa com `numpy.bool_`: no caminho dos
  sinais (floats do numpy) a segunda cláusula de Stage 3 nunca disparava, enquanto o filtro de
  treino (floats do Python) a aplicava. Corrigido; afeta 0,05% dos pregões (Base → Topo).
  `minervini_stage_codes(..., legacy_stage3=True)` reproduz a regra antiga.
- Regra invertida (comprar “atrasado”, evitar “ideal”): ganhava em 2011–2018 (+15% ao ano sobre
  a carteira de todas as ações, mediana das 20 datas de troca) e não se repetiu em 2019–2026
  (+2,8%, positivo em 60% das datas). Evitar “ideal” não muda nada. A regra de COMPRA do GA
  ficou abaixo dessa carteira em todas as 20 datas desde 2019 (mediana −7,2% ao ano).
- Momento de 12 meses (sem o último mês): o terço de maior momento rendeu +4,0% ao ano acima da
  carteira de todas as ações (t = 1,7), e o de menor, −6,0% (t = −2,3), nos dois períodos e nas
  20 datas. Ganhou em 11 de 16 anos; em 2016 rendeu −19%. O de 3 meses não funcionou (−2,0%).
- Filtro de momento nas compras do GA: +1,2% ao ano sobre a regra original (t = 1,7), mas tira só
  7,6% das compras e a regra filtrada segue −6,7% ao ano abaixo da carteira de todas as ações em
  2019–2026. Nos sinais reais, 24 de 90 compras estavam no terço de menor momento: acerto 25% e
  −3,24% por operação, contra 43,9% e +1,15% nas demais (amostra de poucas semanas).

## Filtro de momento no `ga_run.py`

O filtro acima está ligado na geração de sinais (`momentum_filter.py`, na raiz do repositório).
Em cada pregão as ações (classe `equity` em `ticker_metadata`; FIIs, ETFs e cripto ficam de fora)
são ordenadas pelo momento de 12 meses sem o último mês. Uma COMPRA de ação no terço inferior
vira MANTER, com o motivo no início de `recomendacao`. O percentil aparece na coluna
`momento_12m_pct` do arquivo de aplicação (vazio quando não há 252 pregões ou menos de 15 ações
ranqueadas). O filtro só rebaixa compras: vendas e manutenções não mudam.

Para desligar: `GA_MOMENTUM_FILTER=0`.
