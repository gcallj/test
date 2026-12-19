// The ranking for buying a few stocks (tests 16 and 17): one row per stock of
// the market picked, each with the tested trade (target and stop from its
// volatility), ordered and filtered by the controls. Without a choice, the
// order test 17 fixed with the user before its run (search7_state): the
// approved rule with the highest t, else the buying score among the stocks
// above their 200-session average.
(function () {
  const PA = window.PA;
  const MK = PA.mk;
  const yes = (x) => x === true || x === 'true';
  const own = (rows, mk) => (rows || []).filter((r) => !r || !('mk' in r) || r.mk === mk);
  const has = (x) => x !== null && x !== undefined && x !== '' && Number.isFinite(Number(x));
  const lc = (s) => String(s || '').charAt(0).toLowerCase() + String(s || '').slice(1);
  // The page calls the buying score "melhor"; the tests call it "nota".
  const RULE_KEY = (s) => (s === 'melhor' ? 'nota' : s);
  const SORT_KEY = (s) => (s === 'nota' ? 'melhor' : s);

  // The order and filters in use: the reader's, else the market's default.
  PA.pk = (state) => {
    const p = PA.params();
    const st = state || (PA.rows('search7_state') || [])[0] || {};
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

  dash.calc('picks_ranked', {
    inputs: ['picks', 'search7_state'],
    title: 'Ranking para comprar poucas ações',
    description: 'As ações do mercado escolhido com o plano testado, filtradas e ordenadas como nos controles do ranking (sem escolha, pela regra fixada no teste 17), com a posição de cada uma. Nota de compra (0 a 100): média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e da menor volatilidade (o stop mais curto), entre as ações que passam nos filtros. As outras ordens são as regras dos testes 16 e 17.',
    fn: (picks, search7_state) => {
      const mk = window.PA.MK.code;
      const c = window.PA.pk(own(search7_state, mk)[0]);
      const rk = RULE_KEY(c.sort);
      let rows = own(picks, mk).filter((r) => (!c.mm200 || yes(r.above)) && (!c.stage || yes(r.buy_stage)));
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
      rows = rows.map((r) => ({ r, k: key(r), n: Math.round(100 * nota(r)) }))
        .sort((a, b) => b.k - a.k || (a.r.ticker < b.r.ticker ? -1 : 1));
      return rows.map(({ r, n }, i) => ({
        mk, rank: i + 1, top: i < c.n, nota: n, ticker: r.ticker, close: r.close, stage: r.stage, stage_label: r.stage_label,
        buy_stage: r.buy_stage, above: r.above, dist200: r.dist200, score_pct: r.score_pct, p_alvo: r.p_alvo, p_stop: r.p_stop,
        ev: r.ev, alvo: r.alvo, stop: r.stop, alvo_price: r.alvo_price, stop_price: r.stop_price, date: r.date,
      }));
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
  const v = (r, f, t) => PA.v(t, 'picks_ranked', f, { ticker: r.ticker });
  const openAsset = (t) => { PA.setParams({ ticker: t }); if (PA.openTab) PA.openTab('ativo'); };

  dash.draw('pk-table', (tb) => {
    const rows = PA.rows('picks_ranked');
    if (!rows) { tb.replaceChildren(); return; }
    if (!rows.length) {
      const td = PA.node('td', null, 'Nenhuma ação passa nos filtros escolhidos hoje.');
      td.colSpan = 11;
      tb.replaceChildren(PA.node('tr', null, td));
      return;
    }
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', yes(r.top) ? 'pa-top' : null);
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td('pa-num', v(r, 'rank', PA.int(r.rank)));
      const b = PA.node('button', 'pa-chip', PA.node('b', null, r.ticker));
      b.type = 'button';
      b.addEventListener('click', () => openAsset(r.ticker));
      td(null, b);
      td('pa-num', v(r, 'nota', PA.int(r.nota)));
      const [tone, icon] = STAGE_TONE(r);
      const st = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), String(r.stage_label || '—').replace('Stage 2 Alta - ', 'Alta, ').replace('Stage ', 'Estágio '));
      st.setAttribute('data-tone', tone);
      td(null, st);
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

  const WORD = { aprovado: 'aprovada', promissor: 'promissora, não aprovada', 'não passou': 'não passou' };

  // What test 17 found for the order and filters in use, and the market's verdict.
  dash.draw('pk-evidence', (el) => {
    const ver = PA.rows('search7_verdict');
    const st = (PA.rows('search7_state') || [])[0];
    if (!ver || !st) { PA.empty(el, 'search7_verdict'); return; }
    const c = PA.pk(st);
    const filt = c.stage ? 'estagio' : c.mm200 ? 'mm200' : 'todas';
    const rk = RULE_KEY(c.sort);
    const w = (r, f, t) => PA.v(t, 'search7_verdict', f, { rule: r.rule });
    const sv = (f, t) => PA.v(t, 'search7_state', f, { mk: st.mk });
    const r3 = ver.find((r) => r.rule === `${rk}_${filt}_3`);
    const r5 = ver.find((r) => r.rule === `${rk}_${filt}_5`);
    const main = (c.n === 5 ? r5 || r3 : r3 || r5);
    const other = main === r3 ? r5 : r3;
    const out = [PA.node('b', null, 'No teste 17 '), `(${PA.MK.name}, 2016–2026): `];
    if (main) {
      out.push(`as ${main.n} primeiras desta ordem renderam `, w(main, 'alpha', PA.spct(main.alpha)),
        ' ao ano acima de comprar qualquer ação com o mesmo plano (t ', w(main, 't', PA.num(main.t)), '; corte ',
        w(main, 't_needed', PA.num(main.t_needed)), `: ${WORD[main.status] || main.status}). Bateram o alvo `,
        w(main, 'hit', PA.pct(main.hit)), ' das compras e o stop ', w(main, 'stop', PA.pct(main.stop)), '.');
      if (other) out.push(` Com ${other.n}: `, w(other, 'alpha', PA.spct(other.alpha)), ' (t ', w(other, 't', PA.num(other.t)), `; ${WORD[other.status] || other.status}).`);
    } else {
      out.push('esta ordem com este filtro não foi testada.');
    }
    const basis = ver.find((r) => yes(r.basis));
    if (basis) {
      out.push(' Aprovada neste mercado: ', PA.node('b', null, lc(basis.label)), ', a ordem padrão.');
    } else {
      out.push(' Nenhuma das ', sv('n_rules', PA.int(st.n_rules)), ' regras passou neste mercado; a de maior t foi ', lc(st.best_label),
        ' (', sv('best_alpha', PA.spct(st.best_alpha)), ' ao ano, t ', sv('best_t', PA.num(st.best_t)), '). Sem aprovada, a ordem padrão é a nota de compra acima da média de 200, como combinado antes do teste.');
    }
    el.replaceChildren(...out);
  });

  // The target and the stop in use, and what test 17 found about them.
  dash.draw('pk-plan', (el) => {
    const plans = PA.rows('search7_plans');
    const st = (PA.rows('search7_state') || [])[0];
    if (!plans || !st) { PA.empty(el, 'search7_plans'); return; }
    const cur = plans.find((r) => r.plan === st.plan) || plans.find((r) => yes(r.current));
    if (!cur) { el.textContent = '—'; return; }
    const w = (r, f, t) => PA.v(t, 'search7_plans', f, { plan: r.plan });
    const sv = (f, t) => PA.v(t, 'search7_state', f, { mk: st.mk });
    const out = [PA.node('b', null, 'Alvo e stop: '), lc(cur.label.replace(' (o atual)', '')), '. '];
    if (Number(st.n_plans_approved) > 0) {
      out.push('No teste 17 foi o melhor dos ', sv('n_plans', PA.int(st.n_plans)), ' planos testados contra o anterior. ');
    } else {
      out.push('No teste 17, nenhum dos ', sv('n_plans', PA.int(st.n_plans)), ' outros planos foi melhor (corte de t ', sv('plan_bar', PA.num(st.plan_bar)),
        '); stops mais curtos e alvos mais perto foram piores. ');
    }
    if (has(cur.hit)) {
      out.push('Com ele, o alvo foi atingido em ', w(cur, 'hit', PA.pct(cur.hit)), ' das compras e o stop em ', w(cur, 'stop', PA.pct(cur.stop)),
        '; as outras venderam ao fim dos 20 pregões. Por puro acaso seriam ', w(cur, 'rw_hit', PA.pct(cur.rw_hit)), ' e ', w(cur, 'rw_stop', PA.pct(cur.rw_stop)), '.');
    }
    el.replaceChildren(...out);
  });

  dash.draw('pk-foot', (el) => {
    const rows = PA.rows('picks_ranked');
    const st = (PA.rows('search7_state') || [])[0];
    if (!rows || !st) { el.textContent = '—'; return; }
    const sv = (f, t) => PA.v(t, 'search7_state', f, { mk: st.mk });
    const idx = PA.MK.code === 'B3' ? 'Ibovespa' : 'OMXS30';
    el.replaceChildren('Fechamento de ', PA.date(st.date), '. As chances e o retorno esperado vêm de situações parecidas no passado (o motor de análogos), com o alvo e o stop medidos pela volatilidade de cada ação; o estágio é a regra do GA (✓ estágio de compra). ',
      'Nota de compra: 0 a 100, a média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e do stop mais curto entre as ações da lista. ',
      `${idx} contra a sua média de 200: `, sv('index_dist200', PA.spct(st.index_dist200)), '. ',
      `As ${PA.int(st.default_n)} primeiras em negrito. Não é recomendação de investimento.`);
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
