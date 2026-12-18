# Passagem: continuar a pesquisa no Mac

Para o próximo agente (ou para você). Tudo o que está aqui vale para o branch
`claude/youthful-bardeen-1azrnb`. Responda ao usuário em português.

## O pedido em aberto

> "Quero testar ainda mais estratégias tanto na Suécia quanto no Brasil, vale a pena fazer
> localmente no meu Mac?"

A resposta foi sim, mas pelo cache de preços e por dados melhores, não pela velocidade. Este
documento leva a pesquisa para o Mac. A primeira coisa a fazer lá é **pré-registrar o próximo
lote** (seção "Próximo lote"), e só depois rodar.

## Onde parou

- **Painel:** artefato do tipo Data, https://claude.ai/artifact/5gBmuNnaoauGYfqyoLB1bn
  (slug `25dd3395-8a10-49d1-9d84-6f9a934f9661`). Cinco abas: Hoje, Ativos, O que funciona
  (veredictos e placar), Testes (11 testes por tema) e Método.
- **Testes já feitos** (números 2011–2026 salvo indicação, depois de custos):

| Ideia | B3 | Suécia | Situação |
|---|---|---|---|
| Momento 12m, terço superior − inferior | +9,8%/ano (t 2,19) | +1,9% (t 0,61) | só na B3; é a base das recomendações |
| Beta baixo (busca, alfa vs. todas as ações) | +4,5% (t 2,31) | +4,8% (t 3,98), 2003–2026 | **passou**; ganho vem de menos risco |
| Baixa volatilidade | +3,9% (t 2,35) | +2,7% (t 2,42) | quase (t abaixo do corte 2,73) |
| Outras 7 regras da busca | — | — | não passaram (`strategy_search.py`) |
| Regra de COMPRA do GA, 2019–2026 | −7,2% (t −1,65) | −4,4% (t −1,23) | perdeu nos dois |
| Filtro de momento no GA | +1,2% (t 1,72) | não testado | ajuda pouco; já ligado no `ga_run.py` |
| Stop de 1 desvio na carteira de momento | −3,9% (t −1,84) | −6,2% (t −3,21) | custou retorno |
| Volatilidade de hoje para medir risco | Brier +4,0% | não testado | funciona |
| Prever direção (IC 20 pregões) | 0,011 (t 0,90) | não testado | não funciona |

O placar do painel lê esses números dos JSON; a tabela acima é só para orientação.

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

Devem passar 37 testes. Depois, a primeira rodada completa (baixa ~116 ativos da B3 e ~108
da Suécia desde 2000, uns 100 MB em CSV):

```bash
python -m analysis.prob_engine.report --out output/prob_engine_report --refresh-prices
```

Rode sempre da raiz do repositório (o `report.py` importa `momentum_filter` da raiz).

- Os preços ficam em `output/prob_engine_cache` (B3) e `output/prob_engine_cache_se`
  (Suécia). Sem `--refresh-prices`, as rodadas seguintes usam o cache e não tocam no Yahoo.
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
- `report.py`: roda tudo e grava um JSON `{rows, meta}` por conjunto de dados.
- `dashboard/`: o painel (`index.html` e scripts) e `dashboard/harness/`, o verificador local.

## Regras para novas estratégias (as mesmas da busca)

1. **Antes de qualquer rodada**, escrever num módulo novo (por exemplo,
   `strategy_search2.py`) a lista de regras com um ajuste cada, a medida, os períodos e a nota
   de corte. Commitar esse arquivo antes de rodar. Uma emenda antes de ver resultados vai
   no docstring, com o motivo (como a do índice sueco em `strategy_search.py`).
2. **Medida:** alfa (intercepto da regressão) contra a carteira de peso igual de todas as
   ações do universo, na régua acima, com o t da mesma regressão.
3. **Nota de corte:** correção de Holm pelo número de regras **do lote** a 5%. Além disso, o
   alfa precisa ser positivo em cada subperíodo do mercado principal e repetir no outro
   mercado.
