# Passagem: continuar a pesquisa no Mac

Para o próximo agente (ou para você). Tudo o que está aqui vale para o branch
`claude/youthful-bardeen-1azrnb`. Responda ao usuário em português.

## O pedido em aberto

> "Quero testar ainda mais estratégias tanto na Suécia quanto no Brasil, vale a pena fazer
> localmente no meu Mac?"

A resposta foi sim, mas pelo cache de preços e por dados melhores, não pela velocidade. Este
documento leva a pesquisa para o Mac.

Em 2026-12-18 o segundo lote foi pré-registrado (`3cca125`), aprovado pelo usuário e rodado no
Mac: é o teste 12, `strategy_search2.py` (seção "Segundo lote"). Nenhum candidato passou.
No mesmo dia ele foi para o painel (aba Testes, `#teste-busca2`), com o placar e o cartão do
beta baixo medidos acima do caixa.

Depois o usuário pediu "muito mais métodos", sobretudo para a Suécia, e um painel separado
para cada mercado. O terceiro lote (teste 13, 23 métodos em dois mercados, `strategy_search3.py`)
foi pré-registrado em `d0f78fd`, aprovado e rodado no mesmo dia: passaram 3 métodos na Suécia
e 2 na B3 (seção "Terceiro lote"). Os dois painéis foram publicados em seguida.

Em 2026-12-19 o usuário pediu ainda mais métodos ("mesmo que exija mais tempo e processamento"),
o painel sueco no mesmo formato do brasileiro, melhorias nos dois e **nada de outros países**:
"só estou interessado na Suécia e no Brasil por enquanto". O quarto lote (teste 14, 68 métodos
por mercado, `strategy_search4.py`) foi pré-registrado em `fcfabe8`, aprovado e rodado: 6
métodos de baixo risco passaram na Suécia e nenhum na B3 (seção "Quarto lote"). Os dois painéis
passaram a sair de um só modelo e ganharam a carteira do mês, o acompanhamento real, o placar
dos 68 métodos e um explorador de métodos.

Ainda em 2026-12-19 o usuário pediu: "Inclua mais métodos para buscar resultados melhores na
Suécia". O quinto lote (teste 15, `strategy_search5.py`, só Suécia) foi pré-registrado em
`1382f53`, aprovado e rodado: 34 métodos novos julgados junto com os 68 do teste 14, 102 ao
todo. Passaram 33 (27 novos); nenhum rende comprovadamente mais que a correlação baixa, mas a
mistura dos 6 aprovados do teste 14 tem o mesmo ganho com menos risco e virou o método do
painel sueco (seção "Quinto lote"). A B3 continua no teste 14.

