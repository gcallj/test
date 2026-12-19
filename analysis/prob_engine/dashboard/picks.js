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
    return {
      sort: p.pk_sort || SORT_KEY(st.default_sort) || 'melhor',
      mm200: pick(p.pk_mm200, st.default_mm200 === undefined ? true : yes(st.default_mm200)),
      stage: pick(p.pk_stage, yes(st.default_stage)),
      n: Number(st.default_n) || 3,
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
  const rank = (all, sort, mm200, stage, n, mk) => {
    const rk = RULE_KEY(sort);
    let rows = all.filter((r) => (!mm200 || yes(r.above)) && (!stage || yes(r.buy_stage)));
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
    return rows.map((r) => ({ r, k: key(r), n: Math.round(100 * nota(r)), pp: Math.round(100 * pa(SCORE.palvo(r))), pm: Math.round(100 * ps(SCORE.metodo(r))),
      pk: Math.round(100 * ({ combo: (pa(SCORE.palvo(r)) + ps(SCORE.metodo(r))) / 2, notam: (3 * nota(r) + ps(SCORE.metodo(r))) / 4 }[rk] ?? nota(r))) }))
      .sort((a, b) => b.k - a.k || (a.r.ticker < b.r.ticker ? -1 : 1))
      .map(({ r, n: nt, pp, pm, pk }, i) => ({ pct_palvo: pp, pct_metodo: pm, pct_key: pk, score: r.score,
        mk, rank: i + 1, top: i < n, nota: nt, ticker: r.ticker, close: r.close, stage: r.stage, stage_label: r.stage_label,
        buy_stage: r.buy_stage, above: r.above, dist200: r.dist200, score_pct: r.score_pct, p_alvo: r.p_alvo, p_stop: r.p_stop,
        p_prazo: r.p_prazo, ev: r.ev, alvo: r.alvo, stop: r.stop, alvo_price: r.alvo_price, stop_price: r.stop_price, date: r.date,
        sigma: r.sigma,
      }));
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
      if (yes(st.default_ind) && !yes(st.index_up)) return [];
      const n = Number(st.default_n) || 3;
      const top = rank(own(picks, mk), SORT_KEY(st.default_sort) || 'melhor', yes(st.default_mm200), yes(st.default_stage), n, mk)
        .filter((r) => r.top);
      const share = st.default_mod === 'vt' && has(st.vt_exposure) ? Number(st.vt_exposure) / 100 : 1;
      const inv = top.map((r) => 1 / Number(r.sigma || 1));
      const sum = inv.reduce((a, b) => a + b, 0);
      return top.map((r, i) => ({ ...r,
        weight: 100 * share * (st.default_mod === 'inv' ? (inv[i] / sum) * (top.length / n) : 1 / n) }));
    },
  });

  dash.calc('picks_ranked', {
    inputs: ['picks', 'search8_state'],
    title: 'Ranking para comprar poucas ações',
    description: 'As ações do mercado escolhido com o plano testado, filtradas e ordenadas como nos controles do ranking (sem escolha, pela regra do cartão de estratégia), com a posição de cada uma. Nota de compra (0 a 100): média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e da menor volatilidade (o stop mais curto), entre as ações que passam nos filtros. As outras ordens são as regras dos testes 16 e 17.',
    fn: (picks, search8_state) => {
      const mk = window.PA.MK.code;
      const c = window.PA.pk(own(search8_state, mk)[0]);
      return rank(own(picks, mk), c.sort, c.mm200, c.stage, c.n, mk);
    },
  });

  // Controls: listen, and keep each showing the value in use.
  const sel = () => document.querySelectorAll('#sel-pk-sort');
  const boxes = (id) => document.querySelectorAll('#' + id);
  sel().forEach((s) => s.addEventListener('change', () => PA.setParams({ pk_sort: s.value })));
  boxes('chk-pk-mm200').forEach((b) => b.addEventListener('change', () => PA.setParams({ pk_mm200: b.checked })));
  boxes('chk-pk-stage').forEach((b) => b.addEventListener('change', () => PA.setParams({ pk_stage: b.checked })));
  dash.onData(() => {
    if (!PA.pk) return;
    const c = PA.pk();
    sel().forEach((s) => { if (document.activeElement !== s) s.value = c.sort; });
    boxes('chk-pk-mm200').forEach((b) => { b.checked = c.mm200; });
    boxes('chk-pk-stage').forEach((b) => { b.checked = c.stage; });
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
      PA.node('p', null, badge(true, 'Aprovada no teste 19'), ' ', PA.node('b', null, r.label)),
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
      PA.node('p', 'pa-small', PA.node('b', null, 'No teste 19 '), '(2006–2026, 15 regras): ', w(r, 'alpha', PA.spct(r.alpha)),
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
        acoes: 'Compre as 10 ações listadas abaixo, um décimo do dinheiro em cada.' }[s9.decision] || 'Siga os pesos abaixo.';
      const why = { cdi: 'nenhum investimento de risco rendeu mais que o CDI', eua: 'o S&P 500 em reais rendeu mais que o Ibovespa e que o CDI',
        acoes: 'o Ibovespa rendeu mais que o S&P 500 e que o CDI' }[s9.decision] || '';
      el.replaceChildren(
        PA.node('p', 'pa-decision', head),
        PA.node('p', 'pa-decision-why', 'Por quê: nos últimos 12 meses ', why, ' (Ibovespa ', sv('mom_brasil', PA.spct(s9.mom_brasil)), ', S&P 500 em reais ',
          sv('mom_eua', PA.spct(s9.mom_eua)), ', CDI ', sv('mom_cdi', PA.spct(s9.mom_cdi)), '). Reveja em 20 pregões, por volta de ', day(s9.next_date), '.'),
        PA.node('p', 'pa-small', badge(true, 'Aprovada no teste 19'), ' ', r.label || '', ': rendeu ', PA.v(PA.spct(r.cagr), S9V, 'cagr', { rule: r.rule }),
          ' ao ano em 2006–2026, contra ', PA.v(PA.spct(((PA.rows(S9V) || []).find((x) => x.rule === 'brasil') || {}).cagr), S9V, 'cagr', { rule: 'brasil' }), ' do Ibovespa. Veja a ressalva em "Quanto rendeu".'));
      return;
    }
    const st = (PA.rows(SS) || [])[0];
    const ver = PA.rows(SV);
    if (!st || !ver) { PA.empty(el, SS); return; }
    const r = ver.find((x) => x.rule === st.default_rule);
    if (!r) { el.textContent = '—'; return; }
    const n = Number(st.default_n) || 3;
    const ok = r.status === 'aprovado';
    const w = (x, f, t) => PA.v(t, SV, f, { rule: x.rule });
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const how = st.default_mod === 'inv' ? ', com o peso indicado em cada uma' : `, ${PART[n] || '1/' + n} do dinheiro em cada`;
    el.replaceChildren(
      PA.node('p', 'pa-decision', ok ? `Compre as ${n} ações da tabela${how}.` : `Não há estratégia aprovada ${PA.MK.na}: a lista abaixo é só uma referência.`),
      PA.node('p', 'pa-decision-why', 'Venda cada uma no stop, no alvo ou em 20 pregões, por volta de ', day(st.next_date), ', o que vier primeiro. Depois, refaça a lista.'),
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
        li('Ibovespa o melhor e acima do CDI: ', 'compre as 10 ações da lista que mais subiram em 12 meses, um décimo do dinheiro em cada.'),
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
    const steps = order === 'combo' ? [
      li('Duas notas para cada ação, de 0 a 100: ', 'a posição dela entre todas as ações da lista em duas coisas, cada uma pesando metade.'),
      li('Chance de bater o alvo antes do stop: ', 'o motor procura situações parecidas no passado (o mesmo jeito de subir, cair e oscilar) e conta em quantas o preço chegou ao alvo antes de cair até o stop.'),
      li(...metodo),
      li(`Entram as ${n} de maior nota. `, st.default_mod === 'inv' ? 'O dinheiro é dividido pelo inverso da oscilação: quem oscila menos recebe mais, para que todas percam o mesmo se baterem o stop.' : 'Pesos iguais.')]
      : order === 'nota' ? [
        li('Nota de compra, de 0 a 100: ', 'a média de três posições entre as ações da lista: o retorno esperado, a chance de bater o alvo antes do stop e o stop mais curto (menor risco), cada uma pesando um terço.'),
        li(`Entram as ${n} de maior nota `, 'entre as ações acima da média de 200 pregões.')]
        : [li('Ordem: ', SCORE_LABEL_PT[order] || order)];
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
    const r = ver.find((x) => x.rule === st.default_rule);
    if (!r) { el.textContent = '—'; return; }
    const n = Number(st.default_n) || 3;
    const ok = r.status === 'aprovado';
    const sv = (f, t) => PA.v(t, SS, f, { mk: st.mk });
    const w = (x, f, t) => PA.v(t, SV, f, { rule: x.rule });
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
        stat(yr(sv('universo_cagr', PA.spct(st.universo_cagr))), 'qualquer ação com o mesmo plano; pior queda ', sv('universo_maxdd', PA.spct(st.universo_maxdd))),
        stat(yr(sv('indice_cagr', PA.spct(st.indice_cagr))), st.index_label, '; pior queda ', sv('indice_maxdd', PA.spct(st.indice_maxdd))),
        stat(yr(sv('caixa_cagr', PA.spct(st.caixa_cagr))), PA.MK.cash)));
      out.push(PA.node('p', 'pa-small', 'Por metade: ', w(r, 'cagr_h1', PA.spct(r.cagr_h1)), ' ao ano em 2016–2020 e ', w(r, 'cagr_h2', PA.spct(r.cagr_h2)),
        ` em 2021–2026 (${PA.MK.cash}: `, sv('caixa_cagr_h1', PA.spct(st.caixa_cagr_h1)), ' e ', sv('caixa_cagr_h2', PA.spct(st.caixa_cagr_h2)),
        '). Oscilação de ', w(r, 'vol', PA.pct(r.vol)), ' ao ano. Retorno por risco (índice de Sharpe, acima do ', PA.MK.cash, '): ', w(r, 'sharpe', PA.num(r.sharpe)),
        ', contra ', sv('universo_sharpe', PA.num(st.universo_sharpe)), ' de qualquer ação e ', sv('indice_sharpe', PA.num(st.indice_sharpe)), ` do ${st.index_label}.`));
    }
    const time = has(r.hit) && has(r.stop) ? 100 - Number(r.hit) - Number(r.stop) : null;
    out.push(PA.node('p', 'pa-small', PA.node('b', null, `No teste ${T} `), '(2016–2026): ', w(r, 'alpha', PA.spct(r.alpha)),
      ' ao ano acima de comprar qualquer ação com o mesmo plano, descontado o risco de mercado (t ', w(r, 't', PA.num(r.t)), '; corte ',
      w(r, 't_needed', PA.num(r.t_needed)), `: ${WORD[r.status] || r.status}). Das compras, `, w(r, 'hit', PA.pct(r.hit)), ' bateram o alvo, ', w(r, 'stop', PA.pct(r.stop)), ' o stop e ',
      PA.pct(time), ' venderam no prazo.'));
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
    PA.node('tbody', null, row('Ações: as 10 de maior momento (Ibovespa, BOVA11)', 'mom_brasil', dec === 'acoes'),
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
    const se = PA.MK.code === 'SE';
    tb.replaceChildren(...rows.map((r) => {
      const h = hist.find((x) => x.ticker === r.ticker);
      const hv = (f, t) => PA.v(t, 'search8_history', f, { ticker: r.ticker });
      const metodo = se ? ['correlação com o mercado ', PA.num(-Number(r.score)), ' (mais baixa que ', v(r, 'pct_metodo', PA.int(r.pct_metodo)), '% das ações)']
        : ['momento ', PA.spct(100 * Number(r.score)), ' (maior que ', v(r, 'pct_metodo', PA.int(r.pct_metodo)), '% das ações)'];
      return PA.node('tr', null,
        PA.node('td', null, chip(r.ticker), PA.node('div', 'pa-small', String(r.stage_label || '').replace('Stage 2 Alta - ', 'Alta, ').replace('Stage ', 'Estágio '))),
        PA.node('td', 'pa-num', PA.node('b', null, v(r, 'weight', PA.pct(r.weight)))),
        PA.node('td', 'pa-num', v(r, 'close', PA.price(r.close))),
        PA.node('td', 'pa-num', v(r, 'stop_price', PA.price(r.stop_price)), PA.node('div', 'pa-small', '−', v(r, 'stop', PA.pct(r.stop)))),
        PA.node('td', 'pa-num', v(r, 'alvo_price', PA.price(r.alvo_price)), PA.node('div', 'pa-small', '+', v(r, 'alvo', PA.pct(r.alvo)))),
        PA.node('td', 'pa-wrap', 'nota ', PA.node('b', null, v(r, 'pct_key', PA.int(r.pct_key))), ' de 100',
          PA.node('div', 'pa-small', 'chance de alvo ', v(r, 'p_alvo', PA.pct(r.p_alvo)), ' (melhor que ', v(r, 'pct_palvo', PA.int(r.pct_palvo)), '% das ações); ', ...metodo)),
        PA.node('td', 'pa-wrap', ...(h ? [PA.node('b', null, hv('mean', PA.spct(h.mean, 2))), ' por compra',
          PA.node('div', 'pa-small', 'ganhou em ', hv('win', PA.pct(h.win)), ' das ', hv('trades', PA.int(h.trades)), ' compras (escolhida em ', hv('share', PA.pct(h.share)),
            ' dos pregões); bateu o alvo em ', hv('hit', PA.pct(h.hit)), ' e o stop em ', hv('stop', PA.pct(h.stop)))] : ['—'])));
    }));
  });

  // Why buy when the stop is more likely than the target.
  dash.draw('pk-why', (el) => {
    if (alloc()) {
      el.replaceChildren(PA.node('p', 'pa-small', 'A estratégia da B3 não usa alvo nem stop: a proteção é trocar as ações pelo S&P 500 ou pelo CDI quando o Ibovespa rende menos que eles em 12 meses. O ranking completo abaixo ainda mostra o plano com alvo e stop das regras de poucas ações.'));
      return;
    }
    const plans = PA.rows('search7_plans');
    const st = (PA.rows(SS) || [])[0];
    if (!plans || !st) { PA.empty(el, 'search7_plans'); return; }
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
      '. As chances e o retorno esperado vêm de situações parecidas no passado (o motor de análogos); o estágio é a regra do GA (✓ estágio de compra). Não é recomendação de investimento.');
  });

  // The folded ranking: every stock in the order and filters chosen.
  dash.draw('pk-table', (tb) => {
    const rows = PA.rows('picks_ranked');
    if (!rows) { tb.replaceChildren(); return; }
    if (!rows.length) {
      const td = PA.node('td', null, 'Nenhuma ação passa nos filtros escolhidos hoje.');
      td.colSpan = 11;
      tb.replaceChildren(PA.node('tr', null, td));
      return;
    }
    const v = (r, f, t) => PA.v(t, 'picks_ranked', f, { ticker: r.ticker });
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', yes(r.top) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td('pa-num', v(r, 'rank', PA.int(r.rank)));
      td(null, chip(r.ticker));
      td('pa-num', v(r, 'nota', PA.int(r.nota)));
      td(null, stageBadge(r));
      td('pa-num', v(r, 'dist200', PA.spct(r.dist200)));
      td('pa-num', v(r, 'score_pct', PA.int(r.score_pct)));
      td('pa-num', v(r, 'p_alvo', PA.pct(r.p_alvo)));
      td('pa-num', v(r, 'p_stop', PA.pct(r.p_stop)));
      td('pa-num', v(r, 'ev', PA.spct(r.ev, 2)));
      td('pa-num', v(r, 'alvo_price', PA.price(r.alvo_price)), PA.node('div', 'pa-small', '+', v(r, 'alvo', PA.pct(r.alvo))));
      td('pa-num', v(r, 'stop_price', PA.price(r.stop_price)), PA.node('div', 'pa-small', '−', v(r, 'stop', PA.pct(r.stop))));
      return tr;
    }));
  });

  // What test 17 found for the order and filters chosen in the folded ranking.
  dash.draw('pk-evidence', (el) => {
    const ver = PA.rows(SV);
    const st = (PA.rows(SS) || [])[0];
    if (!ver || !st) { PA.empty(el, SV); return; }
    const c = PA.pk(st);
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
