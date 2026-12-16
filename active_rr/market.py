"""Markets the strategy can run on, and the switch between them.

The rules (``strategy.Params``) are the same everywhere. A market only supplies
units and plumbing: which tickers, which index drives the regime, which rate
pays the cash, the currency, the liquidity floor in local money, the trading
costs and the tax model.

    from active_rr import market
    market.use("se")          # every module now reads Swedish data, costs and taxes
    market.current().name     # "Suécia"

The Brazilian market is the default and is exactly the setup the rules were
designed on. On Sweden the Brazilian rules were first run unchanged and failed
(README, Sweden section). Sweden now runs a monthly rotation into the ten
liquid stocks with the best 12-1 momentum (``rotation.py``), chosen by the
cross-market protocol in ``research_v2.py``: trained on Brazil and Sweden,
checked on Norway, Denmark and Finland, which were never used to design
anything. Those three markets are research-only: no page, no recommendations.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

# --------------------------------------------------------------------------- #
# Sweden: Nasdaq Stockholm Large and Mid Cap, one share class per company
# (the more liquid one). Today's list: companies that left the exchange are
# missing, the same survivorship bias as the Brazilian list.
# --------------------------------------------------------------------------- #
SE_STOCKS: dict[str, str] = {
    # banks, brokers, insurance, finance
    "NDA-SE.ST": "financials", "SEB-A.ST": "financials", "SHB-A.ST": "financials", "SWED-A.ST": "financials",
    "AZA.ST": "financials", "SAVE.ST": "financials", "INTRUM.ST": "financials", "EQT.ST": "financials",
    "BHG.ST": "consumer", "RESURS.ST": "financials", "HOFI.ST": "financials",
    # investment companies
    "INVE-B.ST": "investment_companies", "INDU-C.ST": "investment_companies", "KINV-B.ST": "investment_companies",
    "LUND-B.ST": "investment_companies", "LATO-B.ST": "investment_companies", "BURE.ST": "investment_companies",
    "RATO-B.ST": "investment_companies",
    # industrials
    "ATCO-A.ST": "industrials", "EPI-A.ST": "industrials", "SAND.ST": "industrials", "SKF-B.ST": "industrials",
    "VOLV-B.ST": "industrials", "ALFA.ST": "industrials", "ASSA-B.ST": "industrials", "SAAB-B.ST": "industrials",
    "TREL-B.ST": "industrials", "SECU-B.ST": "industrials", "LOOMIS.ST": "industrials", "NIBE-B.ST": "industrials",
    "INDT.ST": "industrials", "LIFCO-B.ST": "industrials", "ADDT-B.ST": "industrials", "BEIJ-B.ST": "industrials",
    "LAGR-B.ST": "industrials", "MTRS.ST": "industrials", "SYSR.ST": "industrials", "TROAX.ST": "industrials",
    "BUFAB.ST": "industrials", "OEM-B.ST": "industrials", "ALIG.ST": "industrials", "HUSQ-B.ST": "industrials",
    "EPRO-B.ST": "industrials", "NOLA-B.ST": "industrials", "AFRY.ST": "industrials", "SWEC-B.ST": "industrials",
    "BRAV.ST": "industrials", "SKA-B.ST": "industrials", "NCC-B.ST": "industrials", "PEAB-B.ST": "industrials",
    "INWI.ST": "industrials", "VOLCAR-B.ST": "consumer", "ALIV-SDB.ST": "consumer",
    # materials
    "BOL.ST": "materials", "SSAB-A.ST": "materials", "HOLM-B.ST": "materials", "SCA-B.ST": "materials",
    "LUMI.ST": "materials", "BILL.ST": "materials",
    # consumer
    "HM-B.ST": "consumer", "ELUX-B.ST": "consumer", "EVO.ST": "consumer", "THULE.ST": "consumer",
    "DOM.ST": "consumer", "MIPS.ST": "consumer", "CLAS-B.ST": "consumer", "MEKO.ST": "consumer",
    "BETS-B.ST": "consumer", "KIND-SDB.ST": "consumer", "BETCO.ST": "consumer", "NOBI.ST": "consumer",
    "EMBRAC-B.ST": "consumer", "MTG-B.ST": "consumer", "VPLAY-B.ST": "consumer", "LIME.ST": "consumer",
    # staples
    "ESSITY-B.ST": "staples", "AAK.ST": "staples", "AXFO.ST": "staples", "ICA.ST": "staples", "SWMA.ST": "staples",
    # health care
    "AZN.ST": "health", "GETI-B.ST": "health", "EKTA-B.ST": "health", "SOBI.ST": "health", "ARJO-B.ST": "health",
    "SECT-B.ST": "health", "VITR.ST": "health", "MCOV-B.ST": "health", "AMBEA.ST": "health", "ATT.ST": "health",
    "BIOA-B.ST": "health", "XVIVO.ST": "health", "CAMX.ST": "health", "BONEX.ST": "health",
    # technology
    "ERIC-B.ST": "tech", "HEXA-B.ST": "tech", "SINCH.ST": "tech", "MYCR.ST": "tech", "NOTE.ST": "tech",
    "HMS.ST": "tech", "FNOX.ST": "tech", "VIT-B.ST": "tech", "NCAB.ST": "tech", "HTRO.ST": "tech",
    "ABB.ST": "industrials",
    # telecom
    "TELIA.ST": "telecom", "TEL2-B.ST": "telecom", "TIGO-SDB.ST": "telecom",
    # real estate
    "CAST.ST": "real_estate", "BALD-B.ST": "real_estate", "FABG.ST": "real_estate", "WALL-B.ST": "real_estate",
    "WIHL.ST": "real_estate", "SAGA-B.ST": "real_estate", "HUFV-A.ST": "real_estate", "NYF.ST": "real_estate",
    "PNDX-B.ST": "real_estate", "ATRLJ-B.ST": "real_estate", "DIOS.ST": "real_estate", "SBB-B.ST": "real_estate",
    "CATE.ST": "real_estate", "JM.ST": "real_estate", "BONAV-B.ST": "real_estate",
}


# --------------------------------------------------------------------------- #
# Fresh markets for the cross-market check (research_v2.py): never used to
# design anything. Today's large and mid caps, one share class per company,
# written from memory: a ticker Yahoo no longer has simply drops out.
# --------------------------------------------------------------------------- #
NO_STOCKS: dict[str, str] = {
    "EQNR.OL": "energy", "AKRBP.OL": "energy", "SUBC.OL": "energy", "TGS.OL": "energy", "AKSO.OL": "energy",
    "DNO.OL": "energy", "BWO.OL": "energy", "VAR.OL": "energy",
    "DNB.OL": "financials", "GJF.OL": "financials", "STB.OL": "financials", "MING.OL": "financials",
    "NONG.OL": "financials", "PROT.OL": "financials", "ABG.OL": "financials", "SB1NO.OL": "financials",
    "TEL.OL": "telecom",
    "NHY.OL": "materials", "YAR.OL": "materials", "ELK.OL": "materials", "BRG.OL": "materials", "NSKOG.OL": "materials",
    "MOWI.OL": "staples", "SALM.OL": "staples", "LSG.OL": "staples", "BAKKA.OL": "staples", "AUSS.OL": "staples",
    "GSF.OL": "staples", "ORK.OL": "staples",
    "KOG.OL": "industrials", "TOM.OL": "industrials", "VEI.OL": "industrials", "AFG.OL": "industrials",
    "NEL.OL": "industrials", "HEX.OL": "industrials", "MULTI.OL": "industrials", "WWI.OL": "industrials",
    "FRO.OL": "shipping", "GOGL.OL": "shipping", "BWLPG.OL": "shipping", "HAFNI.OL": "shipping", "MPCC.OL": "shipping",
    "WAWI.OL": "shipping", "ODF.OL": "shipping", "SNI.OL": "shipping",
    "SCHA.OL": "consumer", "KID.OL": "consumer", "EPR.OL": "consumer", "XXL.OL": "consumer", "SATS.OL": "consumer",
    "NAS.OL": "consumer",
    "NOD.OL": "tech", "ATEA.OL": "tech", "CRAYN.OL": "tech", "BOUV.OL": "tech", "KIT.OL": "tech", "AUTO.OL": "tech",
    "RECSI.OL": "tech",
    "ENTRA.OL": "real_estate", "OLT.OL": "real_estate",
    "AKER.OL": "investment_companies", "BONHR.OL": "investment_companies",
    "SCATC.OL": "utilities",
}
DK_STOCKS: dict[str, str] = {
    "NOVO-B.CO": "health", "COLO-B.CO": "health", "GMAB.CO": "health", "DEMANT.CO": "health", "AMBU-B.CO": "health",
    "BAVA.CO": "health", "ALK-B.CO": "health", "ZEAL.CO": "health", "GN.CO": "health",
    "MAERSK-B.CO": "industrials", "DSV.CO": "industrials", "VWS.CO": "industrials", "FLS.CO": "industrials",
    "ISS.CO": "industrials", "NKT.CO": "industrials", "DFDS.CO": "industrials", "SCHO.CO": "industrials",
    "SOLAR-B.CO": "industrials", "PAAL-B.CO": "industrials", "NTG.CO": "industrials", "DNORD.CO": "industrials",
    "PER.CO": "industrials",
    "CARL-B.CO": "staples", "RBREW.CO": "staples", "STG.CO": "staples",
    "DANSKE.CO": "financials", "JYSK.CO": "financials", "SYDB.CO": "financials", "TRYG.CO": "financials",
    "RILBA.CO": "financials", "ALMB.CO": "financials",
    "PNDORA.CO": "consumer", "MATAS.CO": "consumer", "BO.CO": "consumer",
    "ORSTED.CO": "utilities",
    "NSIS-B.CO": "materials", "ROCK-B.CO": "materials", "HH.CO": "materials",
    "NETC.CO": "tech",
}
FI_STOCKS: dict[str, str] = {
    "NOKIA.HE": "tech", "TIETO.HE": "tech", "QTCOM.HE": "tech", "VAIAS.HE": "tech", "DIGIA.HE": "tech",
    "ENENTO.HE": "tech", "GOFORE.HE": "tech",
    "SAMPO.HE": "financials", "AKTIA.HE": "financials", "CAPMAN.HE": "financials", "EQV1V.HE": "financials",
    "KNEBV.HE": "industrials", "WRT1V.HE": "industrials", "VALMT.HE": "industrials", "KCR.HE": "industrials",
    "METSO.HE": "industrials", "YIT.HE": "industrials", "PON1V.HE": "industrials", "ASPO.HE": "industrials",
    "UPM.HE": "materials", "STERV.HE": "materials", "HUH1V.HE": "materials", "OUT1V.HE": "materials",
    "KEMIRA.HE": "materials", "METSB.HE": "materials",
    "FORTUM.HE": "utilities", "NESTE.HE": "energy",
    "ELISA.HE": "telecom",
    "KESKOB.HE": "staples", "OLVAS.HE": "staples", "RAIVV.HE": "staples",
    "ORNBV.HE": "health", "TTALO.HE": "health", "REG1V.HE": "health", "OKDBV.HE": "health",
    "TYRES.HE": "consumer", "FSKRS.HE": "consumer", "ALMA.HE": "consumer", "SANOMA.HE": "consumer",
    "TOKMAN.HE": "consumer", "HARVIA.HE": "consumer", "MEKKO.HE": "consumer", "STOCKA.HE": "consumer",
    "PUUILO.HE": "consumer",
    "CTY1S.HE": "real_estate", "KOJAMO.HE": "real_estate",
}


def _isk_rates() -> dict[int, float]:
    """Swedish ISK tax as a share of the account per year: 30% of a notional yield.

    The notional yield is the government borrowing rate (statslåneränta) on 30
    November of the previous year: plus 1 pp from 2023 (minimum 1.25%), plus
    0.75 pp in 2016-2022 (minimum 1.25%), with no add-on in 2012-2015. ISK
    started in 2012; for 2009-2011 the 2012 formula is applied to approximate
    rates of those years so that the whole run is taxed the same way. 2027 and
    later reuse the 2026 rate until it is known.
    """
    slr = {2009: 2.86, 2010: 3.30, 2011: 2.85,           # approximate (no ISK yet)
           2012: 1.64, 2013: 1.49, 2014: 2.09, 2015: 0.90, 2016: 0.65, 2017: 0.27, 2018: 0.49,
           2019: 0.51, 2020: 0.03, 2021: -0.09, 2022: 0.23, 2023: 1.94, 2024: 2.62, 2025: 1.96, 2026: 2.55}
    out = {}
    for y, r in slr.items():
        if y <= 2015:
            notional = max(r, 0.0)
        elif y <= 2022:
            notional = max(r + 0.75, 1.25)
        else:
            notional = max(r + 1.0, 1.25)
        out[y] = round(0.30 * notional / 100.0, 6)
    for y in range(2027, 2041):
        out[y] = out[2026]
    return out


ISK_TAX = _isk_rates()
ISK_EXEMPT = {**{y: 0.0 for y in range(2000, 2025)}, 2025: 150_000.0, **{y: 300_000.0 for y in range(2026, 2041)}}
# Avanza's courtage classes for Swedish shares (rate, minimum fee in SEK); the cheapest one is used per order,
# which is slightly optimistic: a customer sits in one class at a time and may switch.
AVANZA_COURTAGE = ((0.0025, 1.0), (0.0015, 39.0), (0.00069, 69.0), (0.0, 99.0))


@dataclass(frozen=True)
class Market:
    key: str
    name: str                    # shown to people (Portuguese)
    name_in: str                 # "in <market>" with the right article: "no Brasil", "na Suécia"
    exchange: str
    currency: str                # ISO code
    money: str                   # how amounts are written: "R$ {}" or "{} kr"
    index: str                   # Yahoo ticker of the index used by the regime
    index_name: str
    fx: str                      # Yahoo ticker of USD -> local currency
    rate_series: str             # FRED series of the cash rate (% a year, monthly)
    rate_name: str               # how the cash rate is called
    suffix: str                  # Yahoo suffix of local shares
    cache_subdir: str            # "" = active_rr/cache (Brazil, kept for compatibility)
    calendar: str                # "index": sessions on which the index printed; "stocks": most stocks printed
    history_start: str           # first day of the reference run
    min_traded_value: float      # liquidity floor, local money per day
    default_capital: float
    tax_label: str               # one line on the tax model
    costs_label: str             # one line on the trading costs
    periods: dict = field(default_factory=dict)
    note: str = ""
    # ---- words for the daily page (Portuguese) ----
    policy_name: str = ""        # the rate the regime watches, as people call it
    example: str = ""            # a ticker to show as an example
    headline_period: str = ""    # the period to judge the rules by (never used to choose them)
    universe_label: str = ""     # where the tradable list comes from
    cash_label: str = ""         # what idle cash earns, after tax
    after_label: str = ""        # what the results are net of
    index_note: str = ""         # caveat on the index as a yardstick
    fund: str = ""               # Yahoo ticker of an index ETF to compare with (dividends reinvested)
    fund_name: str = ""
    fund_from: str = ""          # first day the fund's dividend history is complete in the data
    cash_rate_floor: float | None = None   # idle cash never earns less than this (a retail account pays no
                                           # negative rate); the regime still reads the market rate itself
    strategy: str = "breakout"   # "breakout" (strategy.py) or "rotation" (rotation.py)
    rotation: dict = field(default_factory=dict)   # RotationParams fields when strategy == "rotation"
    stocks: dict = field(default_factory=dict)     # ticker -> sector (every market but Brazil)
    research_only: bool = False  # a fresh market for checks: no daily page, no recommendations
    # versions of the strategy a person can pick on the daily page: key -> {"label": ..., field overrides};
    # "" is the market as defined. ``use(key, variant)`` makes the chosen version the active market.
    variants: dict = field(default_factory=dict)
    variant: str = ""            # the active version ("" = as defined)

    def fmt_money(self, v: float) -> str:
        return self.money.format(f"{v:,.0f}")

    def params(self):
        """Breakout parameters (also the liquidity floor used by the yardsticks)."""
        from . import strategy as S
        return S.Params(min_traded_value=self.min_traded_value)

    def rotation_params(self):
        from . import rotation as RT
        return RT.RotationParams(**{"min_traded_value": self.min_traded_value, **self.rotation})

    def signals(self, cache):
        """Signals of this market's strategy."""
        from . import rotation as RT
        from . import strategy as S
        if self.strategy == "rotation":
            return RT.build_rotation_signals(cache, self.rotation_params())
        return S.build_signals(cache, self.params())

    def rules(self, initial_capital: float = 100_000.0):
        """Portfolio rules of this market's strategy."""
        from . import backtest as B
        from . import rotation as RT
        if self.strategy == "rotation":
            return RT.rotation_rules(self.rotation_params(), initial_capital)
        return B.PortfolioRules(initial_capital=initial_capital)

    def costs(self, exempt_small_sales: bool = False):
        from . import backtest as B
        if self.key == "se":
            return B.Costs(brokerage=0.0, fee_rate=0.0, courtage=AVANZA_COURTAGE, slippage=0.001,
                           tax=dict(B.NO_TAX), cash_tax=0.0, wealth_tax=dict(ISK_TAX), wealth_tax_exempt=dict(ISK_EXEMPT))
        if self.research_only:
            # one cost model for every fresh market and every candidate: 0.15% courtage and 0.10% slippage per
            # side, no tax (tax rules differ by country and account; the check compares rules, not countries)
            return B.Costs(brokerage=0.0, fee_rate=0.0015, slippage=0.001, tax=dict(B.NO_TAX), cash_tax=0.0)
        return B.Costs(equity_exempt_sales=20_000.0 if exempt_small_sales else 0.0)


