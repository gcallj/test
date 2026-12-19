// The strategy for buying a few stocks (tests 16 to 18), stated as steps
// with today's stocks, their weights, stop and target, how much the rule
// made a year, and why the stop is more likely than the target. The rule is
// the one test 18 fixed with the user before its run (search8_state): the
// approved rule with the highest Sharpe ratio, else test 17's. Below, folded,
// every stock in any tested order, with the filters.
(function () {
  const PA = window.PA;
  const MK = PA.mk;
  const yes = (x) => x === true || x === 'true';
  const own = (rows, mk) => (rows || []).filter((r) => !r || !('mk' in r) || r.mk === mk);
  const has = (x) => x !== null && x !== undefined && x !== '' && Number.isFinite(Number(x));
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  const SV = 'search8_verdict';
  const SS = 'search8_state';
  // Test 19 (B3 only): an approved allocation rule takes the B3 card.
  const S9S = 'search9_state';
  const S9V = 'search9_verdict';
  const S9T = 'search9_today';
  const alloc = () => {
    if (PA.MK.code !== 'B3') return null;
    const s9 = (PA.rows(S9S) || [])[0];
    return s9 && s9.basis_rule ? s9 : null;
  };
  // The card's verdict row and its dataset: test 20's when Sweden's card moved to one of its rules.
  const S10V = 'search10_verdict';
  const cardOf = (st) => {
    const src = { 20: S10V, 21: 'search11_verdict', 24: 'search14_verdict' }[Number((st || {}).test)] || SV;
    return { src, row: (PA.rows(src) || []).find((x) => x.rule === (st || {}).default_rule) };
  };
  // The levels of the card's plan for one stock of today's ranking, as tests 16 and 20 set them.
  const LEVELS = {
    atual: (r) => ({ stop: r.stop, stop_price: r.stop_price, alvo: r.alvo, alvo_price: r.alvo_price }),
    analogos: (r) => ({ stop: r.an_stop, stop_price: r.an_stop_price, alvo: r.an_alvo, alvo_price: r.an_alvo_price }),
    analogos_stop: (r) => ({ stop: r.an_stop, stop_price: r.an_stop_price, alvo: null, alvo_price: null }),
    movel: (r) => ({ stop: r.an_stop, stop_price: r.an_stop_price, alvo: null, alvo_price: null }),  // where the trailing stop starts
    segurar: () => ({ stop: null, stop_price: null, alvo: null, alvo_price: null }),
  };
  const planOf = (st) => ((st || {}).default_plan in LEVELS ? st.default_plan : 'atual');
  const noTarget = (st) => ['analogos_stop', 'segurar', 'movel'].includes(planOf(st));
  const trailing = (st) => planOf(st) === 'movel';
  // The page calls the buying score "melhor"; the tests call it "nota".
  const RULE_KEY = (s) => (s === 'melhor' ? 'nota' : s);
  const SORT_KEY = (s) => (s === 'nota' ? 'melhor' : s);
  const badge = (ok, word) => {
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', ok ? '✓' : '✗'), word);
    b.setAttribute('data-tone', ok ? 'ok' : 'bad');
    return b;
  };

  // The order and filters of the folded ranking: the reader's, else the market's rule.
  PA.pk = (state) => {
    const p = PA.params();
    const st = state || (PA.rows(SS) || [])[0] || {};
    const pick = (v, d) => (v === undefined || v === null || v === '' ? d : yes(v));
    const b3 = !!alloc();  // the B3's card is test 19's: its stock part, the 10 of highest 12-month return
    return {
      sort: p.pk_sort || (b3 ? 'mom12' : SORT_KEY(st.default_sort) || 'melhor'),
      mm200: pick(p.pk_mm200, b3 ? false : st.default_mm200 === undefined ? true : yes(st.default_mm200)),
      stage: pick(p.pk_stage, b3 ? false : yes(st.default_stage)),
      acao: pick(p.pk_acao, !b3 && st.default_cond === 'acao'),
      lista: b3,
      n: b3 ? Number(alloc().n_stocks) || 10 : Number(st.default_n) || 3,
      own: [p.pk_sort, p.pk_mm200, p.pk_stage, p.pk_acao].every((v) => v === undefined || v === null || v === ''),
    };
  };

  // Each order's score, higher first; null when the stock has none.
  const SCORE = {
    palvo: (r) => Number(r.p_alvo), ev: (r) => Number(r.ev), metodo: (r) => Number(r.score),
    evr: (r) => Number(r.ev) / Number(r.sigma), risco: (r) => -Number(r.sigma),
    mom12: (r) => (has(r.mom12) ? Number(r.mom12) : null), beta: (r) => (has(r.beta) ? -Number(r.beta) : null),
    outro: (r) => (has(r.outro) ? Number(r.outro) : null),
  };

  // One market's stocks in an order, after the filters; the first n flagged.
  const rank = (all, sort, mm200, stage, n, mk, acao = false, lista = false) => {
    const rk = RULE_KEY(sort);
    let rows = all.filter((r) => (!mm200 || yes(r.above)) && (!stage || yes(r.buy_stage)) && (!acao || yes(r.acima_caixa)) && (!lista || yes(r.lista)));
    if (SCORE[rk]) rows = rows.filter((r) => SCORE[rk](r) !== null && Number.isFinite(SCORE[rk](r)));
    const pct = (f) => {
      const sorted = rows.map(f).sort((a, b) => a - b);
      return (x) => (sorted.length > 1 ? sorted.filter((y) => y <= x).length / sorted.length : 1);
    };
    const pe = pct(SCORE.ev);
    const pa = pct(SCORE.palvo);
    const pr = pct(SCORE.risco);
    const ps = pct(SCORE.metodo);
    const nota = (r) => (pe(SCORE.ev(r)) + pa(SCORE.palvo(r)) + pr(SCORE.risco(r))) / 3;
    const key = {
      nota, notam: (r) => (3 * nota(r) + ps(SCORE.metodo(r))) / 4,
      combo: (r) => (pa(SCORE.palvo(r)) + ps(SCORE.metodo(r))) / 2,
    }[rk] || SCORE[rk] || nota;
    // The order's score, 0 to 100: the mean of its percentiles for the mixed orders, else the percentile of its key.
    const pkey = pct(key);
    const score100 = (r) => Math.round(100 * (['nota', 'notam', 'combo'].includes(rk) || !SCORE[rk] ? key(r) : pkey(key(r))));
    return rows.map((r) => ({ r, k: key(r), n: Math.round(100 * nota(r)), pp: Math.round(100 * pa(SCORE.palvo(r))), pm: Math.round(100 * ps(SCORE.metodo(r))),
      pk: score100(r) }))
      .sort((a, b) => b.k - a.k || (a.r.ticker < b.r.ticker ? -1 : 1))
      .map(({ r, n: nt, pp, pm, pk }, i) => ({ pct_palvo: pp, pct_metodo: pm, pct_key: pk, score: r.score,
        mk, rank: i + 1, top: i < n, nota: nt, ticker: r.ticker, close: r.close, stage: r.stage, stage_label: r.stage_label,
        buy_stage: r.buy_stage, above: r.above, dist200: r.dist200, score_pct: r.score_pct, p_alvo: r.p_alvo, p_stop: r.p_stop,
        p_prazo: r.p_prazo, ev: r.ev, alvo: r.alvo, stop: r.stop, alvo_price: r.alvo_price, stop_price: r.stop_price, date: r.date,
        sigma: r.sigma, mom12: r.mom12, cash12: r.cash12, acima_caixa: r.acima_caixa, lista: r.lista, an_stop: r.an_stop,
        an_stop_price: r.an_stop_price, an_alvo: r.an_alvo, an_alvo_price: r.an_alvo_price, lim05_price: r.lim05_price, lim10_price: r.lim10_price,
      }));
  };

  // The card's stocks today, with the weight and the levels of its plan.
  const cardTop = (all, st, mk) => {
    if (yes(st.default_ind) && !yes(st.index_up)) return [];
    const n = Number(st.default_n) || 3;
    const top = rank(all, SORT_KEY(st.default_sort) || 'melhor', yes(st.default_mm200), yes(st.default_stage), n, mk,
      st.default_cond === 'acao').filter((r) => r.top);
    const lv = LEVELS[planOf(st)];
    const share = st.default_mod === 'vt' && has(st.vt_exposure) ? Number(st.vt_exposure) / 100 : 1;
    const inv = top.map((r) => 1 / Number(r.sigma || 1));
    const sum = inv.reduce((a, b) => a + b, 0);
    return top.map((r, i) => ({ ...r, ...lv(r),
      weight: 100 * share * (st.default_mod === 'inv' ? (inv[i] / sum) * (top.length / n) : 1 / n) }));
  };

  dash.calc('picks_strategy', {
    inputs: ['picks', 'search8_state', 'search9_state'],
    title: 'Ações da estratégia de hoje',
    description: 'As ações que a regra do mercado escolhido compra no último fechamento (a aprovada de maior Sharpe no teste 18; sem aprovada, a do teste 17), com o peso de cada uma e o plano: stop a 1 desvio de 20 pregões, alvo a 2. Pesos iguais; pelo inverso do risco nas regras assim; a parte investida reduzida nas de volatilidade-alvo. Vazio quando a regra manda ficar em caixa.',
    fn: (picks, search8_state, search9_state) => {
      const mk = window.PA.MK.code;
      const st = own(search8_state, mk)[0] || {};
      const s9 = own(search9_state, mk)[0];
      if (s9 && s9.basis_rule) return [];  // the B3 card holds test 19's allocation
      return cardTop(own(picks, mk), st, mk);
    },
  });

  // Today's rule, stock by stock: its place in the rule's order, its score there, and whether the rule buys it (and with how
  // much) or why not. The card, the ranking, the asset list and each asset card all read it, so they say the same thing.
  dash.calc('today_rule', {
    inputs: ['picks', 'search8_state', 'search9_state', 'search9_today'],
    title: 'A regra de hoje, ação por ação',
    description: 'Para cada ação do último fechamento: a posição na ordem da regra do cartão “O que fazer hoje” (pos), a nota de 0 a 100 nessa ordem (nota), se a regra compra (compra) e com que parte do dinheiro (peso), ou por que não (motivo). Na Suécia, as partes da nota: a posição da chance de alta (pct_palvo) e da nota do método (pct_metodo). Na B3, a parte de ações da regra do teste 19: a alta de 12 meses, só a lista do teste 19.',
    fn: (picks, search8_state, search9_state, search9_today) => {
      const mk = window.PA.MK.code;
      const all = own(picks, mk);
      const st = own(search8_state, mk)[0] || {};
      const s9 = own(search9_state, mk)[0];
      if (s9 && s9.basis_rule) {
        const buys = s9.decision === 'acoes';
        const held = new Set(own(search9_today, mk).filter((x) => x.rule === s9.basis_rule && x.kind === 'acao').map((x) => x.asset));
        const k = Number(s9.n_stocks) || 10;
        const pos = new Map(rank(all, 'mom12', false, false, k, mk, false, true).map((r) => [r.ticker, r]));
        const out = s9.decision === 'eua' ? 'a regra está no S&P 500 (IVVB11) hoje' : 'a regra está no CDI hoje';
        return all.map((r) => {
          const x = pos.get(r.ticker);
          const yes1 = buys && held.has(r.ticker);
          return { mk, ticker: r.ticker, pos: x ? x.rank : null, nota: x ? x.pct_key : null, n: k, compra: yes1, peso: yes1 ? 100 / k : null,
            pct_palvo: null, pct_metodo: null,
            motivo: yes1 ? '' : !x ? (yes(r.lista) ? 'sem 12 meses de preços' : 'fora da lista do teste 19 (não é ação)') : buys ? `fora das ${k} primeiras` : out };
        });
      }
      const n = Number(st.default_n) || 3;
      const pos = new Map(rank(all, SORT_KEY(st.default_sort) || 'melhor', yes(st.default_mm200), yes(st.default_stage), n, mk,
        st.default_cond === 'acao').map((r) => [r.ticker, r]));
      const buy = new Map(cardTop(all, st, mk).map((r) => [r.ticker, r.weight]));
      const cash = yes(st.default_ind) && !yes(st.index_up);
      return all.map((r) => {
        const x = pos.get(r.ticker);
        const motivo = buy.has(r.ticker) ? '' : cash ? 'a regra está no caixa hoje'
          : !x ? (st.default_cond === 'acao' && !yes(r.acima_caixa) ? `rendeu menos que o ${window.PA.MK.cash} em 12 meses` : 'sem nota na regra')
            : `fora das ${n} primeiras`;
        return { mk, ticker: r.ticker, pos: x ? x.rank : null, nota: x ? x.pct_key : null, n, compra: buy.has(r.ticker),
          peso: buy.has(r.ticker) ? buy.get(r.ticker) : null, pct_palvo: x ? x.pct_palvo : null, pct_metodo: x ? x.pct_metodo : null, motivo };
      });
    },
  });

  dash.calc('picks_ranked', {
    inputs: ['picks', 'search8_state'],
    title: 'Ranking para comprar poucas ações',
    description: 'As ações do mercado escolhido com o plano testado, filtradas e ordenadas como nos controles do ranking (sem escolha, pela regra do cartão de estratégia), com a posição de cada uma. Nota de compra (0 a 100): média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e da menor volatilidade (o stop mais curto), entre as ações que passam nos filtros. As outras ordens são as regras dos testes 16 e 17.',
    fn: (picks, search8_state) => {
      const mk = window.PA.MK.code;
      const c = window.PA.pk(own(search8_state, mk)[0]);
      return rank(own(picks, mk), c.sort, c.mm200, c.stage, c.n, mk, c.acao, c.lista);
    },
  });

  // Controls: listen, and keep each showing the value in use.
  const sel = () => document.querySelectorAll('#sel-pk-sort');
  const boxes = (id) => document.querySelectorAll('#' + id);
  sel().forEach((s) => s.addEventListener('change', () => PA.setParams({ pk_sort: s.value })));
  boxes('chk-pk-mm200').forEach((b) => b.addEventListener('change', () => PA.setParams({ pk_mm200: b.checked })));
  boxes('chk-pk-stage').forEach((b) => b.addEventListener('change', () => PA.setParams({ pk_stage: b.checked })));
  boxes('chk-pk-acao').forEach((b) => b.addEventListener('change', () => PA.setParams({ pk_acao: b.checked })));
  dash.onData(() => {
    if (!PA.pk) return;
    const c = PA.pk();
    sel().forEach((s) => { if (document.activeElement !== s) s.value = c.sort; });
    boxes('chk-pk-mm200').forEach((b) => { b.checked = c.mm200; });
    boxes('chk-pk-stage').forEach((b) => { b.checked = c.stage; });
    boxes('chk-pk-acao').forEach((b) => { b.checked = c.acao; });
  });

  const STAGE_TONE = (r) => (yes(r.buy_stage) ? ['ok', '✓'] : Number(r.stage) >= 7 || Number(r.stage) === 0 ? ['bad', '✗'] : ['muted', '~']);
  const stageBadge = (r) => {
    const [tone, icon] = STAGE_TONE(r);
    const st = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), String(r.stage_label || '—').replace('Stage 2 Alta - ', 'Alta, ').replace('Stage ', 'Estágio '));
    st.setAttribute('data-tone', tone);
    return st;
  };
  const openAsset = (t) => { PA.setParams({ ticker: t }); if (PA.openTab) PA.openTab('ativo'); };
  const chip = (t) => {
    const b = PA.node('button', 'pa-chip', PA.node('b', null, t));
    b.type = 'button';
    b.addEventListener('click', () => openAsset(t));
    return b;
  };
  const WORD = { aprovado: 'aprovada', promissor: 'promissora, não aprovada', 'não passou': 'não passou' };
  const SCORE_LABEL_PT = { metodo: 'a nota do método do mercado', palvo: 'a chance de bater o alvo antes do stop', ev: 'o retorno esperado',
    mom12: 'o momento de 12 meses', beta: 'o menor beta', evr: 'o retorno esperado por unidade de stop', risco: 'o menor risco' };
  const PART = { 3: 'um terço', 4: 'um quarto', 5: 'um quinto', 8: 'um oitavo', 10: 'um décimo' };

  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const yr = (node) => PA.node('span', null, node, PA.node('span', 'pa-small', ' ao ano'));

  // The B3 card when test 19 approved an allocation rule.
  const allocCard = (el, s9) => {
    const ver = PA.rows(S9V) || [];
    const r = ver.find((x) => x.rule === s9.basis_rule);
    if (!r) { el.textContent = '—'; return; }
    const ref = (k) => ver.find((x) => x.rule === k) || { rule: k };
    const br = ref('brasil');
    const us = ref('eua');
    const cd = ref('cdi');
    const w = (x, f, t) => PA.v(t, S9V, f, { rule: x.rule });
    const sv = (f, t) => PA.v(t, S9S, f, { mk: s9.mk });
    el.replaceChildren(
      PA.node('p', null, badge(true, `Aprovada no teste ${s9.test || 19}`), ' ', PA.node('b', null, r.label)),
      PA.node('div', 'pa-stats',
        stat(yr(w(r, 'cagr', PA.spct(r.cagr))), PA.node('b', null, 'esta estratégia'), `, ${s9.span}; pior queda `, w(r, 'maxdd', PA.spct(r.maxdd))),
        stat(yr(w(br, 'cagr', PA.spct(br.cagr))), 'Ibovespa (BOVA11); pior queda ', w(br, 'maxdd', PA.spct(br.maxdd))),
        stat(yr(w(us, 'cagr', PA.spct(us.cagr))), 'S&P 500 em reais (IVVB11); pior queda ', w(us, 'maxdd', PA.spct(us.maxdd))),
        stat(yr(w(cd, 'cagr', PA.spct(cd.cagr))), 'CDI')),
      PA.node('p', 'pa-small', 'Por metade: ', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' ao ano em 2006–2015 e ', w(r, 'cagr_h2', PA.spct(r.cagr_h2)),
        ' em 2016–2026 (CDI: ', w(cd, 'cagr_h1', PA.spct(cd.cagr_h1)), ' e ', w(cd, 'cagr_h2', PA.spct(cd.cagr_h2)), '). Oscilação de ', w(r, 'vol', PA.pct(r.vol)),
        ' ao ano; Sharpe ', w(r, 'sharpe', PA.num(r.sharpe)), ', contra ', w(br, 'sharpe', PA.num(br.sharpe)), ' do Ibovespa. Ficou no CDI em ', w(r, 'cash_share', PA.pct(r.cash_share)), ' do tempo.'),
      PA.node('p', 'pa-warn', 'Cuidado com o número das ações: a lista só tem empresas que existem hoje, com o mesmo peso cada. Só por isso, a média simples delas rendeu ',
        sv('ew_cagr', PA.spct(s9.ew_cagr)), ' ao ano, contra ', w(br, 'cagr', PA.spct(br.cagr)), ' do Ibovespa, e o momento acrescentou pouco (', sv('mom10_cagr', PA.spct(s9.mom10_cagr)),
        '). O que se sustenta é a troca: a mesma média com a troca para EUA ou CDI rendeu ', sv('ew_gem_cagr', PA.spct(s9.ew_gem_cagr)), ' com pior queda de ',
        sv('ew_gem_maxdd', PA.spct(s9.ew_gem_maxdd)), ', contra ', sv('ew_maxdd', PA.spct(s9.ew_maxdd)), ' sem ela (checagem fora do teste).'),
      PA.node('p', 'pa-small', PA.node('b', null, `No teste ${s9.test || 19} `), `(2006–2026, ${s9.n_rules || 15} regras): `, w(r, 'alpha', PA.spct(r.alpha)),
        ' ao ano acima do Ibovespa descontado o risco (t ', w(r, 't', PA.num(r.t)), '; corte ', w(r, 't_needed', PA.num(r.t_needed)), ': aprovada).'));
  };

  // Today's decision, in one sentence, with the rule and when to look again.
  dash.draw('pk-decision', (el) => {
    const s9 = alloc();
    const day = (iso) => (iso ? PA.date(iso) : '—');
    if (s9) {
      const r = (PA.rows(S9V) || []).find((x) => x.rule === s9.basis_rule) || {};
      const sv = (f, t) => PA.v(t, S9S, f, { mk: s9.mk });
      const head = { cdi: 'Fique no CDI (Tesouro Selic ou um CDB de liquidez diária).', eua: 'Ponha o dinheiro em IVVB11 (o S&P 500 em reais).',
        acoes: `Compre as ${Number(s9.n_stocks) || 10} ações listadas abaixo, ${PART[Number(s9.n_stocks) || 10] || 'partes iguais'} do dinheiro em cada.` }[s9.decision] || 'Siga os pesos abaixo.';
      const why = { cdi: 'nenhum investimento de risco rendeu mais que o CDI', eua: 'o S&P 500 em reais rendeu mais que o Ibovespa e que o CDI',
        acoes: 'o Ibovespa rendeu mais que o S&P 500 e que o CDI' }[s9.decision] || '';
      el.replaceChildren(
        PA.node('p', 'pa-decision', head),
        PA.node('p', 'pa-decision-why', 'Por quê: nos últimos 12 meses ', why, ' (Ibovespa ', sv('mom_brasil', PA.spct(s9.mom_brasil)), ', S&P 500 em reais ',
          sv('mom_eua', PA.spct(s9.mom_eua)), ', CDI ', sv('mom_cdi', PA.spct(s9.mom_cdi)), '). Reveja em 20 pregões, por volta de ', day(s9.next_date), '.'),
        PA.node('p', 'pa-small', badge(true, `Aprovada no teste ${s9.test || 19}`), ' ', r.label || '', ': rendeu ', PA.v(PA.spct(r.cagr), S9V, 'cagr', { rule: r.rule }),
          ' ao ano em 2006–2026, contra ', PA.v(PA.spct(((PA.rows(S9V) || []).find((x) => x.rule === 'brasil') || {}).cagr), S9V, 'cagr', { rule: 'brasil' }), ' do Ibovespa. Veja a ressalva em "Quanto rendeu".'));
      return;
    }
    const st = (PA.rows(SS) || [])[0];
    if (!st || !PA.rows(SV)) { PA.empty(el, SS); return; }
    const { src, row: r } = cardOf(st);
    if (!r) { el.textContent = '—'; return; }
    const n = Number(st.default_n) || 3;
    const ok = r.status === 'aprovado';
    const w = (x, f, t) => PA.v(t, src, f, { rule: x.rule });
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const how = st.default_mod === 'inv' ? ', com o peso indicado em cada uma' : `, ${PART[n] || '1/' + n} do dinheiro em cada`;
    const out = trailing(st)
      ? ['Venda cada uma no fechamento em que ela fechar abaixo do seu stop móvel, ou no 20º pregão, por volta de ', day(st.next_date),
        '. O stop começa no preço da tabela e sobe com o maior fechamento desde a compra, sempre à mesma distância. Não há alvo. Depois, refaça a lista.']
      : noTarget(st)
      ? ['Venda cada uma se cair ao stop, ou no 20º pregão, por volta de ', day(st.next_date), '. Não há alvo: a alta fica até o prazo. Depois, refaça a lista.']
      : ['Venda cada uma no stop, no alvo ou em 20 pregões, por volta de ', day(st.next_date), ', o que vier primeiro. Depois, refaça a lista.'];
    el.replaceChildren(
      PA.node('p', 'pa-decision', ok ? `Compre as ${n} ações da tabela${how}.` : `Não há estratégia aprovada ${PA.MK.na}: a lista abaixo é só uma referência.`),
      PA.node('p', 'pa-decision-why', ...out),
      PA.node('p', 'pa-small', badge(ok, ok ? `Aprovada no teste ${st.test || 17}` : `Sem aprovação no teste ${st.test || 17}`), ' ', r.label, ': rendeu ',
        w(r, 'cagr', PA.spct(r.cagr)), ' ao ano em 2016–2026, contra ', sv('indice_cagr', PA.spct(st.indice_cagr)), ` do ${st.index_label} e `,
        sv('caixa_cagr', PA.spct(st.caixa_cagr)), ` do ${PA.MK.cash}.`));
  });

  // How the rule picks, and what weighs.
  dash.draw('pk-method', (el) => {
    const s9 = alloc();
    const li = (b, ...t) => PA.node('li', null, PA.node('b', null, b), ...t);
    if (s9) {
      el.replaceChildren(PA.node('ol', 'pa-list',
        li('A cada 20 pregões, compare quanto renderam nos últimos 12 meses: ', 'o Ibovespa (BOVA11), o S&P 500 em reais (IVVB11) e o CDI.'),
        li('Ibovespa o melhor e acima do CDI: ', `compre as ${Number(s9.n_stocks) || 10} ações da lista que mais subiram em 12 meses, ${PART[Number(s9.n_stocks) || 10] || 'partes iguais'} do dinheiro em cada.`),
        li('S&P 500 o melhor e acima do CDI: ', 'tudo em IVVB11.'),
        li('Nenhum acima do CDI: ', 'tudo no CDI.'),
        li('O que pesa: ', 'só quanto cada um rendeu em 12 meses. A ideia é ficar no que está subindo e sair do que está caindo; não há stop nem alvo, a troca é a proteção.')));
      return;
    }
    const st = (PA.rows(SS) || [])[0];
    if (!st) { PA.empty(el, SS); return; }
    const n = Number(st.default_n) || 3;
    const se = PA.MK.code === 'SE';
    const metodo = se ? ['Correlação com o mercado: ', 'o quanto a ação acompanhou a média das ações suecas no último ano. Quanto menor, maior a nota: ações que andam por conta própria seguraram melhor as quedas (o método aprovado nos testes 14 e 15).']
      : ['Momento: ', 'quanto a ação subiu de 12 meses atrás até 1 mês atrás. Quanto mais, maior a nota.'];
    const order = st.default_sort;
    const today = PA.rows('picks') || [];
    const c12 = today.find((x) => has(x.cash12));
    const cond = st.default_cond === 'acao' ? [li('Só ações em alta: ', `entram só as que renderam mais que o ${PA.MK.cash} nos últimos 12 meses`,
      ...(c12 ? [' (hoje, ', PA.v(PA.spct(c12.cash12), 'picks', 'cash12', { ticker: c12.ticker }), ')'] : []), '.')] : [];
    const steps = order === 'combo' ? [...cond,
      li('Duas notas para cada ação, de 0 a 100: ', `a posição dela entre ${cond.length ? 'essas ações' : 'todas as ações da lista'} em duas coisas, cada uma pesando metade.`),
      noTarget(st) ? li('Chance de alvo (só para ordenar): ', 'o motor procura situações parecidas no passado (o mesmo jeito de subir, cair e oscilar) e conta em quantas o preço subiu 2 desvios antes de cair 1. A venda não usa alvo.')
        : li('Chance de bater o alvo antes do stop: ', 'o motor procura situações parecidas no passado (o mesmo jeito de subir, cair e oscilar) e conta em quantas o preço chegou ao alvo antes de cair até o stop.'),
      li(...metodo),
      li(`Entram as ${n} de maior nota. `, st.default_mod === 'inv' ? 'O dinheiro é dividido pelo inverso da oscilação: quem oscila menos recebe mais, para que todas percam o mesmo se baterem o stop.' : 'Pesos iguais.')]
      : order === 'nota' ? [
        li('Nota de compra, de 0 a 100: ', 'a média de três posições entre as ações da lista: o retorno esperado, a chance de bater o alvo antes do stop e o stop mais curto (menor risco), cada uma pesando um terço.'),
        li(`Entram as ${n} de maior nota `, 'entre as ações acima da média de 200 pregões.')]
        : [li('Ordem: ', SCORE_LABEL_PT[order] || order)];
    if (planOf(st) === 'analogos_stop' || trailing(st)) {
      const v10 = PA.rows(S10V) || [];
      const card = v10.find((x) => x.rule === (trailing(st) ? 't20_acao_analogos_stop' : st.default_rule));
      const alvo = v10.find((x) => x.cond === (st.default_cond || 'sempre') && x.plan === 'atual');
      const v11 = PA.rows('search11_verdict') || [];
      const mov = v11.find((x) => x.rule === st.default_rule);
      const w11 = (x, f, t) => PA.v(t, 'search11_verdict', f, { rule: x.rule });
      const top = (PA.rows('picks_strategy') || []).filter((x) => has(x.stop)).sort((a, b) => a.stop - b.stop);
      const ps = (x) => PA.v(PA.pct(x.stop), 'picks_strategy', 'stop', { ticker: x.ticker });
      const w10 = (x, f, t) => PA.v(t, S10V, f, { rule: x.rule });
      el.replaceChildren(PA.node('ol', 'pa-list', ...steps,
        li(trailing(st) ? 'Stop móvel: ' : 'Stop: ', trailing(st) ? 'começa na queda que só 1 em cada 5 situações parecidas passou em 20 pregões, medida hoje para cada ação'
          : 'a queda que só 1 em cada 5 situações parecidas passou em 20 pregões, medida hoje para cada ação',
          ...(top.length ? ['; nas ações da tabela, de ', ps(top[0]), ' a ', ps(top[top.length - 1]), ' abaixo da compra'] : []),
          trailing(st) ? ['. Depois sobe com o maior fechamento desde a compra, sempre à mesma distância, e é conferido no fechamento: se a ação fechar abaixo dele, venda.',
            ...(mov && card ? [' No teste 21 rendeu ', w11(mov, 'cagr', PA.spct(mov.cagr)), ' ao ano, contra ', w10(card, 'cagr', PA.spct(card.cagr)),
              ' do stop fixo: praticamente o mesmo, com Sharpe um pouco maior (', w11(mov, 'sharpe', PA.num(mov.sharpe)), ' contra ', w10(card, 'sharpe', PA.num(card.sharpe)), ').'] : [])]
            : '. Uma ação que costuma oscilar mais tem o stop mais longe.'),
        li('Sem alvo: ', 'a ação fica até o 20º pregão, a menos que caia ao stop',
          ...(card && alvo ? ['. No teste 20, as mesmas compras com alvo a 2× o stop renderam ', w10(alvo, 'cagr', PA.spct(alvo.cagr)), ' ao ano; sem alvo, ',
            w10(card, 'cagr', PA.spct(card.cagr)), ': o alvo cortava as altas grandes'] : []), '.'),
        li('Venda: ', trailing(st) ? 'no fechamento abaixo do stop móvel ou depois de 20 pregões; então refaça a lista.' : 'no stop ou depois de 20 pregões; então refaça a lista.')));
      return;
    }
    el.replaceChildren(PA.node('ol', 'pa-list', ...steps,
      li('Stop e alvo: ', 'o stop fica a 1 desvio de 20 pregões abaixo da compra, e o alvo a 2 desvios acima. O desvio é a oscilação típica da ação em um mês, medida hoje: numa ação calma o stop fica perto (uns 5%), numa agitada fica longe (10% ou mais).'),
      li('Venda: ', 'no stop, no alvo ou depois de 20 pregões, o que vier primeiro.')));
  });

  // The rule, its status, the steps and what to expect.
  dash.draw('pk-strategy', (el) => {
    const s9 = alloc();
    if (s9) { allocCard(el, s9); return; }
    const st = (PA.rows(SS) || [])[0];
    const ver = PA.rows(SV);
    if (!st || !ver) { PA.empty(el, SS); return; }
    const { src, row: r } = cardOf(st);
    if (!r) { el.textContent = '—'; return; }
    const n = Number(st.default_n) || 3;
    const ok = r.status === 'aprovado';
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const w = (x, f, t) => PA.v(t, x.rule === r.rule ? src : SV, f, { rule: x.rule });
    const same = Number(st.test) >= 20 ? 'com o plano anterior (stop 1 desvio, alvo 2×)' : 'com o mesmo plano';
    const T = st.test || 17;
    const out = [PA.node('p', null, badge(ok, ok ? `Aprovada no teste ${T}` : `Sem aprovação no teste ${T}`), ' ', PA.node('b', null, r.label))];
    if (!ok) {
      const best = ver.find((x) => x.rule === st.best_rule);
      const below = (x, c) => has(x) && has(c) && Number(x) < Number(c);
      const worse = [Number(r.cagr) < Number(st.universo_cagr) ? 'que comprar qualquer ação com o mesmo plano' : null,
        below(r.cagr, st.caixa_cagr) ? `que o ${PA.MK.cash}` : null].filter(Boolean);
      out.push(PA.node('p', 'pa-warn', 'Nenhuma das ', sv('n_rules', PA.int(st.n_rules)), ` regras para poucas ações passou no teste ${T} ${PA.MK.code === 'B3' ? 'na B3' : 'na Suécia'}`,
        '. A lista abaixo segue a regra combinada antes do teste', worse.length ? `, que rendeu menos ${worse.join(' e menos ')}` : ', sem evidência suficiente',
        '. A de maior t (', sv('best_t', PA.num(st.best_t)), '; corte ', sv('bar', PA.num(st.bar)), ') foi ', lc(st.best_label), ...(best && has(best.cagr) ? [': rendeu ', w(best, 'cagr', PA.spct(best.cagr)), ' ao ano, sendo ',
          w(best, 'cagr_h1', PA.spct(best.cagr_h1)), ' ao ano em 2016–2020 e ', w(best, 'cagr_h2', PA.spct(best.cagr_h2)), ' em 2021–2026',
          below(best.cagr_h2, st.caixa_cagr_h2) ? [`, menos que o ${PA.MK.cash} (`, sv('caixa_cagr_h2', PA.spct(st.caixa_cagr_h2)), ')'] : []].flat() : []),
        '. Aqui não há, hoje, estratégia de poucas ações com evidência.'));
    }
    if (has(r.cagr)) {
      out.push(PA.node('div', 'pa-stats',
        stat(yr(w(r, 'cagr', PA.spct(r.cagr))), PA.node('b', null, 'esta estratégia'), `, ${st.span}; pior queda `, w(r, 'maxdd', PA.spct(r.maxdd))),
        stat(yr(sv('universo_cagr', PA.spct(st.universo_cagr))), `qualquer ação ${same}; pior queda `, sv('universo_maxdd', PA.spct(st.universo_maxdd))),
        stat(yr(sv('indice_cagr', PA.spct(st.indice_cagr))), st.index_label, '; pior queda ', sv('indice_maxdd', PA.spct(st.indice_maxdd))),
        stat(yr(sv('caixa_cagr', PA.spct(st.caixa_cagr))), PA.MK.cash)));
      out.push(PA.node('p', 'pa-small', 'Por metade: ', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' ao ano em 2016–2020 e ', w(r, 'cagr_h2', PA.spct(r.cagr_h2)),
        ` em 2021–2026 (${PA.MK.cash}: `, sv('caixa_cagr_h1', PA.spct(st.caixa_cagr_h1)), ' e ', sv('caixa_cagr_h2', PA.spct(st.caixa_cagr_h2)),
        '). Oscilação de ', w(r, 'vol', PA.pct(r.vol)), ' ao ano. Retorno por risco (índice de Sharpe, acima do ', PA.MK.cash, '): ', w(r, 'sharpe', PA.num(r.sharpe)),
        ', contra ', sv('universo_sharpe', PA.num(st.universo_sharpe)), ' de qualquer ação e ', sv('indice_sharpe', PA.num(st.indice_sharpe)), ` do ${st.index_label}.`));
    }
    const time = has(r.hit) && has(r.stop) ? 100 - Number(r.hit) - Number(r.stop) : null;
    out.push(PA.node('p', 'pa-small', PA.node('b', null, `No teste ${T} `), '(2016–2026): ', w(r, 'alpha', PA.spct(r.alpha)),
      ` ao ano acima de comprar qualquer ação ${same}, descontado o risco de mercado (t `, w(r, 't', PA.num(r.t)), '; corte ',
      w(r, 't_needed', PA.num(r.t_needed)), `: ${WORD[r.status] || r.status}). Das compras, `,
      ...(noTarget(st) ? [w(r, 'stop', PA.pct(r.stop)), ' bateram o stop e ', PA.pct(time), ' venderam no prazo.']
        : [w(r, 'hit', PA.pct(r.hit)), ' bateram o alvo, ', w(r, 'stop', PA.pct(r.stop)), ' o stop e ', PA.pct(time), ' venderam no prazo.'])));
    el.replaceChildren(...out);
  });

  // What test 19's rule holds today (the B3 only).
  dash.draw('pk-alloc', (el) => {
    const s9 = alloc();
    if (!s9) { el.replaceChildren(PA.node('p', 'pa-small', 'Nenhuma regra de alocação foi aprovada no teste 19; a estratégia é a lista de ações abaixo.')); return; }
    const sv = (f, t) => PA.v(t, S9S, f, { mk: s9.mk });
    const dec = s9.decision;
    const row = (name, f, on) => PA.node('tr', on ? 'pa-top' : null, PA.node('td', null, name), PA.node('td', 'pa-num', sv(f, PA.spct(s9[f]))),
      PA.node('td', null, on ? '✓ hoje' : ''));
    const table = PA.node('table', 'pa-table', PA.node('thead', null, PA.node('tr', null, PA.node('th', null, 'Onde pôr o dinheiro'),
      PA.node('th', 'pa-num', 'Rendeu em 12 meses'), PA.node('th', null, 'Escolha'))),
    PA.node('tbody', null, row(`Ações: as ${Number(s9.n_stocks) || 10} de maior momento (Ibovespa, BOVA11)`, 'mom_brasil', dec === 'acoes'),
      row('S&P 500 em reais (IVVB11)', 'mom_eua', dec === 'eua'), row('CDI (Tesouro Selic)', 'mom_cdi', dec === 'cdi')));
    const out = [PA.node('p', 'pa-small', 'Quanto cada um rendeu em 12 meses, no fechamento de ', PA.date(s9.date), ':'), PA.node('div', 'pa-table-wrap', table)];
    if (dec === 'acoes') {
      const held = (PA.rows(S9T) || []).filter((x) => x.rule === s9.basis_rule && x.kind === 'acao');
      const hist = PA.rows('search9_history') || [];
      const hv = (x, f, t) => PA.v(t, 'search9_history', f, { rule: s9.basis_rule, ticker: x });
      const body = held.map((x) => {
        const h = hist.find((y) => y.ticker === x.asset && y.rule === s9.basis_rule);
        return PA.node('tr', null, PA.node('td', null, chip(x.asset)),
          PA.node('td', 'pa-num', PA.node('b', null, PA.v(PA.pct(x.weight), S9T, 'weight', { rule: x.rule, asset: x.asset }))),
          PA.node('td', 'pa-wrap', ...(h ? [PA.node('b', null, hv(x.asset, 'mean', PA.spct(h.mean, 2))), ' a cada 20 pregões',
            PA.node('div', 'pa-small', 'ganhou em ', hv(x.asset, 'win', PA.pct(h.win)), ' das ', hv(x.asset, 'trades', PA.int(h.trades)),
              ' vezes em que a regra a teve (', hv(x.asset, 'share', PA.pct(h.share)), ' dos pregões de sinal), antes de custos')] : ['sem histórico na regra'])));
      });
      out.push(PA.node('div', 'pa-table-wrap', PA.node('table', 'pa-table', PA.node('thead', null, PA.node('tr', null, PA.node('th', null, 'Ação'),
        PA.node('th', 'pa-num', 'Quanto do dinheiro'), PA.node('th', null, 'A regra com esta ação, 2006–2026'))), PA.node('tbody', null, ...body))));
    }
    el.replaceChildren(...out);
  });

  // Today's stocks of the strategy: how much, where to sell, why, and how the method did with each.
  dash.draw('pk-top', (tb) => {
    const rows = PA.rows('picks_strategy');
    if (!rows) { tb.replaceChildren(); return; }
    if (!rows.length) {
      const td = PA.node('td', null, alloc() ? 'A estratégia da B3 não usa stop nem alvo: o que fazer hoje está acima.' : 'Hoje a regra não compra nenhuma ação.');
      td.colSpan = 7;
      tb.replaceChildren(PA.node('tr', null, td));
      return;
    }
    const hist = PA.rows('search8_history') || [];
    const v = (r, f, t) => PA.v(t, 'picks_strategy', f, { ticker: r.ticker });
    // The buy order for the next session: test 23's approved order with the highest Sharpe ratio (test 21's before it ran),
    // else at the close, as tested. A limit k daily deviations under the signal close is close x exp(-k sigma).
    const s13 = (PA.rows('search13_state') || []).find((x) => x.mk === PA.MK.code) || {};
    const s11 = (PA.rows('search11_state') || []).find((x) => x.mk === PA.MK.code) || {};
    const ent = s13.test ? s13 : s11;
    const order = (r) => {
      const anchor = ent.entry_anchor || 'lim';
      const days = Number(ent.entry_days) || 1;
      const px = anchor === 'low' ? Number(r.low) : Number(r.close) * Math.exp(-Number(ent.entry_k) * Number(r.sigma) / 100);
      if (!ent.entry_rule || (anchor !== 'open' && !Number.isFinite(px))) {
        return [v(r, 'close', PA.price(r.close)), PA.node('div', 'pa-small', 'no fechamento (leilão)')];
      }
      if (anchor === 'open') return [PA.node('span', null, 'a mercado'), PA.node('div', 'pa-small', 'na abertura')];
      return [PA.node('span', null, 'limitada a ', v(r, 'close', PA.price(px))),
        PA.node('div', 'pa-small', (days > 1 ? `válida ${days} pregões; ` : '') + (ent.entry_fallback ? `sem execução: no fechamento${days > 1 ? ' do último' : ''}` : 'sem execução: não compre'))];
    };
    const se = PA.MK.code === 'SE';
    const st = (PA.rows(SS) || [])[0] || {};
    tb.replaceChildren(...rows.map((r) => {
      const h = hist.find((x) => x.ticker === r.ticker);
      const hv = (f, t) => PA.v(t, 'search8_history', f, { ticker: r.ticker });
      const metodo = se ? ['correlação com o mercado ', PA.num(-Number(r.score)), ' (mais baixa que ', v(r, 'pct_metodo', PA.int(r.pct_metodo)), '% das ações)']
        : ['momento ', PA.spct(100 * Number(r.score)), ' (maior que ', v(r, 'pct_metodo', PA.int(r.pct_metodo)), '% das ações)'];
      return PA.node('tr', null,
        PA.node('td', null, chip(r.ticker), PA.node('div', 'pa-small', String(r.stage_label || '').replace('Stage 2 Alta - ', 'Alta, ').replace('Stage ', 'Estágio '))),
        PA.node('td', 'pa-num', PA.node('b', null, v(r, 'weight', PA.pct(r.weight)))),
        PA.node('td', 'pa-num', ...order(r)),
        PA.node('td', 'pa-num', v(r, 'stop_price', PA.price(r.stop_price)), PA.node('div', 'pa-small', '−', v(r, 'stop', PA.pct(r.stop))),
          ...(trailing(st) ? [PA.node('div', 'pa-small', 'móvel: sobe com o maior fechamento')] : [])),
        PA.node('td', 'pa-num', ...(has(r.alvo_price) ? [v(r, 'alvo_price', PA.price(r.alvo_price)), PA.node('div', 'pa-small', '+', v(r, 'alvo', PA.pct(r.alvo)))]
          : ['sem alvo', PA.node('div', 'pa-small', 'vende por volta de ', st.next_date ? PA.date(st.next_date) : '—')])),
        PA.node('td', 'pa-wrap', 'nota ', PA.node('b', null, v(r, 'pct_key', PA.int(r.pct_key))), ' de 100',
          PA.node('div', 'pa-small', 'chance de alvo ', v(r, 'p_alvo', PA.pct(r.p_alvo)), ' (melhor que ', v(r, 'pct_palvo', PA.int(r.pct_palvo)), '% das ações); ', ...metodo,
            ...(st.default_cond === 'acao' && has(r.mom12) ? ['; rendeu ', v(r, 'mom12', PA.spct(r.mom12)), ' em 12 meses (', PA.MK.cash, ' ', v(r, 'cash12', PA.spct(r.cash12)), ')'] : []))),
        PA.node('td', 'pa-wrap', ...(h ? [PA.node('b', null, hv('mean', PA.spct(h.mean, 2))), ' por compra',
          PA.node('div', 'pa-small', 'ganhou em ', hv('win', PA.pct(h.win)), ' das ', hv('trades', PA.int(h.trades)), ' compras (escolhida em ', hv('share', PA.pct(h.share)),
            ' dos pregões); ', ...(noTarget(st) ? ['bateu o stop em ', hv('stop', PA.pct(h.stop))]
              : ['bateu o alvo em ', hv('hit', PA.pct(h.hit)), ' e o stop em ', hv('stop', PA.pct(h.stop))]))] : ['—'])));
    }));
  });

  // Why buy when the stop is more likely than the target.
  dash.draw('pk-why', (el) => {
    if (alloc()) {
      el.replaceChildren(PA.node('p', 'pa-small', 'A estratégia da B3 não usa alvo nem stop: a proteção é trocar as ações pelo S&P 500 ou pelo CDI quando o Ibovespa rende menos que eles em 12 meses. O ranking completo abaixo mostra as ações na ordem da parte de ações da regra.'));
      return;
    }
    const plans = PA.rows('search7_plans');
    const st = (PA.rows(SS) || [])[0];
    if (!plans || !st) { PA.empty(el, 'search7_plans'); return; }
    if (Number(st.test) === 21) {
      const v11 = PA.rows('search11_verdict') || [];
      const NAMES = { t21_movel: 'stop móvel (sobe com o maior fechamento), sem alvo', t20_acao_analogos_stop: 'stop fixo das situações parecidas, sem alvo',
        t21_parcial: 'metade vendida no alvo das situações parecidas', t20_acao_largo: 'stop de 2 desvios e alvo 2× o stop',
        t20_acao_segurar: 'sem stop nem alvo', t20_acao_atual: 'stop de 1 desvio e alvo 2× o stop (o plano mais antigo)' };
      const rows = Object.keys(NAMES).map((k) => v11.find((x) => x.rule === k)).filter(Boolean);
      const w = (x, f, t) => PA.v(t, 'search11_verdict', f, { rule: x.rule });
      el.replaceChildren(
        PA.node('p', 'pa-cart-why', PA.node('b', null, 'Por que um stop móvel? '),
          'Os testes 20 e 21 venderam as mesmas compras de vários jeitos (2016–2026, depois de custos). O alvo cortava as altas grandes; sem stop, as quedas foram mais fundas. O stop móvel e o fixo das situações parecidas ficaram praticamente empatados; como combinado antes da rodada, fica com a regra o aprovado de maior Sharpe:'),
        PA.node('ul', 'pa-list', ...rows.map((x) => PA.node('li', null, x.rule === st.default_rule ? PA.node('b', null, NAMES[x.rule]) : NAMES[x.rule], ': ',
          w(x, 'cagr', PA.spct(x.cagr)), ' ao ano, Sharpe ', w(x, 'sharpe', PA.num(x.sharpe)), ', pior queda ', w(x, 'maxdd', PA.spct(x.maxdd)),
          ` (${WORD[x.status] || x.status}${x.rule === st.default_rule ? '; o da regra' : ''})`))),
        PA.node('p', 'pa-small', 'Situações parecidas: o motor procura no passado momentos em que a ação (e o mercado) subia, caía e oscilava do mesmo jeito que hoje, e mede até onde o preço caiu nos 20 pregões seguintes. O stop começa na queda que só 1 em cada 5 delas passou.'));
      return;
    }
    if (Number(st.test) === 20) {
      const v10 = PA.rows(S10V) || [];
      const NAMES = { atual: 'stop de 1 desvio e alvo 2× o stop (o plano anterior)', largo: 'stop de 2 desvios e alvo 2× o stop',
        analogos: 'stop e alvo das situações parecidas', analogos_stop: 'só o stop das situações parecidas, sem alvo',
        suporte: 'stop abaixo da mínima de 20 pregões, alvo 2×', segurar: 'sem stop nem alvo' };
      const cond = st.default_cond || 'sempre';
      const rows = Object.keys(NAMES).map((k) => v10.find((x) => x.cond === cond && x.plan === k)).filter(Boolean);
      const w = (x, f, t) => PA.v(t, S10V, f, { rule: x.rule });
      el.replaceChildren(
        PA.node('p', 'pa-cart-why', PA.node('b', null, 'Por que este stop e nenhum alvo? '),
          'O teste 20 vendeu as mesmas compras de seis jeitos (2016–2026, depois de custos). O alvo cortava as altas grandes, e o stop curto vendia cedo demais nas quedas passageiras. Ficou com a regra o jeito aprovado de maior Sharpe, como combinado antes da rodada:'),
        PA.node('ul', 'pa-list', ...rows.map((x) => PA.node('li', null, x.rule === st.default_rule ? PA.node('b', null, NAMES[x.plan]) : NAMES[x.plan], ': ',
          w(x, 'cagr', PA.spct(x.cagr)), ' ao ano, Sharpe ', w(x, 'sharpe', PA.num(x.sharpe)), ', pior queda ', w(x, 'maxdd', PA.spct(x.maxdd)),
          ` (${WORD[x.status] || x.status}${x.rule === st.default_rule ? '; o da regra' : ''})`))),
        PA.node('p', 'pa-small', 'Situações parecidas: o motor procura no passado momentos em que a ação (e o mercado) subia, caía e oscilava do mesmo jeito que hoje, e mede até onde o preço caiu nos 20 pregões seguintes. O stop fica na queda que só 1 em cada 5 delas passou.'));
      return;
    }
    const cur = plans.find((r) => r.plan === st.plan) || plans.find((r) => yes(r.current));
    const near = plans.find((r) => r.plan === 'k1_rr1');
    if (!cur) { el.textContent = '—'; return; }
    const w = (r, f, t) => PA.v(t, 'search7_plans', f, { plan: r.plan });
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const round = (x) => Math.round(Number(x));
    const p1 = [PA.node('b', null, 'Por que comprar se o stop é mais provável que o alvo? '),
      'Porque o alvo fica duas vezes mais longe que o stop. Em qualquer ação, então, o stop é mais provável: um preço que se movesse ao acaso bateria o stop em ',
      w(cur, 'rw_stop', PA.pct(cur.rw_stop)), ' das vezes e o alvo em ', w(cur, 'rw_hit', PA.pct(cur.rw_hit)), '. O que decide é o resultado médio.'];
    if (has(st.avg_hit)) {
      p1.push(` Em 2016–2026, de cada 100 compras de qualquer ação com este plano, ${round(cur.hit)} bateram o alvo e ganharam `, sv('avg_hit', PA.spct(st.avg_hit)),
        ` cada, ${round(cur.stop)} bateram o stop e perderam `, sv('avg_stop', PA.spct(st.avg_stop)), ` cada, e ${round(cur.time)} venderam no prazo com `,
        sv('avg_time', PA.spct(st.avg_time)), ' em média: ', w(cur, 'trade', PA.spct(cur.trade, 2)), ' por compra, depois de custos. O alvo paga o dobro do stop, e a maioria das compras termina no prazo.');
    }
    const p2 = [];
    if (near) {
      p2.push('Com o alvo à mesma distância do stop, o alvo fica mais provável que o stop (', w(near, 'hit', PA.pct(near.hit)), ' contra ', w(near, 'stop', PA.pct(near.stop)),
        '), mas rendeu ', w(near, 'alpha', PA.spct(near.alpha)), ' ao ano contra este plano (t ', w(near, 't', PA.num(near.t)), '): os ganhos grandes são cortados cedo. ');
    }
    p2.push(Number(st.n_plans_approved) > 0 ? 'Este plano foi o melhor dos testados no teste 17. '
      : ['No teste 17, nenhum dos ', sv('n_plans', PA.int(st.n_plans)), ' outros planos de alvo e stop foi melhor que este (corte de t ', sv('plan_bar', PA.num(st.plan_bar)), '). '],
      'As chances de cada ação, na tabela, vêm do motor: acertam na média, mas não mostram quais ações vão bater o alvo (a correlação com o resultado ficou perto de zero). Servem para ver o risco de cada compra, não para escolher.');
    el.replaceChildren(PA.node('p', 'pa-cart-why', ...p1), PA.node('p', 'pa-small', ...p2.flat()));
  });

  dash.draw('pk-foot', (el) => {
    if (alloc()) { el.textContent = 'Rendimentos do passado, depois de custos; não garantem os do futuro. Não é recomendação de investimento.'; return; }
    const rows = PA.rows('picks_strategy');
    const st = (PA.rows(SS) || [])[0];
    if (!rows || !st) { el.textContent = '—'; return; }
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const idx = PA.MK.code === 'B3' ? 'Ibovespa' : 'OMXS30';
    el.replaceChildren('Fechamento de ', PA.date(st.date), `. ${idx} contra a sua média de 200: `, sv('index_dist200', PA.spct(st.index_dist200)),
      Number(st.test) >= 20 ? `. Só entram as ${Number(st.default_n) || 3} primeiras da ordem da regra; a posição e a nota de cada uma das outras estão em “Todas as ações”, abaixo, e na aba Ativos. A chance de alvo e o stop vêm de situações parecidas no passado (o motor de análogos); o estágio é a regra do GA (✓ estágio de compra). Não é recomendação de investimento.`
        : '. As chances e o retorno esperado vêm de situações parecidas no passado (o motor de análogos); o estágio é a regra do GA (✓ estágio de compra). Não é recomendação de investimento.');
  });

  // The folded ranking: every stock in the order and filters chosen.
  dash.draw('pk-table', (tb) => {
    const rows = PA.rows('picks_ranked');
    if (!rows) { tb.replaceChildren(); return; }
    if (!rows.length) {
      const td = PA.node('td', null, 'Nenhuma ação passa nos filtros escolhidos hoje.');
      td.colSpan = 9;
      tb.replaceChildren(PA.node('tr', null, td));
      return;
    }
    const v = (r, f, t) => PA.v(t, 'picks_ranked', f, { ticker: r.ticker });
    const st = (PA.rows(SS) || [])[0] || {};
    const b3 = !!alloc();
    const an = planOf(st).startsWith('analogos');
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', yes(r.top) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td('pa-num', v(r, 'rank', PA.int(r.rank)));
      td(null, chip(r.ticker));
      td('pa-num', v(r, 'pct_key', PA.int(r.pct_key)));
      td('pa-num', v(r, 'mom12', PA.spct(r.mom12)));
      td(null, stageBadge(r));
      td('pa-num', v(r, 'dist200', PA.spct(r.dist200)));
      td('pa-num', v(r, 'p_alvo', PA.pct(r.p_alvo)));
      td('pa-num', v(r, 'score_pct', PA.int(r.score_pct)));
      if (b3) td('pa-num', PA.node('span', 'pa-muted', 'sem stop'));
      else if (an) td('pa-num', v(r, 'an_stop_price', PA.price(r.an_stop_price)), PA.node('div', 'pa-small', '−', v(r, 'an_stop', PA.pct(r.an_stop))));
      else td('pa-num', v(r, 'stop_price', PA.price(r.stop_price)), PA.node('div', 'pa-small', '−', v(r, 'stop', PA.pct(r.stop))));
      return tr;
    }));
  });

  // What test 17 found for the order and filters chosen in the folded ranking.
  dash.draw('pk-evidence', (el) => {
    const ver = PA.rows(SV);
    const st = (PA.rows(SS) || [])[0];
    if (!ver || !st) { PA.empty(el, SV); return; }
    const c = PA.pk(st);
    const s9 = alloc();
    if (c.lista && s9) {  // the B3: test 19's stock part
      const buys = s9.decision === 'acoes';
      const k = Number(s9.n_stocks) || 10;
      el.replaceChildren(PA.node('b', null, buys ? `Hoje a regra da B3 compra as ${k} primeiras desta lista, ${PART[k] || 'partes iguais'} do dinheiro em cada. `
        : `Hoje a regra da B3 está ${s9.decision === 'eua' ? 'no S&P 500 (IVVB11)' : 'no CDI'}, e nenhuma ação é compra. `),
      `A lista está na ordem da parte de ações da regra do teste ${s9.test || 19}: a alta dos últimos 12 meses. `,
      buys ? '' : `Quando o Ibovespa render mais que o S&P 500 e o CDI em 12 meses, a regra compra as ${k} primeiras, ${PART[k] || 'partes iguais'} do dinheiro em cada. `,
      'Só entram as ações da lista do teste 19 (sem ETFs). Nota: a posição da ação nessa ordem, de 0 a 100.');
      return;
    }
    if (c.own && Number(st.test) >= 20) {  // Sweden: the card's rule
      const { src, row: r } = cardOf(st);
      if (r) {
        const w = (x, f, t) => PA.v(t, src, f, { rule: x.rule });
        el.replaceChildren(PA.node('b', null, 'Esta é a ordem da regra de hoje: '), `as ${c.n} primeiras são as do cartão acima, com a mesma nota. `,
          'Só entram as ações que renderam mais que o ', PA.MK.cash, ` em 12 meses. No teste ${st.test} (2016–2026), a regra rendeu `, w(r, 'cagr', PA.spct(r.cagr)),
          ' ao ano (t ', w(r, 't', PA.num(r.t)), '; corte ', w(r, 't_needed', PA.num(r.t_needed)), `: ${WORD[r.status] || r.status}). Mude a ordem ou os filtros para ver outras regras testadas.`);
        return;
      }
    }
    const filt = c.stage ? 'estagio' : c.mm200 ? 'mm200' : 'todas';
    const rk = RULE_KEY(c.sort);
    const w = (r, f, t) => PA.v(t, SV, f, { rule: r.rule });
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const r3 = ver.find((r) => r.rule === `${rk}_${filt}_3`);
    const r5 = ver.find((r) => r.rule === `${rk}_${filt}_5`);
    const main = (c.n === 5 ? r5 || r3 : r3 || r5);
    const other = main === r3 ? r5 : r3;
    const out = [PA.node('b', null, `No teste ${st.test || 17} `), `(${PA.MK.name}, 2016–2026): `];
    if (main) {
      out.push(`as ${main.n} primeiras desta ordem renderam `, w(main, 'cagr', PA.spct(main.cagr)), ' ao ano (qualquer ação com o mesmo plano: ',
        sv('universo_cagr', PA.spct(st.universo_cagr)), `; ${PA.MK.cash}: `, sv('caixa_cagr', PA.spct(st.caixa_cagr)), '), ',
        w(main, 'alpha', PA.spct(main.alpha)), ' ao ano acima de qualquer ação descontado o risco (t ', w(main, 't', PA.num(main.t)), '; corte ',
        w(main, 't_needed', PA.num(main.t_needed)), `: ${WORD[main.status] || main.status}). Bateram o alvo `,
        w(main, 'hit', PA.pct(main.hit)), ' das compras e o stop ', w(main, 'stop', PA.pct(main.stop)), '.');
      if (other) out.push(` Com ${other.n}: `, w(other, 'cagr', PA.spct(other.cagr)), ' ao ano (', w(other, 'alpha', PA.spct(other.alpha)), ' acima de qualquer ação, t ', w(other, 't', PA.num(other.t)), `; ${WORD[other.status] || other.status}).`);
    } else {
      out.push('esta ordem com este filtro não foi testada.');
    }
    el.replaceChildren(...out);
  });
})();

