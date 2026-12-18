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
beta baixo medidos acima do caixa. O próximo passo é, antes de qualquer rodada nova,
pré-registrar o terceiro lote (seção "Próximo lote").

## Onde parou

- **Painel:** artefato do tipo Data, https://claude.ai/artifact/5gBmuNnaoauGYfqyoLB1bn
  (slug `25dd3395-8a10-49d1-9d84-6f9a934f9661`). Cinco abas: Hoje, Ativos, O que funciona
  (veredictos e placar), Testes (12 testes por tema) e Método.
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

O placar do painel lê esses números dos JSON; a tabela acima é só para orientação. No placar,
a linha "Beta baixo" mostra o alfa acima do caixa (teste 12), com veredito "Só na Suécia", e
uma nota com o resultado do teste 10; "Beta baixo + momento" é linha nova; momento, MM200 e
novembro a abril ganharam uma nota com o teste 12.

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

Devem passar 42 testes (eram 37 antes do teste 12). No Mac do usuário o `.venv` usa o Python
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
  `output/prob_engine_cache_us` e `output/prob_engine_cache_eu`.
- `report.py`: roda tudo e grava um JSON `{rows, meta}` por conjunto de dados.
- `dashboard/`: o painel (`index.html` e scripts) e `dashboard/harness/`, o verificador local.

## Regras para novas estratégias (as mesmas da busca)

1. **Antes de qualquer rodada**, escrever num módulo novo (por exemplo,
   `strategy_search2.py`) a lista de regras com um ajuste cada, a medida, os períodos e a nota
   de corte. Commitar esse arquivo antes de rodar. Uma emenda antes de ver resultados vai
   no docstring, com o motivo (como a do índice sueco em `strategy_search.py`).
2. **Medida:** alfa (intercepto da regressão) contra a carteira de peso igual de todas as
   ações do universo, na régua acima, com o t da mesma regressão. A partir do teste 12, o
   alfa é medido sobre o retorno **acima do juro local** (alfa de Jensen, `rates.py`). Com o
   caixa a zero, uma carteira de beta b ganha (1 − b) × CDI de alfa sem mérito nenhum.
3. **Nota de corte:** correção de Holm pelo número de regras **do lote** a 5%. Além disso, o
   alfa precisa ser positivo em cada subperíodo do mercado principal e repetir no outro
   mercado.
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

## Próximo lote (sugerido, ainda não pré-registrado nem rodado)

- **Evitar o terço de menor momento** (todas as ações menos esse terço). Só foi visto nas
  checagens destes quatro mercados, então o teste precisa de amostra nova: outros mercados
  (Reino Unido, Japão, Canadá, Austrália) ou dados com empresas deslistadas.
- **Beta baixo em mercados novos**, com o alfa acima do juro local, como repetição do que
  passou na Suécia.
- **Dados melhores**, que precisam de acesso do usuário:
  - Börsdata para a Suécia, com fundamentos e empresas deslistadas;
  - Economatica ou ComDinheiro para a B3.

  Com eles dá para testar valor, qualidade e investimento, e tirar o viés de sobrevivência
  (hoje só entram empresas listadas hoje, o que infla os resultados).

Mostrar a lista e a nota de corte ao usuário antes de rodar.

## Publicar no painel

O painel é um artefato do tipo **Data**. O conteúdo fica no banco do artefato e se publica
com as ferramentas do conector `claude-artifacts`: `upload_asset`, `db_list`, `db_get`,
`db_write`, `db_str_replace` e `db_whoami`. Se a sessão do Mac não tiver esse conector, faça a pesquisa,
commite e deixe a publicação para uma sessão que tenha (por exemplo, na nuvem).

- **Documentos:**
  - `files/<nome>` guarda `{text}`, um por arquivo da página (`index.html`, `app.js`,
    `tabs.js`, `decide.js`, `detail.js`, `tests.js`, `rule.js`, `search.js`, `search2.js`);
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

  Cada chamada de escrita aceita no máximo 64 KB, e `index.html` (66 KB) e `decide.js` (65 KB)
  já passaram disso. Para eles, use `db_str_replace` no campo `text`, um trecho por chamada,
  com `ifVersion` encadeado (cada resposta dá a versão seguinte). Depois, baixe os `files` de
  novo e compare byte a byte com o repositório.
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

- **Conjuntos do teste 12:** `search2` (todas as regras, mercados e períodos) e
  `search2_verdict` (os 4 candidatos). Para refazê-los sem rodar o relatório inteiro:
  `python -m analysis.prob_engine.report --only-search2` (usa os preços em cache; ~1 min).

### Verificar o painel no Mac antes de publicar

O Node.js foi instalado neste Mac com `brew install node` em 2026-12-18.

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

A atualização agendada na nuvem foi cancelada a pedido do usuário. Em 2026-12-18 a tarefa
"Atualizar painel com o pregão de 18/12" ainda aparecia na lista, mas desligada. Agora quem atualiza os
preços e publica no painel é a sessão do Mac: rode o relatório com `--refresh-prices` depois
do fechamento (18h30 em São Paulo; cripto depois da meia-noite UTC) e publique só os JSON que
mudaram.

## Convenções

- Desenvolver e dar push só em `claude/youthful-bardeen-1azrnb`; pull request só se pedirem.
- Nada de `output/` no git.
- Escrever para o usuário em português, com dados e probabilidades. O painel diz que não é
  recomendação de investimento, e assim deve continuar.
