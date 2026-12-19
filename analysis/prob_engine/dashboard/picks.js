// The ranking for buying a few stocks (test 16): one row per stock of the
// market picked, each with the test's trade (target and stop from its
// volatility), ordered and filtered by the controls. Without a choice, the
// order the user asked for: the best to buy first, by the highest expected
// return, the highest chance of the target before the stop and the lowest
// risk (the shortest stop), above the 200-session average. Test 16 did not
// test that order; its approved order stays one choice away.
(function () {
  const PA = window.PA;
  const MK = PA.mk;
  const yes = (x) => x === true || x === 'true';
  const own = (rows, mk) => (rows || []).filter((r) => !r || !('mk' in r) || r.mk === mk);

  // The order and filters in use: the reader's, else the default the user asked for.
  PA.pk = () => {
    const p = PA.params();
    const pick = (v, d) => (v === undefined || v === null || v === '' ? d : yes(v));
    return { sort: p.pk_sort || 'melhor', mm200: pick(p.pk_mm200, true), stage: pick(p.pk_stage, false) };
  };

  dash.calc('picks_ranked', {
    inputs: ['picks', 'search6_state'],
    title: 'Ranking para comprar poucas ações',
    description: 'As ações do mercado escolhido com o plano do teste 16, filtradas e ordenadas como nos controles do ranking, com a posição de cada uma. Nota de compra (0 a 100): média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e do stop mais curto, entre as ações que passam nos filtros; é a ordem padrão. Chance + nota: média dos percentis da chance e da nota do método.',
    fn: (picks, search6_state) => {
      const mk = window.PA.MK.code;
      const c = window.PA.pk();
      let rows = own(picks, mk).filter((r) => (!c.mm200 || yes(r.above)) && (!c.stage || yes(r.buy_stage)));
      const pct = (key) => {
        const v = rows.map((r) => Number(r[key]));
        const sorted = [...v].sort((a, b) => a - b);
        return (x) => (sorted.length > 1 ? sorted.filter((y) => y <= x).length / sorted.length : 1);
      };
      const pa = pct('p_alvo');
      const ps = pct('score');
      rows = rows.map((r) => ({ ...r, neg_stop: -Number(r.stop) }));  // a shorter stop, a smaller loss
      const pe = pct('ev');
      const short = pct('neg_stop');
      const nota = (r) => Math.round((100 * (pe(Number(r.ev)) + pa(Number(r.p_alvo)) + short(r.neg_stop))) / 3);
      const key = {
        melhor: nota, palvo: (r) => Number(r.p_alvo), ev: (r) => Number(r.ev), metodo: (r) => Number(r.score),
        combo: (r) => (pa(Number(r.p_alvo)) + ps(Number(r.score))) / 2,
      }[c.sort] || nota;
      rows = rows.map((r) => ({ r, k: key(r), n: nota(r) })).sort((a, b) => b.k - a.k || (a.r.ticker < b.r.ticker ? -1 : 1));
      return rows.map(({ r, n }, i) => ({
        mk, rank: i + 1, nota: n, ticker: r.ticker, close: r.close, stage: r.stage, stage_label: r.stage_label, buy_stage: r.buy_stage,
        above: r.above, dist200: r.dist200, score_pct: r.score_pct, p_alvo: r.p_alvo, p_stop: r.p_stop, ev: r.ev,
        alvo: r.alvo, stop: r.stop, alvo_price: r.alvo_price, stop_price: r.stop_price, date: r.date,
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
      const tr = PA.node('tr', Number(r.rank) <= 3 ? 'pa-top' : null);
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

  // What test 16 found for the order and filters in use, with 3 and with 5 stocks.
  dash.draw('pk-evidence', (el) => {
    const ver = PA.rows('search6_verdict');
    const st = (PA.rows('search6_state') || [])[0];
    if (!ver || !st) { PA.empty(el, 'search6_verdict'); return; }
    const c = PA.pk();
    const filt = c.stage ? 'estagio' : c.mm200 ? 'mm200' : 'todas';
    const w = (r, f, t) => PA.v(t, 'search6_verdict', f, { rule: r.rule });
    const sv = (f, t) => PA.v(t, 'search6_state', f, { market: st.market });
    const word = { aprovado: 'aprovado', promissor: 'promissor, não aprovado', 'não passou': 'não passou' };
    if (c.sort === 'melhor') {  // the order the user asked for: not in test 16
      const e3 = ver.find((r) => r.rule === `ev_${filt}_3`);
      const p3 = ver.find((r) => r.rule === `palvo_${filt}_3`);
      const best = ver.find((r) => yes(r.basis));
      const out = [PA.node('b', null, 'Ordem pedida por você, ainda não testada: '),
        'primeiro as de maior retorno esperado, maior chance de bater o alvo antes do stop e stop mais curto (a nota de compra). '];
      if (e3 && p3) {
        out.push(`No teste 16 (${PA.MK.name}, 2016–2026), com este filtro, as 3 primeiras só pelo retorno esperado renderam `, w(e3, 'alpha', PA.spct(e3.alpha)),
          ' ao ano (t ', w(e3, 't', PA.num(e3.t)), ') e só pela chance ', w(p3, 'alpha', PA.spct(p3.alpha)), ' (t ', w(p3, 't', PA.num(p3.t)),
          ') acima de comprar qualquer ação com o mesmo plano: nenhuma das duas passou. ');
      }
      if (best) {
        out.push('A ordem aprovada foi “', best.label.toLowerCase(), '”, com ', w(best, 'alpha', PA.spct(best.alpha)), ' ao ano (t ', w(best, 't', PA.num(best.t)),
          '): escolha “Chance + nota do método”, sem filtros, para vê-la.');
      }
      el.replaceChildren(...out);
      return;
    }
    const r3 = ver.find((r) => r.rule === `${c.sort}_${filt}_3`);
    const r5 = ver.find((r) => r.rule === `${c.sort}_${filt}_5`);
    const out = [PA.node('b', null, 'No teste 16 '), `(${PA.MK.name}, 2016–2026): `];
    if (r3) {
      out.push('comprar as 3 primeiras desta ordem rendeu ', w(r3, 'alpha', PA.spct(r3.alpha)),
        ' ao ano acima de comprar qualquer ação com o mesmo plano (t ', w(r3, 't', PA.num(r3.t)), '; corte ', w(r3, 't_needed', PA.num(r3.t_needed)),
        `: ${word[r3.status] || r3.status}). Bateram o alvo `, w(r3, 'hit', PA.pct(r3.hit)), ' das compras e o stop ', w(r3, 'stop', PA.pct(r3.stop)),
        ', contra ', sv('hit_yard', PA.pct(st.hit_yard)), ' e ', sv('stop_yard', PA.pct(st.stop_yard)), ' de uma ação qualquer.');
    }
    if (r5) out.push(' Com 5 ações: ', w(r5, 'alpha', PA.spct(r5.alpha)), ' (t ', w(r5, 't', PA.num(r5.t)), `; ${word[r5.status] || r5.status}).`);
    out.push(' ', sv('n_approved', PA.int(st.n_approved)), ' de ', sv('n_rules', PA.int(st.n_rules)), ' regras passaram.');
    el.replaceChildren(...out);
  });

  dash.draw('pk-foot', (el) => {
    const rows = PA.rows('picks_ranked');
    const st = (PA.rows('search6_state') || [])[0];
    if (!rows || !st) { el.textContent = '—'; return; }
    el.replaceChildren('Fechamento de ', PA.date(st.date), '. As chances e o retorno esperado vêm de situações parecidas no passado (o motor de análogos), com o alvo e o stop medidos pela volatilidade de cada ação; o estágio é a regra do GA (✓ estágio de compra). ',
      'Nota de compra: 0 a 100, a média dos percentis do retorno esperado, da chance de bater o alvo antes do stop e do stop mais curto entre as ações da lista. As 3 primeiras em negrito. Não é recomendação de investimento.');
  });
})();

// Test 16 in the tests tab.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const STATUS = { aprovado: ['ok', '✓', 'Aprovado'], promissor: ['warn', '~', 'Promissor'], 'não passou': ['bad', '✗', 'Não passou'] };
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
})();