// Tests 16 and 17 in the tests tab.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const has = (x) => x !== null && x !== undefined && x !== '' && Number.isFinite(Number(x));
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovado'], promissor: ['warn', '~', 'Promissor'], 'não passou': ['bad', '✗', 'Não passou'],
    'o atual': ['muted', '•', 'O atual'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  dash.draw('s6-stats', (el) => {
    const st = (PA.rows('search6_state') || [])[0];
    if (!st) { PA.empty(el, 'search6_state'); return; }
    const sv = (f, t) => PA.v(t, 'search6_state', f, { market: st.market });
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_rules', PA.int(st.n_rules))), 'regras aprovadas; ', sv('n_promising', PA.int(st.n_promising)), ' promissoras'),
      stat(sv('hit_yard', PA.pct(st.hit_yard)), 'das compras de uma ação qualquer bateram o alvo antes do stop; ', sv('stop_yard', PA.pct(st.stop_yard)), ' bateram o stop'),
      stat(sv('ic', PA.num(st.ic, 3)), 'correlação entre a chance prevista e o resultado de cada compra (t ', sv('ic_t', PA.num(st.ic_t)), ')'),
      stat(sv('plan_vs_hold', PA.spct(st.plan_vs_hold, 2)), 'por compra: o plano com alvo e stop contra só segurar 20 pregões'));
  });
  dash.draw('s6-table', (el) => {
    const v = PA.rows('search6_verdict');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search6_verdict', f, { rule: r.rule });
    el.replaceChildren(...[...v].sort((a, b) => b.t - a.t).map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, yes(r.basis) ? PA.node('b', null, r.label) : r.label, yes(r.basis) ? PA.node('div', 'pa-small', 'a aprovada de maior t') : '');
      td('pa-num', w(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')'));
      td('pa-num', w(r, 'alpha_h1', PA.spct(r.alpha_h1)), ' · ', w(r, 'alpha_h2', PA.spct(r.alpha_h2)));
      td('pa-num', w(r, 'hit', PA.pct(r.hit)));
      td('pa-num', w(r, 'stop', PA.pct(r.stop)));
      td(null, badge(r.status));
      return tr;
    }));
  });
  dash.draw('s6-calib', (el) => {
    const rows = PA.rows('search6_calibration');
    if (!rows) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search6_calibration', f, { bin: r.bin });
    el.replaceChildren(...[...rows].sort((a, b) => a.bin - b.bin).filter((r) => Number(r.n) >= 30).map((r) => PA.node('tr', null,
      PA.node('td', 'pa-num', w(r, 'p_mean', PA.pct(r.p_mean))), PA.node('td', 'pa-num', w(r, 'freq', PA.pct(r.freq))),
      PA.node('td', 'pa-num', w(r, 'n', PA.int(r.n))))));
  });

  dash.draw('s7-stats', (el) => {
    const st = (PA.rows('search7_state') || [])[0];
    if (!st) { PA.empty(el, 'search7_state'); return; }
    const sv = (f, t) => PA.v(t, 'search7_state', f, { mk: st.mk });
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_rules', PA.int(st.n_rules))), 'regras aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising', PA.int(st.n_promising)), ' promissoras'),
      stat(sv('best_alpha', PA.spct(st.best_alpha)), 'ao ano na de maior t: ', lc(st.best_label), ' (t ', sv('best_t', PA.num(st.best_t)), ')'),
      stat(PA.node('span', null, sv('n_plans_approved', PA.int(st.n_plans_approved)), ' de ', sv('n_plans', PA.int(st.n_plans))), 'planos de alvo e stop melhores que o atual (corte de t ', sv('plan_bar', PA.num(st.plan_bar)), ')'),
      stat(sv('pbo', PA.pct(st.pbo)), 'de chance de a melhor regra numa metade do histórico ficar abaixo da mediana na outra (PBO)'));
  });
  dash.draw('s7-table', (el) => {
    const v = PA.rows('search7_verdict');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search7_verdict', f, { rule: r.rule });
    el.replaceChildren(...[...v].sort((a, b) => b.t - a.t).map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, yes(r.basis) ? PA.node('b', null, r.label) : r.label,
        PA.node('div', 'pa-small', Number(r.test) === 16 ? 'do teste 16' : 'nova', yes(r.basis) ? ', a ordem padrão' : ''));
      td('pa-num', w(r, 'cagr', PA.spct(r.cagr)), PA.node('div', 'pa-small', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' · ', w(r, 'cagr_h2', PA.spct(r.cagr_h2))));
      td('pa-num', w(r, 'sharpe', PA.num(r.sharpe)), PA.node('div', 'pa-small', 'queda ', w(r, 'maxdd', PA.spct(r.maxdd))));
      td('pa-num', w(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')'));
      td('pa-num', w(r, 'alpha_h1', PA.spct(r.alpha_h1)), ' · ', w(r, 'alpha_h2', PA.spct(r.alpha_h2)));
      td('pa-num', ...(has(r.vs_ref) ? [w(r, 'vs_ref', PA.spct(r.vs_ref)), PA.node('span', 'pa-muted', ' (t ', w(r, 'vs_ref_t', PA.num(r.vs_ref_t)), ')')] : ['—']));
      td('pa-num', w(r, 'hit', PA.pct(r.hit)), ' · ', w(r, 'stop', PA.pct(r.stop)));
      td(null, badge(r.status));
      return tr;
    }));
  });
  const planOrder = (v) => [...v].sort((a, b) => (yes(b.current) - yes(a.current)) || (has(b.t) ? b.t : -99) - (has(a.t) ? a.t : -99));
  dash.draw('s7-plans', (el) => {
    const v = PA.rows('search7_plans');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search7_plans', f, { plan: r.plan });
    el.replaceChildren(...planOrder(v).map((r) => {
      const tr = PA.node('tr', yes(r.current) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.label);
      td('pa-num', w(r, 'hit', PA.pct(r.hit)), ' · ', w(r, 'stop', PA.pct(r.stop)));
      td('pa-num', ...(has(r.rw_stop) ? [w(r, 'rw_hit', PA.pct(r.rw_hit)), ' · ', w(r, 'rw_stop', PA.pct(r.rw_stop))] : ['—']));
      td('pa-num', w(r, 'trade', PA.spct(r.trade, 2)));
      td('pa-num', ...(yes(r.current) ? ['—'] : [w(r, 'alpha', PA.spct(r.alpha)), PA.node('span', 'pa-muted', ' (t ', w(r, 't', PA.num(r.t)), '; corte ', w(r, 't_needed', PA.num(r.t_needed)), ')')]));
      td(null, badge(r.status));
      return tr;
    }));
  });
  dash.draw('s7-chances', (el) => {
    const v = PA.rows('search7_plans');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search7_plans', f, { plan: r.plan });
    el.replaceChildren(...planOrder(v.filter((r) => has(r.p_stop))).map((r) => PA.node('tr', yes(r.current) ? 'pa-top' : null,
      PA.node('td', null, r.label),
      PA.node('td', 'pa-num', w(r, 'p_alvo', PA.pct(r.p_alvo)), ' · ', w(r, 'seen_hit', PA.pct(r.seen_hit))),
      PA.node('td', 'pa-num', w(r, 'p_stop', PA.pct(r.p_stop)), ' · ', w(r, 'seen_stop', PA.pct(r.seen_stop))),
      PA.node('td', 'pa-num', ...(has(r.ic) ? [w(r, 'ic', PA.num(r.ic, 3)), PA.node('span', 'pa-muted', ' (t ', w(r, 'ic_t', PA.num(r.ic_t)), ')')] : ['—'])))));
  });
})();

