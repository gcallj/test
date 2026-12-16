# Próximos passos

Duas frentes: melhorar a estratégia no Brasil sem cair em overfitting, e testar as
mesmas regras na bolsa sueca (feito em dez/2026: não se transferiram; ver abaixo).
A regra que vale para as duas: **toda mudança é
decidida só com dados de desenho (2006–2019) e olhada uma única vez fora da
amostra**. Cada nova variante testada no período 2020–2026 gasta um pouco da
honestidade desse período.

O ponto de partida: nos anos nunca vistos (2020–2026), antes de impostos, a
seleção de ações rendeu cerca de 5 pontos ao ano acima da mesma cesta comprada
por igual, mas o filtro de regime não acrescentou nada, e o IR consumiu uns 4
pontos ao ano. Os passos abaixo atacam essas três coisas, nessa ordem de
importância.

## Brasil

### 1. Tirar o viés de sobrevivência (primeiro, antes de qualquer melhoria)

**Problema.** O universo é a lista de hoje do `stock_etl.py`. Empresas que
quebraram ou saíram da bolsa não estão lá, e isso infla todos os números,
inclusive o da cesta de comparação.

**O que fazer.** Montar o universo histórico a partir das carteiras teóricas do
IBrX-100 / Ibovespa (a B3 publica as carteiras de cada quadrimestre) e baixar
também os tickers que saíram. Para os que o Yahoo não tem mais, usar a série
histórica da B3 (arquivos COTAHIST, gratuitos, desde 1986).

**Como medir.** Rodar as regras congeladas no universo novo, sem mudar nada. Se
o resultado do período de desenho cair muito, a vantagem era em parte da lista
e não das regras.

**Esforço.** Alto (dados), mas é o que diz se existe alguma vantagem real.

### 2. Dados de juros diários e sem atraso

**Problema.** O CDI vem de uma série mensal do FRED, usada com 21 pregões de
atraso para não ver o futuro. A decisão do Copom é pública no mesmo dia.

**O que fazer.** Trocar por séries do Banco Central (SGS): CDI diário (série 12)
e meta Selic (série 432). O regime passa a reagir no dia seguinte à decisão.

**Como medir.** Primeiro só no período de desenho. Se a regra de juros com dado
diário não melhorar lá, manter a atual.

### 3. Repensar o filtro de regime

**Problema.** Fora da amostra o regime não ajudou: em 2025 deixou tudo em caixa
enquanto o Ibovespa subiu 34%. O "portão" de juros (0% de ações) é uma decisão
binária com poucos ciclos para aprender.

**O que testar no desenho.** Orçamento gradual em vez de portão (por exemplo 25%
com juros subindo); juros reais (Selic menos IPCA esperado) em vez da variação
da Selic; inclinação da curva DI. Escolher pelo efeito médio em grades grandes,
como foi feito, e não pelo melhor caso.

### 4. Um caixa que rende mais que o CDI líquido

**Problema.** O caixa é a posição padrão e foi modelado como CDI com 15% de IR.
Na prática há opções isentas ou com IR menor.

**O que fazer.** Modelar o caixa como LCI/LCA (isentas, tipicamente 85–95% do
CDI, com carência) ou Tesouro Selic com a tabela regressiva de IR. Isso melhora a
estratégia e o padrão de comparação ao mesmo tempo, então o certo é comparar com
o mesmo caixa.

### 5. Reduzir o custo do IR

**O que testar.** Isenção de R$ 20 mil/mês em vendas (já modelada:
`--exempt-20k`), que favorece contas pequenas; compensação explícita de
prejuízos; e uma versão com menos giro (segurar posições vencedoras mais tempo).
A pesquisa já mostrou que, sem IR, o período fora da amostra iria de 9,4% para
13,5% ao ano.

### 6. Fundamentos com data de publicação

**Ideia.** O único fator que funcionou foi momentum. Qualidade e revisão de
lucros podem ajudar a separar tendências sólidas de bolhas.

**Dados.** Portal de dados abertos da CVM (DFP/ITR), usando a **data de entrega**
de cada demonstração para não olhar o futuro.

**Cuidado.** O ranqueador de machine learning com cerca de 40 fatores não superou
o momentum puro. Testar um fator por vez, com hipótese clara.

### 7. Acompanhamento real (paper trading)

**O que fazer.** Agendar `python -m active_rr.dashboard --refresh` no workflow
diário que já existe (`.github/workflows/daily_pipeline.yml`), publicar a página e
mandar as ordens pelo Telegram. Guardar cada recomendação com data e preço de
abertura real.

