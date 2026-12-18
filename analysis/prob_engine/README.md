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
Yahoo Finance (`yfinance`) e ficam em cache em `output/prob_engine_cache/` (ações suecas em
`output/prob_engine_cache_se/`). `--refresh-prices` baixa de novo os dois mercados.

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
- `stop_test.py`: a carteira de momento com stop por volatilidade (0,5, 1 e 1,5 desvio, e 1 desvio
  com alvo de 2x), checado na mínima de cada pregão, com saída no stop ou na abertura abaixo dele.
- `sweden.py`: 110 ações de grande e média capitalização de Estocolmo e o índice OMXS30, para
  repetir os testes de momento e de stop em outro mercado.
- `strategy_search.py`: busca pré-registrada de uma regra que funcione na Suécia. Nove regras só de
  preço, a medida (alfa contra todas as ações) e a nota de corte (Holm para 9 testes, alfa positivo
  em 2003–2010, 2011–2018 e 2019–2026, e na B3) foram fixadas no commit 3d6e388, antes da primeira
  rodada. Usa preços desde 2000 (`prepare_asset(..., start=)`); o OMXS30 no Yahoo começa em 2010,
  então o índice sueco é a média das ações da lista (`sweden.equal_weight_index`).
- `ga_filter_test.py`: regra de COMPRA do GA com e sem o terço de menor momento de 12 meses, no
  histórico (régua acima) e nos sinais reais de mar–abr/2026.
- `signal_history.py` e `signal_audit.py`: sinais do GA gravados no git e o que aconteceu depois.
- `report.py`: gera os JSON `{rows, meta}` que o painel lê, incluindo `plan` (stop e alvo por
  volatilidade), `ladder` (chance de tocar cada nível), `prices` (último ano com médias),
  `mom_years` (momento ano a ano), `stop_test` e `stop_pos` (teste de stop) e `se_test`,
  `se_years` e `se_skipped` (bolsa sueca), e `se_search*` e `se_lowbeta_now` (busca na Suécia).
- `dashboard/`: a página do painel (HTML + scripts), em cinco abas: Hoje (mercado, mapa e
  recomendações), Ativos (um ativo e a tabela de todos), O que funciona (veredictos e o placar de
  cada ideia na B3 e na Suécia), Testes (os 11 testes por tema) e Método. `tabs.js` cuida das
  abas, dos links `#id` e da impressão; `decide.js` desenha a camada de decisão e o placar.
- `dashboard/harness/`: verifica a página fora do artefato (`build_page.py` + `check.js`, com
  Playwright). Como rodar tudo localmente e publicar: `HANDOFF.md`.

## Recomendação e plano no painel

- Recomendação: só ações com 12 meses de preços, pelo terço de momento de 12 meses no último
  pregão (mesmo código do `ga_run.py`): superior = COMPRAR, meio = NEUTRO, inferior = EVITAR.
  FIIs, cripto e o índice ficam SEM SINAL: em FIIs o momento não funcionou (terço superior
  −2,2% ao ano, inferior −1,2%, diferença t = −0,35) e em cripto não há ativos para terços.
- Plano: entrada no fechamento, saída no fim do prazo (a regra testada), posição = 1% ÷ oscilação
  típica (1 desvio = volatilidade diária prevista × √prazo). Como o teste de stop custou retorno,
  o painel não sugere stop fixo: mostra um stop de proteção opcional de 1,5 desvio
  (`PLAN_DEFAULT` em `report.py`), a chance de ele ser tocado no prazo (`p_stop_any`) e quanto
  cada largura custou na carteira de momento. O JSON `plan` mantém k ∈ {0,5; 1; 1,5} com alvo de
  2 × o stop e a chance de cada saída, de todos os dias do histórico reescalados pela
  volatilidade de hoje. O retorno médio histórico (`ev`) fica no JSON mas não aparece no painel:
  nenhum teste mostrou que ele prevê o resultado.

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
- Stop na carteira de momento (2011–2026, mediana das 20 datas, contra a mesma carteira sem
  stop): na B3, −9,6% ao ano com 0,5 desvio, −3,9% com 1 desvio (pior nas 20 datas) e −1,8% com
  1,5 desvio; 1 desvio com alvo de 2x, −4,4%. Na Suécia, −11,9%, −6,2%, −3,4% e −7,2%. Quanto
  mais curto, pior. O stop de 1 desvio cortou a queda máxima na B3 (−40,9% → −28,5%, quase toda
  do crash de out/2026), mas não na Suécia (−36,3% → −37,0%), e em 2011–2018 a piorou. 56% das
  posições stopadas na B3 (60% na Suécia) terminariam o prazo acima do preço de saída.
- Bolsa sueca (106 ações, 83 com preços desde 2011): o momento de 12 meses não se repetiu.
  Terço superior 0,0% ao ano acima da média (t = −0,03), diferença entre terços +1,9% (t = 0,61),
  acima da média em 10 de 16 anos; +1,5% em 2011–2018 e −1,5% em 2019–2026. A regra de COMPRA do
  GA também ficou abaixo da média (−4,4% ao ano em 2019–2026). Por isso a recomendação de
  momento é tratada como sinal moderado.
- Busca na Suécia (2003–2026, 82 ações na mediana): só o terço de menor beta passou. Alfa de +4,8%
  ao ano (t = 3,98; o limite de Holm era 2,77), positivo nos três períodos (+6,5%, +3,9%, +4,4%) e
  na B3 (+4,5%, t = 2,3). Com o OMXS30 real em 2013–2026: +5,2% (t = 3,1). Janelas de 126 e 504
  pregões, quinto e metade de menor beta dão o mesmo sinal nos dois mercados. O ganho é de risco,
  não de retorno: na Suécia, 18,9% contra 17,9% ao ano, volatilidade 15,1% contra 18,7%, queda
  máxima −41% contra −52%; perde nas altas fortes (2009: −19%; 2020: −12%). Baixa volatilidade
  ficou perto (t = 2,42), sem passar. Reversão de 1 mês foi o pior (−4,3% ao ano; −8,6% na B3), e
  índice acima da média de 200 só funcionou em 2003–2010.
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