// Test 18 in the tests tab: the 81 rules with how much each made a year.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovado'], promissor: ['warn', '~', 'Promissor'], 'não passou': ['bad', '✗', 'Não passou'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  dash.draw('s8-stats', (el) => {
    const st = (PA.rows('search8_state') || [])[0];
    if (!st) { PA.empty(el, 'search8_state'); return; }
    const sv = (f, t) => PA.v(t, 'search8_state', f, { mk: st.mk });
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_rules', PA.int(st.n_rules))), 'regras aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising', PA.int(st.n_promising)), ' promissoras'),
      stat(sv('best_sharpe', PA.num(st.best_sharpe)), 'o maior Sharpe: ', lc(st.best_sharpe_label)),
      stat(sv('universo_cagr', PA.spct(st.universo_cagr)), 'ao ano de qualquer ação com o mesmo plano; ', PA.MK.cash, ' ', sv('caixa_cagr', PA.spct(st.caixa_cagr))),
      stat(sv('pbo', PA.pct(st.pbo)), 'de chance de a melhor regra numa metade do histórico ficar abaixo da mediana na outra (PBO)'));
  });
  dash.draw('s8-table', (el) => {
    const v = PA.rows('search8_verdict');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search8_verdict', f, { rule: r.rule });
    el.replaceChildren(...[...v].sort((a, b) => b.t - a.t).map((r) => {
      const tr = PA.node('tr', yes(r.basis) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, yes(r.basis) ? PA.node('b', null, r.label) : r.label,
        PA.node('div', 'pa-small', `teste ${r.test}`, yes(r.basis) ? ', a do cartão de estratégia' : ''));
      td('pa-num', w(r, 'cagr', PA.spct(r.cagr)), PA.node('div', 'pa-small', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' · ', w(r, 'cagr_h2', PA.spct(r.cagr_h2))));
      td('pa-num', w(r, 'vol', PA.pct(r.vol)));
      td('pa-num', w(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', w(r, 'maxdd', PA.spct(r.maxdd)));
      td('pa-num', w(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')'));
      td(null, badge(r.status));
      return tr;
    }));
  });
})();