**Como medir.** Depois de 6 a 12 meses, comparar o resultado acompanhado com o
backtest do mesmo período e medir o slippage real da abertura.

**Por quê.** É o único teste que não depende de dados passados.

## Suécia (Nasdaq Stockholm)

O valor de testar na Suécia: as regras foram congeladas no Brasil, então rodá-las
sem ajuste num mercado diferente é um **teste fora da amostra de verdade**, com
outros ciclos de juros.

### Feito: as regras congeladas rodaram uma vez (dez/2026)

`market.py` separa o que é do mercado do que é da estratégia; `--market se` vale
para todos os comandos e o painel do dia tem a troca Brasil/Suécia. O que mudou
foram só as unidades, fixadas antes da primeira rodada:

| Item | Brasil | Suécia |
|---|---|---|
| Ações | 79 de `stock_etl.py`, sufixo `.SA` | 116 Large e Mid Cap, uma classe por empresa, sufixo `.ST` |
| Índice do regime | Ibovespa `^BVSP` | OMXS30 `^OMX` (Yahoo só tem desde 20/11/2008; `^OMXSPI` só desde 2013) |
| Juros e caixa | CDI (FRED `IRSTCI01BRM156N`) | STIBOR 3 meses (FRED `IR3TIB01SEM156N`; a série `IRSTCI01SEM156N` acaba em 2020), caixa com piso de 0% |
| Liquidez mínima | R$ 2 milhões/dia | 5 milhões de SEK/dia |
| Custos | R$ 7 + 0,0325% por ordem, slippage 0,10% | corretagem da Avanza (a classe mais barata em cada ordem), slippage 0,10% |
| Imposto | 15% sobre ganho líquido mensal | conta ISK: imposto anual sobre o saldo médio, com isenção de 150 mil SEK em 2025 e 300 mil a partir de 2026 |