BRAZIL = Market(
    key="br", name="Brasil", name_in="no Brasil", exchange="B3", currency="BRL", money="R$ {}", index="^BVSP", index_name="Ibovespa",
    fx="BRL=X", rate_series="IRSTCI01BRM156N", rate_name="CDI", suffix=".SA", cache_subdir="", calendar="index",
    history_start="2006-01-02", min_traded_value=2e6, default_capital=100_000.0,
    tax_label="IR de 15% sobre o ganho líquido do mês, com compensação de prejuízos; 15% sobre o rendimento do caixa",
    costs_label="R$ 7 por ordem, emolumentos de 0,0325% por lado e slippage de 0,10% por lado",
    periods={"design 2006-2019": ("2006-01-02", "2019-12-31"), "validation 2020-2022": ("2020-01-01", "2022-12-31"),
             "test 2023-now": ("2023-01-01", None), "unseen 2020-now": ("2020-01-01", None),
             "full 2006-now": ("2006-01-02", None)},
    note="As regras foram desenhadas com 2006 a 2019; é lá que está o ganho grande. Não há vantagem comprovada "
         "sobre o CDI nos anos que elas não tinham visto.",
    policy_name="Selic", example="PETR4", headline_period="unseen 2020-now",
    universe_label="ações da lista do ETL deste repositório (FIIs, ETFs e cripto ficam de fora)",
    cash_label="rende CDI, com 15% de IR sobre o rendimento",
    after_label="após corretagem, emolumentos, slippage e IR",
    index_note="O Ibovespa já reinveste os dividendos.",
)