// Test 19 in the tests tab (the B3 only): allocation, momentum and the CDI switch.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovado'], promissor: ['warn', '~', 'Promissor'], 'não passou': ['bad', '✗', 'Não passou'],
    'referência': ['muted', '•', 'Referência'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  dash.draw('s9-stats', (el) => {
    const st = (PA.rows('search9_state') || [])[0];
    const v = PA.rows('search9_verdict');
    if (!st || !v) { PA.empty(el, 'search9_state'); return; }
    const sv = (f, t) => PA.v(t, 'search9_state', f, { mk: st.mk });
    const w = (x, f, t) => PA.v(t, 'search9_verdict', f, { rule: x.rule });
    const b = v.find((x) => yes(x.basis));
    const br = v.find((x) => x.rule === 'brasil') || {};
    const cd = v.find((x) => x.rule === 'cdi') || {};
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_rules', PA.int(st.n_rules))), 'regras aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising', PA.int(st.n_promising)), Number(st.n_promising) === 1 ? ' promissora' : ' promissoras'),
      stat(b ? w(b, 'cagr', PA.spct(b.cagr)) : '—', b ? ['ao ano na de maior Sharpe: ', lc(b.label)].join('') : 'nenhuma aprovada'),
      stat(PA.node('span', null, w(br, 'cagr', PA.spct(br.cagr)), ' · ', w(cd, 'cagr', PA.spct(cd.cagr))), 'ao ano: Ibovespa e CDI, ', st.span),
      stat(sv('pbo', PA.pct(st.pbo)), 'de chance de a melhor regra numa metade do histórico ficar abaixo da mediana na outra (PBO)'));
  });
  dash.draw('s9-table', (el) => {
    const v = PA.rows('search9_verdict');
    if (!v) { el.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, 'search9_verdict', f, { rule: r.rule });
    const order = [...v].sort((a, b) => (yes(a.ref) - yes(b.ref)) || ((b.t ?? -99) - (a.t ?? -99)));
    el.replaceChildren(...order.map((r) => {
      const tr = PA.node('tr', yes(r.basis) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, yes(r.basis) ? PA.node('b', null, r.label) : r.label, yes(r.basis) ? PA.node('div', 'pa-small', 'a do cartão de estratégia da B3') : '');
      td('pa-num', w(r, 'cagr', PA.spct(r.cagr)), PA.node('div', 'pa-small', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' · ', w(r, 'cagr_h2', PA.spct(r.cagr_h2))));
      td('pa-num', w(r, 'vol', PA.pct(r.vol)));
      td('pa-num', w(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', w(r, 'maxdd', PA.spct(r.maxdd)));
      td('pa-num', w(r, 'cash_share', PA.pct(r.cash_share)));
      td('pa-num', yes(r.ref) && r.rule !== 'eua' && r.rule !== 'ouro' ? '—' : w(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', ...(yes(r.ref) ? ['—'] : [w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')')]));
      td(null, badge(r.status));
      return tr;
    }));
  });
  dash.draw('s9-check', (el) => {
    const st = (PA.rows('search9_state') || [])[0];
    if (!st) { el.textContent = '—'; return; }
    const sv = (f, t) => PA.v(t, 'search9_state', f, { mk: st.mk });
    el.replaceChildren(PA.node('b', null, 'Checagem fora do teste: '), 'a média simples de todas as ações da lista rendeu ', sv('ew_cagr', PA.spct(st.ew_cagr)),
      ' ao ano (pior queda ', sv('ew_maxdd', PA.spct(st.ew_maxdd)), '); com a troca para EUA ou CDI, ', sv('ew_gem_cagr', PA.spct(st.ew_gem_cagr)), ' (pior queda ',
      sv('ew_gem_maxdd', PA.spct(st.ew_gem_maxdd)), '). As 10 de maior momento: ', sv('mom10_cagr', PA.spct(st.mom10_cagr)), ' sem a troca e ', sv('mom10_gem_cagr', PA.spct(st.mom10_gem_cagr)),
      ' com ela. A lista só tem empresas que existem hoje, com o mesmo peso cada; por isso a média delas fica muito acima do Ibovespa, e esse ganho não deve se repetir.');
  });
})();

// Test 20 in the tests tab: the base rule under buying conditions and exit plans.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovada'], promissor: ['warn', '~', 'Promissora'], 'não passou': ['bad', '✗', 'Não passou'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  const CONDS = [['sempre', 'Sempre'], ['mercado', 'Só com o índice rendendo mais que o caixa em 12 meses'],
    ['acao', 'Só ações que renderam mais que o caixa em 12 meses'], ['correcao', 'Só ações acima da média de 200 que caíram nos últimos 5 pregões'],
    ['motor', 'Só ações com retorno esperado positivo']];
  const PLANS = ['atual', 'largo', 'analogos', 'analogos_stop', 'suporte', 'segurar'];
  const SV = 'search10_verdict';
  const SS = 'search10_state';
  dash.draw('s10-stats', (el) => {
    const st = (PA.rows(SS) || [])[0];
    if (!st) { PA.empty(el, SS); return; }
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved_new', PA.int(st.n_approved_new)), ' de ', sv('n_new', PA.int(st.n_new))),
        'regras novas aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising_new', PA.int(st.n_promising_new)), ' promissoras'),
      stat(sv('card_cagr', PA.spct(st.card_cagr)), 'ao ano da regra base, sempre e com o plano atual: ',
        lc((STATUS[st.card_status] || STATUS['não passou'])[2]), ' entre as ', sv('n_rules', PA.int(st.n_rules)), ' (t ', sv('card_t', PA.num(st.card_t)), ')'),
      stat(sv('best_cagr', PA.spct(st.best_cagr)), 'ao ano da nova de maior t: ', lc(String(st.best_label || '').split('; ').slice(1).join('; ')),
        ' (t ', sv('best_t', PA.num(st.best_t)), ')'),
      stat(sv('universo_cagr', PA.spct(st.universo_cagr)), 'ao ano de qualquer ação com o plano atual; ', PA.MK.cash, ' ', sv('caixa_cagr', PA.spct(st.caixa_cagr))));
  });
  dash.draw('s10-table', (tb) => {
    const v = PA.rows(SV);
    const st = (PA.rows(SS) || [])[0];
    if (!v || !st) { tb.replaceChildren(); return; }
    const find = (c, p) => v.find((r) => r.cond === c && r.plan === p);
    const w = (r, f, t) => PA.v(t, SV, f, { rule: r.rule });
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const has = (x) => x !== null && x !== undefined && x !== '';
    const dist = PA.node('tr', null, PA.node('td', null, 'Distância mediana da compra ao stop e ao alvo'),
      ...PLANS.map((p) => PA.node('td', 'pa-small', p === 'segurar' ? 'nenhuma: vende em 20 pregões' : [
        'stop −', sv(`stop_${p}`, PA.pct(st[`stop_${p}`])),
        ...(has(st[`alvo_${p}`]) ? [' · alvo +', sv(`alvo_${p}`, PA.pct(st[`alvo_${p}`]))] : [' · sem alvo'])])),
      PA.node('td', null, ''));
    const rows = CONDS.map(([c, name]) => {
      const tr = PA.node('tr', null, PA.node('td', null, name));
      PLANS.forEach((p) => {
        const r = find(c, p);
        if (!r) { tr.append(PA.node('td', null, '—')); return; }
        tr.append(PA.node('td', yes(r.basis) ? 'pa-cell-top' : null,
          PA.node('div', 'pa-cell-num', w(r, 'cagr', PA.spct(r.cagr)), ' ao ano'),
          PA.node('div', 'pa-small', 'Sharpe ', w(r, 'sharpe', PA.num(r.sharpe)), ' · t ', w(r, 't', PA.num(r.t))),
          PA.node('div', null, badge(r.status), Number(r.test) === 20 ? '' : PA.node('span', 'pa-small', ' regra base'))));
      });
      const inv = find(c, 'largo');  // the plan never changes what is bought
      tr.append(PA.node('td', 'pa-num', inv ? w(inv, 'invested', PA.pct(inv.invested)) : '—'));
      return tr;
    });
    tb.replaceChildren(dist, ...rows);
  });
})();

