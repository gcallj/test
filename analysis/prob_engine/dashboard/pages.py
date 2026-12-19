"""Write the two dashboards' pages from one template, so they keep one format.

    python analysis/prob_engine/dashboard/pages.py

page.html is the template: {{key}} takes each market's words below, and a
block between <!--b3--> and <!--/b3--> (or <!--se--> and <!--/se-->) stays
only in that market's page. Out: index.html (the B3's artifact) and se.html
(the Swedish one, published there as its index.html). Edit page.html, never
the two outputs.
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
B3_URL = "https://claude.ai/artifact/5gBmuNnaoauGYfqyoLB1bn"
SE_URL = "https://claude.ai/artifact/LTejuCDmXM5hDMeJyFE4n4"

WORDS = {
    "b3": {
        "code": "B3", "market": "B3", "na": "na B3",
        "title": "Ações na B3: o que ter hoje e o que funciona",
        "scope": "Ações, FIIs e cripto negociados na B3.",
        "other_url": SE_URL, "other_name": "Painel da Suécia",
        "cash": "CDI", "period": "2011–2026", "subs_text": "2011–2018 e em 2019–2026",
        "mom_test": "8", "tests_picking": "8, 12, 13 e 14", "pool_name": "México + Chile",
        "verdict_sources": "search4_verdict validation_overview validation_summary rule_test mom_summary ga_filter_pair stop_test",
        "score_sort": "Maior momento de 12 meses", "score_col": "Momento 12m (percentil)",
        "data_text": "barras diárias do Yahoo Finance ajustadas por proventos e desdobramentos, desde 2000 nos testes de métodos e desde 2010 nas chances. A barra do dia só entra depois do fechamento (18h30 em São Paulo). A queda de 26/10/2026 (circuit breaker, IBOV −13,9%) foi mantida. Caixa: CDI do Banco Central.",
        "fii_text": "; em FIIs, a frequência histórica pura, que foi a melhor nos testes",
        "better_data": "Economatica ou ComDinheiro",
        "costs_text": "corretagem, emolumentos e imposto de renda",
        "next_extra": "    <li><b>Decidir o papel do GA:</b> a regra de COMPRA do GA ficou abaixo da carteira com todas as ações desde 2019 (teste 5); comparar com o melhor método do teste 14 na mesma régua.</li>",
        "s": "search4", "test_no": "14", "n_rules": "68", "test_short": "busca4", "weights_text": "Pesos iguais",
        "placar_extra": "",
    },
    "se": {
        "code": "SE", "market": "Suécia", "na": "na Suécia",
        "title": "Ações na Suécia: o que ter hoje e o que funciona",
        "scope": "Ações grandes e médias da bolsa de Estocolmo (Nasdaq Stockholm).",
        "other_url": B3_URL, "other_name": "Painel da B3",
        "cash": "juro do Riksbank", "period": "2003–2026", "subs_text": "2003–2010, 2011–2018 e 2019–2026",
        "mom_test": "9", "tests_picking": "9, 10, 12, 13, 14 e 15", "pool_name": "Noruega + Dinamarca + Finlândia",
        "verdict_sources": "search5_verdict validation_overview validation_summary mom_summary stop_test",
        "score_sort": "Melhor nota do método", "score_col": "Nota do método (percentil)",
        "data_text": "barras diárias do Yahoo Finance (sufixo .ST) ajustadas por proventos e desdobramentos, desde 2000 nos testes de métodos e desde 2010 nas chances; o OMXS30 (^OMX) como índice. Nos testes de métodos o índice é a média das ações da lista, que começa antes. Empresas que pagam dividendo em outra moeda (ABB, AstraZeneca, Evolution, Nordea) têm o retorno total subestimado pelo Yahoo. Caixa: taxa do Riksbank.",
        "fii_text": "",
        "better_data": "Börsdata",
        "costs_text": "conta ISK e corretora, como a Avanza",
        "next_extra": "",
        "s": "search5", "test_no": "15", "n_rules": "102", "test_short": "busca5",
        "weights_text": "Pesos iguais, salvo nas carteiras otimizadas e nas misturas, que usam os pesos do método",
        "placar_extra": " “Novo” marca os 34 métodos que entraram no teste 15.",
    },
}
OUT = {"b3": "index.html", "se": "se.html"}


def render(template: str, market: str) -> str:
    other = "se" if market == "b3" else "b3"
    text = re.sub(rf"<!--{other}-->.*?<!--/{other}-->\n?", "", template, flags=re.S)
    text = re.sub(rf"<!--/?{market}-->\n?", "", text)
    words = WORDS[market]
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: words[m.group(1)], text)
    left = re.findall(r"\{\{\w+\}\}|<!--/?(?:b3|se)-->", text)
    if left:
        raise ValueError(f"{market}: left in the page: {sorted(set(left))}")
    return text


def main():
    template = (HERE / "page.html").read_text(encoding="utf-8")
    for market, name in OUT.items():
        page = render(template, market)
        (HERE / name).write_text(page, encoding="utf-8")
        print(name, len(page.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