SWEDEN = Market(
    key="se", name="Suécia", name_in="na Suécia", exchange="Nasdaq Stockholm", currency="SEK", money="{} kr", index="^OMX",
    index_name="OMXS30", fx="SEK=X", rate_series="IR3TIB01SEM156N", rate_name="STIBOR 3m", suffix=".ST",
    cache_subdir="se", calendar="stocks",
    # Yahoo's OMXS30 starts on 2008-11-20; its 200-day average exists from July 2009.
    history_start="2009-08-03", min_traded_value=5e6, default_capital=100_000.0,
    tax_label="conta ISK: cerca de 0,4% a 1,1% ao ano sobre o valor da conta, sem IR sobre ganhos; "
              "isenção de 150 mil kr em 2025 e 300 mil kr a partir de 2026",
    costs_label="corretagem da Avanza (a classe mais barata para cada ordem) e slippage de 0,10% por lado",
    # chosen by research_v2.py (trained on Brazil and Sweden, checked on Norway, Denmark and Finland)
    periods={"2009-2019": ("2009-08-03", "2019-12-31"), "2020-now": ("2020-01-01", None),
             "full 2009-now": ("2009-08-03", None)},
    note="A regra foi escolhida em dezembro de 2026 entre 9 candidatas treinadas no Brasil e na Suécia e conferidas "
         "em três bolsas nunca usadas (Oslo, Copenhague, Helsinque), com as regras do teste registradas antes. Nessas "
         "bolsas ela praticamente empatou com a anterior (baixa volatilidade) e caiu 65% em 2008: é uma carteira "
         "agressiva, sem proteção em quedas longas. 2020–2026 já tinha sido visto e não é um teste limpo. A lista de "
         "ações é a de hoje, o que favorece qualquer estratégia que escolhe dentro dela.",
    strategy="rotation", rotation={"score": "mom_12_1", "n": 10, "hold_n": 20, "regime": "none"},
    fund="XACT-SVERIGE.ST", fund_name="XACT Sverige", fund_from="2013-01-01",   # Yahoo has no dividends before 2013
    cash_rate_floor=0.0,   # STIBOR was below zero in 2015-2021; Swedish savings accounts paid 0%, not less
    stocks=SE_STOCKS,
    variants={
        "": {"label": "Sempre investida"},
        # a risk choice offered after the cross-market check, not a performance claim (README, Sweden)
        "protect": {
            "label": "Com proteção",
            "rotation": {"score": "mom_12_1", "n": 10, "hold_n": 20, "regime": "index_sma200"},
            "note": "Versão com proteção: a mesma rotação por momentum, mas a carteira vai toda para o caixa no mês "
                    "seguinte sempre que o OMXS30 fecha um mês abaixo da média de 200 dias. É uma escolha de risco, "
                    "não de desempenho: na Suécia rendeu menos (13% contra 19% ao ano em 2009–2026), com pior queda "
                    "de 31% contra 44%. Em Oslo e Helsinque caiu cerca de 30% em 2008, contra 65% da versão sempre "
                    "investida; em quedas rápidas, como a de março de 2020, quase não ajuda, porque só reage no "
                    "fechamento do mês. Fica em média 70% investida e perde parte das altas. A lista de ações é a de "
                    "hoje, o que favorece qualquer estratégia que escolhe dentro dela.",
        },
    },
    policy_name="STIBOR 3m", example="VOLV-B", headline_period="2020-now",
    universe_label="ações Large e Mid Cap da Nasdaq Stockholm de uma lista fixa do pacote (uma classe por empresa)",
    cash_label="rende a STIBOR de 3 meses, nunca abaixo de 0%; a conta ISK paga o imposto anual sobre o saldo",
    after_label="após corretagem, slippage e imposto da conta ISK",
    index_note="O OMXS30 é um índice de preço: não inclui os dividendos, que somam cerca de 3% ao ano.",
)