// The map of the rules for a few stocks (tests 16 to 21): the annual return against the worst fall, colored by the verdict,
// with the card's rule and the references (the index, any stock, cash).
(function () {
  const PA = window.PA;
  // test 24's 126 rules when that test ran, else test 21's 118
  const t24 = () => (PA.rows('search14_verdict') || []).length > 0;
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const TONE = { aprovado: 'var(--color-ok)', promissor: 'var(--color-warn)', 'não passou': 'var(--cds-chart-muted)' };
  const WORD = { aprovado: '✓ aprovada', promissor: '~ promissora', 'não passou': '✗ não passou' };
  const card = () => ((PA.rows('search8_state') || [])[0] || {}).default_rule;
  dash.draw('rules-map-head', (el) => {
    const SV = t24() ? 'search14_verdict' : 'search11_verdict';
    const SS = t24() ? 'search14_state' : 'search11_state';
    const st = (PA.rows(SS) || [])[0];
    const v = PA.rows(SV);
    if (!st || !v) { PA.empty(el, SS); return; }
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const c = v.find((r) => r.rule === card());
    const w = (f, t) => PA.v(t, SV, f, { rule: c.rule });
    el.replaceChildren(sv('n_rules', PA.int(st.n_rules)), ' regras testadas de 2016 a 2026, ', sv('n_approved', PA.int(st.n_approved)), ' aprovadas (corte de t ',
      sv('bar', PA.num(st.bar)), '). ', ...(c ? ['A do cartão: ', PA.node('b', null, c.label), ': ', w('cagr', PA.spct(c.cagr)), ' ao ano, pior queda ',
        w('maxdd', PA.spct(c.maxdd)), ', Sharpe ', w('sharpe', PA.num(c.sharpe)), '.'] : []));
  });
  dash.draw('rules-map', {
    mount: () => ({}),
    update: (el) => {
      const SV = t24() ? 'search14_verdict' : 'search11_verdict';
      const SS = t24() ? 'search14_state' : 'search11_state';
      const v = PA.rows(SV);
      const st = (PA.rows(SS) || [])[0];
      if (!v || !st) { PA.empty(el, SV); return; }
      const cur = card();
      const pts = v.filter((d) => Number.isFinite(Number(d.cagr)) && Number.isFinite(Number(d.maxdd)))
        .map((d) => ({ ...d, fall: -Number(d.maxdd), cagr: Number(d.cagr) }));
      const refs = [[st.index_label, st.indice_cagr, st.indice_maxdd], ['qualquer ação', st.universo_cagr, st.universo_maxdd], [PA.MK.cash, st.caixa_cagr, 0]]
        .filter((r) => r[1] !== null && r[1] !== undefined && r[2] !== null && r[2] !== undefined)
        .map(([name, c, dd]) => ({ name: String(name || '').replace(/ \(.*\)$/, ''), cagr: Number(c), fall: -Number(dd) }));
      if (!pts.length) { el.replaceChildren(PA.node('p', 'pa-small', '—')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const h = Math.round(Math.max(300, Math.min(460, width * 0.55)));
      const m = { t: 24, r: 24, b: 42, l: 52 };
      const all = [...pts, ...refs];
      const x = d3.scaleLinear().domain([0, d3.max(all, (d) => d.fall)]).nice().range([m.l, width - m.r]);
      const y = d3.scaleLinear().domain([Math.min(0, d3.min(all, (d) => d.cagr)), d3.max(all, (d) => d.cagr)]).nice().range([h - m.b, m.t]);
      const svg = svgOf(width, h, 'Mapa das regras para poucas ações: rendimento ao ano na vertical, pior queda na horizontal, cor pelo resultado do teste');
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat(''))
        .call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 90))).tickFormat((d) => (d === 0 ? '0%' : '−' + d + '%')));
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((d) => d + '%'));
      svg.append('text').attr('class', 'pa-lbl').attr('x', width - m.r).attr('y', h - 6).attr('text-anchor', 'end').text('pior queda →');
      svg.append('text').attr('class', 'pa-lbl').attr('x', m.l).attr('y', 12).text('↑ rende ao ano');
      const order = { 'não passou': 0, promissor: 1, aprovado: 2 };
      svg.append('g').selectAll('circle').data([...pts].sort((a, b) => (order[a.status] || 0) - (order[b.status] || 0))).join('circle')
        .attr('cx', (d) => x(d.fall)).attr('cy', (d) => y(d.cagr)).attr('r', 4.5)
        .style('fill', (d) => TONE[d.status] || TONE['não passou']).style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5);
      refs.forEach((r) => {
        svg.append('path').attr('d', d3.symbol().type(d3.symbolDiamond).size(80)()).attr('transform', `translate(${x(r.fall)},${y(r.cagr)})`)
          .style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 1.5);
        const right = x(r.fall) < (m.l + width - m.r) / 2;
        svg.append('text').attr('class', 'pa-lbl pa-halo').attr('x', x(r.fall) + (right ? 8 : -8)).attr('y', y(r.cagr) + 4)
          .attr('text-anchor', right ? 'start' : 'end').text(r.name);
      });
      const c = pts.find((d) => d.rule === cur);
      if (c) {
        svg.append('circle').attr('cx', x(c.fall)).attr('cy', y(c.cagr)).attr('r', 9).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2);
        const right = x(c.fall) < (m.l + width - m.r) / 2;
        svg.append('text').attr('class', 'pa-lbl pa-halo pa-lbl-strong').attr('x', x(c.fall) + (right ? 13 : -13)).attr('y', y(c.cagr) + 4)
          .attr('text-anchor', right ? 'start' : 'end').text('a regra do cartão');
      }
      svg.append('g').selectAll('circle').data(pts).join('circle')
        .attr('cx', (d) => x(d.fall)).attr('cy', (d) => y(d.cagr)).attr('r', 9).style('fill', 'transparent')
        .on('mousemove', (ev, d) => tip.show(ev, [d.label, `rende ${PA.spct(d.cagr)} ao ano · pior queda ${PA.spct(d.maxdd)}`,
          `Sharpe ${PA.num(d.sharpe)} · t ${PA.num(d.t)} (corte ${PA.num(d.t_needed)})`, `teste ${d.test}: ${WORD[d.status] || d.status}`]))
        .on('mouseleave', () => tip.hide());
      el.append(svg.node());
      const sw = (color, ring) => {
        const s = PA.node('span', 'pa-sw');
        s.style.background = ring ? 'transparent' : color;
        if (ring) s.style.border = `2px solid ${color}`;
        return s;
      };
      el.append(PA.node('div', 'pa-legend',
        ...['aprovado', 'promissor', 'não passou'].map((k) => PA.node('span', null, sw(TONE[k]), WORD[k])),
        PA.node('span', null, sw('var(--color-fg)', true), 'a regra do cartão'),
        PA.node('span', null, '◇ referências: o índice, qualquer ação com o plano de teste e o caixa')));
    },
  });
})();

