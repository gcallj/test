# active_rr: cash by default, stocks only when the odds are good

A small, rule-based way to invest actively on B3. Money sits in cash earning CDI.
It moves into stocks only when two things line up: the interest-rate regime is
friendly, and a liquid stock in a strong uptrend breaks to a new high. Every
position risks about 1% of the book, and it is sold when its trend breaks.

The rules were designed on Brazil. The same frozen rules also run on Nasdaq
Stockholm (`--market se`) as an out-of-sample test; see [Sweden](#sweden-the-frozen-rules-on-another-market).
They did not carry over.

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

```bash
python -m active_rr.data          # baixa precos e CDI (cache local)
python -m active_rr.signals --refresh --capital 50000 --start 2026-12-14
python -m active_rr.report        # evidencia por periodo
python -m active_rr.simulator     # pagina interativa em active_rr/output/simulator.html
python -m active_rr.dashboard     # painel do dia (Brasil e Suecia): regime, ordens e teste de qualquer acao
python -m active_rr.data --market se && python -m active_rr.report --market se   # Suecia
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
| TRIM | sell part of a position that grew past the concentration limit |
| HOLD | keep; the stop shown is the resting stop |
| SKIP | a valid setup with no room for it (budget, slots or sector limit) |
| WATCH | strong uptrend, waiting for a new 20-day closing high |

It also writes `active_rr/output/signals_latest.csv` and `.json`. Both
`active_rr/cache/` and `active_rr/output/` are git-ignored.

Every command takes `--market se` for Nasdaq Stockholm (amounts in SEK). Swedish
data lives in `active_rr/cache/se/` and the outputs in `active_rr/output/se/`.

## The simulator

`python -m active_rr.simulator` writes two things:

- `active_rr/output/simulator.html`: one self-contained file, open it in a browser;
- `active_rr/output/simulator_site/` (`index.html` + `data.json`): the same page for hosting.

The page replays the strategy one trading day at a time: portfolio value against
CDI and the Ibovespa, the share invested against the regime budget, drawdowns,
the open positions, every trade, and a scoreboard split into design, validation
and test years. The start date, capital, risk per trade, number of positions,
regime filter, costs and taxes can be changed, and the run is recomputed in the
browser.

The page carries its own JavaScript copy of the backtest engine. `--check` runs
that copy in Node against `backtest.run_backtest` on the same inputs and fails if
any day's portfolio value differs by more than 1e-9 (in practice they agree to
the last floating-point digit). The test suite repeats the check on synthetic data.

## The daily page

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
| Regime de hoje | budget for stocks (0/50/100%) and the two switches behind it | `signals.regime_state` |
| Ordens e carteira | SELL/TRIM/BUY/HOLD/SKIP/WATCH rows; value and quantity scaled to the capital typed in | `signals.daily_view` (reference book since 2006) |
| Testar uma ação | for any stock of the market (79 in Brazil, 116 in Sweden): a verdict, every entry rule with its value, the stop and size for the typed capital, a year of prices with the 50/200-day averages and the prior 20-session high, the momentum score against the 1.0 cut, and the strategy's past trades in that stock | `strategy.opportunity_frame`, `Signals`, `backtest.round_trips` |
| A estratégia | the rules, costs and taxes, and results by period against cash after tax, the index and the same run without the regime filter | `Market.periods`, `report.benchmark_returns`, `backtest.perf_stats` |

How to read the verdict:

| Verdict | Meaning |
|---|---|
| Comprar na abertura | passed every rule and the book has budget, a free slot and room in the sector |
| Sinal válido, mas sem espaço | passed every rule, but budget, slots or the sector limit are full |
| Observar | passed liquidity, trend, cash and score; waiting for a close above the prior 20-session high |
| Em carteira: manter / Vender / Reduzir | the reference book holds it; the row says what to do at the next open |
| Não compra hoje | lists the rules it failed |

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
| Trading calendar | days the index printed | days most listed shares printed |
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
| `backtest.py` | day-by-day portfolio engine, costs, taxes, statistics |
| `report.py` | results by research period against the benchmarks |
| `signals.py` | regime, orders for the next session, watch-list |
| `simulator.py`, `simulator_template.html` | the interactive replay page |
| `dashboard.py`, `dashboard_template.html` | the daily page: regime, orders, and a checker for any stock (`python -m active_rr.dashboard`) |
| `../tests/test_active_rr.py` | 27 tests on synthetic data |

```bash
python -m unittest discover -s tests -p 'test_active_rr.py' -v
```

The tests need no network. They check that signals never use future data, that
fills, stops, sizing, taxes and caps behave as described above, that the cleaning
rules keep real crashes, and that the simulator page computes the same portfolio
as the Python engine.

Past results do not predict future ones, and nothing here is investment advice.