def _fresh(key: str, name: str, exchange: str, currency: str, index: str, index_name: str, fx: str, rate: str,
           suffix: str, start: str, floor: float, stocks: dict) -> Market:
    return Market(key=key, name=name, name_in=name, exchange=exchange, currency=currency, money="{} " + currency,
                  index=index, index_name=index_name, fx=fx, rate_series=rate, rate_name="3-month interbank",
                  suffix=suffix, cache_subdir=key, calendar="stocks", history_start=start, min_traded_value=floor,
                  default_capital=100_000.0, tax_label="no tax", costs_label="0.15% courtage, 0.10% slippage per side",
                  periods={"full": (start, None)}, cash_rate_floor=0.0, stocks=stocks, research_only=True)


# Liquidity floors are about 5 million SEK a day in local money. Each run starts once the index has a
# 200-day average and a year of liquidity history exists (Yahoo's Danish indices start in March 2013).
NORWAY = _fresh("no", "Norway", "Oslo Børs", "NOK", "OBX.OL", "OBX", "NOK=X", "IR3TIB01NOM156N", ".OL",
                "2006-06-01", 5e6, NO_STOCKS)
DENMARK = _fresh("dk", "Denmark", "Nasdaq Copenhagen", "DKK", "^OMXCGI", "OMX Copenhagen GI", "DKK=X",
                 "IR3TIB01DKM156N", ".CO", "2014-01-02", 3.5e6, DK_STOCKS)