// Test 21 in the tests tab: the GA's ideas on the card's rule, and the buy order.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovada'], promissor: ['warn', '~', 'Promissora'], 'não passou': ['bad', '✗', 'Não passou'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  const SV = 'search11_verdict';
  const SS = 'search11_state';
  const SE = 'search11_entries';
  const rest = (label) => String(label || '').split('; ').slice(-1)[0];
  dash.draw('s11-stats', (el) => {
    const st = (PA.rows(SS) || [])[0];
    const v = PA.rows(SV);
    if (!st || !v) { PA.empty(el, SS); return; }
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const ent = (PA.rows(SE) || []).find((x) => x.entry === st.entry_rule);
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved_new', PA.int(st.n_approved_new)), ' de ', sv('n_new', PA.int(st.n_new))),
        'regras novas aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising_new', PA.int(st.n_promising_new)), ' promissoras'),
      stat(sv('best_t', PA.num(st.best_t)), 'o maior t das novas: ', rest(st.best_label)),
      stat(st.entry_rule ? PA.node('span', null, '✓') : PA.node('span', null, '—'),
        st.entry_rule ? ['a ordem aprovada de maior Sharpe: ', ent ? ent.label : st.entry_label] : 'nenhum jeito de mandar a ordem ganhou de comprar no fechamento'),
      stat(sv('pbo', PA.pct(st.pbo)), 'de chance de a melhor regra numa metade do histórico ficar abaixo da mediana na outra (PBO)'));
  });
  dash.draw('s11-table', (tb) => {
    const v = PA.rows(SV);
    if (!v) { tb.replaceChildren(); return; }
    const card = ((PA.rows('search8_state') || [])[0] || {}).default_rule;
    const w = (r, f, t) => PA.v(t, SV, f, { rule: r.rule });
    const BASE = 't20_acao_analogos_stop';  // test 21's base: the card before it
    const rows = v.filter((r) => Number(r.test) === 21 || r.rule === card || r.rule === BASE).sort((a, b) => b.t - a.t);
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', r.rule === card ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.rule === card ? PA.node('b', null, 'A regra do cartão: ', rest(r.label)) : r.rule === BASE ? 'A regra base: stop fixo das situações parecidas' : rest(r.label),
        PA.node('div', 'pa-small', `teste ${r.test}`));
      td('pa-num', w(r, 'cagr', PA.spct(r.cagr)), PA.node('div', 'pa-small', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' · ', w(r, 'cagr_h2', PA.spct(r.cagr_h2))));
      td('pa-num', w(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', w(r, 'maxdd', PA.spct(r.maxdd)));
      td('pa-num', r.rule === BASE ? '—' : [w(r, 'vs_card', PA.spct(r.vs_card)), PA.node('div', 'pa-small', 't ', w(r, 'vs_card_t', PA.num(r.vs_card_t)))]);
      td('pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')'));
      td(null, badge(r.status));
      return tr;
    }));
  });
  dash.draw('s11-entries', (tb) => {
    const v = PA.rows(SE);
    if (!v) { tb.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, SE, f, { entry: r.entry });
    tb.replaceChildren(...v.map((r) => {
      const tr = PA.node('tr', yes(r.basis) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.label);
      td('pa-num', w(r, 'filled', PA.pct(r.filled)));
      td('pa-num', w(r, 'gain_filled', PA.spct(r.gain_filled, 2)));
      td('pa-num', w(r, 'missed_trade', PA.spct(r.missed_trade, 2)));
      td('pa-num', w(r, 'cagr', PA.spct(r.cagr)));
      td('pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')'));
      td(null, badge(r.status));
      return tr;
    }));
  });
})();