Depois, no mesmo dia, o usuário pediu: chances úteis ("passar do objetivo e não acionar o
stop"), um ranking das ações de maior potencial, proteção contra ações abaixo de uma média,
o estágio para o momento de compra, e "na prática vou comprar algumas poucas ações entre as
melhores classificadas e nunca uma carteira inteira". Pediu também um painel só, com Brasil e
Suécia. O sexto lote (teste 16, `strategy_search6.py`) foi pré-registrado em `cdae278`,
aprovado e rodado (seção "Sexto lote"). Os dois painéis viraram um só, no endereço do da B3,
com um botão de mercado e o ranking para poucas ações no topo da aba Hoje.

Em seguida o usuário pediu o ranking "da melhor ticket a se comprar, com maior retorno previsto,
maior taxa de sucesso e menor risco primeiro" (a nota de compra, sem teste), depois "investigue
mais métodos e verifique se há estratégia melhor" e "verifique se alvo e stop estão bem
definidos". O sétimo lote (teste 17, `strategy_search7.py`) foi pré-registrado em `315bd63`,
aprovado e rodado (seção "Sétimo lote"). Antes da rodada o usuário escolheu a ordem do painel:
a regra aprovada de maior t; sem aprovada, a nota de compra acima da média de 200.

Depois o usuário perguntou: "Por que investir em ticker com mais chance de stop que alvo?
Estratégia deve ser clara". O cartão do topo da aba Hoje virou a estratégia de cada mercado em
passos, com a resposta: o alvo fica duas vezes mais longe que o stop, então o stop é mais
provável em qualquer ação; o que decide é o resultado médio (na B3, de cada 100 compras, 7
alvos de +19,8%, 27 stops de −9,6% e 66 saídas no prazo de +3,5%: +1,17% por compra). Com o
alvo à mesma distância do stop o alvo fica mais provável, mas o teste 17 mostrou que rende menos.

Em seguida o usuário pediu: "Quanto cada estratégia rende ao ano em percentual? Deixe essa
informação clara. Busque mais alternativas para maximizar risco retorno". O rendimento anual
de cada regra (composto, 2016–2026 e metades), com oscilação, Sharpe e pior queda, sai de
`strategy_returns.py` e foi para o painel (seção "Rendimento ao ano"). O oitavo lote (teste 18,
`strategy_search8.py`), sobre como montar a carteira para mais retorno por risco, foi
pré-registrado em `3373783` e aprovado; o usuário escolheu que o cartão mostre a aprovada de
maior Sharpe. Rodado no mesmo dia (seção "Oitavo lote"): na Suécia o cartão passou a ser 5
ações por chance + nota do método com pesos pelo inverso do risco; na B3 nada passou.

Depois o usuário pediu: "busque estratégias melhores para a B3". O nono lote (teste 19,
`strategy_search9.py`, só B3) saiu da escolha de ações: Brasil (BOVA11), S&P 500 em reais
(IVVB11), ouro (GOLD11) e CDI, com e sem momento, de 2006 a 2026. Pré-registrado em `c4a034f`,
aprovado e rodado (seção "Nono lote"); o usuário escolheu que a aprovada de maior Sharpe vá para
o cartão da B3.

## Onde parou

- **O painel único (B3 e Suécia):** artefato do tipo Data, https://claude.ai/artifact/5gBmuNnaoauGYfqyoLB1bn
  (slug `25dd3395-8a10-49d1-9d84-6f9a934f9661`). O botão "Brasil (B3) | Suécia" muda o filtro
  `mk` da página.
- **O antigo painel da Suécia** (https://claude.ai/artifact/LTejuCDmXM5hDMeJyFE4n4, slug
  `9d963afe-9aca-4b57-a51f-3b3a15cfd249`) ficou parado no teste 15 e não é mais atualizado;
  só se apaga se o usuário pedir.
- **O formato:** cinco abas, as mesmas nos dois mercados.
  - Hoje: "O que fazer hoje" (`#ranking-poucas`), refeito em 2026-12-19 porque o usuário achou o
    painel confuso. Abre com a decisão numa frase (`pk-decision`), o porquê e a data da próxima
    revisão (`next_date` em `search8_state` e `search9_state`: 20 pregões depois do fechamento).
    Suécia: desde o teste 21, a aprovada de maior Sharpe das 118 (`t21_movel`: só ações que
    renderam mais que o caixa em 12 meses, as 5 de maior chance + nota do método, pesos pelo
    inverso do risco, stop móvel que começa na queda que 1 em 5 situações parecidas passou e sobe
    com o maior fechamento, conferido no fechamento, sem alvo). O `report.py` grava isso no
    `search8_state` sueco (`test` 21, `default_cond`, `default_plan`) e os números no
    `search11_verdict`; o `picks.js` lê a linha do cartão com `cardOf`. A coluna "Ordem de
    compra" mostra a ordem do teste 23 (`search13_state`; antes dele, a do teste 21): 1 desvio
    diário abaixo do fechamento na Suécia e 0,75 na B3, a fechamento × exp(−k × desvio); sem
    execução, compra no fechamento. Logo abaixo, recolhido, "Qual preço pôr na oferta"
    (`#melhor-oferta`) traz a curva do teste 23. "Como ler os números" explica
    nota, chance, desvio, stop, Sharpe, t e corte. A aba "O que funciona" abre com o mapa das 118
    regras (`#mapa-regras`: rende ao ano contra pior queda, cor pelo resultado). A tabela (`pk-top`, só na
    Suécia) dá, por ação, o peso, a compra, o stop e o alvo (ou o prazo, sem alvo) com preço e
    distância, por que está na lista (a nota da ordem, `pct_key`, e as duas
    posições que a formam, `pct_palvo` e `pct_metodo`) e como a regra foi com essa ação em
    2016–2026 (`search8_history`, refeito para a regra do teste 20 com o painel
    `output/strategy_search10/panel_Suécia.pkl`: resultado médio por compra depois de custos,
    ganhos, compras, parte dos pregões, alvo e stop). B3: a aprovada do teste 19 (10 ações de maior momento, ou
    IVVB11, ou CDI: o melhor em 12 meses), com o rendimento de 12 meses de cada opção
    (`pk-alloc`); quando a escolha são as ações, cada uma vem com o histórico de
    `search9_history`. Depois, recolhidos: "Como o método escolhe e o que pesa"
    (`#como-funciona`: `pk-method` e `pk-why`) e "Quanto rendeu e quão confiável é"
    (`#quanto-rendeu`: `pk-strategy`, com o aviso dos sobreviventes na B3). O ranking completo
    fica recolhido em `#ranking-todas` (`picks_ranked`) e segue a regra do cartão (pedido do
    usuário: "Ranking de ações precisa ser coerente com o hoje. Revise notas"). Na Suécia, a
    mesma ordem, o mesmo filtro e a mesma nota do cartão; na B3, a parte de ações da regra do
    teste 19 (alta de 12 meses, só a lista do teste 19, sem ETFs), com o aviso de que hoje a regra
    está no CDI. A nota é uma só: a posição na ordem escolhida, de 0 a 100. Desde 2026-12-19 (pedido:
    "dashboard ainda precisa ser reformulado") a aba Hoje tem só esse cartão. Os cartões do
    mercado (`#mercado`) e o mapa das ações (`#mapa`) do método anterior foram para o fim da aba
    Ativos, recolhidos em `#metodo-anterior`. A carteira do mês dos testes 14 e 15 e o
    acompanhamento real (`#carteiras-anteriores`) foram para o fim da aba Testes. A frase do topo
    (`page-lede`, em `search4.js`) diz a decisão de hoje: as ações que a regra compra ou, na B3,
    onde a regra fica e por quê. O sinal por ação desses
    métodos (COMPRAR, NEUTRO, EVITAR) virou "Sinal do método anterior", e o cartão de cada ativo
    diz antes o que a regra de hoje faz com ele.
  - Uma conta só diz o que a regra de hoje faz com cada ação: o cálculo `today_rule` (em
    `picks.js`: posição na ordem da regra, nota, compra e peso, ou o motivo de ficar fora). O
    cartão, o ranking da aba Hoje, a lista da aba Ativos (coluna "Regra de hoje", que é a ordem
    padrão: `sort` = `hoje_ord` no documento `dash/params` do artefato e no `PA.params`) e o
    cartão de cada ativo leem dele. Motivo: o usuário viu a TELIA em primeiro na lista de ativos,
    que estava na ordem da nota do método antigo, e fora do cartão (ela é a 9ª da regra, nota 79,
    porque a chance de alta é baixa).
  - Ativos: no alto do cartão do ativo, o que a regra de hoje faz com ele (`reco-card`) e o
    plano da regra (`#plano`, `plan-cards` em `decide.js`): quanto do dinheiro, a ordem de compra
    (a do teste 23), o stop móvel e a saída. Para uma ação fora da compra, só "nada hoje" (antes
    o plano genérico mostrava "Entrada (fechamento de …)", o que o usuário estranhou). Depois o
    gráfico de preço; as chances do motor, a escada, a faixa e a grade ficam recolhidas em
    `#motor`. No fim, a lista de todos os ativos e o recolhido `#metodo-anterior`.
  - O que funciona: veredictos, placar dos métodos do teste que manda no mercado (`#placar`:
    os 68 do teste 14 na B3, os 102 do teste 15 na Suécia), explorador de um método
    (`#explorar`) e outras ideias.
  - Testes: esse teste aberto (`#teste-busca4` na B3, `#teste-busca5` na Suécia, com a tabela
    de vizinhos), depois os anteriores.
  - Método.

  A página sai de `dashboard/page.html` com `python dashboard/pages.py`, que escreve
  `index.html` com os dois mercados: cada `{{chave}}` vira as palavras dos dois em `<span
  data-mk="B3">` e `<span data-mk="SE" hidden>`, e os blocos `<!--b3-->`/`<!--se-->` marcam os
  seus elementos. `pa.js` mostra só o mercado do filtro `mk` (o que está `hidden` não carrega
  nem desenha). Cada linha de dado tem o mercado na coluna `mk`; `PA.rows` devolve só as do
  mercado escolhido, `PA.v` põe `mk` na marca, `PA.MK` (e o substituto `PA.mk`) é o cadastro
  do mercado da hora, e `PA.setParams` guarda ativo, método e carteira por mercado
  (`se_ticker` etc.). `PA.MK.s` diz de onde vêm os dados do teste (`search4` na B3, `search5`
  na Suécia). A página sai com os atributos entre aspas simples, salvo `<script>`, `<link>` e
  `<meta>`: assim ela cabe numa escrita sem quase nada a escapar.
- **Testes já feitos** (números 2011–2026 salvo indicação, depois de custos):

| Ideia | B3 | Suécia | Situação |
|---|---|---|---|
| Momento 12m, terço superior − inferior | +9,8%/ano (t 2,19) | +1,9% (t 0,61) | só na B3; é a base das recomendações |
| Beta baixo (busca, alfa vs. todas as ações) | +4,5% (t 2,31) | +4,8% (t 3,98), 2003–2026 | **passou**; ganho vem de menos risco |
| Beta baixo, alfa acima do juro (teste 12, checagem) | +0,8% (t 0,39) | +4,5% (t 3,73) | na B3 quase todo o alfa era o CDI que a régua não descontava |
| Baixa volatilidade | +3,9% (t 2,35) | +2,7% (t 2,42) | quase (t abaixo do corte 2,73) |
| Outras 7 regras da busca | — | — | não passaram (`strategy_search.py`) |
| Regra de COMPRA do GA, 2019–2026 | −7,2% (t −1,65) | −4,4% (t −1,23) | perdeu nos dois |
| Filtro de momento no GA | +1,2% (t 1,72) | não testado | ajuda pouco; já ligado no `ga_run.py` |
| Stop de 1 desvio na carteira de momento | −3,9% (t −1,84) | −6,2% (t −3,21) | custou retorno |
| Volatilidade de hoje para medir risco | Brier +4,0% | não testado | funciona |
| Prever direção (IC 20 pregões) | 0,011 (t 0,90) | não testado | não funciona |
| Teste 12: beta baixo + momento (B3 principal) | −1,0% (t −0,30) | +5,7% | não passou |
| Teste 12: beta baixo + momento (Suécia principal) | −1,0% | +5,7% (t 2,67), 2003–2026 | não passou: Holm e subperíodos ok, mas negativo na B3 |
| Teste 12: momento nos EUA / Alemanha + França | — | — | não passaram: +0,8% (t 0,57) e +1,7% (t 1,13), 2003–2026 |
| Teste 13: momento 12-1 | +4,4% (t 1,93) | não passou na triagem | **passou na B3**: México + Chile +4,9% (t 3,06) |
| Teste 13: momento 12-1 por volatilidade | +4,4% (t 1,96) | não passou na triagem | **passou na B3**: México + Chile +4,1% (t 2,58) |
| Teste 13: rotação de momento com MM200 do índice | +1,7% (t 0,44) | +8,6% (t 2,89), 2003–2026 | **passou na Suécia**: nórdicos +13,3% (t 4,08) |
| Teste 13: beta baixo + momento | −1,0% | +5,7% (t 2,67) | **passou na Suécia**: nórdicos +7,9% (t 3,90) |
| Teste 13: beta baixo | +0,8% | +4,5% (t 3,73) | **passou na Suécia**: nórdicos +3,5% (t 3,05) |
| Teste 14: correlação baixa com o mercado | +1,9% (t 0,98) | +5,7% (t 4,06; corte 2,95) | **aprovado na Suécia**; é o método do painel sueco |
| Teste 14: outros 5 de baixo risco | — | +4,4% a +7,7% (t 3,54 a 3,88) | **aprovados na Suécia** |
| Teste 14: melhor da B3, momento 12 meses com o último | +5,4% (t 2,41; corte 3,03) | +0,9% | nenhum dos 68 passou na B3 |
| Teste 15: mistura dos 6 aprovados do teste 14 | — | +6,0% (t 4,80; corte 3,00) | **aprovado na Suécia**; é o método do painel sueco |
| Teste 15: outros 26 novos aprovados | — | +1,4% a +8,5% (t 2,95 a 4,67) | **aprovados**; nenhum bate a correlação baixa com t ≥ 1,5 na diferença |
| Teste 16: 3 primeiras por chance + nota do método, sem filtro | +16,9% (t 2,32; corte 2,26) | +9,5% (t 1,66) | **aprovado na B3**; quase tudo em 2016–2020 |
| Teste 16: 5 primeiras por chance + nota do método, sem filtro | +10,1% (t 1,90) | +8,4% (t 2,04; corte 1,79) | **aprovado na Suécia** |
| Teste 16: só a chance de bater o alvo, ou os filtros de média e estágio | — | — | não ajudaram (IC da chance −0,006 e +0,005) |
| Teste 17: as 60 regras de poucas ações (26 do teste 16 + 34 novas) | nenhuma (corte 2,51); a melhor, 3 por momento de 12 meses, +18,3% (t 2,36) | 5 por chance + nota segue aprovada (t 2,04; corte 2,03) | a regra aprovada da B3 no teste 16 deixou de ser |
| Teste 17: nota de compra (o pedido do usuário) | −3,2% a −5,5% (t −0,7 a −1,2) | +0,2% a +2,1% (t 0,1 a 0,6) | não passou; ~20 pontos ao ano abaixo da aprovada na B3 |
| Teste 17: 16 outros planos de alvo e stop | nenhum (corte 2,87) | nenhum (corte 1,99) | o plano atual fica; mais curtos foram piores |
| Teste 20: 5 condições de compra × 6 planos de saída, na regra base | nenhuma (corte 2,61) | 14 aprovadas (corte 2,12); a melhor por Sharpe, +16,7%/ano (t 2,79) | substituída no cartão pelo teste 21 |
| Teste 24: ideias do GA juntas com o stop móvel, e a largura do stop (8 regras) | Suécia: as 8 aprovadas, nenhuma com Sharpe acima do stop móvel sozinho; B3: nenhuma | — | o cartão segue com o stop móvel sozinho |
| Teste 23: 21 jeitos de mandar a ordem de compra | Suécia 7 aprovados, B3 2; ganho num platô de 0,25 a 1,5 desvio | — | **no cartão**: 1 desvio na Suécia, 0,75 na B3; sem execução, compra no fechamento |
| Teste 22: a regra da B3 com menos ações (5 regras) | as 5 aprovadas; a melhor por Sharpe, 3 ações, +30,4%/ano (t 3,45) | — | **no cartão da B3**: 3 ações quando o Ibovespa é o melhor |
| Teste 21: 8 ideias do GA na regra do cartão e 6 jeitos de mandar a ordem | nenhuma (corte 2,61); oferta 1 desvio abaixo aprovada | 5 aprovadas; a melhor por Sharpe, stop móvel, +16,3%/ano (t 2,75); oferta 1 desvio abaixo com compra no fechamento | **no cartão sueco**: stop móvel; a ordem é oferta 1 desvio diário abaixo do fechamento |

Os painéis leem esses números dos JSON; a tabela acima é só para orientação. Cada painel mostra
só o seu mercado. O veredito que vale para escolher ações agora é o do teste 14; os testes
anteriores ficam na aba Testes. Na Suécia vale o teste 15, que contém os 68 do teste 14.

## Configurar o Mac

Python 3.11 ou mais novo (aqui rodou em 3.13). O pacote só precisa de pandas, numpy, scipy e
yfinance; o `requirements.txt` da raiz traz bibliotecas de ML que esta pesquisa não usa.

```bash
git clone https://github.com/gcallj/test.git
```

```bash
cd test && git checkout claude/youthful-bardeen-1azrnb
```

```bash
python3 -m venv .venv && source .venv/bin/activate
```

```bash
pip install pandas numpy scipy yfinance pytest
```

```bash
python -m pytest tests/test_prob_engine.py tests/test_momentum_filter.py -q
```

Devem passar 100 testes (56 antes do teste 15, 69 antes do teste 16, 74 antes do teste 17, 78 antes do
teste 18, 81 antes do teste 19, 85 antes do cartão "O que fazer hoje", 87 antes do teste 20, 93 antes
do teste 21, 97 antes do teste 22, 98 antes do teste 23, 99 antes do teste 24). No Mac do usuário o `.venv` usa o Python
3.9.6 do sistema e funciona. Depois, a primeira rodada completa (baixa ~116 ativos da B3 e ~108
da Suécia desde 2000, uns 100 MB em CSV):

```bash
python -m analysis.prob_engine.report --out output/prob_engine_report --refresh-prices
```

Rode sempre da raiz do repositório (o `report.py` importa `momentum_filter` da raiz).

- Os preços ficam em `output/prob_engine_cache` (B3), `output/prob_engine_cache_se`
  (Suécia), `output/prob_engine_cache_us` e `_eu`; os juros do caixa, em
  `output/prob_engine_rates`. Desde o teste 12, `--refresh-prices` atualiza também os EUA, a
  Europa e os juros, e o relatório inteiro grava `search2*.json`. Sem `--refresh-prices`, as
  rodadas seguintes usam o cache e não tocam no Yahoo.
- `output/` está no `.gitignore`: **nunca commitar**. Manter esses arquivos é justamente a
  vantagem de rodar no Mac.
- Para pular a validação walk-forward, que é a parte lenta, quando só a busca mudou:
  `--walkforward output/prob_engine_report/wf.pkl` (e `--signals output/prob_engine_report/signals.pkl`
  se o arquivo existir).
- Tempos aqui: busca ~2 min, relatório inteiro ~12 min.

## Como o código está organizado

Tudo em `analysis/prob_engine/`. O `README.md` da pasta tem o detalhe.

- `data.py`, `universe.py`: download e cache dos preços da B3 e a lista de ativos.
- `features.py`: limpeza; corta os preços em `ANALYSIS_START = 2010-01-01`, salvo quando
  `engine.prepare_asset(..., start=...)` pede outro início (a busca usa 2000).
- `stage_rule_test.py`: a **régua** usada por todos os testes de carteira: troca a cada
  20 pregões, entrada no fechamento seguinte, 0,275% de custo por lado, todas as 20 grades de
  datas (o resultado é a mediana; o intervalo vai da pior à melhor grade).
- `momentum_test.py`, `ga_filter_test.py`, `stop_test.py`, `sweden.py`: testes 8, 7, 11 e 9.
- `strategy_search.py`: a busca pré-registrada (teste 10). É o modelo para o próximo lote.
- `strategy_search2.py`: o segundo lote (teste 12). Roda sozinho, fora do `report.py`, em
  cerca de 1 minuto, e grava CSVs em `output/strategy_search2/`:
  `python -m analysis.prob_engine.strategy_search2`.
- `rates.py`: juros do caixa (CDI do SGS 12, Riksbank, T-bill `^IRX`, depósito do BCE), em
  `output/prob_engine_rates`.
- `markets.py`: EUA (lista do S&P 100) e Alemanha + França (DAX 40 + CAC 40), em
  `output/prob_engine_cache_us` e `output/prob_engine_cache_eu`; desde o teste 13, também os
  grupos de confirmação "Nórdicos" (Noruega, Dinamarca, Finlândia) e "América Latina"
  (México, Chile), por `load_pool`.
- `strategy_search3.py`: o terceiro lote (teste 13). `today(name)` dá a carteira de cada
  método aprovado no último fechamento. `report.py` grava os conjuntos `search3*` dos dois
  painéis: `output/prob_engine_report` (B3) e `output/prob_engine_report_se` (Suécia).
- `strategy_search4.py`: o quarto lote (teste 14), só B3 e Suécia. Roda em menos de 1 minuto:
  `python -m analysis.prob_engine.strategy_search4` (CSVs em `output/strategy_search4/`). A
  classe `Market` e `picks_at` dão a carteira de cada um dos 68 métodos numa data, só com dados
  até ela (usados pelo painel e pelo acompanhamento, não pelo teste).
- `strategy_search5.py`: o quinto lote (teste 15), só Suécia, 102 métodos (os 68 do teste 14
  e 34 novos: carteiras pela covariância, a correlação baixa de outras formas, medidas novas
  de risco, combinações, aprendidos do passado e duas misturas) e 13 vizinhos só de
  checagem. Roda em cerca de 10 minutos: `python -m analysis.prob_engine.strategy_search5`
  (CSVs em `output/strategy_search5/`). Sua `Market` e `picks_at` dão a carteira dos 102 numa
  data; os otimizadores (`lw_cov`, `min_var`, `max_div`, `erc`, `hrp`) são numpy e scipy.
- `strategy_search6.py`: o sexto lote (teste 16), B3 e Suécia: as 3 ou 5 primeiras de um
  ranking, cada uma com alvo e stop pela volatilidade (o plano 1,0 desvio de 20 pregões do
  `report.py`). Calcula as chances do motor em todo pregão desde 2016 em processos paralelos:
  `python -m analysis.prob_engine.strategy_search6 --workers 8` (uns 15 minutos; CSVs e o
  `panel.pkl` em `output/strategy_search6/`). `--fake` roda num mercado inventado. `today()`
  dá o ranking do último fechamento, usado pelo painel. Os processos de cálculo aparecem como
  `spawn_main`; o principal fica parado esperando por eles, o que não é travamento.
- `strategy_search7.py`: o sétimo lote (teste 17). Reaproveita o painel do teste 16
  (`output/strategy_search6/panel.pkl`) e confere que as compras e as chances não mudaram;
  calcula as saídas dos 17 planos para cada compra e as chances do motor em cada plano nas
  datas da grade 0. `python -m analysis.prob_engine.strategy_search7 --workers 8` (uns 25
  minutos; CSVs em `output/strategy_search7/`); `--fake` roda em mercados inventados.
  `today()` dá o ranking do último fechamento com todas as notas e o plano escolhido.
- `strategy_search9.py`: o nono lote (teste 19, só B3): alocação entre Brasil, EUA, ouro e CDI e
  o momento de ações com a troca. `python -m analysis.prob_engine.strategy_search9` (cerca de um
  minuto, CSVs em `output/strategy_search9/`); `--fake` em preços inventados. `survivor_check` e
  `write_check` fazem a checagem dos sobreviventes; `write_today` refaz só a decisão de hoje.
- `track.py`: o acompanhamento real. A cada 20 pregões grava a carteira de cada método
  acompanhado (o do painel, os aprovados e os promissores) em
  `output/prob_engine_track/b3.csv` e `se.csv`; as linhas gravadas nunca mudam.
  Se uma atualização atrasar, as formações vencidas entram com as suas datas. Um método novo
  na lista entra na última formação só se ela está no último fechamento dos dados (a compra,
  e todo retorno dela, ainda desconhecidos); senão, na próxima. Na Suécia usa o `picks_at` do
  teste 15 (o mercado tem o seu), na B3 o do teste 14.
- `report.py`: roda tudo e grava um JSON `{rows, meta}` por conjunto de dados. `--market se`
  monta o relatório sueco completo (o mesmo motor, validação, momento e stops; sem GA, FIIs e
  cripto) em `output/prob_engine_report_se`; `--only-search4` refaz só o teste que manda em
  cada mercado (14 na B3, 15 na Suécia), as carteiras do mês e o acompanhamento dos dois;
  `--only-search5` faz o mesmo só para a Suécia. `_test(home)` diz qual teste manda.
  `--merge` escreve os dados do painel único em `output/prob_engine_report_all`: os de cada
  mercado juntos por nome (listas `B3_SETS` e `SE_SETS`), com `mk` em cada linha, mais o
  ranking de hoje (`picks`, do `strategy_search7.today`, com o plano aprovado ou o atual) e os
  testes 16 (`search6_*`) e 17 (`search7_verdict`, `search7_plans`, `search7_state`).
- `universe.py`: `load_universe_se()` monta o universo sueco (ações da lista e o OMXS30).
- `dashboard/`: os dois painéis e `dashboard/harness/`, o verificador local.
  - `page.html` é o modelo e `pages.py` escreve `index.html` (B3) e `se.html` (Suécia). Blocos
    entre `<!--b3-->` e `<!--/b3-->` (ou `se`) ficam só num deles;
  - `pa.css` é o estilo dos dois; `pa.js` tem os formatos, as marcas `PA.v` e o cadastro de
    cada mercado (`PA.MK`);
  - `app.js`, `tabs.js`, `detail.js`, `tests.js`, `rule.js` e `decide.js` servem aos dois;
    `search4.js` desenha o teste 14, a carteira do mês, o acompanhamento e o explorador;
  - só a B3 carrega `search2.js`; só a Suécia carrega `se.js`; os dois carregam `search3.js`.

## Regras para novas estratégias (as mesmas da busca)

1. **Antes de qualquer rodada**, escrever num módulo novo (por exemplo,
   `strategy_search2.py`) a lista de regras com um ajuste cada, a medida, os períodos e a nota
   de corte. Commitar esse arquivo antes de rodar. Uma emenda antes de ver resultados vai
   no docstring, com o motivo (como a do índice sueco em `strategy_search.py`).
2. **Medida:** alfa (intercepto da regressão) contra a carteira de peso igual de todas as
   ações do universo, na régua acima, com o t da mesma regressão. A partir do teste 12, o
   alfa é medido sobre o retorno **acima do juro local** (alfa de Jensen, `rates.py`). Com o
   caixa a zero, uma carteira de beta b ganha (1 − b) × CDI de alfa sem mérito nenhum.
3. **Nota de corte:** até o teste 13, correção de Holm pelo número de regras do lote a 5%,
   alfa positivo em cada subperíodo e repetição em outro mercado. Desde o teste 14, sem outros
   países: correção de Romano e Wolf a 5% sobre todas as regras do lote, no próprio mercado
   (`strategy_search4.romano_wolf`), mais alfa positivo em cada subperíodo. No teste 15 a
   família somou as regras já tentadas na Suécia (68 + 34): um lote novo é julgado junto com
   os anteriores.
4. Janelas e cortes vizinhos servem de **checagem**, não de escolha.
5. Contar tudo: uma regra que não passou entra no placar como "não passou". Não some.

## Segundo lote (teste 12): feito em 2026-12-18, nenhum candidato passou

Pré-registrado em `3cca125`, rodado logo depois com os preços até 17/12/2026. Alfa de Jensen
(acima do juro local), mediana das 20 grades. Holm para 4 candidatos: t acima de 2,50, 2,39,
2,24 e 1,96.

| Candidato | Mercado principal | Alfa (t) | Subperíodos | Repetição | Resultado |
|---|---|---|---|---|---|
| Beta baixo + momento | B3 2011–2026 | −1,0% (−0,30) | +0,8 · −2,4 | Suécia +5,7% | não passou |
| Beta baixo + momento | Suécia 2003–2026 | +5,7% (2,67) | +3,1 · +6,8 · +6,8 | B3 −1,0% | não passou (só falhou na repetição) |
| Momento 12-1 | EUA 2003–2026 | +0,8% (0,57) | +0,2 · +0,5 · +1,1 | B3 +4,4% | não passou |
| Momento 12-1 | Alemanha + França 2003–2026 | +1,7% (1,13) | −0,3 · +2,4 · +2,4 | B3 +4,4% | não passou |

As checagens mostram o seguinte (não são resultado do lote):

- **CDI:** na B3, "beta baixo" cai de +4,5% (t 2,31) com o caixa a zero para +0,8% (t 0,39)
  acima do CDI. Na Suécia fica em +4,5% (t 3,73). MM200 e Halloween com CDI: −3,4% e −0,4%
  na B3, como o docstring previa.
- **Momento:** o terço superior só se destaca na B3 (+4,4%, t 1,93). O terço **inferior**
  perde nos quatro mercados: B3 −6,8% (t −2,83), Suécia −2,9% (−1,92), EUA −3,0% (−1,80) e
  Europa −5,0% (−3,04).
- **Beta baixo + momento contra beta baixo:** B3 −1,9%, Suécia +1,7% (t 1,05), EUA −1,4% e
  Europa +0,8%. O momento não acrescenta nada claro dentro do beta baixo.
- **Beta baixo fora da B3 e da Suécia:** Europa +4,4% (t 3,24), EUA +1,6% (t 1,17).

## Terceiro lote (teste 13): feito em 2026-12-18, 3 métodos passaram na Suécia e 2 na B3

Pré-registrado em `d0f78fd`, rodado logo depois com os preços até 17/12/2026. Alfa de Jensen
acima do caixa local, mediana das 20 grades, mesma régua dos testes anteriores.

- **Triagem no mercado de casa:** t ≥ 1,65 no período inteiro (B3 2011–2026, Suécia
  2003–2026) e alfa positivo em cada subperíodo.
- **Confirmação em mercados nunca usados:** Holm a 5% (bilateral) pelo número de sobreviventes
  da triagem, mais alfa positivo nos três subperíodos do grupo. B3 → México + Chile; Suécia →
  Noruega + Dinamarca + Finlândia. Os preços do grupo são divididos pelo caixa local.

| Mercado | Método | Casa: alfa (t) | Grupo: alfa (t) | Corte | Resultado |
|---|---|---|---|---|---|
| Suécia | Rotação de momento com MM200 do índice | +8,6% (2,89) | +13,3% (4,08) | 2,50 | passou |
| Suécia | Beta baixo + momento | +5,7% (2,67) | +7,9% (3,90) | 2,39 | passou |
| Suécia | Beta baixo | +4,5% (3,73) | +3,5% (3,05) | 2,24 | passou |
| Suécia | Baixa volatilidade | +2,4% (2,14) | +0,1% (0,05) | 1,96 | não passou |
| B3 | Momento 12-1 | +4,4% (1,93) | +4,9% (3,06) | 2,24 | passou |
| B3 | Momento 12-1 por volatilidade | +4,4% (1,96) | +4,1% (2,58) | 1,96 | passou |

Os outros 19 métodos de cada mercado pararam na triagem. Ressalvas:

- **Viés de sobrevivência:** só entram empresas listadas hoje, nos mercados de casa e nos
  grupos. A confirmação afasta o acaso, não esse viés, que favorece justamente o momento.
- **Rotação com MM200 na Suécia:** boa parte do alfa vem de 2003–2010 (as crises de 2008 e
  2011 passadas em caixa).
- **Beta baixo nos nórdicos** foi o mais fraco dos aprovados em 2019–2026.
- **Dados:** a Novo Nordisk tem preços dobrados no Yahoo em feriados dinamarqueses de 2003 a
  2010 (sem ela, os resultados nórdicos mudam até 0,6 ponto e os aprovados seguem aprovados).
  Ações que pagam dividendo em outra moeda (ABB, AstraZeneca, Evolution, Nordea) têm o retorno
  total subestimado.
- A lista da B3 inclui o IVVB11 (ETF do S&P 500), que entra na régua como uma ação.

Carteiras de hoje (fechamento de 17/12/2026; estão nos painéis, aba Hoje):

- **Suécia:** índice 3,7% acima da MM200, então a rotação está investida: CLAS-B, BRAV, CLA-B,
  LOOMIS, SOBI, SWED-A, ORES, SHB-A, SAVE e TELIA. Beta baixo + momento tem 12 ações; beta
  baixo, 35.
- **B3:** índice 8,0% abaixo da MM200. O momento 12-1 continua a base das recomendações.

Para refazer só os conjuntos do teste 13, com os preços em cache:
`python -m analysis.prob_engine.report --only-search3`.

## Quarto lote (teste 14): feito em 2026-12-19, 6 métodos passaram na Suécia e nenhum na B3

Pré-registrado em `fcfabe8` e aprovado pelo usuário antes da rodada. Preços até 17/12/2026 (a
rodada do teste) e 18/12/2026 na B3 (carteiras do painel).

- **68 métodos por mercado:**
  - os 23 do teste 13, que repetem os números do teste 13 com diferença menor que 2e-6;
  - 45 novos: momento de 3, 9 e 12 meses e 12-7, alta contínua, tendência regular, meses
    positivos, momento contra o caixa, 10 maiores, troca a cada 60 pregões, peso pelo risco,
    seis medidas novas de baixo risco, reversão de 1 semana, sazonalidade de 5 anos, dividendos
    pagos e crescendo, liquidez, médias de 50 e 200, máxima de 52 semanas, quatro combinações,
    seis regras de entrar e sair, um modelo ridge treinado só com o passado e "seguir o melhor
    dos últimos 5 anos".
- **Sem outro mercado para confirmar**, por pedido do usuário. A proteção contra a sorte vem da
  correção de Romano e Wolf a 5% sobre os 68 métodos de cada mercado: bootstrap estacionário
  de 20 mil sorteios, blocos de 6 períodos em média, o mesmo sorteio para as 20 grades e todos
  os métodos. Aprovado exige ainda alfa positivo em cada subperíodo. Promissor (10% de falsas
  descobertas) não é aprovação.

| Mercado | Método | Alfa ao ano (t; corte) | Subperíodos | Resultado |
|---|---|---|---|---|
| Suécia | Correlação baixa com o mercado | +5,7% (4,06; 2,95) | +7,8 / +4,5 / +5,3 | aprovado; o método do painel |
| Suécia | Beta baixo (3 anos, Frazzini-Pedersen) | +5,1% (3,88; 2,95) | +4,9 / +4,0 / +6,1 | aprovado |
| Suécia | Beta baixo com MM200 do índice | +7,4% (3,82; 2,94) | +16,8 / +4,3 / +1,0 | aprovado |
| Suécia | 10 de menor beta | +7,7% (3,78; 2,92) | +7,4 / +7,4 / +7,1 | aprovado |
| Suécia | Beta baixo | +4,5% (3,73; 2,92) | +5,9 / +3,8 / +4,0 | aprovado |
| Suécia | Beta baixo, troca a cada 60 pregões | +4,4% (3,54; 2,92) | +5,1 / +3,8 / +4,1 | aprovado |
| Suécia | Rotação com MM200 do índice | +8,6% (2,899; 2,904) | +17,4 / +5,3 / +1,7 | promissor (por 0,005 de t) |
| Suécia | Beta baixo + momento, beta de queda, volatilidade baixa | +2,4% a +5,7% | | promissores |
| B3 | Momento 12 meses com o último | +5,4% (2,41; 3,03) | +6,7 / +4,2 | o mais forte; não passou |
| B3 | Momento 12-1 (o do painel) | +4,4% (1,95; 3,03) | +5,3 / +3,9 | não passou |

- **Checagens dos aprovados suecos:** com o custo dobrado, o alfa fica entre +4,0% e +7,0%;
  com blocos de 3 ou 12 períodos, o p corrigido segue em 0,01 ou menos. Na B3 nenhum deles
  passa (t entre 0,03 e 1,10).
- **Probabilidade de overfitting (PBO):**
  - Suécia: 2,4%. O melhor numa metade do histórico fez +9,6% ao ano lá e +5,5% na outra metade.
  - B3: 27,4%, com +6,7% caindo para +3,0%.
- **Aprendido do passado:** o modelo ridge não acrescentou nada (Suécia t 0,14; B3 1,03).
  "Seguir o melhor dos últimos 5 anos" teve t 2,72 na Suécia, mas perdeu em 2019–2026.
- **Ressalvas:** tudo é dentro da amostra, nos mesmos anos dos testes anteriores. Só entram
  empresas listadas hoje. O beta baixo já tinha passado nos testes 10, 12 e 13 na Suécia, então
  o teste 14 confirma uma família já conhecida, não uma descoberta nova.

Carteiras do mês (aba Hoje de cada painel):

- **Suécia** (fechamento de 17/12/2026): correlação baixa, 35 ações a 2,9% cada.
- **B3** (18/12/2026): sem método aprovado, o painel segue o momento 12-1 de antes, 26 ações a
  3,8% cada. A recomendação por ação (COMPRAR, NEUTRO, EVITAR) continua vindo do ranking do
  `ga_run.py` (`momentum_filter.py`), que pede 12 meses de preços e deixa de fora ETFs e FIIs.
  A carteira do mês pede 3 anos de pregão, como o teste, e por isso difere em poucas ações (o
  IVVB11 está na carteira e não no ranking).

O acompanhamento real começou com essas carteiras. A próxima formação é por volta de
14/01/2027 na Suécia e 15/01/2027 na B3.

## Quinto lote (teste 15): feito em 2026-12-19, 33 métodos passaram na Suécia

Pré-registrado em `1382f53` e aprovado pelo usuário antes da rodada. Preços suecos até
17/12/2026. Mesma régua e mesmos 20 mil sorteios do teste 14; a família é a de 102 (68 + 34),
e o corte de t ficou entre 2,91 e 3,00.

| Método | Alfa ao ano (t) | Subperíodos | Contra a correlação baixa | Resultado |
|---|---|---|---|---|
| Mistura dos 6 aprovados do teste 14 | +6,0% (4,80) | +8,0 / +4,8 / +4,8 | +0,1% (t 0,14) | aprovado; o método do painel |
| Correlação baixa com folga para ficar | +5,4% (4,67) | +7,0 / +5,1 / +4,0 | −0,3% | aprovado; troca 7% por mês, metade da original |
| Correlação baixa, peso pelo inverso do risco | +6,1% (4,66) | +7,9 / +4,8 / +5,7 | +0,3% | aprovado |
| Correlação em cada faixa de volatilidade | +6,0% (4,46) | +7,8 / +5,8 / +4,3 | +0,3% | aprovado |
| Mínima variância com média de 200 | +8,2% (4,45) | +17,8 / +4,6 / +2,0 | +2,5% (t 1,24) | aprovado; ganho concentrado em 2003–2010 |
| Máxima diversificação | +6,7% (4,22) | +6,6 / +5,3 / +7,5 | +0,9% | aprovado |
| Correlação baixa (a de antes) | +5,7% (4,08) | +7,7 / +4,5 / +5,3 | — | aprovado |
| 10 de menor correlação | +8,5% (3,30) | +9,0 / +6,3 / +9,6 | +2,8% (t 1,43) | aprovado; o maior alfa |
| Rotação com média de 200 | +8,6% (2,89) | +17,4 / +5,3 / +1,7 | | promissor de novo |

- **Leitura:** o baixo risco passou de muitas formas (27 dos 34 novos), mas nenhum método
  rende comprovadamente mais que a correlação baixa: o maior t da diferença é 1,43. A mistura
  ganha no t porque tem menos risco (beta 0,69 contra 0,85, queda máxima −37% contra −42%,
  Sharpe 1,24 contra 1,16), não porque rende mais.
- **Liquidez:** a correlação baixa entre os dois terços mais negociados rende só +1,0% (t 0,62).
  O ganho vem das ações menos negociadas da lista (até 36 milhões de coroas por dia hoje). Para
  um investidor pessoa física elas são negociáveis, mas é onde o viés de sobrevivência pesa mais.
- **Os 68 do teste 14** dão os mesmos números com o mesmo código e os mesmos preços (diferença
  de 1e-16, conferida). Os publicados no teste 14 diferem até 0,19 no t (ml_ridge) porque os
  preços suecos foram baixados de novo às 00:23 de 19/12, depois daquela rodada (00:13). Dois
  métodos antigos viraram promissores (cinco notas juntas, rotação por momento/volatilidade) só
  porque o Benjamini-Hochberg fica mais frouxo com muitos aprovados na família.
- **Checagens:** PBO 5,3% (melhor numa metade +10,4%, na outra +5,1%). Os vizinhos da correlação
  baixa (janelas de 6 meses a 3 anos, quinto, metade, 20 ações) ficam entre +4,1% e +7,1%
  (t 3,56 a 4,28): o resultado não depende da janela.
- **Ressalvas:** os 34 foram escolhidos sabendo que o baixo risco tinha passado; as duas
  misturas usam os vencedores do teste 14. Tudo é dentro da amostra.

Carteira do mês sueca (17/12/2026): a mistura tem 53 ações, de 0,5% a 4,0%; inclui as 35 da
correlação baixa. O acompanhamento passou a seguir 42 métodos na Suécia (o do painel, os
aprovados e os promissores); os novos entraram na formação de 17/12, cuja compra ainda não
estava nos dados.

## Sexto lote (teste 16): feito em 2026-12-19, uma regra passou em cada mercado

Pré-registrado em `cdae278` e aprovado pelo usuário antes da rodada. B3 até 18/12/2026, Suécia
até 17/12/2026, sinais a cada 20 pregões desde 2016 (20 grades), contra comprar qualquer ação
com o mesmo plano. 26 regras por mercado: quatro ordens (chance de bater o alvo antes do stop,
retorno esperado do plano, nota do método, chance + nota), três filtros (nenhum, média de 200,
média de 200 + estágio de compra), 3 ou 5 ações, e as duas regras só de filtro.

| Mercado | Regra | Alfa ao ano (t; corte) | Metades | Bateu o alvo (qualquer ação) | Resultado |
|---|---|---|---|---|---|
| B3 | 3 primeiras por chance + nota, sem filtro | +16,9% (2,32; 2,26) | +27,2 / +4,1 | 7,6% (7,2%) | aprovada; a ordem padrão do ranking |
| B3 | a mesma com a média de 200 | +14,2% (2,06) | +27,8 / +3,8 | 6,9% | não passou |
| B3 | 3 primeiras pela nota do método (momento) | +13,2% (1,80) | +23,5 / +5,6 | 9,1% | não passou |
| Suécia | 5 primeiras por chance + nota, sem filtro | +8,4% (2,04; 1,79) | +10,0 / +6,5 | 7,5% (6,0%) | aprovada; a ordem padrão |
| Suécia | 5 primeiras pela nota, com a média de 200 | +8,3% (1,78) | +6,2 / +7,4 | 7,2% | promissora (por 0,01 de t) |

- **A chance sozinha não escolhe:** ordenar só pela chance de bater o alvo deu t de 0,3 a 1,6;
  a correlação de ordem entre a chance e o resultado foi −0,006 (B3) e +0,005 (Suécia). A
  chance prevista está mal calibrada para este plano: na B3, 11% previstos viraram 7% de fato.
  O que a combinação aprovada tem de bom vem sobretudo da nota do método.
- **Os filtros não ajudaram:** "todas acima da média de 200" −1,4% (B3) e −0,1% (Suécia);
  "todas no estágio de compra" −4,0% e +0,8%. Com eles, as 3 primeiras renderam menos.
- **O plano contra segurar:** sair no alvo ou no stop rendeu 0,06 (B3) e 0,22 (Suécia) ponto
  percentual a menos por compra do que segurar 20 pregões.
- **Ressalvas:** na B3 o ganho da regra aprovada veio quase todo de 2016–2020; PBO 23% (B3) e 22%
  (Suécia); dentro da amostra; só empresas listadas hoje.

O ranking do painel abriu primeiro na regra aprovada de cada mercado, sem filtro, como a regra
fixada antes mandava. Depois o usuário pediu outra ordem: "da melhor ticket a se comprar, com
maior retorno previsto, maior taxa de sucesso e menor risco primeiro". Agora o ranking abre na
**nota de compra** (0 a 100): a média dos percentis do retorno esperado do plano, da chance de
bater o alvo antes do stop e do stop mais curto (o risco é a perda se o stop for acionado),
entre as ações acima da média de 200. Essa ordem **não foi testada**; o teste 16 só tem as
partes (retorno esperado sozinho e chance sozinha, nenhuma aprovada), e a frase acima da tabela
diz isso. A ordem aprovada (chance + nota do método) e as outras ficam no seletor; com elas, a
frase mostra o resultado do teste 16 para a ordem e os filtros escolhidos. O estágio fica numa
coluna (✓ de compra, ✗ topo ou queda) e num filtro desligado.

## Sétimo lote (teste 17): feito em 2026-12-19, nada novo passou

Pré-registrado em `315bd63` e aprovado pelo usuário antes da rodada. Mesmas compras e mesmo
painel de chances do teste 16 (o código confere que as compras e as chances são as mesmas).

**Parte 1, escolher poucas ações:** 34 regras novas por mercado, julgadas junto com as 26 do
teste 16 (60 por mercado). Corte de t: 2,51 na B3, 2,03 na Suécia.

| Mercado | Regra | Alfa ao ano (t) | Metades | Resultado |
|---|---|---|---|---|
| B3 | 3 primeiras por momento de 12 meses, sem filtro | +18,3% (2,36) | +35,3 / +6,7 | não passou; a de maior t |
| B3 | 3 primeiras por chance + nota (aprovada no teste 16) | +16,9% (2,32) | +27,2 / +4,1 | perdeu a aprovação com o corte maior |
| B3 | nota de compra, acima da média de 200, 3 ações | −3,9% (−0,71) | −3,1 / −5,5 | não passou; −20,5 pontos ao ano contra a aprovada do teste 16 (t −2,58) |
| Suécia | 5 primeiras por chance + nota, sem filtro | +8,4% (2,04) | +10,0 / +6,5 | **aprovada** por 0,01 de t; a ordem padrão |
| Suécia | 5 primeiras pela nota do método, acima da média de 200 | +8,3% (1,78) | +6,2 / +7,4 | promissora |
| Suécia | nota de compra, acima da média de 200, 5 ações | +1,4% (0,42) | +4,5 / −2,4 | não passou |

- Nenhuma das 34 novas passou nem ficou promissora. Menor beta (Suécia, acima da média de 200)
  chegou a t 1,51; o índice acima da média de 200 piorou as duas regras em que foi aplicado.
- PBO: 8,8% na B3, 24,6% na Suécia.

**Parte 2, o alvo e o stop:** 16 planos contra o atual (stop de 1 desvio de 20 pregões, alvo 2×
o stop), em todas as ações. Nenhum passou: o plano atual fica.

- Com o atual, o alvo foi atingido em 7,3% (B3) e 6,2% (Suécia) das compras, o stop em 26,7% e
  28,9%; as outras venderam ao fim dos 20 pregões. Um preço sem tendência e com a mesma
  volatilidade bateria o alvo em 4,2% e o stop em 30,2%: o stop é atingido mais ou menos tanto
  quanto o acaso faria.
- Mais curtos foram claramente piores: stop de 0,5 desvio, alvo 1× o stop, ou −5%/+10%, de
  −2% a −11% ao ano contra o atual (t de −2 a −6,6). Ex.: −5%/+10% deu −8,0% ao ano na B3
  (t −4,58) e −3,2% na Suécia (t −2,08).
- Mais largos ou sem alvo foram um pouco melhores, sem prova: na B3 alvo 3× +1,0% (t 1,98,
  promissor) e só stop +1,0% (t 1,74, promissor); na Suécia stop de 1,5 desvio e alvo 3× +1,4%
  (t 1,30). Segurar sem alvo nem stop empatou com o atual (B3 t 0,03, Suécia t 1,11).
- As chances do motor batem na média (B3: alvo 5,9% previsto e 7,2% visto, stop 28,4% e 27,7%;
  Suécia: 6,3% e 6,0%, 28,2% e 29,1%), mas não separam as ações melhores das piores
  (correlação perto de zero em todos os planos) e exageram quando dão chance alta (Suécia: 22,8%
  previstos, 4,0% vistos, 125 compras).

Pela regra escolhida pelo usuário antes da rodada, o ranking abre na B3 na nota de compra acima
da média de 200 (nenhuma aprovada) e na Suécia nas 5 primeiras por chance + nota do método,
sem filtro. O plano segue o atual nos dois.

## Rendimento ao ano (2016–2026)

`strategy_returns.py` encadeia os períodos de 20 pregões de cada grade numa curva e dá o
rendimento composto ao ano, a oscilação ao ano, o Sharpe acima do caixa e a pior queda (mediana
das 20 grades), para 2016–2026 e as metades, ao lado de comprar qualquer ação com o mesmo
plano, do caixa e do índice (o Ibovespa inclui dividendos; o OMXS30 do Yahoo não).
`python -m analysis.prob_engine.strategy_returns` grava `output/strategy_search7/returns.csv`.

| | B3 | Suécia |
|---|---|---|
| Qualquer ação, mesmo plano | 14,7% ao ano (32,4% em 2016–2020, 1,3% em 2021–2026) | 4,0% (12,2% / −1,9%) |
| Caixa (CDI, juro do Riksbank) | 9,9% (7,8% / 11,6%) | 0,9% |
| Índice | Ibovespa 14,5% | OMXS30 sem dividendos 8,7% |
| A regra do cartão | nota de compra: 7,1% | 5 por chance + nota: 11,0% (23,5% / 3,9%), Sharpe 0,62 |
| A de maior Sharpe do teste 17 | 3 por momento 12 meses: 34,2% (76,7% / 6,8%), Sharpe 0,78 | 5 pela nota do método acima da média: 11,8%, Sharpe 0,66, pior queda −24,8% |

- Na B3, todas as regras de poucas ações renderam menos que o CDI em 2021–2026.
- As carteiras do mês (testes 14 e 15, outro período): B3 momento 12-1 18,1% ao ano em
  2011–2026 (todas as ações 13,9%, CDI 10,0%); Suécia, a mistura de baixo risco, 19,5% em
  2003–2026 com oscilação de 14,3% e Sharpe 1,24, o melhor risco-retorno de todos os testes.

## Oitavo lote (teste 18): feito em 2026-12-19, 5 regras novas aprovadas na Suécia

Pré-registrado em `3373783` e aprovado pelo usuário antes da rodada. As três ordens com mais
evidência (chance + nota do método, momento de 12 meses, nota do método) com 21 jeitos novos de
montar a carteira, julgadas junto com as 60 dos testes 16 e 17 (81 por mercado). O código
confere que as 60 antigas dão o mesmo t do teste 17. Corte de t: 2,55 na B3 e 2,10 na Suécia.

| Mercado | Regra | Rende ao ano (2016–2020 / 2021–2026) | Oscilação | Sharpe | Pior queda | t | Resultado |
|---|---|---|---|---|---|---|---|
| Suécia | 5 por chance + nota, pesos pelo inverso do risco | 11,7% (20,2 / 6,5) | 16,5% | 0,71 | −29,5% | 2,42 | **aprovada; o cartão** (maior Sharpe) |
| Suécia | 10 por chance + nota, pesos pelo inverso do risco | 10,7% (20,1 / 3,6) | 14,6% | 0,71 | −29,2% | 2,58 | aprovada (maior t) |
| Suécia | 10 e 8 por chance + nota, pesos iguais | 11,4% e 11,5% | 16,6% e 17,5% | 0,69 e 0,67 | −37,3% e −32,7% | 2,38 e 2,22 | aprovadas |
| Suécia | 10 por chance + nota, volatilidade-alvo de 15% | 9,9% | 15,2% | 0,64 | −32,8% | 2,20 | aprovada |
| Suécia | 5 por chance + nota, pesos iguais (a do teste 16) | 11,0% (23,5 / 3,9) | 19,1% | 0,62 | −37,2% | 2,04 | perdeu a aprovação (promissora) |
| B3 | 8 por chance + nota, pesos iguais | 24,1% (49,6 / 4,6) | 23,1% | 0,65 | −32,5% | 1,98 | não passou; a melhor nova |
| B3 | 10 por momento 12m, volatilidade-alvo | 16,8% (30,7 / 6,5) | 16,7% | 0,45 | −20,0% | 1,02 | não passou; a menor queda |

- Na Suécia, espalhar o dinheiro (mais ações e pesos pelo risco) melhorou o retorno por risco
  da ordem chance + nota e reduziu a pior queda de −37% para −29%. O momento não funciona lá
  (Sharpe 0,13 a 0,26).
- Na B3 nada passou; todas as regras renderam menos que o CDI em 2021–2026 (11,6% ao ano).
- O índice sueco do Yahoo não tem dividendos: o OMXS30 com dividendos deve ter rendido perto
  de 12% ao ano em 2016–2026 (8,7% de preço e uns 3% de dividendos), o mesmo que a regra
  aprovada.
- PBO: 11,6% na B3, 28,2% na Suécia.

O cartão da aba Hoje lê `search8_state` e `search8_verdict` (escritos por `report.py --merge`
quando existe `output/strategy_search8/verdict.csv`), com uma coluna de peso por ação. Depois de
atualizar os preços, rode também `python -m analysis.prob_engine.strategy_returns` antes do
`--merge`, para o rendimento anual da tabela do teste 17.

## Nono lote (teste 19): feito em 2026-12-19, B3, 2 regras aprovadas

Pré-registrado em `c4a034f` e aprovado pelo usuário antes da rodada. 15 regras com o que se
compra na B3 (Brasil = BOVA11, EUA = IVVB11, ouro = GOLD11, CDI) e as 10 ações de maior
momento, de 2006 a 2026; antes dos ETFs, os índices de origem com a taxa descontada (^BVSP,
^SP500TR e GC=F vezes o dólar BRL=X; preços em `output/prob_engine_assets`). Medida: alfa de
Jensen acima do CDI contra o Ibovespa; Romano e Wolf a 5% entre as 15 (corte 2,49 a 2,53) e as
duas metades (2006–2015, 2016–2026). FIIs ficaram de fora: o Yahoo tem cerca de metade dos
rendimentos deles (o HGLG11 aparece com 4% ao ano, contra 7 a 9% de verdade).

| Regra | Rende ao ano (2006–2015 / 2016–2026) | Sharpe | Pior queda | No CDI | t | Resultado |
|---|---|---|---|---|---|---|
| 10 de maior momento, ou EUA, ou CDI (o melhor em 12 meses) | 25,1% (27,5 / 22,4) | 0,65 | −28,3% | 20% | 3,22 | **aprovada; o cartão da B3** |
| 10 de maior momento | 19,5% (13,7 / 25,6) | 0,43 | −47,6% | 0% | 2,87 | aprovada |
| O melhor entre Brasil e EUA, se acima do CDI | 17,6% (20,5 / 14,9) | 0,43 | −20,8% | 20% | 2,09 | promissora |
| Cada um de Brasil, EUA e ouro só se acima do CDI | 13,2% | 0,30 | −13,2% | 47% | 1,42 | não passou |
| Referências: Ibovespa / EUA / ouro / CDI | 7,6% / 13,4% / 12,8% / 10,6% | 0,01 / 0,23 / 0,20 / — | −51% / −53% / −27% / 0 | | | |

- **Cuidado (checagem fora do teste, `survivor_check`):** a lista só tem empresas que existem
  hoje, com o mesmo peso. A média simples delas rendeu 18,4% ao ano (pior queda −44%), contra
  7,6% do Ibovespa: é daí que vem a maior parte do alfa das regras de ações, e isso não se repete.
  O momento acrescentou pouco (19,5%). O que se sustenta é a troca para EUA ou CDI: a média
  simples com a troca rendeu 23,0% com pior queda de −21,8%.
- O Ibovespa rendeu menos que o CDI em 2006–2026 (7,6% contra 10,6% ao ano).
- Hoje (18/12/2026) a regra do cartão está toda no CDI: em 12 meses o Ibovespa rendeu 4,2%, o
  S&P 500 em reais 9,6% e o CDI 14,4%.
- PBO 3,4%.

O cartão da B3 lê `search9_state`, `search9_verdict` e `search9_today` (escritos por
`report.py --merge` quando existe `output/strategy_search9/check.csv`); a tabela de ações com alvo
e stop fica para a Suécia. Para atualizar a decisão de hoje sem refazer o teste:
`python -c "from analysis.prob_engine import strategy_search9 as S; S.write_today(refresh=True)"`
e depois o `--merge`.

## Décimo lote (teste 20): feito em 2026-12-19, 14 regras novas aprovadas na Suécia, nenhuma na B3

Pedido do usuário depois do teste 19: alvo e stop a uns 5% estão perto demais, os níveis devem
vir da situação do momento, e é preciso avaliar mais métodos e condições mais favoráveis para
comprar. O pré-registro está em `strategy_search10.py` (o docstring é o registro). Rodar com
`python -m analysis.prob_engine.strategy_search10 --workers 8`, que usa os painéis do teste 16 e
grava os CSVs em `output/strategy_search10/`.

- **Regra base:** a do cartão sueco (`combo_todas_5_inv`). Entre as ações que cumprem a
  condição, entram as 5 de maior nota (chance do alvo + nota do método), com pesos pelo
  inverso do risco.
- **5 condições:**
  - `sempre`: sem condição;
  - `mercado`: o índice rendeu mais que o caixa em 252 pregões (senão, tudo em caixa);
  - `acao`: a ação rendeu mais que o caixa em 252 pregões;
  - `correcao`: a ação está acima da média de 200 e abaixo do fechamento de 5 pregões antes;
  - `motor`: o retorno esperado do motor é positivo.
- **6 planos:**
  - `atual`: stop de 1 desvio, alvo 2×;
  - `largo`: stop de 2 desvios, alvo 2×;
  - `analogos`: stop na queda que 1 em 5 situações parecidas passou em 20 pregões, alvo na
    alta que 1 em 5 alcançou (cada um entre 0,25 e 4 desvios);
  - `analogos_stop`: só esse stop, sem alvo;
  - `suporte`: stop 0,5% abaixo da mínima de 20 pregões (entre 0,5 e 3 desvios), alvo 2×;
  - `segurar`: sem stop nem alvo.
- **29 regras por mercado** (5 × 6, menos `sempre` × `atual`, que já é `combo_todas_5_inv`).
  São julgadas junto com as 81 dos testes 16 a 18, numa família de 110: Romano e Wolf a 5% e
  alfa positivo nas duas metades. O t das 81 tem de repetir o do teste 18, e a rodada confere.
- **Painel (fixado antes da rodada):** na Suécia, a aprovada de maior Sharpe das 110; na B3, o
  cartão continua o do teste 19.
- **Ensaio:** antes do commit, o código rodou de ponta a ponta em dois mercados inventados de
  30 ações (`--fake --draws 2000`; só o encanamento), com os níveis dos análogos em 24.065 e
  29.413 linhas. Os testes de unidade são os de `StrategySearch10Test`.
- **Resultado** (pré-registro no commit `2d2be4b`, rodada em cerca de 25 minutos; o t das 81
  regras antigas repetiu o do teste 18):
  - Suécia (corte 2,12): 14 das 29 aprovadas e 9 promissoras. A aprovada de maior Sharpe, que
    foi para o cartão, é `t20_acao_analogos_stop`: +16,7% ao ano em 2016–2026 (a regra base,
    +11,7%), Sharpe 0,89 (0,71), pior queda −22,3% (−29,5%), t 2,79, stop mediano a 8,8% e
    nenhum alvo. Alvo longe ou nenhum ajudou: stop de 2 desvios +17,3% (Sharpe 0,88), sem stop
    nem alvo +16,6%. Comprar na correção e só com o índice em alta pioraram (o índice deixou
    o dinheiro 31% do tempo no caixa). O stop no suporte foi batido demais (35% a 41%).
    Nenhuma nova ganhou da regra base com t de 1,5 na diferença (a maior, 1,38).
  - B3 (corte 2,61): nenhuma aprovada nem promissora; a melhor, t 1,38. O cartão continua o do
    teste 19.
  - PBO: B3 12,6%, Suécia 17,4%.

## Décimo primeiro lote (teste 21): feito em 2026-12-19, 5 regras aprovadas na Suécia e uma ordem de compra

Pedido do usuário: continuar buscando estratégias úteis nos dois mercados, "considerando em
parte o que foi bom de tudo feito no GA", e dizer que preço pôr na oferta limitada do próximo
pregão. O GA (`ga_run.py`) tem alfa negativo contra segurar nos próprios relatórios (−8% ao
ano; −49% no holdout de 90 dias), mas os genes promovidos com mais frequência (pausa depois de
perda, confirmação de momento, saída parcial, filtro de volatilidade, stop móvel, estágio de
Minervini, entrada com desconto) melhoraram acerto e queda. O pré-registro está em
`strategy_search11.py`. Rodar com `python -m analysis.prob_engine.strategy_search11 --workers 8`.

- **Parte 1, 8 regras por mercado**, cada uma a regra do cartão sueco com uma mudança:
  - `t21_confirma`: só ações acima do fechamento de 5 pregões antes;
  - `t21_pausa`: a ação vendida no stop no período anterior fica de fora por um período;
  - `t21_calmas`: sem o décimo mais volátil das candidatas;
  - `t21_estagio`: só no estágio 2 de Minervini (ideal ou momento);
  - `t21_topo`: só a menos de 25% da máxima de 252 pregões;
  - `t21_rs`: ordem pela força relativa (3, 6, 9 e 12 meses);
  - `t21_parcial`: metade vendida no alvo das situações parecidas;
  - `t21_movel`: stop móvel no fechamento.

  São julgadas com as 110 dos testes 16 a 20, numa família de 118, com o critério do teste 20.
  O t das 110 tem de repetir o do teste 20.
- **Parte 2, a ordem de compra** da regra do cartão: oferta no fechamento do sinal, 0,5 ou 1
  desvio diário abaixo, com e sem compra no fechamento se não executar (6 variantes), contra
  comprar no fechamento. Romano e Wolf a 5% na família de 6 e as duas metades.
- **Painel (fixado antes da rodada):** o cartão sueco fica com a aprovada de maior Sharpe das
  118; o da B3 continua o do teste 19. O preço da ordem é o da entrada aprovada de maior Sharpe;
  sem aprovada, o cartão manda comprar no fechamento (leilão), como testado.
- **Resultado** (pré-registro no commit `1d31908`; o t das 110 regras antigas repetiu o do teste 20):
  - Suécia (corte 2,12): 5 das 8 aprovadas (stop móvel, metade no alvo, pausa, perto da máxima,
    sem as mais voláteis), 2 promissoras (confirmação, estágio 2), a força relativa não passou.
    A aprovada de maior Sharpe das 118, que foi para o cartão, é `t21_movel` (stop móvel no
    fechamento): +16,3% ao ano, Sharpe 0,91, pior queda −26,3%, t 2,75. Empata com a regra base
    (+16,7%, Sharpe 0,89; diferença −0,2 ponto, t −0,15).
  - B3 (corte 2,61): nenhuma aprovada; a melhor, a confirmação (t 1,99), quase toda em 2016–2020.
  - Ordem de compra: aprovada nos dois mercados a oferta 1 desvio diário abaixo do fechamento,
    com compra no fechamento se não executar (`lim10_rep`; Suécia t 1,22, corte 0,80; executou
    28% das vezes, +0,18% na compra; +0,7 ponto ao ano). Ficar sem comprar quando não executa
    piorou: as compras perdidas renderam +1,2% (Suécia) e +2,9% (B3) em média.
  - O corte da parte 2 fica perto de 0,5 a 0,9, e não de 2, porque a medida é a mediana das 20
    grades, e as entradas de cada grade caem em dias diferentes; o bootstrap da mesma mediana dá
    o corte, então a comparação vale.

## Décimo segundo lote (teste 22): feito em 2026-12-19, as 5 regras aprovadas na B3

A regra do cartão da B3 (teste 19, `mom10_gem`) compra 10 ações quando o Ibovespa é o melhor;
o usuário compra poucas. O pré-registro está em `strategy_search12.py`, que acrescenta 5 regras
ao código do teste 19 (`install()` troca `RULES`, `signals` e `weights` do `strategy_search9`):
`mom5_gem`, `mom3_gem`, `mom5_gem_inv` (inverso da volatilidade de 63 pregões),
`mom5_gem_121` (momento 12-1) e `mom5_gem_caixa` (só ações acima do CDI em 12 meses). Família
de 20 com as 15 do teste 19, o mesmo critério; o t das 15 tem de repetir o do teste 19. Painel:
o cartão da B3 fica com a aprovada de maior Sharpe das 20 e, quando comprar ações, usa a oferta
aprovada no teste 21. Rodar com `python -m analysis.prob_engine.strategy_search12` (uns 15 s).

- **Resultado** (pré-registro no commit `997fe13`; o t das 15 do teste 19 repetiu): as 5 novas
  aprovadas (corte perto de 2,5). A de maior Sharpe das 20, que foi para o cartão da B3, é
  `mom3_gem` (3 ações): +30,4% ao ano em 2006–2026, Sharpe 0,74, pior queda −37,9%, t 3,45.
  `mom5_gem_121` teve a menor queda (−24,5%; +26,7%, Sharpe 0,70); `mom5_gem` e
  `mom5_gem_caixa` deram o mesmo (+26,2%). PBO 0,6%. Com menos ações pesa mais o viés de
  sobrevivência (a lista tem só empresas de hoje). O `report.py` lê o teste 22 quando ele existe
  (`search9_*` passam a ter as 20 regras, `test` 22 e `n_stocks` 3).

## Décimo terceiro lote (teste 23): feito em 2026-12-19, o melhor preço da oferta de compra

`strategy_search13.py`, pré-registrado no commit `b507bd9` e aprovado pelo usuário antes da
rodada, porque ele perguntou o melhor valor para a oferta limitada e se dava para testar mais.
A regra do cartão sueco (`t21_movel`) com 21 jeitos de mandar a ordem, nos dois mercados (na
B3, só como informação):

- oferta 0 a 3 desvios diários abaixo do fechamento do sinal, com o fechamento como reserva (10);
- 0,5, 1 e 1,5 desvio valendo 2 ou 3 pregões (6);
- as três do teste 21 sem reserva (3);
- a mínima do pregão do sinal, e compra na abertura (2).

Medida: o alfa contra comprar no fechamento, com Romano–Wolf a 5% numa família de 21 por
mercado e ganho nas duas metades. O cartão mostra a aprovada de maior Sharpe. Rodar com
`python -m analysis.prob_engine.strategy_search13` (uns 25 minutos, quase tudo para refazer os
painéis com os preços do dia).

- **Resultado na Suécia:** 7 de 21 aprovadas (corte de t perto de 1), de 0,25 a 1,5 desvio e a
  mínima do sinal. O ganho é um platô: de +0,5 a +1,0 ponto ao ano entre 0,25 e 1,5 desvio, com
  pico em 0,5 (+1,0). A de maior Sharpe é **1 desvio** (17,4% ao ano contra 16,3% comprando no
  fechamento; executa em 28%), então o cartão não mudou. Ofertas valendo 2 ou 3 pregões, compra
  na abertura e sem reserva renderam menos: as compras perdidas subiram em média 1,2% a 2,7%.
- **Resultado na B3:** só 0,75 e 1 desvio aprovadas; a de maior Sharpe é **0,75 desvio**, que o
  cartão da B3 mostra quando comprar ações.
- A execução precisou refazer o painel do teste 16 da B3, porque o Yahoo revisou o histórico
  de ABCB4 (`S7.checked_panel`, abaixo); nada mudou nas ordens nem na medida.
- O `report.py` grava `search13_entries` (as 21 por mercado) e `search13_state` (a ordem do
  cartão: `entry_anchor`, `entry_k`, `entry_days`, `entry_fallback`). O `picks.js` e o
  `decide.js` calculam o preço como fechamento × exp(−k × desvio diário) para qualquer k.

## Décimo quarto lote (teste 24): feito em 2026-12-19, as 8 aprovadas na Suécia, nenhuma melhor que o stop móvel

`strategy_search14.py`, pré-registrado no commit seguinte a `7d5e3ce` e aprovado pelo usuário
antes da rodada. As ideias do GA que passaram uma a uma no teste 21 entram juntas com o stop
móvel do cartão sueco. São 8 regras, julgadas com as 118 dos testes 16 a 21 (126 por mercado):

- pausa depois de um stop móvel;
- perto da máxima de 12 meses;
- sem as mais agitadas;
- as duas condições, com e sem pausa;
- metade vendida no alvo e metade com stop móvel;
- o stop 1,5 vez mais longe ou a 0,75 da distância.

As 118 rodam de novo com os preços do dia. Rodar com
`python -m analysis.prob_engine.strategy_search14` (uns 10 minutos com os painéis em dia).

- **Suécia** (corte de t 2,12): as 8 aprovadas, mas nenhuma passou o Sharpe do stop móvel
  sozinho (0,91, +16,3% ao ano), que segue no cartão pela regra fixada antes.
  - A pausa teve o maior t (2,84) e rendeu +16,7% (Sharpe 0,89; contra a base −0,2 ponto,
    t −0,11): empate.
  - O stop 1,5 vez mais longe rendeu mais (+17,2%, Sharpe 0,89), com pior queda maior
    (−28,4% contra −26,3%) e só 11,7% das compras vendidas no stop (contra 25,6%).
  - As outras renderam menos.
  - PBO 20,4%.
- **B3** (corte 2,61): nenhuma passou; o maior t foi 1,33.
- O `report.py` grava `search14_verdict` (as 126 por mercado) e `search14_state`. O mapa das
  regras (`#mapa-regras`) usa as 126 quando elas existem, e a aba Testes tem `#teste-24`.

## Próximo lote (sugerido, ainda não pré-registrado nem rodado)

- **Acompanhar a regra do cartão fora da amostra** (o `track.py` ainda grava as carteiras dos
  testes 14 e 15): gravar a cada 20 pregões as compras do cartão sueco e as do teste 19 na B3.

- **Acompanhar sem mexer** (já começou: `track.py`): é a única medida fora da amostra. Antes de
  trocar o método do painel, esperar o registro de ao menos um ano.
- **Mais métodos nos mesmos dados rendem pouco:** cada lote novo nos mesmos anos aumenta a
  família de testes (o teste 15 pediu t perto de 3 com 102 métodos). O teste 15 achou formas
  de ter o mesmo ganho com menos risco, não um ganho maior. O usuário não quer outros países,
  então o próximo ganho real vem de dados novos, não de regras novas.
- **Carteira com menos ações:** a mistura tem 53 ações, muitas com 0,5%. Se o usuário achar
  demais para o tamanho da conta, um lote pode testar a mistura sem as posições pequenas.
- **Dados melhores**, que precisam de acesso do usuário:
  - Börsdata para a Suécia, com fundamentos e empresas deslistadas;
  - Economatica ou ComDinheiro para a B3.

  Com eles dá para testar valor, qualidade e investimento, e tirar o viés de sobrevivência
  (hoje só entram empresas listadas hoje, o que infla os resultados).
- **Momento por volatilidade contra momento puro** na B3: a diferença entre os dois ainda não
  foi testada.

Mostrar a lista e a nota de corte ao usuário antes de rodar, e pré-registrar num módulo novo.

## Publicar no painel

Os dois painéis são artefatos do tipo **Data** (slugs em "Onde parou"). O conteúdo fica no banco do artefato e se publica
com as ferramentas do conector `claude-artifacts`: `upload_asset`, `db_list`, `db_get`,
`db_write`, `db_str_replace` e `db_whoami`. Se a sessão do Mac não tiver esse conector, faça a pesquisa,
commite e deixe a publicação para uma sessão que tenha (por exemplo, na nuvem).

- **Documentos:**
  - `files/<nome>` guarda `{text}`, um por arquivo da página. No painel único: `index.html`,
    `pa.css`, `pa.js`, `app.js`, `tabs.js`, `detail.js`, `tests.js`, `rule.js`, `decide.js`,
    `search2.js`, `search3.js`, `search4.js`, `se.js` e `picks.js` (`search.js` sobrou de antes
    e não é carregado). O antigo painel sueco guarda a sua cópia do teste 15 e não muda mais;
  - `datasets/<id>` guarda `{title, description, source: {kind: "file", url: "/_blob/<id do upload>", name, format: "json"}, updated: {at, by}, fixed: true}`;
  - existem também `dash/meta` e `dash/params`.
- **Dados novos ou mudados:**
  1. `upload_asset` do JSON;
  2. `db_list` em `datasets` (com `as_file`) para pegar as versões;
  3. `db_write` com `op: update`, o novo `source.url` e `updated.at`, e `ifVersion`.

  Para um conjunto novo, use `op: set` com o documento inteiro.
- **Arquivos da página:**
  1. antes de escrever, leia as versões vivas (`db_list files`) e compare com o repositório:
     o usuário pode ter editado o texto no lápis do painel;
  2. escreva com `ifVersion`.

  Cada chamada de escrita aceita no máximo 64 KB. O maior arquivo é `decide.js` (58 KB):
  para ele, mande só os trechos que mudaram com `db_str_replace` no campo `text`, um por
  chamada, com `ifVersion` encadeado (cada resposta dá a versão seguinte). Depois, baixe os
  `files` de novo e compare byte a byte com o repositório.
- **Regras da página** (ela começa com `<meta name="dash-one-writer">`; o tipo explica em
  `artifact-type/reference/one-writer.md` e `design-defaults.md`, que se leem com
  `describe_type` no slug `7dfcf06e-b15d-4b48-aeaf-1d6edfc6d7a0`):
  - texto conhecido na escrita fica no HTML;
  - o que vem dos dados é um elemento `data-draw` guardado vazio ou com `—`;
  - fora de um desenho, um script só escuta e muda `class`, `style`, `hidden`, `aria-*` e
    afins;
  - cada número da página é marcado com `data-source`/`data-field`/`data-where` (`PA.v`);
  - as abas são `<section role="tabpanel">` com `hidden`; `tabs.js` cuida dos links `#id`,
    das teclas e da impressão.
- **Depois de publicar:**
  1. `db_whoami` dá o id do usuário;
  2. leia `data/users/<id>/check` e `runs`;
  3. `failed` lista o que quebrou (rótulos cortados, desenhos não vazios etc.);
  4. em `runs`, `marks` lista números cujo texto não bate com o dado marcado. O verificador
     local não confere isso: um número calculado na página (como `k + 1`) precisa de um campo
     próprio no JSON.

  O relatório só aparece quando alguém está com o painel aberto.

- **Conjuntos do teste 12:** `search2` (todas as regras, mercados e períodos) e
  `search2_verdict` (os 4 candidatos). Para refazê-los sem rodar o relatório inteiro:
  `python -m analysis.prob_engine.report --only-search2` (usa os preços em cache; ~1 min).
- **Conjuntos do teste 13**, em cada painel com os números do seu mercado: `search3`,
  `search3_verdict` e `search3_state`.
- **Conjuntos do teste 14 e das carteiras**, em cada painel com o seu mercado: `search4`,
  `search4_verdict`, `search4_curves`, `search4_years`, `search4_now`, `search4_state`,
  `carteira`, `carteira_info`, `acompanhamento` e `reco_now`.
- **Painel único:** os conjuntos acima ficaram num artefato só (o da B3), cada um com as linhas
  dos dois mercados e a coluna `mk`; os novos são `picks`, `search6_verdict`, `search6_state` e
  `search6_calibration`, e os do teste 15 (`search5*`). Os do cartão "O que fazer hoje" vêm dos
  testes 17 a 19 (`search7_*`, `search8_*`, `search9_*`); `search8_history` (Suécia) e
  `search9_history` (B3) dão como a regra do cartão foi com cada ação. Os arquivos da página
  são os de antes mais `se.js` e `picks.js`. Para atualizar: rode os relatórios dos dois
  mercados, depois `python -m analysis.prob_engine.report --merge`, e publique os JSON de
  `output/prob_engine_report_all` que mudaram.
- **Conjuntos do teste 15**, só no painel sueco, que lê estes no lugar dos `search4*`:
  `search5`, `search5_verdict`, `search5_checks` (os vizinhos), `search5_curves`,
  `search5_years`, `search5_now` e `search5_state`. Os `search4*` suecos ficaram guardados,
  sem uso.
- **O que cada página pede:** a B3 lê 41 conjuntos e a Suécia 32. Os painéis ainda guardam
  conjuntos antigos que não leem mais (`se_*`, `mom_now` e `search3_curves` na B3; `se_test`,
  `search3_curves` e `search3_now` na Suécia).

### Verificar o painel no Mac antes de publicar

O Node.js foi instalado neste Mac com `brew install node` em 2026-12-18.

```bash
cd analysis/prob_engine/dashboard/harness && npm install && npx playwright install chromium
```

O painel único (depois de `report.py --merge`), nos dois mercados e com a seção do teste 17
aberta:

```bash
python ../pages.py && python build_page.py && node check.js && node check.js --mk SE && node check.js --caption 13.5 --widths 360,800 && node check.js --mk SE --caption 13.5 --widths 360,800 && node check.js --mk SE --hash teste-poucas-17
```

Escreva as opções por extenso, como acima. O shell deste Mac é o zsh, que não separa uma
variável em palavras: num laço `for a in "--mk SE" ...; do node check.js $a`, o `check.js`
recebe `--mk SE` como um argumento só e roda a B3 com a largura padrão. Em laço, use `${=a}`.
Até 2026-12-19 as checagens "da Suécia" e "de tela estreita" foram rodadas assim, sem efeito;
desde o teste 17 rodam certas.

`check.js` abre cada aba em várias larguras e aponta erros de script, elementos que passam da
borda, desenhos vazios e rótulos cortados. Também testa os links entre abas, a impressão e o
`#hash`. As capturas ficam em `harness/shots/`. O `--caption 13.5` simula uma fonte mais
larga, como a real.

Duas coisas que o `check.js` não vê, e que pedem uma captura de `#ranking-poucas` nos dois
mercados: colunas de tabela que passam da borda (o que está dentro de `.pa-table-wrap` rola e
não conta) e blocos do outro mercado. Até 2026-12-19 o `theme.css` do harness não tinha a regra
do tipo que faz `hidden` esconder sempre (`[hidden]{display:none!important}`, no `app.css` do
tipo); sem ela, um elemento `hidden` com classe que define `display` (`.pa-section`, `.pa-card`,
`.pa-test-box`) aparecia no harness, mas não no painel.

## Atualização dos dados

A atualização agendada na nuvem foi cancelada a pedido do usuário. Em 2026-12-18 a tarefa
"Atualizar painel com o pregão de 18/12" ainda aparecia na lista, mas desligada. Agora quem atualiza os
preços e publica no painel é a sessão do Mac, depois do fechamento (18h30 em São Paulo; cripto
depois da meia-noite UTC):

```bash
python -m analysis.prob_engine.report --refresh-prices --walkforward output/prob_engine_report/wf.pkl
```

```bash
python -m analysis.prob_engine.report --market se --walkforward output/prob_engine_report_se/wf.pkl
```

```bash
python -m analysis.prob_engine.report --merge
```

O primeiro baixa os preços dos dois mercados e monta a B3; o segundo monta a Suécia. Os dois
acrescentam ao acompanhamento as carteiras que venceram. O terceiro junta os dois no formato do
painel único e refaz o ranking de hoje. Publique no painel único os JSON de
`output/prob_engine_report_all` que mudaram.

Confira a saída de cada comando: em 2026-12-19 o `--merge` falhou e o painel ficou com a Suécia
de quinta. O Yahoo revisou o histórico de algumas ações (AAK, ABCB4), e o painel do teste 16
salvo em disco deixou de bater com os preços. Agora `S7.checked_panel` refaz e grava esse
painel quando ele é de outros dados ou quando os preços das suas linhas mudaram. O
`S10.panel10` refaz o painel sueco do teste 20 quando a data não bate. O `--merge` leva uns
15 minutos quando precisa refazer os painéis. Na B3 a decisão de hoje (`search9_today`) passou a
ser calculada com os preços do dia, não com o `today.csv` do dia em que o teste rodou.

Para publicar tudo de uma vez: suba os JSON com `upload_asset` (até 25 por chamada) e aponte cada
`datasets/<id>` para o novo `/_blob/<id>` com `db_write` merge e `ifVersion`. O endereço do blob
não é o hash do arquivo, então confira pelo `sha256` que o `upload_asset` devolve.

O registro do acompanhamento (`output/prob_engine_track/`) fica fora do git, como todo o
`output/`. Não apague essa pasta: é o resultado fora da amostra. Os conjuntos `carteira` e
`acompanhamento` publicados nos painéis guardam uma cópia.

## Convenções

- Desenvolver e dar push só em `claude/youthful-bardeen-1azrnb`; pull request só se pedirem.
- Nada de `output/` no git.
- Só B3 e Suécia: o usuário não quer comparações com outros países.
- Escrever para o usuário em português, com dados e probabilidades. O painel diz que não é
  recomendação de investimento, e assim deve continuar.
