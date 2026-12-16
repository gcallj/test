# active_rr: cash by default, stocks only when the odds are good

A small, rule-based way to invest actively on B3. Money sits in cash earning CDI.
It moves into stocks only when two things line up: the interest-rate regime is
friendly, and a liquid stock in a strong uptrend breaks to a new high. Every
position risks about 1% of the book, and it is sold when its trend breaks.

The rules were designed on Brazil. The same frozen rules also run on Nasdaq
Stockholm (`--market se`) as an out-of-sample test; see [Sweden](#sweden-the-frozen-rules-on-another-market).
They did not carry over. Sweden got a strategy of its own, a monthly rotation
([Sweden: a strategy of its own](#sweden-a-strategy-of-its-own)). In December 2026
both markets' rules were checked on three markets never used before (Oslo,
Copenhagen, Helsinki) under a protocol committed before the run
([Cross-market check](#cross-market-check-oslo-copenhagen-helsinki)). Brazil's
breakout rules did best there and stay. Sweden moved from the low-volatility
rotation to the 12-1 momentum rotation, by a margin too small to call proven.

The package is independent of the GA pipeline in this repository. It shares only
the ticker lists (`stock_etl.py`) and the sector map (`ticker_metadata.py`).

## The honest bottom line

All numbers are after brokerage, exchange fees, slippage and income tax, for a
R$ 100,000 book. "CDI net" is CDI after 15% tax, which is what cash really pays.

| Stretch | Strategy | CDI | CDI net | Ibovespa | Strategy's worst fall | Ibovespa's worst fall |
|---|---|---|---|---|---|---|
| Design years 2006-2019 (rules were chosen here) | 20.9% a year | 10.7% | 9.0% | 9.5% | -17% | -60% |
| Validation 2020-2022 (used once, led to one fix) | 8.6% | 6.6% | 5.6% | -1.8% | -24% | -47% |
| Test 2023 to Dec 2026 (looked at once, after freezing) | 10.0% | 13.2% | 11.1% | 11.0% | -18% | -22% |
| All unseen years 2020-2026 | 9.4% | 10.3% | 8.7% | 5.3% | -24% | -47% |
| Whole history 2006-2026 | 17.0% | 10.6% | 8.9% | 8.1% | -24% | -60% |

- In the years used to design the rules, the strategy beat cash by a wide margin.
- In the seven years the rules had not seen, it roughly matched cash after tax
  (9.4% against 8.7% net, 10.3% gross), beat the Ibovespa (5.3%), and fell about
  half as far in the worst stretch.
- In the clean test window it made less than cash and slightly less than the index.
- There is **no statistically demonstrated edge over CDI out of sample**. A
  bootstrap of the excess return over gross CDI gives +9.3% a year in the design
  years (95% interval +2.4 to +16.7) and -0.9% a year in the unseen years
  (-11.3 to +9.2).

So treat this as a disciplined way to take stock-market risk only in favourable
regimes, with controlled losses. It is not a proven way to beat cash.

## Resumo (PT-BR)

Estrategia ativa para a B3 que fica em caixa rendendo CDI por padrao. So compra
acoes quando o regime e favoravel (Selic sem subir nos ultimos 6 meses; metade do
orcamento se o Ibovespa esta abaixo da media de 200 dias) e quando uma acao
liquida, em tendencia forte, fecha em nova maxima de 20 dias. Cada posicao arrisca
cerca de 1% do patrimonio; no maximo 10 posicoes e 3 por setor.

Resultado honesto, ja com corretagem, emolumentos, slippage e IR: nos anos usados
para desenhar as regras (2006-2019) rendeu 20,9% a.a. contra 10,7% do CDI. Nos
anos que as regras nao viram (2020-2026) rendeu 9,4% a.a. contra 10,3% do CDI
bruto (8,7% liquido de IR) e 5,3% do Ibovespa, com queda maxima de 24% contra 47%
do indice. Fora da amostra nao ha vantagem comprovada sobre o CDI: o que a
estrategia entregou foi risco de bolsa com cerca de metade da queda.

Na Suecia (Nasdaq Stockholm), as mesmas regras, sem nenhum ajuste, renderam 2,6%
a.a. em 2009-2026 contra 7,9% do OMXS30 (so preco, sem dividendos) e 0,4% do
caixa liquido do imposto da conta ISK, com queda maxima de 42% contra 32% do
indice. As regras nao se transferiram: o filtro de juros tirou cerca de 5 pontos
ao ano, e mesmo sem ele a estrategia nao bateu o indice com dividendos.

Por isso a Suecia ganhou uma estrategia propria, escolhida entre 13 candidatas
usando so 2009-2019 (regra fixada antes: a maior Sharpe na pior metade do
periodo): uma carteira com as 10 acoes liquidas de menor volatilidade do ultimo
ano, em pesos iguais, revisada no ultimo pregao de cada mes, vendendo so quem cai
abaixo da 20a posicao. Em 2009-2019 rendeu 14,5% a.a.; em 2020-2026, visto so
depois da escolha, 9,5% a.a. contra 10,9% do ETF XACT Sverige com dividendos,
com oscilacao menor (15,8% contra 18,7%) e queda maxima parecida (31% contra
32%). Nao ha vantagem comprovada sobre comprar o ETF. A rotacao por dividend
yield ficou empatada no desenho e rendeu 16,7% em 2020-2026, mas troca-la agora
seria escolher olhando o teste.

Em dezembro de 2026 as regras dos dois mercados foram conferidas em tres bolsas
nunca usadas (Oslo, Copenhague, Helsinque), com o protocolo registrado no git
antes de rodar. As regras do Brasil tiveram a melhor Sharpe media nelas (0,67) e
as menores quedas (17% a 20%, com 2008 incluido), entao ficam. A Suecia passou
para a rotacao por momentum de 12 meses, que ganhou da de baixa volatilidade por
muito pouco (0,590 contra 0,588, depois de uma correcao de arredondamento): na
pratica um empate. E uma carteira agressiva:
+105% em 2020, -24% em 2022 e -65% em 2008 nas bolsas novas.

O painel do dia agora diz, para cada acao, o que fazer se voce tem e se nao tem,
e monta um plano com as acoes que voce marcar. O simulador permite rodar as
regras numa acao so, comparando com simplesmente segurar a acao.

```bash
python -m active_rr.data          # baixa precos e CDI (cache local)
python -m active_rr.signals --refresh --capital 50000 --start 2026-12-14
python -m active_rr.report        # evidencia por periodo
python -m active_rr.simulator     # pagina interativa em active_rr/output/simulator.html
python -m active_rr.dashboard     # painel do dia (Brasil e Suecia): regime, ordens e teste de qualquer acao
python -m active_rr.data --market se && python -m active_rr.report --market se   # Suecia
python -m active_rr.research_se   # pesquisa sueca: as 13 candidatas em 2009-2019 e a escolhida
```

## The rules

**Budget for stocks (regime).** Decided every day from two switches:

| Policy rate over the last 6 months | Ibovespa vs its 200-day average | Budget |
|---|---|---|
| rose more than 0.25 pp | any | 0% (all cash) |
| not rising | below | 50% |
| not rising | above | 100% |

The rate figure is monthly and is used with a 21-session delay, so the rule never
sees a number before it was published.

**Which stocks.** B3 stocks only, with a median traded value of at least R$ 2
million a day and a year of history. A stock is a candidate when all of these hold:

- close above its 200-day average, and the 50-day average above the 200-day;
- six-month return above CDI;
- six-month return divided by its volatility at 1.0 or more (the score);
- today's close is the highest close of the last 20 sessions (the trigger).

**Entry and size.** Buy at the next session's open. The stop sits 3 ATR(20) below
the fill, never closer than 4% nor further than 15%. Size the position so that
being stopped out costs 1% of the book, capped at 15% of the book. At most 10
positions and 3 per sector group. When candidates compete, the higher score wins.

**Exit.** Sell at the next open when the close falls under the 200-day average or
the score turns negative; sell at the stop if it trades there (a gap through the
stop fills at the open). When the budget shrinks, the weakest scores are sold
first. A position that grows past 20% of the book is trimmed back to 15%. There
is no profit target and no trailing stop: winners run until the trend breaks.

**Costs in every number.** R$ 7 brokerage per order, 0.0325% exchange fees per
side, 0.10% slippage per side, 15% income tax on each month's net realised gains
with losses carried forward, and 15% tax on the interest earned by idle cash.
The R$ 20,000-a-month exemption for stock sales is off by default
(`--exempt-20k` turns it on).

"R" in the outputs is the amount risked on a trade: a trade that ends at +2R made
twice what it would have lost at its stop.

## Using it

```bash
python -m active_rr.data                       # download prices and CDI into active_rr/cache/
python -m active_rr.signals --refresh --capital 50000 --start 2026-12-14
python -m active_rr.report                     # the table above, plus CSV/JSON in active_rr/output/
python -m active_rr.simulator --check          # build the interactive page and verify its engine
```

`signals` prints the regime, the book and what to do at the next open. `--start`
is the day you began following the rules: the book is path dependent, so someone
who starts today holds nothing yet, while the reference book (the default, running
since 2006) already holds positions. `--capital` scales the order sizes.

| Signal | Meaning |
|---|---|
| BUY | enter at the next open with the weight, quantity and stop shown |
| SELL | exit at the next open (trend broke, score negative, or the budget shrank) |
| TRIM | sell part of a position that grew past the concentration limit (Sweden: sell a slice when the year-end ISK tax leaves the cash negative) |
| HOLD | keep; the stop shown is the resting stop |
| SKIP | a valid setup with no room for it (budget, slots or sector limit) |
| WATCH | strong uptrend, waiting for a new 20-day closing high |

It also writes `active_rr/output/signals_latest.csv` and `.json`. Both
`active_rr/cache/` and `active_rr/output/` are git-ignored.

Every command takes `--market se` for Nasdaq Stockholm (amounts in SEK). Swedish
data lives in `active_rr/cache/se/` and the outputs in `active_rr/output/se/`.

## The simulator

`python -m active_rr.simulator` writes two things:

- `active_rr/output/simulator.html`: one self-contained file with both markets
  (about 12 MB); open it in a browser.
- `active_rr/output/simulator_site/`: the same page for hosting. It holds
  `index.html`, `markets.json` and one data file per market, `data_br.json`
  (about 5 MB) and `data_se.json` (about 6 MB).

The page replays a market's strategy one trading day at a time. It shows:
- portfolio value against cash and the index;
- the share invested against the budget;
- drawdowns, the open positions and every trade;
- a scoreboard by period.

A switch at the top picks **Brazil** (the breakout rules) or **Sweden** (the
monthly momentum rotation); `#br` and `#se` in the address open either one.

Settings you can change, recomputed in the browser:
- Both markets: start date, capital, costs and taxes.
- Brazil: also risk per trade, number of positions and the regime filter.
- Sweden: also *Protection*, the index filter of the protected version, off by
  default (the selected rule).

For Sweden the engine also models Avanza's courtage classes, the yearly ISK tax
(charged on the last day of data for the current year) and the sale of a slice
when that tax leaves the cash negative.

**Why each trade happened.** The trade close-up (click a stock in the book or
in the activity list) has three lists:

- **Why it was bought.** Every entry rule with the value it saw on the signal
  day. Brazil: the breakout over the prior 20-session high, the 200- and 50-day
  averages, the 6-month return against CDI, the momentum score, the regime
  budget and the sizing. Sweden: the review date, the stock's ranking position
  and 12-1 momentum, and the protection state.
- **Stop and target.** Brazil: the stop price and distance (3 ATR(20), 4% to
  15%, fixed). Sweden: no stop. Neither market has a profit target, and the
  list says what ends the position instead. It also shows how the run's closed
  trades ended so far: average gain of the winners, average loss of the losers,
  and how long each lasted.
- **Why it was sold.** The rule that fired, with its values. For example, the
  close and the 200-day average when the trend broke, the stop, the budget
  change, or the ranking position at the review.

The activity list and the next-open orders give the same reasons in short form.
To make this possible, the data carries, for each stock and day, a code for the
exit rule that fired, plus the prior 20-session high (Brazil) or the ranking
position at each review (Sweden).

**One stock alone.** "Stocks" picks a single stock (any of the 80 that gave at
least one buy signal since 2006). The rules then trade only that stock, and the
rest of the book stays in cash. "Position size" chooses between the rule's
sizing (risk per trade at the stop) and the whole book on each entry. A
buy-and-hold line of the same stock (dividends reinvested, no costs) is added to
the value and drawdown charts, the tiles and the tables.

This is a close-up of how the rules trade one stock, not a strategy. For
example, PETR4 alone from 2006 made 9.3% a year with the rule's sizing (mostly
CDI) and 10.4% with the whole book. Holding it made 12.5% a year with a 90%
worst fall; the rules' worst fall was 6% and 48% respectively.

The page carries its own JavaScript copy of the backtest engine. `--check` runs
that copy in Node against `backtest.run_backtest` on the same inputs and fails if
any day's portfolio value differs by more than 1e-9 (in practice they agree to
the last floating-point digit). It checks the cash line too. Six settings are
checked for Brazil and five for Sweden (protection on and off, ISK tax, courtage,
capital from 20,000 to 600,000 SEK, one stock alone). The test suite repeats the
check on synthetic data for both markets.

## The daily page

The first panel after the regime, **O que fazer com cada ação, tendo ou não**,
answers "what do I do with this stock" for anyone, not only for the reference
book. Each stock gets two answers:

- **Se você não tem** (if you don't have it): *Comprar*, *Esperar* or *Não comprar*.
- **Se você tem** (if you have it): *Manter* or *Vender*.

The reason that applies to you is shown under the matching answer.

Tick the stocks you own and the panel turns into a plan for the next open: what
to sell, what to keep, and what to buy with the capital typed in. Buys follow
the same limits as the strategy: at most 10 stocks, 3 per sector, the regime
budget in Brazil, and 10% each in Sweden. They come with a value and a quantity.
The ticks are kept in the browser (localStorage) and never leave it.

The plan ends with the **stop** and the **target** (objetivo) for the market.
In Brazil each buy comes with its stop price; holdings you keep show their stop
too. In Sweden there is no stop. Neither market has a profit target: the plan
says what ends a position, and how closed positions ended in the strategy's
history. For example, Brazil's 327 closed positions: the winners gained +30% on
average over about 107 sessions, the losers lost -7% over about 29, and 47%
were winners.

- **Brazil, if you have it.** Sell when the close is under the 200-day average,
  the momentum score is negative, the stock lost liquidity, or the rate regime
  is at 0%. Otherwise keep, with a suggested stop 3 ATR under the last close
  (the reference book's own stop when it holds the stock).
**Sweden has two versions**, switched at the top of the page next to the market:

- *Sempre investida* (always invested) is the rule the cross-market check chose.
- *Com proteção* (protected) is the same rotation, but the whole book goes to
  cash for the next month whenever OMXS30 closes a month below its 200-day
  average.

Each version has its own data file (`data_se.json`, `data_se_protect.json`). The
page remembers the last one picked, and the ticked holdings are shared by both.
The protected version is a risk choice, not a better rule; see the table at the
end of [Cross-market check](#cross-market-check-oslo-copenhagen-helsinki).

- **Sweden, if you have it.** Keep while the stock ranks in the top 20; sell
  below that (the rule acts at the monthly review). If you don't have it, buy
  when it is in the top 10. The rule buys only at month-end reviews; buying
  mid-month changed little in the tests (reviews 5 to 15 sessions early gave
  similar results).

`python -m active_rr.dashboard` writes `active_rr/output/dashboard_site/`:
`index.html`, `markets.json` (the list for the market switch) and one data file
per market, `data_br.json` (about 0.7 MB) and `data_se.json` (about 1.2 MB).
The switch at the top of the page loads the other market's file; every label
(currency, index, cash rate, costs, taxes, liquidity floor, periods) comes from
that file. Open the page through a web server or publish all the files together;
opening `index.html` straight from disk does not work. The text is in Portuguese.

```bash
python -m active_rr.dashboard --refresh        # download prices for both markets, then build the page
python -m active_rr.dashboard --market se      # rebuild only Sweden's file; Brazil's stays as it was
python -m http.server -d active_rr/output/dashboard_site 8000   # then open http://localhost:8000
```

What it shows, all as of the last close in the data:

| Section | Content | Source |
|---|---|---|
| Regime de hoje | budget for stocks (0/50/100%) and the two switches behind it; Sweden has no regime filter and shows the date of the next monthly review | `signals.regime_state`, `signals.rotation_regime_state` |
| Ordens e carteira | SELL/TRIM/BUY/HOLD/SKIP/WATCH rows; value and quantity scaled to the capital typed in. Sweden shows each stock's place in the ranking and its 1-year volatility instead of the stop and momentum score | `signals.daily_view` (reference book since 2006; Sweden since 2009) |
| Testar uma ação | for any stock of the market (79 in Brazil, 116 in Sweden): a verdict, every rule with its value, the size for the typed capital, a year of prices with the 50/200-day averages, the score against its cut, and the strategy's past trades in that stock. Brazil adds the stop and the prior 20-session high; Sweden shows the stock's ranking, the volatility of the 10th name each day, and the review date | `strategy.opportunity_frame`, `rotation.scores`, `Signals`, `backtest.round_trips` |
| A estratégia | the rules, costs and taxes, and results by period against cash after tax, the index, the same run without the regime filter (Brazil), and the XACT Sverige ETF with dividends (Sweden, from 2013) | `Market.periods`, `report.benchmark_returns`, `backtest.perf_stats` |

How to read the verdict:

| Verdict | Meaning |
|---|---|
| Comprar na abertura | passed every rule and the book has budget, a free slot and room in the sector |
| Sinal válido, mas sem espaço | passed every rule, but budget, slots or the sector limit are full |
| Observar | passed liquidity, trend, cash and score; waiting for a close above the prior 20-session high |
| Em carteira: manter / Vender / Reduzir | the reference book holds it; the row says what to do at the next open |
| Não compra hoje | lists the rules it failed |

In Sweden the verdicts follow the rotation: *Em carteira: manter* (held; sold
only below rank 20 at a review), *Candidata na próxima revisão* (in today's top
10 but not held; the text says whether the book or the sector is full), *Não
compra* (outside the top 10), *Fora do ranking* (fails the liquidity floor),
and *Comprar/Vender na abertura* on a review day.

Notes:

- Prices on the charts include reinvested dividends (the series the rules use);
  the last point equals the last traded price.
- The stop and size shown for a stock not in the book are estimates from the
  last close. The real stop is set from the fill price at the open.
- A person starting today holds nothing: they follow only the BUY rows. The
  HOLD rows describe the reference book.
- `#br-PETR4` or `#se-VOLV-B` in the address opens the page on that market and
  stock. Old links such as `#PETR4` open Brazil.
- The page is a snapshot. Rebuild and republish it after each close; nothing in
  the browser recomputes the signals.

## Sweden: the frozen rules on another market

The rules were run once on Nasdaq Stockholm, unchanged. Only the units changed,
and they were fixed in `market.py` before the first Swedish run:

| Item | Brazil | Sweden |
|---|---|---|
| Stocks | 79 from `stock_etl.py` | 116 Large and Mid Cap shares, one class per company (`market.SE_STOCKS`); 7 more no longer download |
| Regime index | Ibovespa `^BVSP` (total return) | OMXS30 `^OMX` (price only; Yahoo's history starts on 2008-11-20) |
| Cash rate | CDI (FRED `IRSTCI01BRM156N`) | STIBOR 3 months (FRED `IR3TIB01SEM156N`); idle cash earns it but never less than 0%, as a retail account did in 2015-2021; the regime reads the rate itself |
| Trading calendar | days the index printed, plus trailing days whose index close Yahoo has not published yet (most shares printed) | days most listed shares printed |
| Liquidity floor | R$ 2 million a day | 5 million SEK a day |
| Trading costs | R$ 7 + 0.0325% per order, 0.10% slippage | Avanza courtage, the cheapest class for each order (0.25% min 1 kr, 0.15% min 39 kr, 0.069% min 69 kr, or 99 kr flat), 0.10% slippage |
| Taxes | 15% on monthly net gains, 15% on cash income | ISK account: no tax on gains or income; a yearly tax on the average account value (0.375% to 1.086% a year, 30% of the government rate plus a margin), with 150,000 SEK tax-free in 2025 and 300,000 SEK from 2026 |
| Start | 2006-01-02 | 2009-08-03, when OMXS30's 200-day average exists |

Results for a 100,000 SEK book, after courtage, slippage and the ISK tax. Every
year is out of sample: no Swedish data was used to choose anything.

| Stretch | Strategy | Without the regime filter | STIBOR 3m | Cash after ISK tax | OMXS30 (price) | Strategy's worst fall | OMXS30's worst fall |
|---|---|---|---|---|---|---|---|
| 2009-2019 | 1.1% a year | 2.4% | 0.5% | -0.1% | 7.0% | -38% | -28% |
| 2020-2022 | 0.8% | 15.3% | 0.3% | -0.1% | 4.9% | -20% | -32% |
| 2023 to Dec 2026 | 8.1% | 16.3% | 2.8% | 2.3% | 12.9% | -12% | -21% |
| 2020-2026 | 4.8% | 15.8% | 1.7% | 1.2% | 9.3% | -20% | -32% |
| Whole run 2009-2026 | 2.6% | 7.6% | 1.0% | 0.4% | 7.9% | -42% | -32% |

What this says:

- **The rules did not carry over.** Over 17 years the strategy made 2.6% a year
  against 7.9% for the index, and its worst fall (-42%, from 2015 to 2020) was
  deeper than the index's. It beat cash only because Swedish cash paid almost nothing.
- **The regime filter was the biggest drag**, about 5 points a year over the
  run (7.6% a year with the budget always at 100%), almost all of it after 2019.
  It helped in 2011, when the index fell 14.5% and the book sat in cash, but it
  halved the budget through the 2019 rally (+26% for the index) and kept the
  book entirely in cash in 2023 (+17%). In Brazil the filter was chosen on the
  design years, so this is the kind of failure an out-of-sample test exists to
  find. The no-filter column is a diagnostic, not a candidate rule: picking it
  now, after seeing these numbers, would be fitting to Sweden.
- **The stock selection was weak too.** Even without the filter and before any
  cost (not in the table: 5.2% a year with the filter and no costs or tax), the
  strategy did not beat OMXS30 once dividends are counted: OMXS30 is a price
  index, and Swedish dividends add roughly 3 points a year.
- **Costs and tax are heavier for a small book.** Courtage and slippage were
  about 44,000 SEK over the run (orders of about 12,000 SEK pay the 0.25% class),
  and the ISK tax about 10,700 SEK. With a larger book the courtage share falls.
- The equal-weight basket of the same 116 shares made 15.7% a year, which mostly
  measures survivorship: the list is today's Large and Mid Cap, so every name
  is one that did well enough to be there now.

Caveats specific to Sweden:

- **ISK before 2012 did not exist.** For 2009-2011 the 2012 formula is applied to
  approximate government rates of those years, so the whole run is taxed one way.
  The tax-free amount assumes this is the person's only ISK/KF saving.
- **Best courtage class per order is slightly optimistic**: a customer sits in
  one class at a time.
- **Spin-offs are not adjusted** by Yahoo. Autoliv's spin-off of Veoneer on
  2018-06-29 shows as a -27% day, and the strategy, which held Autoliv, booked
  it as a loss of 3.5R (about 5,400 SEK). Other spin-offs may be in the data too.
- Results are in SEK. Someone investing from Brazil would also carry the SEK/BRL
  exchange rate.

```bash
python -m active_rr.data --market se            # download Swedish prices and STIBOR into active_rr/cache/se/
python -m active_rr.report --market se          # the table above
python -m active_rr.signals --market se --capital 200000
```

## Sweden: a strategy of its own

> Superseded in December 2026: the cross-market check below moved Sweden to the
> 12-1 momentum rotation. This section is the record of how the low-volatility
> rotation was chosen. Its numbers predate the rounding fix described in the
> cross-market check. A rerun with the fix moves them by a few tenths of a point
> and keeps the same pick.

After the frozen rules failed, Swedish candidates were compared on Swedish data
with the same discipline as in Brazil. The protocol is written at the top of
`research_se.py` and was fixed before any candidate was run:

1. **Thirteen candidates, fixed in advance.** The breakout rules with three
   regimes (rate and index, index only, none), and a monthly rotation
   (`rotation.py`) with five scores and two regimes. The rotation uses textbook
   settings, none tuned: on the last session of each month, rank the liquid
   stocks by the score, buy the top 10 not yet held at the next open with equal
   weight, and sell a holding only when it falls below rank 20 at a review (or
   loses liquidity). No stops, at most 3 per sector. The regime variant holds
   cash for the whole month while OMXS30 closed the previous month below its
   200-day average.
2. **Design years 2009-08 to 2019-12 only**, 100,000 SEK, Avanza courtage,
   0.10% slippage and the ISK tax.
3. **The pick is the highest worse-half Sharpe**: the lower of the Sharpe ratios
   of 2009-08..2015-12 and 2016..2019. A rule has to work in both halves.
4. **2020 onward is looked at after the pick** and reported whatever it shows.

The holdout is not perfectly clean: the frozen breakout and its no-regime
variant had already been run on 2020 onward (section above). Both are in the
list as they were, and nothing was added or dropped because of them.

**Design years** (the scores: 12-month return without the last month; 6-month
return over volatility; low 1-year volatility; trailing 12-month dividend
yield; the average rank of momentum and low volatility):

| Candidate | Return a year | Worst fall | Sharpe 2009-15 | Sharpe 2016-19 | Worse half | Trades a year |
|---|---|---|---|---|---|---|
| breakout: rate + index (frozen rules) | 1.1% | -38% | 0.47 | -0.60 | -0.60 | 27 |
| breakout: index only | 2.1% | -25% | 0.41 | -0.30 | -0.30 | 26 |
| breakout: no regime | 2.4% | -36% | 0.26 | 0.11 | 0.11 | 20 |
| rotation, 12-1 momentum | 16.4% | -31% | 0.92 | 0.80 | 0.80 | 17 |
| rotation, 12-1 momentum, index regime | 13.3% | -20% | 1.04 | 0.55 | 0.55 | 18 |
| rotation, risk-adjusted 6-month momentum | 12.3% | -26% | 0.77 | 0.65 | 0.65 | 25 |
| rotation, risk-adjusted 6-month momentum, index regime | 9.2% | -20% | 0.85 | 0.25 | 0.25 | 24 |
| **rotation, low volatility (the pick)** | **14.5%** | **-20%** | **0.95** | **1.09** | **0.95** | **3** |
| rotation, low volatility, index regime | 9.8% | -16% | 1.10 | 0.44 | 0.44 | 10 |
| rotation, dividend yield | 16.4% | -22% | 0.99 | 0.93 | 0.93 | 4 |
| rotation, dividend yield, index regime | 10.4% | -24% | 0.97 | 0.35 | 0.35 | 10 |
| rotation, momentum + low volatility | 13.6% | -24% | 0.82 | 0.98 | 0.82 | 13 |
| rotation, momentum + low volatility, index regime | 8.6% | -22% | 0.89 | 0.23 | 0.23 | 16 |

Yardsticks over the same years: cash after the ISK tax -0.1% a year, OMXS30
(price only) 6.9%, and an equal-weight basket of today's 116 shares 18.5% a
year (Sharpe 1.06). That basket holds only companies that are still listed
today, so it carries the full survivorship bias; no candidate beat it.

**A correction after the first look.** The first full run, holdout included,
used an engine that handled one case badly. When the yearly ISK tax left a fully
invested book with slightly negative cash (0.3% to 0.8% of the book), it sold
the weakest *whole* position and recorded the sale as a "regime" exit. Its slot
then stayed in cash until the next review. That happened 7 times in 2009-2026.

That run picked the dividend-yield rotation (worse half 0.953 against 0.950 for
low volatility). Its 2020-2026 result was 16.8% a year.

The fault showed up while building the daily page: a strategy with no regime
filter was listing "regime" exits. It was fixed in the engine for its own sake.
A shortfall now sells a slice of the largest holding, leaving 0.5% cash
(`PortfolioRules.trim_for_cash`, used only by the rotation; Brazil is unchanged
to the cent).

With the fix the two leaders swapped places (0.95 against 0.93), and the
protocol now picks low volatility. The pick follows the protocol. Keeping the
dividend rotation after seeing its 2020+ result would be choosing by the test.
The flip is itself the main finding: the design years cannot tell the two apart.

**2020-01 to 2026-12-11, after the pick:**

| | Return a year | Sharpe | Worst fall | Volatility |
|---|---|---|---|---|
| **The pick: low-volatility rotation** | **9.5%** | **0.55** | **-31%** | **15.8%** |
| XACT Sverige ETF, dividends reinvested | 10.9% | 0.56 | -32% | 18.7% |
| OMXS30 (price only) | 9.3% | 0.48 | -32% | 18.6% |
| Equal-weight basket (survivors, no costs) | 11.6% | 0.56 | -39% | 20.5% |
| Cash after ISK tax | 1.2% | | -1% | 0.6% |

- Pick minus the ETF: -1.7% a year (95% bootstrap interval -7.9 to +4.6;
  stationary blocks of 21 days, 5,000 draws). Pick minus cash: +9.1% (-2.5 to +19.6).
- The pick made about what the ETF made, with less volatility. It shows **no
  edge over simply holding the fund**.
- It holds banks, investment companies (Investor, Industrivärden,
  Lundbergföretagen), Telia, Essity and similar steady names. It trades about
  3 times a year, so costs are about 0.2% a year.
- Its worst fall was in February-March 2020. With no regime filter, the book
  stays invested through a crash.

The other candidates over 2020-2026, shown only for transparency (choosing among
them now would be fitting to the test):

| Candidate | Return a year | Worst fall |
|---|---|---|
| breakout: rate + index (frozen) | 4.8% | -20% |
| breakout: index only | 7.0% | -21% |
| breakout: no regime | 15.8% | -32% |
| rotation, 12-1 momentum | 24.1% | -44% |
| rotation, 12-1 momentum, index regime | 13.4% | -31% |
| rotation, risk-adjusted 6-month momentum | 13.1% | -39% |
| rotation, risk-adjusted 6-month momentum, index regime | 5.8% | -31% |
| rotation, low volatility, index regime | 9.3% | -12% |
| rotation, dividend yield | 16.7% | -37% |
| rotation, dividend yield, index regime | 11.8% | -14% |
| rotation, momentum + low volatility | 11.6% | -32% |
| rotation, momentum + low volatility, index regime | 11.9% | -14% |

Two patterns stand out.

- **The spread is wide.** The five always-invested rotations ran from 9.5% to
  24.1% a year (15.0% on average) against 10.9% for the fund. The protocol could
  not have known in 2019 which would lead.
- **The index regime cut the falls** for three of the five scores (low
  volatility, dividend yield, the combined score): from -31% to -37% down to
  -12% to -14%. In the design years it lowered the Sharpe of every score, so it
  was not picked.

**Robustness of the pick** (diagnostics, not used to choose). Return a year in
2020-2026:

| Variant | Return a year |
|---|---|
| 5 names, sell below rank 10 | 8.0% |
| 15 names, sell below 30 | 11.0% |
| 20 names, sell below 40 | 9.7% |
| 10 names, sell below 10 (no buffer) | 11.5% |
| 10 names, sell below 30 | 11.8% |
| No sector cap | 8.1% |
| 500,000 SEK | 9.2% |
| 30,000 SEK | 9.5% |
| Review 5 sessions before month end | 10.3% |
| Review 10 sessions before month end | 9.7% |
| Review 15 sessions before month end | 9.2% |

Nearby settings give 8% to 12% a year: the result is not a lucky setting, and
it is not better than the fund either.

What to take from it:

- For Swedish shares the bar is a cheap index fund with dividends, not OMXS30.
  The rotation is a lower-volatility way to hold Swedish equities. It is not a
  proven improvement on the fund.
- Every candidate picks from today's list of companies. That flatters all of
  them, and the equal-weight basket shows by how much.
- The holdout has now been seen. Any new Swedish rule chosen from these numbers
  needs fresh data: another Nordic market, or the months after December 2026.

```bash
python -m active_rr.research_se              # the design table and the pick
python -m active_rr.research_se --holdout    # adds 2020-now
python -m active_rr.report --market se       # the pick by period, with the ETF
python -m active_rr.signals --market se --capital 200000
```

## Cross-market check: Oslo, Copenhagen, Helsinki

By December 2026 both home markets had been seen end to end, holdouts included,
so any new rule chosen from them could not be tested on them again. Three
markets never used for anything became the test. The protocol is at the top of
`research_v2.py`. It was committed and pushed (commit 10401dc) before any
candidate ran on them; only their data coverage had been checked.

**Protocol**

1. Nine candidates, fixed in advance:
   - breakout, rate + index regime (Brazil's rule);
   - breakout, no regime;
   - rotation, low volatility (Sweden's rule at the time);
   - rotation, low volatility with the index regime;
   - rotation, dividend yield;
   - rotation, 12-1 momentum;
   - rotation, momentum + low volatility;
   - rotation, momentum + low volatility + dividend yield (new);
   - the same three-score rotation with the index regime.

   The rotations keep the Swedish settings: 10 names, sell below 20, month-end
   reviews, 3 per sector.
2. Training: Brazil and Sweden, with each market's own costs and taxes, in four
   stretches: Brazil 2006-2019 and 2020-now, Sweden 2009-2019 and 2020-now.
3. Pick: the highest *worst* Sharpe over the four stretches.
4. Fresh check: Norway (57 stocks) and Finland (43) from June 2006, Denmark (37)
   from 2014, when Yahoo's Danish index starts. One cost model for all: 0.15%
   courtage and 0.10% slippage per side, no tax.
5. Decision: a home market's rule is replaced only if the pick has the higher
   average Sharpe over the three fresh markets.

**Training** (Sharpe over the market's own cash, return a year in brackets):

| Candidate | Brazil 2006-19 | Brazil 2020-26 | Sweden 2009-19 | Sweden 2020-26 | Worst |
|---|---|---|---|---|---|
| breakout, rate + index regime | 0.70 (20.9%) | -0.01 (9.3%) | 0.08 (0.7%) | 0.28 (4.9%) | -0.01 |
| breakout, no regime | 0.53 (19.0%) | -0.03 (7.8%) | 0.21 (2.4%) | 0.78 (15.6%) | -0.03 |
| rotation, low volatility | 0.14 (11.6%) | -0.10 (6.2%) | 1.00 (14.5%) | 0.52 (9.0%) | -0.10 |
| rotation, low volatility, index regime | 0.19 (12.5%) | -0.30 (5.9%) | 0.89 (9.8%) | 0.74 (9.1%) | -0.30 |
| rotation, dividend yield | 0.29 (15.3%) | -0.21 (2.0%) | 0.97 (16.5%) | 0.86 (16.6%) | -0.21 |
| **rotation, 12-1 momentum** | **0.39 (18.5%)** | **0.10 (8.9%)** | **0.86 (16.1%)** | **0.83 (23.1%)** | **0.10** |
| rotation, momentum + low volatility | 0.33 (16.0%) | -0.09 (6.1%) | 0.87 (13.6%) | 0.61 (11.2%) | -0.09 |
| rotation, three scores | 0.44 (18.7%) | -0.10 (5.9%) | 0.95 (14.4%) | 0.60 (10.9%) | -0.10 |
| rotation, three scores, index regime | 0.48 (17.8%) | -0.32 (4.7%) | 0.86 (10.2%) | 0.79 (10.5%) | -0.32 |

The momentum rotation is the only candidate with a positive Sharpe in all four
stretches, so it is the pick.

**Fresh markets** (whole run; Sharpe, return a year, worst fall):

| Candidate | Norway 2006-26 | Denmark 2014-26 | Finland 2006-26 | Average Sharpe |
|---|---|---|---|---|
| **breakout, rate + index regime** | 0.82, 11.9%, -17% | 0.64, 8.7%, -18% | 0.54, 6.2%, -20% | **0.666** |
| breakout, no regime | 0.63, 11.6%, -27% | 0.78, 12.4%, -20% | 0.49, 7.2%, -29% | 0.632 |
| rotation, low volatility | 0.42, 9.6%, -65% | 0.90, 14.8%, -34% | 0.44, 8.0%, -54% | 0.588 |
| rotation, low volatility, index regime | 0.53, 9.0%, -26% | 0.77, 9.9%, -26% | 0.52, 6.0%, -22% | 0.603 |
| rotation, dividend yield | 0.53, 13.1%, -65% | 0.84, 14.2%, -24% | 0.50, 9.4%, -59% | 0.624 |
| **rotation, 12-1 momentum (the pick)** | 0.49, 12.5%, -65% | 0.91, 19.5%, -34% | 0.36, 7.0%, -64% | **0.590** |
| rotation, momentum + low volatility | 0.45, 10.4%, -66% | 0.82, 13.9%, -29% | 0.43, 7.7%, -60% | 0.567 |
| rotation, three scores | 0.48, 10.8%, -65% | 0.75, 11.7%, -29% | 0.49, 9.2%, -59% | 0.573 |
| rotation, three scores, index regime | 0.53, 9.4%, -32% | 0.90, 12.2%, -26% | 0.57, 6.8%, -27% | 0.667 |

Yardsticks over the same runs: OBX 9.3% a year (worst fall -65%), the OMX
Copenhagen GI 10.5% (-42%), the OMX Helsinki price index 1.8% (-68%). Equal-weight
baskets of today's lists, which carry survivorship bias and no costs: 14.8%,
15.0% and 9.5%.

**Decision**

- **Brazil keeps the breakout rules.** The pick averaged 0.590 against 0.666
  for the current rule.
- **Sweden moves to the momentum rotation.** It averaged 0.590 against 0.588 for
  the low-volatility rotation.

**A correction after the run** (December 2026, while porting the engine to the
simulator page). In months when the book was fully invested, cash ended at
exactly zero. Rounding noise of about 1e-12 then decided whether the rule that
covers a cash shortfall (`trim_for_cash`, rotations only) fired. When it did,
it sold 0.5% of a holding for nothing.

The rule now needs a real shortfall (more than 0.0001% of the book). The tables
above are the rerun with that fix:
- **Decisions unchanged.** The pick, Brazil's decision and Sweden's decision
  all stay the same.
- **Momentum's lead shrank.** It was 0.608 against 0.590 before the fix, and is
  0.590 against 0.588 now: a tie in all but name.
- **Brazil is unaffected**, since its rules never use that one.

**What it says**

- **The Brazilian rule travelled better than the Swedish test suggested.** On
  the fresh markets it had the best average Sharpe and by far the smallest worst
  falls (17% to 20%, with 2008 included). Sweden's own history starts in August
  2009, after the 2008 crash, which is exactly when the regime filter earns its
  keep. Its failure in Sweden came from a window without a long bear market.
- **Sweden's change is a coin flip on the evidence.** 0.590 against 0.588 is
  far inside the noise of three markets. The protocol said to switch, so it switched.
  The momentum rotation is also the most aggressive candidate:
  - in Sweden, +105% in 2020 and -24% in 2022;
  - on the fresh markets, -65% in 2008.

  It trades about 18 times a year against 3.
- **Always-invested rotations need a crash plan.** Every rotation without the
  index regime fell 54% to 66% in Norway and Finland in 2008. With the regime
  they fell 22% to 32%. On the fresh markets the three-score rotation with the
  regime tied the Brazilian rule (0.67). It was not the pick because Brazil
  2020-2026 was its worst stretch. Someone who cannot sit through a 50% fall
  should prefer a regime variant, as a risk choice, not a performance claim.
  The daily page offers one for Sweden (below).
- **Nothing here beats the survivor baskets.** Today's company lists flatter
  every candidate and every basket the same way.

**The protected Swedish version** (added on request after the check; the same
momentum rotation with the index regime; never part of any pick):

| Momentum rotation | Always invested | Protected |
|---|---|---|
| Sweden 2009-2019 | 16.1% a year, worst fall -31% | 13.2%, -20% |
| Sweden 2020-2026 | 23.1%, -45% (2022) | 13.4%, -31% |
| Sweden 2009-2026 | 18.9%, -45% | 13.3%, -31%; about 70% invested on average |
| Norway 2006-2026 | 12.5%, -65% (2008) | 10.1%, -31% |
| Denmark 2014-2026 | 19.5%, -34% (March 2020) | 16.2%, -33% |
| Finland 2006-2026 | 7.0%, -65% (2008-09) | 8.2%, -29% |

- **It helps in slow bear markets.** It halved the 2008 falls.
- **It does little in fast crashes.** In March 2020 the market fell before a
  month-end check could react.
- **It costs return in rising years**, such as 2020-2021 in Sweden. It can also
  lose on whipsaws: -10% in 2025 against +2% for the always-invested version.

```bash
python -m active_rr.data --market no             # likewise dk, fi: research-only markets, no page
python -m active_rr.research_v2                  # the training table and the pick
python -m active_rr.research_v2 --fresh          # adds the fresh markets and the decision
```

## How the rules were chosen

**Protocol.** Design on 2006-2019 only. Validation on 2020-2022, looked at once,
with one documented fix allowed. Test on 2023 onwards, looked at once after
everything was frozen. Choices were made on the average effect of a setting across
large grids of runs, not on the best single run.

**What the design years showed** (Sharpe over CDI, median across the grid):

- Momentum is the factor that works in this universe. A machine-learning ranker
  trained walk-forward on about 40 factors was worse than the plain momentum
  score (rank correlation with later returns 0.004, t = 0.3, against 0.063,
  t = 3.1) and its portfolio did not beat CDI. Rejected.
- Wide exits beat tight ones (0.61 against 0.34). Trailing stops of 5 to 7 ATR
  lowered the result (0.62 to 0.42-0.48). Rejected.
- The interest-rate switch was the most useful regime filter (0.61 with it, 0.44
  with no filter). A four-indicator regime was worse than the two used here.
- Requiring a 20-day breakout gave the smallest worst fall (-17% against -23%
  with no trigger).
- A monthly "top momentum" rotation had no advantage after costs and taxes.
- FIIs, ETFs and crypto are in the dataset and the engine can trade them
  (`Params.classes`), but the tests did not support adding them. A BTC/ETH sleeve
  looked good in the design years because of two trades in 2015-2017 and made the
  test years worse (7.8% a year against 10.0%).

**A flaw found on the way.** The first candidate looked excellent (28% a year)
because one position, MGLU3, was allowed to grow to 74% of the book. The
concentration limit (trim above 20%) and the sector cap exist because of that.
With them, MGLU3 is still about a third of the design-years profit. Without
MGLU3 the design-years Sharpe falls from 0.70 to 0.53, and an earlier version of
the rules without its five best stocks fell to 0.30.

**Validation.** The first frozen version failed: 3.5% a year against 6.6% for CDI
with a 33% fall. It was fully invested going into March 2020 and kept buying
during the 2021-2022 rate hikes. The fix, decided from design-years evidence: the
rate rule became a hard gate (budget 0%, not a partial cut), positions are sold
when the budget shrinks, and the sector cap was added.

**Test.** One look: 10.0% a year against 13.2% for CDI and 11.0% for the Ibovespa.
The window includes 26 October 2026, when the Ibovespa fell 13.9% in one session;
the book lost 7.4% that day. In 2025 the rate gate kept the book in cash while
the index rose 34%.

**Robustness of the unseen years (2020-2026).**

- Trading costs doubled or tripled: 9.0% to 9.6% a year (9.4% as modelled).
- Orders delayed one more day: 9.5%.
- No taxes at all: 13.5% a year. Taxes cost about 4 points a year.
- 864 nearby rule sets: median Sharpe 0.64 in the design years and -0.08 in the
  unseen years, with no correlation between the two (-0.02). Picking the best
  design-years variant would not have helped.
- With the R$ 20,000 exemption, a R$ 100,000 book started in 2020 makes 10.3%
  instead of 9.7%; a R$ 30,000 book started in 2023 makes 10.6% instead of 9.2%.

## What can still be wrong

Next steps for Brazil, and what the Swedish test leaves open, are in [ROADMAP.md](ROADMAP.md).


- **Survivorship.** The stock list is today's hand-picked list. Companies that
  failed or were delisted are missing (11 of the 130 tickers in the ETL lists no
  longer download at all). This flatters every number built from the list,
  including the equal-weight benchmark.
- **Few regimes.** Twenty years hold only a handful of interest-rate cycles. The
  rate rule helped in the design years and added nothing in the unseen ones.
- **Data.** Prices come from Yahoo Finance and needed repairs (see below). CDI
  is a monthly series from FRED turned into a daily rate.
- **Taxes and cash are simplified.** Cash is assumed to earn 100% of CDI taxed
  at 15%; shorter holdings of fixed income are taxed at higher rates. Day trades,
  JCP withholding and custody fees are not modelled.
- **Fills.** Orders fill at the open with fixed slippage. That is reasonable for
  a book of this size in stocks trading R$ 2 million a day, not for a large one.

## Data and cleaning

`data.py` downloads daily prices with `yfinance` for the tickers in
`stock_etl.py` (119 usable: 79 stocks, 32 FIIs, 6 crypto, 2 ETFs) and the
Brazilian policy rate from FRED (`IRSTCI01BRM156N`). Yahoo's B3 history has three
recurring defects, and each repair is logged in `Panel.cleaning_log`:

| Defect | Example | Repair | Count |
|---|---|---|---|
| Bad print that reverts | a price printed at 10 times its value for a day | removed | 37 |
| Unadjusted corporate action | UGPA3 +119% on 2021-06-28 | earlier history rescaled | 28 |
| Absurd dividend | a single dividend above 60% of the price | ignored | 3 |

Real crashes are kept: a large fall that does not revert stays in the data. The
adjusted close from Yahoo is not used; the package builds its own total-return
index from closes and dividends.

## Files

| File | Role |
|---|---|
| `market.py` | the markets (Brazil, Sweden): tickers, index, cash rate, calendar, liquidity floor, costs, taxes, page labels; `market.use("se")` switches every module |
| `universe.py` | ticker lists, asset classes, sector groups of the active market |
| `data.py` | download, cleaning, total-return index, the `Panel` |
| `factors.py` | point-in-time factors per stock and for the market |
| `strategy.py` | `Params` (the selected rules are the defaults), regime, signals |
| `rotation.py` | the monthly rotation used in Sweden: scores, month-end reviews, signals and rules |
| `research_se.py` | the Swedish research: 13 candidates on 2009-2019, the pick, and the 2020-now look (`--holdout`) |
| `research_v2.py` | the cross-market check: 9 candidates trained on Brazil and Sweden, judged on Norway, Denmark and Finland (`--fresh`) |
| `backtest.py` | day-by-day portfolio engine, costs, taxes, statistics |
| `report.py` | results by research period against the benchmarks |
| `signals.py` | regime, orders for the next session, watch-list |
| `simulator.py`, `simulator_template.html` | the interactive replay page |
| `dashboard.py`, `dashboard_template.html` | the daily page: regime, orders, and a checker for any stock (`python -m active_rr.dashboard`) |
| `../tests/test_active_rr.py` | 37 tests on synthetic data |

```bash
python -m unittest discover -s tests -p 'test_active_rr.py' -v
```

The tests need no network. They check that signals never use future data, that
fills, stops, sizing, taxes and caps behave as described above, that the cleaning
rules keep real crashes, and that the simulator page computes the same portfolio
as the Python engine.

Past results do not predict future ones, and nothing here is investment advice.