// Test 23: the price of the buy order, tried finely: the gain over buying at the close, per distance under the signal close.
(function () {
  const PA = window.PA;
  const SE = 'search13_entries';
  const SS = 'search13_state';
  const yes = (x) => x === true || x === 'true';
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const TONE = { aprovado: 'var(--color-ok)', promissor: 'var(--color-warn)', 'não passou': 'var(--cds-chart-muted)' };
  const WORD = { aprovado: '✓ aprovada', promissor: '~ promissora', 'não passou': '✗ não passou' };
  const STATUS = { aprovado: ['ok', '✓', 'Aprovada'], promissor: ['warn', '~', 'Promissora'], 'não passou': ['bad', '✗', 'Não passou'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  const kTxt = (k) => String(Math.round(Number(k) * 100) / 100).replace('.', ',');
  const DASH = { 1: null, 2: '6 4', 3: '2 3' };
  const DAYS = { 1: '1 pregão', 2: '2 pregões', 3: '3 pregões' };
  // The order shown on the cards: test 23's approved order with the highest Sharpe ratio, as fixed before the run.
  const head = (el, v, st) => {
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const b = v.find((d) => yes(d.basis));
    const w = (d, f, t) => PA.v(t, SE, f, { entry: d.entry });
    // the approved one-session limits with the close as fallback: how wide the good region is
    const ok = v.filter((d) => d.anchor === 'lim' && yes(d.fallback) && Number(d.days) === 1 && d.status === 'aprovado')
      .sort((a, c) => Number(a.k) - Number(c.k));
    const lo = ok[0];
    const hi = ok[ok.length - 1];
    el.append(PA.node('p', null, sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_entries', PA.int(st.n_entries)), ' jeitos aprovados (corte de t ',
      sv('bar', PA.num(st.bar)), '). ',
      ...(b ? [PA.node('b', null, 'A ordem do cartão: '), b.label, '. Rendeu ', w(b, 'cagr', PA.spct(b.cagr)), ' ao ano, contra ', sv('base_cagr', PA.spct(st.base_cagr)),
        ' comprando direto no fechamento (', w(b, 'alpha', PA.spct(b.alpha)), ' ao ano descontado o risco), e executou em ', w(b, 'filled', PA.pct(b.filled)), ' das vezes. ']
        : [PA.node('b', null, 'Nenhum jeito ganhou de comprar no fechamento: '), 'o cartão manda comprar no fechamento (leilão). ']),
      ...(lo && hi && lo !== hi ? [`Entre ${kTxt(lo.k)} e ${kTxt(hi.k)} desvio o ganho é parecido (de `, w(lo, 'alpha', PA.spct(Math.min(...ok.map((d) => Number(d.alpha))))),
        ' a ', PA.spct(Math.max(...ok.map((d) => Number(d.alpha)))), ' ao ano): o melhor preço é uma faixa, não um número exato. '] : []),
      'Ofertas mais longe executam pouco; deixar a oferta valendo 2 ou 3 pregões e não comprar quando ela não executa renderam menos.'));
  };
  const curve = (el, v, st) => {
    const pts = v.filter((d) => d.anchor === 'lim' && yes(d.fallback) && Number.isFinite(Number(d.k)) && Number.isFinite(Number(d.alpha)))
      .map((d) => ({ ...d, k: Number(d.k), a: Number(d.alpha), days: Number(d.days) }));
    if (!pts.length) return;
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280);
    const h = Math.round(Math.max(240, Math.min(360, width * 0.45)));
    const m = { t: 26, r: 78, b: 42, l: 52 };
    const x = d3.scaleLinear().domain([0, d3.max(pts, (d) => d.k)]).range([m.l, width - m.r]);
    const lo = Math.min(0, d3.min(pts, (d) => d.a));
    const y = d3.scaleLinear().domain([lo, Math.max(0.1, d3.max(pts, (d) => d.a))]).nice().range([h - m.b, m.t]);
    const svg = svgOf(width, h, 'Ganho ao ano da oferta de compra sobre comprar no fechamento, pela distância da oferta abaixo do fechamento, em desvios diários');
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat(''))
      .call((g) => g.select('.domain').remove());
    svg.append('line').attr('x1', m.l).attr('x2', width - m.r).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-reference)').attr('stroke-width', 1.5);
    svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(6).tickFormat((d) => kTxt(d)));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((d) => (d > 0 ? '+' : '') + PA.num(d, 1) + '%'));
    svg.append('text').attr('class', 'pa-lbl').attr('x', width - 4).attr('y', h - 6).attr('text-anchor', 'end').text('desvios abaixo →');
    svg.append('text').attr('class', 'pa-lbl').attr('x', m.l).attr('y', 15).text('↑ ganho ao ano');
    const line = d3.line().x((d) => x(d.k)).y((d) => y(d.a));
    [1, 2, 3].forEach((n) => {
      const s = pts.filter((d) => d.days === n).sort((a, c) => a.k - c.k);
      if (!s.length) return;
      svg.append('path').attr('d', line(s)).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2)
        .attr('stroke-dasharray', DASH[n]);
      const e = s[s.length - 1];
      svg.append('text').attr('class', 'pa-lbl pa-halo').attr('x', x(e.k) + 8).attr('y', y(e.a) + 4).text(DAYS[n]);
    });
    svg.append('g').selectAll('circle').data(pts).join('circle').attr('cx', (d) => x(d.k)).attr('cy', (d) => y(d.a)).attr('r', 5)
      .style('fill', (d) => TONE[d.status] || TONE['não passou']).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
    const b = pts.find((d) => yes(d.basis));
    if (b) {
      svg.append('circle').attr('cx', x(b.k)).attr('cy', y(b.a)).attr('r', 10).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2);
      const right = x(b.k) < width - m.r - 100;  // above and to the right of the point, where the curve falls away
      svg.append('text').attr('class', 'pa-lbl pa-halo pa-lbl-strong').attr('x', x(b.k) + (right ? 12 : -12)).attr('y', y(b.a) - 14)
        .attr('text-anchor', right ? 'start' : 'end').text('a do cartão');
    }
    svg.append('g').selectAll('circle').data(pts).join('circle').attr('cx', (d) => x(d.k)).attr('cy', (d) => y(d.a)).attr('r', 11).style('fill', 'transparent')
      .on('mousemove', (ev, d) => tip.show(ev, [d.label, `${PA.spct(d.alpha)} ao ano sobre comprar no fechamento · executou em ${PA.pct(d.filled)}`,
        `ganho na compra quando executou ${PA.spct(d.gain_filled)} · rende ${PA.spct(d.cagr)} ao ano`, `t ${PA.num(d.t)} (corte ${PA.num(d.t_needed)}): ${WORD[d.status] || d.status}`]))
      .on('mouseleave', () => tip.hide());
    el.append(svg.node());
    const sw = (tone, ring) => {
      const s = PA.node('span', 'pa-sw');
      s.style.background = ring ? 'transparent' : tone;
      if (ring) s.style.border = `2px solid ${tone}`;
      return s;
    };
    const ln = (dash) => { const s = PA.node('span', dash ? 'pa-sw pa-sw-dash' : 'pa-sw pa-sw-line'); s.style.borderTopColor = 'var(--color-fg)'; return s; };
    el.append(PA.node('div', 'pa-legend', ...['aprovado', 'promissor', 'não passou'].map((k) => PA.node('span', null, sw(TONE[k]), WORD[k])),
      PA.node('span', null, sw('var(--color-fg)', true), 'a ordem do cartão'), PA.node('span', null, ln(false), 'oferta válida 1 pregão'),
      PA.node('span', null, ln(true), 'válida 2 ou 3 pregões')));
  };
  const draw = (el) => {
    const v = PA.rows(SE);
    const st = (PA.rows(SS) || [])[0];
    if (!v || !v.length || !st) { PA.empty(el, SE); return; }
    el.replaceChildren();
    head(el, v, st);
    curve(el, v, st);
    el.append(PA.node('p', 'pa-small', 'Cada ponto é uma oferta limitada a tantos desvios diários abaixo do fechamento do dia do sinal, válida por 1, 2 ou 3 pregões; se não executar no prazo, a compra sai no fechamento (leilão). Ganho ao ano: quanto a oferta rendeu a mais que comprar direto no fechamento, depois de custos, de 2016 a 2026. Dentro da amostra e só com empresas listadas hoje.'));
  };
  dash.draw('s13-curve', { mount: () => ({}), update: draw });
  dash.draw('s13-curve-test', { mount: () => ({}), update: draw });
  dash.draw('s13-table', (tb) => {
    const v = PA.rows(SE);
    if (!v) { tb.replaceChildren(); return; }
    const rank = (d) => (d.anchor === 'lim' ? (yes(d.fallback) ? Number(d.days) * 10 : 40) : d.anchor === 'low' ? 50 : 60) + (Number(d.k) || 0);
    const w = (d, f, t) => PA.v(t, SE, f, { entry: d.entry });
    tb.replaceChildren(...[...v].sort((a, c) => rank(a) - rank(c)).map((d) => PA.node('tr', yes(d.basis) ? 'pa-top' : null,
      PA.node('td', null, d.label),
      PA.node('td', 'pa-num', w(d, 'filled', PA.pct(d.filled))),
      PA.node('td', 'pa-num', w(d, 'gain_filled', PA.spct(d.gain_filled))),
      PA.node('td', 'pa-num', yes(d.fallback) ? w(d, 'gain_trade', PA.spct(d.gain_trade)) : '—'),
      PA.node('td', 'pa-num', w(d, 'cagr', PA.spct(d.cagr))),
      PA.node('td', 'pa-num', w(d, 't', PA.num(d.t)), ' (', w(d, 't_needed', PA.num(d.t_needed)), ')'),
      PA.node('td', null, badge(d.status)))));
  });
})();

