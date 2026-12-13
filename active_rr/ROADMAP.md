# Próximos passos

Duas frentes: melhorar a estratégia no Brasil sem cair em overfitting, e testar as
mesmas regras na bolsa sueca. A regra que vale para as duas: **toda mudança é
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
lucros podem ajudar a separar tendências sólidas de bolhas (como MGLU3 em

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
outros ciclos de juros. Isso responde melhor do que qualquer ajuste local se a
família de regras tem algo de geral.

### Passo 1: separar o que é do mercado do que é da estratégia

Hoje o código assume o Brasil em vários lugares. O trabalho é criar uma
configuração de mercado (`market.py`) e passar essa configuração adiante:

| Item | Brasil (hoje) | Suécia |
|---|---|---|
| Tickers | `stock_etl.py`, sufixo `.SA` | Large e Mid Cap da Nasdaq Stockholm, sufixo `.ST` (ex.: `VOLV-B.ST`, `ERIC-B.ST`) |
| Índice do regime | Ibovespa `^BVSP` | OMX Stockholm 30 `^OMX` ou OMX Stockholm PI `^OMXSPI` |
| Juros e caixa | CDI (FRED `IRSTCI01BRM156N`) | Riksbank/STIBOR (FRED `IRSTCI01SEM156N`, mesma família de série) |
| Moeda | BRL | SEK |
| Liquidez mínima | R$ 2 milhões/dia | a definir em SEK, pelo mesmo percentil do universo (ex.: ~15–25 milhões SEK/dia) |
| Setores | `ticker_metadata.SECTOR_MAP` | mapa novo (GICS ou setores da Nasdaq Nordic) |
| Custos | R$ 7 + 0,065% + slippage | corretagem de Avanza/Nordnet (por exemplo 0,069% com mínimo), sem imposto de selo; slippage a medir |
| Imposto | 15% sobre ganho líquido mensal | ver abaixo |

`universe.py`, `data.py` (sufixo, índice, câmbio, série de juros), `backtest.Costs`
e `report.py` (nomes dos benchmarks) são os arquivos a mudar. `strategy.py` e as
regras não mudam.

### Passo 2: o imposto sueco muda a conta

Numa conta **ISK (investeringssparkonto)** não há imposto sobre ganhos. Paga-se
uma taxa anual sobre o valor da conta. Em 2026 essa taxa é cerca de 1,065% ao ano
(30% de uma receita presumida de 3,55%), e os primeiros 300.000 SEK por pessoa
são isentos. Numa conta comum (depå) o ganho é tributado em 30%.

Consequências para a estratégia:

- Na ISK o giro não gera imposto. Uma estratégia ativa perde menos para o fisco
  do que no Brasil, onde o IR custou uns 4 pontos ao ano.
- O imposto incide também sobre o dinheiro parado em caixa, e o juro sueco é
  baixo. Ficar em caixa custa muito mais em oportunidade do que no Brasil, onde o
  CDI de dois dígitos é uma alternativa forte. O filtro de regime, que manda para
  o caixa, tende a valer menos lá.
- `backtest.Costs` precisa de um modelo de imposto anual sobre o patrimônio
  (com a faixa isenta), além do modelo atual sobre ganhos.

### Passo 3: dados

- Yahoo tem as ações suecas com `.ST`. Os mesmos defeitos devem aparecer (preços
  errados, desdobramentos sem ajuste); a limpeza de `data.py` deve funcionar, mas
  conferir o relatório de limpeza.
- Muitas empresas têm ações A e B. Usar só a classe mais líquida para não contar
  a mesma empresa duas vezes.
- Dividendos suecos costumam ser anuais e grandes, então o índice de retorno
  total é ainda mais importante.
- O viés de sobrevivência também existe lá: usar as composições históricas do
  OMXS30 e da Large Cap, não só a lista de hoje.

### Passo 4: protocolo do teste

1. Rodar as regras **exatamente como estão**, trocando só as unidades (liquidez
   em SEK, custos, imposto, série de juros). Uma única rodada, resultado
   registrado no README, seja qual for.
2. Comparar com: caixa (juros suecos), OMXS30, a cesta do mesmo universo comprada
   por igual e a mesma estratégia **sem** o filtro de regime.
3. Só depois disso, se fizer sentido, ajustar algo para a Suécia, usando um
   período de desenho sueco separado e guardando os anos mais recentes para um
   teste final.

### Passo 5: se a Suécia for operada a partir do Brasil

O resultado em reais inclui o câmbio SEK/BRL, que pode dominar o retorno. Medir
em SEK (a estratégia) e em BRL (o investidor) separadamente. Para quem mora na
Suécia, medir só em SEK.

## Ordem sugerida

| Ordem | Passo | Por quê |
|---|---|---|
| 1 | Paper trading no Brasil (7) | barato, e o tempo corre a favor |
| 2 | Suécia com regras congeladas (passos 1–4) | o melhor teste disponível de que as regras são gerais |
| 3 | Viés de sobrevivência no Brasil (1) | diz se a vantagem no desenho é real |
| 4 | Juros diários e regime (2, 3) | onde a estratégia falhou fora da amostra |
| 5 | Caixa e imposto (4, 5) | ganho quase certo, pouco risco de overfitting |
| 6 | Fundamentos (6) | maior esforço e maior risco de ilusão |
