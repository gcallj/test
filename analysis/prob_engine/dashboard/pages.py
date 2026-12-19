"""Write the dashboard's single page, with the B3 and Sweden in it, from the
template.

    python analysis/prob_engine/dashboard/pages.py

page.html is the template. A {{key}} in text becomes both markets' words,
each in a span marked data-mk="B3" or data-mk="SE"; a {{s}} in a
data-source becomes both markets' datasets (search4 on the B3, search5 in
Sweden). A block between <!--b3--> and <!--/b3--> (or <!--se--> and
<!--/se-->) keeps its elements, each marked with its market. pa.js shows
the marked elements of the market the reader picked (the "mk" filter) and
hides the others; hidden elements load nothing and draw nothing. Out:
index.html, the page of the single dashboard. Edit page.html, never the
output.
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORDS = {
    "b3": {
        "market": "B3", "na": "na B3",
        "scope": "Ações, FIIs e cripto negociados na B3.",
        "cash": "CDI", "period": "2011–2026", "subs_text": "2011–2018 e em 2019–2026",
        "mom_test": "8", "tests_picking": "8, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23 e 24", "pool_name": "México + Chile",
        "verdict_sources": "search4_verdict validation_overview validation_summary rule_test mom_summary ga_filter_pair stop_test",
        "score_col": "Momento 12m (percentil)",
        "data_text": "barras diárias do Yahoo Finance ajustadas por proventos e desdobramentos, desde 2000 nos testes de métodos e desde 2010 nas chances. A barra do dia só entra depois do fechamento (18h30 em São Paulo). A queda de 26/10/2026 (circuit breaker, IBOV −13,9%) foi mantida. Caixa: CDI do Banco Central.",
        "fii_text": "; em FIIs, a frequência histórica pura, que foi a melhor nos testes",
        "better_data": "Economatica ou ComDinheiro",
        "costs_text": "corretagem, emolumentos e imposto de renda",
        "test_no": "14", "n_rules": "68",
        "weights_text": "Pesos iguais",
        "placar_extra": "",
    },
    "se": {
        "market": "Suécia", "na": "na Suécia",
        "scope": "Ações grandes e médias da bolsa de Estocolmo (Nasdaq Stockholm).",
        "cash": "juro do Riksbank", "period": "2003–2026", "subs_text": "2003–2010, 2011–2018 e 2019–2026",
        "mom_test": "9", "tests_picking": "9, 10, 12, 13, 14, 15, 16, 17, 18, 20, 21, 23 e 24", "pool_name": "Noruega + Dinamarca + Finlândia",
        "verdict_sources": "search5_verdict validation_overview validation_summary mom_summary stop_test",
        "score_col": "Nota do método (percentil)",
        "data_text": "barras diárias do Yahoo Finance (sufixo .ST) ajustadas por proventos e desdobramentos, desde 2000 nos testes de métodos e desde 2010 nas chances; o OMXS30 (^OMX) como índice. Nos testes de métodos o índice é a média das ações da lista, que começa antes. Empresas que pagam dividendo em outra moeda (ABB, AstraZeneca, Evolution, Nordea) têm o retorno total subestimado pelo Yahoo. Caixa: taxa do Riksbank.",
        "fii_text": "",
        "better_data": "Börsdata",
        "costs_text": "conta ISK e corretora, como a Avanza",
        "test_no": "15", "n_rules": "102",
        "weights_text": "Pesos iguais, salvo nas carteiras otimizadas e nas misturas, que usam os pesos do método",
        "placar_extra": " “Novo” marca os 34 métodos que entraram no teste 15.",
    },
}
TEST_SETS = {"b3": "search4", "se": "search5"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def _sources(m: re.Match) -> str:
    """A data-source with both markets' datasets."""
    out = []
    for tok in m.group(1).split():
        if tok == "{{verdict_sources}}":
            out += WORDS["b3"]["verdict_sources"].split() + WORDS["se"]["verdict_sources"].split()
        elif "{{s}}" in tok:
            out += [tok.replace("{{s}}", TEST_SETS[k]) for k in ("b3", "se")]
        else:
            out.append(tok)
    return 'data-source="' + " ".join(dict.fromkeys(out)) + '"'


def mark(fragment: str, code: str) -> str:
    """Every top-level element of `fragment` marked data-mk=code (and hidden
    for Sweden, the market the page does not open on)."""
    extra = f' data-mk="{code}"' + (" hidden" if code == "SE" else "")
    out, depth, pos = [], 0, 0
    for m in re.finditer(r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)\b[^>]*?(/?)>", fragment):
        closing, tag, selfclose = m.group(1), m.group(2).lower(), m.group(3)
        if closing:
            depth -= 1
            continue
        if depth == 0:
            out.append(fragment[pos:m.end(2)] + extra)
            pos = m.end(2)
        if tag not in VOID and not selfclose:
            depth += 1
    out.append(fragment[pos:])
    return "".join(out)


def _words(m: re.Match) -> str:
    b, s = WORDS["b3"][m.group(1)], WORDS["se"][m.group(1)]
    if b == s:
        return b
    return f'<span data-mk="B3">{b}</span><span data-mk="SE" hidden>{s}</span>'


def render(template: str) -> str:
    text = re.sub(r'data-source="([^"]*)"', _sources, template)
    for key, code in (("b3", "B3"), ("se", "SE")):
        text = re.sub(rf"<!--{key}-->\n?(.*?)<!--/{key}-->\n?", lambda m: mark(m.group(1), code), text, flags=re.S)
    text = re.sub(r"\{\{(\w+)\}\}", _words, text)
    left = re.findall(r"\{\{\w+\}\}|<!--/?(?:b3|se)-->", text)
    if left:
        raise ValueError(f"left in the page: {sorted(set(left))}")
    # attributes in single quotes (the same HTML), so the stored page needs few escapes
    return _requote(text)


def _requote(text: str) -> str:
    """Every attribute of every tag in single quotes where its value has no
    quote of its own."""
    def tag(t: re.Match) -> str:
        if re.match(r"<(script|link|meta)\b", t.group(0)):  # the type finds the page's files by these
            return t.group(0)
        return re.sub(r'="([^"\']*)"', lambda a: "='" + a.group(1) + "'", t.group(0))
    return re.sub(r"<[^<>]+>", tag, text)


def main():
    page = render((HERE / "page.html").read_text(encoding="utf-8"))
    (HERE / "index.html").write_text(page, encoding="utf-8")
    print("index.html", len(page.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