// Test 24: the GA's approved ideas combined with the trailing stop, and the stop's width.
(function () {
  const PA = window.PA;
  const SV = 'search14_verdict';
  const SS = 'search14_state';
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovada'], promissor: ['warn', '~', 'Promissora'], 'não passou': ['bad', '✗', 'Não passou'] };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  const rest = (label) => String(label || '').split('; ').slice(1).join('; ');
  dash.draw('s14-stats', (el) => {
    const st = (PA.rows(SS) || [])[0];
    const v = PA.rows(SV);
    if (!st || !v) { PA.empty(el, SS); return; }
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const b = v.find((r) => r.rule === st.basis_rule);
    el.replaceChildren(
      stat(PA.node('span', null, sv('n_approved_new', PA.int(st.n_approved_new)), ' de ', sv('n_new', PA.int(st.n_new))),
        'regras novas aprovadas (corte de t ', sv('bar', PA.num(st.bar)), '); ', sv('n_promising_new', PA.int(st.n_promising_new)), ' promissoras'),
      stat(sv('base_cagr', PA.spct(st.base_cagr)), 'ao ano do stop móvel sozinho (a regra base), Sharpe ', sv('base_sharpe', PA.num(st.base_sharpe))),
      stat(b ? PA.v(PA.spct(b.cagr), SV, 'cagr', { rule: b.rule }) : '—',
        b ? ['ao ano da aprovada de maior Sharpe das ', sv('n_rules', PA.int(st.n_rules)), ': ',
          b.rule === 't21_movel' ? 'o stop móvel sozinho (teste 21), que segue no cartão' : `${rest(b.label) || b.label} (teste ${b.test})`] : 'nenhuma regra aprovada'),
      stat(sv('pbo', PA.pct(st.pbo)), 'de chance de a melhor regra numa metade do histórico ficar abaixo da mediana na outra (PBO)'));
  });
  dash.draw('s14-table', (tb) => {
    const v = PA.rows(SV);
    if (!v) { tb.replaceChildren(); return; }
    const w = (r, f, t) => PA.v(t, SV, f, { rule: r.rule });
    const rows = v.filter((r) => Number(r.test) === 24 || r.rule === 't21_movel')
      .sort((a, c) => (a.rule === 't21_movel' ? -1 : c.rule === 't21_movel' ? 1 : (Number(c.t) || -99) - (Number(a.t) || -99)));
    tb.replaceChildren(...rows.map((r) => PA.node('tr', r.basis === true || r.basis === 'true' ? 'pa-top' : null,
      PA.node('td', null, r.rule === 't21_movel' ? 'stop móvel sozinho (a regra base, teste 21)' : (rest(r.label) || r.label)),
      PA.node('td', 'pa-num', w(r, 'cagr', PA.spct(r.cagr)), PA.node('div', 'pa-small', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' · ', w(r, 'cagr_h2', PA.spct(r.cagr_h2)))),
      PA.node('td', 'pa-num', w(r, 'sharpe', PA.num(r.sharpe))),
      PA.node('td', 'pa-num', w(r, 'maxdd', PA.spct(r.maxdd))),
      PA.node('td', 'pa-num', r.rule === 't21_movel' ? '—' : [w(r, 'vs_base', PA.spct(r.vs_base)), PA.node('div', 'pa-small', 't ', w(r, 'vs_base_t', PA.num(r.vs_base_t)))]),
      PA.node('td', 'pa-num', w(r, 't', PA.num(r.t)), PA.node('span', 'pa-muted', ' (', w(r, 't_needed', PA.num(r.t_needed)), ')')),
      PA.node('td', null, badge(r.status)))));
  });
})();