4. Janelas e cortes vizinhos servem de **checagem**, não de escolha.
5. Contar tudo: uma regra que não passou entra no placar como "não passou". Não some.

## Próximo lote (sugerido, ainda não pré-registrado nem rodado)

- **Beta baixo + momento:** terço de maior momento dentro do terço de menor beta, na B3 e na
  Suécia.
- **CDI no caixa** nas regras que saem do mercado. A série diária do CDI é a 12 do SGS do
  Banco Central. Hoje o caixa rende zero, o que joga contra essas regras.
- **Momento em outros mercados** (EUA, Europa), para entender por que não se repetiu na
  Suécia.
- **Dados melhores**, que precisam de acesso do usuário:
  - Börsdata para a Suécia, com fundamentos e empresas deslistadas;
  - Economatica ou ComDinheiro para a B3.

  Com eles dá para testar valor, qualidade e investimento, e tirar o viés de sobrevivência
  (hoje só entram empresas listadas hoje, o que infla os resultados).

Mostrar a lista e a nota de corte ao usuário antes de rodar.

## Publicar no painel

O painel é um artefato do tipo **Data**. O conteúdo fica no banco do artefato e se publica
com as ferramentas do conector `claude-artifacts`: `upload_asset`, `db_list`, `db_get`,
`db_write_files` e `db_whoami`. Se a sessão do Mac não tiver esse conector, faça a pesquisa,
commite e deixe a publicação para uma sessão que tenha (por exemplo, na nuvem).

- **Documentos:**
  - `files/<nome>` guarda `{text}`, um por arquivo da página (`index.html`, `app.js`,
    `tabs.js`, `decide.js`, `detail.js`, `tests.js`, `rule.js`, `search.js`);
  - `datasets/<id>` guarda `{title, description, source: {kind: "file", url: "/_blob/<id do upload>", name, format: "json"}, updated: {at, by}, fixed: true}`;
  - existem também `dash/meta` e `dash/params`.
- **Dados novos ou mudados:**
  1. `upload_asset` do JSON;
  2. `db_list` em `datasets` (com `as_file`) para pegar as versões;
  3. `db_write_files` com `op: update`, o novo `source.url` e `updated.at`, e `ifVersion`.

  Para um conjunto novo, use `op: set` com o documento inteiro.
- **Arquivos da página:**
  1. antes de escrever, leia as versões vivas (`db_list files`) e compare com o repositório:
     o usuário pode ter editado o texto no lápis do painel;
  2. escreva com `ifVersion`.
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
  3. `failed` lista o que quebrou (rótulos cortados, desenhos não vazios etc.).

  O relatório só aparece quando alguém está com o painel aberto.

### Verificar o painel no Mac antes de publicar

```bash
cd analysis/prob_engine/dashboard/harness && npm install && npx playwright install chromium
```

```bash
python build_page.py && node check.js && node check.js --caption 13.5 --widths 360,800
```

`check.js` abre cada aba em várias larguras e aponta erros de script, elementos que passam da
borda, desenhos vazios e rótulos cortados. Também testa os links entre abas, a impressão e o
`#hash`. As capturas ficam em `harness/shots/`. O `--caption 13.5` simula uma fonte mais
larga, como a real.

## Atualização dos dados

A atualização agendada na nuvem foi cancelada a pedido do usuário. Agora quem atualiza os
preços e publica no painel é a sessão do Mac: rode o relatório com `--refresh-prices` depois
do fechamento (18h30 em São Paulo; cripto depois da meia-noite UTC) e publique só os JSON que
mudaram.

## Convenções

- Desenvolver e dar push só em `claude/youthful-bardeen-1azrnb`; pull request só se pedirem.
- Nada de `output/` no git.
- Escrever para o usuário em português, com dados e probabilidades. O painel diz que não é
  recomendação de investimento, e assim deve continuar.