FINLAND = _fresh("fi", "Finland", "Nasdaq Helsinki", "EUR", "^OMXHPI", "OMX Helsinki PI", "EUR=X",
                 "IR3TIB01FIM156N", ".HE", "2006-06-01", 5e5, FI_STOCKS)

MARKETS = {m.key: m for m in (BRAZIL, SWEDEN, NORWAY, DENMARK, FINLAND)}
SUFFIX_MARKET = {m.suffix: m for m in MARKETS.values() if m.key != "br"}


def stock_sector(ticker: str) -> str | None:
    """Sector of a non-Brazilian share from its market's list (None if it is not one)."""
    t = ticker.strip().upper()
    for suffix, m in SUFFIX_MARKET.items():
        if t.endswith(suffix.upper()):
            return m.stocks.get(t, "other_equity")
    return None
_current = BRAZIL


def current() -> Market:
    return _current


def use(key: str, variant: str = "") -> Market:
    """Switch every module to ``key`` ("br", "se", or a research-only market: "no", "dk", "fi")."""
    global _current
    if key not in MARKETS:
        raise ValueError(f"unknown market {key!r}; choose from {sorted(MARKETS)}")
    base = MARKETS[key]
    if variant and variant not in base.variants:
        raise ValueError(f"unknown version {variant!r} of {key!r}; choose from {sorted(base.variants)}")
    over = {k: v for k, v in base.variants.get(variant, {}).items() if k != "label"}
    _current = replace(base, **over, variant=variant) if variant else base
    from . import universe as U
    U.IBOV, U.USDBRL = _current.index, _current.fx
    return _current


class using:
    """``with market.using("se"): ...`` runs a block on another market and switches back."""

    def __init__(self, key: str, variant: str = ""):
        self.key, self.variant = key, variant

    def __enter__(self) -> Market:
        self.prev = (current().key, current().variant)
        return use(self.key, self.variant)

    def __exit__(self, *exc) -> None:
        use(*self.prev)