Resultado com 100 mil SEK, já com corretagem, slippage e imposto da ISK (detalhes
no [README](README.md#sweden-the-frozen-rules-on-another-market)):

| Período | Estratégia | Sem filtro de regime | Caixa líquido | OMXS30 (só preço) | Pior queda | Pior queda OMXS30 |
|---|---|---|---|---|---|---|
| 2009–2019 | 1,1% a.a. | 2,4% | −0,1% | 7,0% | −38% | −28% |
| 2020–2026 | 4,8% | 15,8% | 1,2% | 9,3% | −20% | −32% |
| 2009–2026 | 2,6% | 7,6% | 0,4% | 7,9% | −42% | −32% |

**As regras não se transferiram.** O filtro de juros custou cerca de 5 pontos ao
ano (ajudou em 2011, mas cortou o orçamento na alta de 2019 e deixou tudo em caixa
em 2023), e mesmo sem ele a seleção de ações não bateu o OMXS30 com dividendos
(cerca de 3 pontos ao ano a mais que o índice de preço). Junto com o Brasil, onde
fora da amostra a estratégia empatou com o CDI líquido, isso reforça que a
vantagem dos anos de desenho brasileiros era, em boa parte, ajuste àqueles anos.

### Estratégia própria da Suécia (feito, dezembro de 2026)

Escolhida só com 2009–2019, entre 13 candidatas fixadas antes, pela maior Sharpe
na pior metade (`research_se.py`; detalhes no
[README](README.md#sweden-a-strategy-of-its-own)): rotação mensal nas 10 ações
líquidas de menor volatilidade de 1 ano, pesos iguais, venda só abaixo da 20ª
posição, sem stop e sem filtro de regime.

| Período | Rotação escolhida | ETF XACT Sverige (com dividendos) | OMXS30 (só preço) | Pior queda |
|---|---|---|---|---|
| 2009–2019 (desenho) | 14,5% a.a. | – | 6,9% | −20% |
| 2020–2026 (depois da escolha) | 9,5% | 10,9% | 9,3% | −31% (ETF −32%) |

Sem vantagem comprovada sobre o ETF (−1,7% a.a., intervalo de 95% de −7,9 a
+4,6), com oscilação menor. Uma correção no motor (imposto da ISK deixando o
caixa negativo) trocou a escolhida da rotação por dividendos, que rendeu 16,7%
em 2020–2026, para a de baixa volatilidade; a escolha seguiu a regra, não o
teste. Está registrado no README e no próprio `research_se.py`.

### Conferência em bolsas novas (feito, dezembro de 2026)

`research_v2.py`: 9 candidatas treinadas no Brasil e na Suécia e conferidas em
Oslo, Copenhague e Helsinque, que nunca tinham sido usadas, com o protocolo
publicado no git antes de rodar. Resultado: o Brasil mantém o rompimento (melhor
Sharpe média nas bolsas novas, 0,67, e quedas de 17% a 20% com 2008 incluído); a
Suécia passou para a rotação por momentum de 12 meses (0,590 contra 0,588 da baixa
volatilidade, um empate na prática). Detalhes no
[README](README.md#cross-market-check-oslo-copenhagen-helsinki).

O que isso deixa em aberto:

- As bolsas novas agora também foram vistas. A próxima conferência limpa é o
  tempo real (paper trading), nos dois mercados, a partir de dezembro de 2026.
- ~~Uma versão "com proteção" para a Suécia~~ feito (dezembro de 2026): a página
  tem a troca "Sempre investida" / "Com proteção" (a mesma rotação, em caixa
  quando o OMXS30 fecha o mês abaixo da média de 200 dias). Na Suécia, 13% contra
  19% ao ano em 2009–2026, com pior queda de 31% contra 44%; em Oslo e Helsinque,
  cerca de 30% contra 65% em 2008. É opção de risco, não foi a escolhida.

### O que ficou em aberto na Suécia

1. **Não escolher regras novas com 2020–2026.** Esse período já foi visto para as
   13 candidatas. Trocar agora para a rotação por dividendos ou por momentum
   (16,7% e 24,1% em 2020–2026) seria escolher pelo teste. O próximo dado limpo é
   o que vier depois de dezembro de 2026: acompanhar a carteira da página em
   tempo real (paper trading) contra o XACT Sverige, sem mexer nas regras.
2. **Outro mercado nórdico como teste novo.** Oslo, Copenhague ou Helsinque com as
   mesmas 13 candidatas e o mesmo protocolo dizem se "baixa volatilidade" e
   "dividendos" funcionam fora da Suécia, sem tocar no período já visto.
3. **Combinação decidida antes de olhar.** Uma carteira que divide o dinheiro
   entre as cinco rotações (ou entre baixa volatilidade e dividendos) evita
   depender de qual delas lidera; precisa ser fixada agora e julgada só com dados
   novos (item 1 ou 2).
4. **Filtro de regime para quem não aguenta −30%.** As versões com filtro do
   OMXS30 caíram 12% a 14% em 2020–2026 contra 31% a 37% sem filtro, com retorno
   menor no desenho. É uma escolha de risco da pessoa, não de desempenho; dá para
   oferecer como opção na página, deixando claro que não foi a escolhida.
5. **Índice com dividendos.** O OMXS30 GI (ou o SIXRX) dá a comparação justa; o
   Yahoo não tem a série. O XACT Sverige com dividendos já cobre isso a partir de
   2013. Fontes para antes: Nasdaq Nordic (download manual) ou a SIX.
6. **Viés de sobrevivência.** A lista é a Large e Mid Cap de hoje. As composições
   históricas do OMXS30 (Nasdaq Nordic publica as revisões semestrais) tirariam o
   viés da cesta de comparação e da própria estratégia.
7. **Spin-offs.** O Yahoo não ajusta cisões (Autoliv/Veoneer em 2018 aparece como
   queda de 27% num dia). Uma lista de eventos corporativos com o valor
   distribuído, aplicada como dividendo, corrige isso nos dois mercados.
8. **Resultado em reais.** Para quem investe a partir do Brasil, medir também em
   BRL, com o câmbio SEK/BRL (`SEK=X` e `BRL=X` já estão no cache).

## Ordem sugerida

| Ordem | Passo | Por quê |
|---|---|---|
| 1 | Paper trading no Brasil (7) | barato, e o tempo corre a favor |
| ~~2~~ | ~~Suécia com regras congeladas~~ | feito: as regras não se transferiram (acima) |
| ~~2b~~ | ~~Estratégia própria da Suécia~~ | feito: rotação de baixa volatilidade, empatada com o ETF fora da amostra |
| ~~2c~~ | ~~Outro mercado nórdico~~ | feito: Oslo, Copenhague e Helsinque (acima) |
| 2d | Paper trading nos dois mercados, guardando as ordens do painel | o único dado limpo que resta |
| 2 | Viés de sobrevivência no Brasil (1) | diz se a vantagem no desenho é real; mais urgente depois do resultado sueco |
| 3 | Juros diários e regime (2, 3) | o filtro de regime falhou fora da amostra nos dois mercados |
| 4 | Caixa e imposto (4, 5) | ganho quase certo, pouco risco de overfitting |
| 5 | Fundamentos (6) | maior esforço e maior risco de ilusão |
