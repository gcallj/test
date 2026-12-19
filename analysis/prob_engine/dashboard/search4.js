// The ruling test on both dashboards (14 on the B3, 15 in Sweden: MK.s names
// its datasets): the month's portfolio of the market's method, the real
// record since the first formation, the board of every method, and a method
// explorer. The datasets hold this dashboard's market only.
(function () {
  const PA = window.PA;
  const MK = PA.mk;  // the market shown now
  const yes = (x) => x === true || x === 'true';
  const color = (c) => dash.colors[c] || 'var(--color-fg-muted)';
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));

  const state = () => (PA.rows(MK.s + '_state') || [])[0];
  const verdict = () => PA.rows(MK.s + '_verdict') || [];
  const vrow = (rule) => PA.find(PA.rows(MK.s + '_verdict'), { rule });
  const vv = (r, f, t) => PA.v(t, MK.s + '_verdict', f, { candidate: r.candidate });
  const sv = (s, f, t) => PA.v(t, MK.s + '_state', f, { market: s.market });
  const tab = (period, strategy) => PA.find(PA.rows(MK.s), { period, strategy });
  const tv = (r, f, t) => PA.v(t, MK.s, f, { period: r.period, strategy: r.strategy });
  const yr = (v) => PA.spct(v) + ' ao ano';

  const STATUS = {
    aprovado: ['ok', '✓', 'Aprovado'],
    promissor: ['warn', '~', 'Promissor'],
    'não passou': ['bad', '✗', 'Não passou'],
  };
  const badge = (status) => {
    const [tone, icon, word] = STATUS[status] || STATUS['não passou'];
    const b = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
    b.setAttribute('data-tone', tone);
    return b;
  };
  const openAsset = (t) => { PA.setParams({ ticker: t }); if (PA.openTab) PA.openTab('ativo'); };
  const tickerChip = (t, ...rest) => {
    const c = PA.node('button', 'pa-chip', PA.node('b', null, t), ...rest);
    c.type = 'button';
    c.addEventListener('click', () => openAsset(t));
    return c;
  };
  const evidence = (r) => PA.node('span', null, vv(r, 'alpha', yr(r.alpha)), ` acima do ${MK.cash} e da carteira com todas as ações, ${MK.period}, depois de custos (t `,
    vv(r, 't', PA.num(r.t)), '; corte ', vv(r, 't_needed', PA.num(r.t_needed)), ')');

  // ---------------------------------------------------------- header line: today's decision, as in the card of tab Hoje
  dash.draw('page-lede', (el) => {
    const code = PA.MK.code;
    const rule = (PA.rows('today_rule') || []).filter((r) => r.mk === code);
    const pk = (PA.rows('picks') || []).filter((r) => r.mk === code);
    const s9 = (PA.rows('search9_state') || []).find((r) => r.mk === code);
    if (!rule.length && !s9) { PA.empty(el, 'today_rule'); return; }
    const date = pk.length ? pk.map((r) => r.date).sort().slice(-1)[0] : s9 && s9.date;
    const buys = rule.filter((r) => yes(r.compra)).sort((a, b) => Number(a.pos) - Number(b.pos)).map((r) => r.ticker);
    const list = (xs) => (xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' e ' + xs[xs.length - 1]);
    const head = date ? ['Fechamento de ', PA.date(date), '. '] : [];
    const s9v = (f) => PA.v(PA.spct(s9[f]), 'search9_state', f, { mk: code });
    if (code === 'B3' && s9 && s9.decision !== 'acoes') {
      const where = { cdi: `no ${MK.cash}`, eua: 'no S&P 500 (IVVB11)', ouro: 'no ouro (GOLD11)', brasil: 'no Ibovespa (BOVA11)' }[s9.decision] || s9.decision;
      el.replaceChildren(PA.node('span', null, ...head, PA.node('b', null, `Hoje a regra da B3 fica ${where}`), ': em 12 meses o Ibovespa rendeu ',
        s9v('mom_brasil'), ', o S&P 500 ', s9v('mom_eua'), ' e o ', MK.cash, ' ', s9v('mom_cdi'), '. Nenhuma ação para comprar no próximo pregão.'));
      return;
    }
    el.replaceChildren(PA.node('span', null, ...head, ...(buys.length
      ? [PA.node('b', null, `Hoje a regra compra ${buys.length} ações: ${list(buys)}`), '. O preço da oferta, o stop e a data de saída de cada uma estão no cartão abaixo.']
      : [PA.node('b', null, 'Hoje a regra não compra nenhuma ação.')])));
  });

  // ---------------------------------------------------------- the month's portfolio
  const chosen = () => {
    const info = PA.rows('carteira_info') || [];
    const p = PA.params().carteira;
    return info.find((r) => r.rule === p) || info.find((r) => yes(r.basis)) || info[0];
  };
  dash.draw('cart-head', (el) => {
    const info = PA.rows('carteira_info'); const s = state();
    if (!info || !info.length || !s) { PA.empty(el, 'carteira_info'); return; }
    const c = chosen(); const r = vrow(c.rule);
    const out = [];
    if (info.length > 1) {
      const sel = document.createElement('select');
      sel.className = 'dash-select';
      sel.setAttribute('aria-label', 'Método da carteira');
      info.forEach((x) => {
        const o = new Option(`${x.label} — ${(STATUS[x.status] || STATUS['não passou'])[2].toLowerCase()}${yes(x.basis) ? ' (o do painel)' : ''}`, x.rule);
        sel.append(o);
      });
      sel.value = c.rule;
      sel.addEventListener('change', () => PA.setParams({ carteira: sel.value }));
      out.push(PA.node('label', 'pa-small pa-cart-pick', 'Método ', sel));
    }
    out.push(PA.node('div', 'pa-verdict-head', PA.node('h3', 'pa-h3 pa-cart-name', c.label), badge(c.status)));
    out.push(PA.node('p', 'pa-small', c.detail));
    if (r) out.push(PA.node('p', 'pa-cart-why', evidence(r), '.'));
    const t = tab(MK.period, c.rule); const u = tab(MK.period, 'universo');
    const s7 = (PA.rows('search7_state') || [])[0];
    if (t && t.cagr !== null && t.cagr !== undefined) {
      const cmp = [];
      if (u) cmp.push('todas as ações: ', tv(u, 'cagr', PA.spct(u.cagr)));
      if (s7 && s7.cash_long_cagr !== null && s7.cash_long_cagr !== undefined) {
        cmp.push(cmp.length ? '; ' : '', `${MK.cash}: `, PA.v(PA.spct(s7.cash_long_cagr), 'search7_state', 'cash_long_cagr', { mk: s7.mk }));
      }
      out.push(PA.node('p', 'pa-cart-why', PA.node('b', null, 'Rendeu ', tv(t, 'cagr', PA.spct(t.cagr)), ' ao ano'), ` em ${MK.period}, depois de custos`,
        ...(cmp.length ? [' (', ...cmp, ')'] : []), '. Oscilação de ', tv(t, 'vol', PA.pct(t.vol)), ' ao ano, pior queda ',
        tv(t, 'max_dd', PA.spct(t.max_dd)), ', Sharpe ', tv(t, 'sharpe', PA.num(t.sharpe)), '.'));
    }
    if (c.status !== 'aprovado') {
      out.push(PA.node('p', 'pa-small pa-warn', c.status === 'promissor'
        ? `Promissor: passou a 10% de falsas descobertas, mas não na correção pelos ${MK.nRules} métodos testados. Pode ser sorte.`
        : `Nenhum dos ${MK.nRules} métodos passou no teste ${MK.test} ${MK.na}. Este é o método que o painel já usava (o mesmo corte do GA): é o melhor candidato, não um aprovado.`));
    }
    out.push(PA.node('p', 'pa-small', MK.series, ' ', sv(s, 'index_vs_ma200', PA.spct(s.index_vs_ma200)), ' ',
      Number(s.index_vs_ma200) >= 0 ? 'acima' : 'abaixo', ' da sua média de 200 pregões', c.rule.includes('ma200')
        ? (yes(s.ma200) ? ': este método está investido.' : ': este método está em caixa.') : '.'));
    el.replaceChildren(...out);
  });
  dash.draw('cart-groups', (el) => {
    const rows = PA.rows('carteira'); const c = PA.rows('carteira_info') ? chosen() : null;
    if (!rows || !c) { PA.empty(el, 'carteira'); return; }
    const mine = rows.filter((x) => x.rule === c.rule);
    const w = (x, f, t) => PA.v(t, 'carteira', f, { rule: x.rule, ticker: x.ticker });
    const group = (action, title, note) => {
      const g = mine.filter((x) => x.action === action).sort((a, b) => d3.ascending(a.ticker, b.ticker));
      if (!g.length) return null;
      const equal = g.every((x) => Number(x.weight) === Number(g[0].weight));
      return PA.node('div', 'pa-cart-group', PA.node('div', 'pa-cart-group-head', PA.node('b', null, title), ' ', PA.node('span', 'pa-muted', `${PA.int(g.length)}`,
        action !== 'vender' && equal ? `, ${PA.pct(g[0].weight)} cada` : '', note || '')),
      PA.node('div', 'pa-chips', ...g.map((x) => {
        const chip = tickerChip(x.ticker, action === 'vender' || equal ? '' : w(x, 'weight', PA.pct(x.weight)));
        chip.title = `${x.ticker}: beta ${PA.num(x.beta)}, correlação com o mercado ${PA.num(x.corr)}, momento 12-1 ${PA.spct(x.mom_12_1)}, volatilidade ${PA.pct(x.vol_year)} ao ano, dividendos ${PA.pct(x.dividend_yield)} em 12 meses`;
        return chip;
      })));
    };
    const parts = [group('comprar', 'Comprar', Number(c.k) === 0 ? ' · primeira carteira registrada' : ''), group('manter', 'Manter'), group('vender', 'Vender', ' · saíram desde a carteira anterior')].filter(Boolean);
    if (Number(c.cash_weight) > 0.05) parts.push(PA.node('p', 'pa-small', 'Em caixa: ', PA.v(PA.pct(c.cash_weight), 'carteira_info', 'cash_weight', { rule: c.rule }), '.'));
    el.replaceChildren(...(parts.length ? parts : [PA.node('p', null, 'Todo o dinheiro em caixa nesta carteira.')]));
  });
  dash.draw('cart-foot', (el) => {
    const c = PA.rows('carteira_info') ? chosen() : null;
    if (!c) { el.textContent = '—'; return; }
    const mine = (PA.rows('carteira') || []).filter((x) => x.rule === c.rule && x.action !== 'vender');
    const equal = mine.every((x) => Number(x.weight) === Number(mine[0].weight));
    el.replaceChildren('Formada no fechamento de ', PA.date(c.date), ', só com dados até esse dia; compra no pregão seguinte',
      c.entry ? ` (${PA.date(c.entry)})` : '', equal ? ', em pesos iguais' : ', com os pesos do método', '. Próxima troca por volta de ', PA.date(c.next),
      '. Só entram ações com 3 anos de pregão, como no teste.');
  });

  // ---------------------------------------------------------- the real record
  dash.draw('track-table', (el) => {
    const rec = PA.rows('acompanhamento'); const info = PA.rows('carteira_info');
    if (!rec || !info) { PA.empty(el, 'acompanhamento'); return; }
    const last = (rule) => rec.filter((x) => x.rule === rule).sort((a, b) => a.k - b.k).pop();
    const first = rec.reduce((m, x) => (!m || x.date < m ? x.date : m), null);
    const started = rec.some((x) => x.entry);
    const rows = info.map((i) => ({ i, r: last(i.rule) })).filter((x) => x.r);
    const head = PA.node('p', 'pa-small', started
      ? PA.node('span', null, 'Desde ', PA.date(first), ', com custos; a última carteira de cada método ainda corre.')
      : PA.node('span', null, 'Começou em ', PA.date(first), ': as carteiras entram no pregão seguinte e o primeiro resultado aparece na próxima atualização.'));
    const w = (r, f, t) => PA.v(t, 'acompanhamento', f, { rule: r.rule, k: r.k });
    const tableOf = (list) => {
      const table = PA.node('table', 'pa-table pa-track');
      table.append(PA.node('thead', null, PA.node('tr', null, ...['Método', 'Situação', 'Carteiras', 'Rendeu', 'Todas as ações', 'Diferença'].map((h, j) => {
        const th = PA.node('th', j > 1 ? 'pa-num' : null, h); return th;
      }))));
      const body = PA.node('tbody');
      list.forEach(({ i, r }) => {
        const tr = PA.node('tr');
        const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
        td(null, i.label, yes(i.basis) ? PA.node('span', 'pa-muted', ' · o do painel') : '');
        td(null, badge(i.status));
        td('pa-num', w(r, 'n_portfolios', PA.int(r.n_portfolios)));
        td('pa-num', r.entry ? w(r, 'total', PA.spct(r.total)) : '—');
        td('pa-num', r.entry ? w(r, 'total_yardstick', PA.spct(r.total_yardstick)) : '—');
        td('pa-num', r.entry ? w(r, 'excess_total', PA.spct(r.excess_total)) : '—');
        body.append(tr);
      });
      table.append(body);
      return PA.node('div', 'pa-table-wrap', table);
    };
    const SHOW = 6;  // the dashboard's method and the strongest; the rest folded
    const out = [head, tableOf(rows.slice(0, SHOW))];
    if (rows.length > SHOW) {
      const more = PA.node('details', 'pa-more');
      more.append(PA.node('summary', null, `Os outros ${rows.length - SHOW} métodos acompanhados`), tableOf(rows.slice(SHOW)));
      out.push(more);
    }
    el.replaceChildren(...out);
  });

  // ---------------------------------------------------------- the board of every method
  const toExplorer = (rule) => { PA.setParams({ metodo: rule }); if (PA.openTab) PA.openTab('explorar'); };
  const subText = (r) => MK.subs.map((p, j) => {
    const f = 'alpha_p' + (j + 1);
    return PA.node('span', 'pa-nowrap', p.slice(2, 4) + '–' + p.slice(7) + ' ', vv(r, f, PA.spct(r[f])));
  }).flatMap((x, j) => (j ? [', ', x] : [x]));
  const boardTable = (rows) => {
    const t = PA.node('table', 'pa-table pa-s4');
    t.append(PA.node('thead', null, PA.node('tr', null, PA.node('th', null, 'Método'), PA.node('th', 'pa-num', `Alfa ao ano, ${MK.period}`),
      PA.node('th', 'pa-num', 't (corte)'), PA.node('th', null, 'Cada subperíodo'), PA.node('th', null, 'Resultado'))));
    const body = PA.node('tbody');
    rows.forEach((r) => {
      const tr = PA.node('tr');
      tr.tabIndex = 0;
      tr.addEventListener('click', () => toExplorer(r.rule));
      tr.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') toExplorer(r.rule); });
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.status === 'aprovado' ? PA.node('b', null, r.label) : r.label, PA.node('div', 'pa-small', r.family + (yes(r.new) ? ' · novo' : '') + (yes(r.basis) ? ' · o do painel' : '')));
      td('pa-num', vv(r, 'alpha', PA.spct(r.alpha)));
      const d = PA.num(r.t) === PA.num(r.t_needed) ? 3 : 2;  // a near miss shows the third decimal
      td('pa-num', vv(r, 't', PA.num(r.t, d)), PA.node('span', 'pa-muted', ' (', vv(r, 't_needed', PA.num(r.t_needed, d)), ')'));
      td(null, PA.node('div', 'pa-small', ...subText(r)));
      td(null, badge(r.status), r.reason && r.reason !== 't abaixo do corte' ? PA.node('div', 'pa-small', r.reason) : '');
      body.append(tr);
    });
    t.append(body);
    return PA.node('div', 'pa-table-wrap pa-tall', t);
  };
  dash.draw('placar4', (el) => {
    const v = verdict(); const s = state();
    if (!v.length || !s) { PA.empty(el, MK.s + '_verdict'); return; }
    const by = (st) => v.filter((r) => r.status === st).sort((a, b) => b.t - a.t);
    const ok = by('aprovado'); const pr = by('promissor'); const no = by('não passou');
    const out = [];
    const TOP = 10;  // the strongest approved open, the rest folded
    if (ok.length) {
      out.push(PA.node('h3', 'pa-h3', `Aprovados (${ok.length})`), boardTable(ok.slice(0, TOP)));
      if (ok.length > TOP) {
        const fold = PA.node('details', 'pa-more');
        fold.append(PA.node('summary', null, `Os outros ${ok.length - TOP} aprovados, do maior t para o menor`), boardTable(ok.slice(TOP)));
        out.push(fold);
      }
    } else {
      out.push(PA.node('p', null, PA.node('b', null, `Nenhum método aprovado ${MK.na}.`), ' O mais forte tem t ',
        vv(no[0], 't', PA.num(no[0].t)), ', abaixo do corte de ', vv(no[0], 't_needed', PA.num(no[0].t_needed)), `: com ${MK.nRules} tentativas, ganhos assim aparecem por sorte.`));
      out.push(PA.node('h3', 'pa-h3', 'Os cinco mais fortes'), boardTable(no.slice(0, 5)));
    }
    if (pr.length) out.push(PA.node('h3', 'pa-h3', `Promissores (${pr.length}): passaram a 10% de falsas descobertas, não na correção`), boardTable(pr));
    const more = PA.node('details', 'pa-more');
    const rest = ok.length ? no : no.slice(5);
    more.append(PA.node('summary', null, `${ok.length ? 'Não passaram' : 'Os outros'} (${rest.length}), do maior t para o menor`), boardTable(rest));
    out.push(more);
    el.replaceChildren(...out);
  });

  // ---------------------------------------------------------- explorer
  const picked = () => {
    const v = verdict();
    const p = PA.params().metodo;
    return v.find((r) => r.rule === p) || v.find((r) => yes(r.basis)) || v[0];
  };
  dash.draw('explore-select', (sel) => {
    const v = verdict();
    if (!v.length) { sel.replaceChildren(new Option('—', '')); return; }
    const fams = d3.group([...v].sort((a, b) => b.t - a.t), (r) => r.family);
    const kids = [];
    for (const [fam, rs] of fams) {
      const og = document.createElement('optgroup');
      og.label = fam;
      rs.forEach((r) => og.append(new Option(`${r.label}${r.status === 'aprovado' ? ' ✓' : r.status === 'promissor' ? ' ~' : ''}`, r.rule)));
      kids.push(og);
    }
    sel.replaceChildren(...kids);
    sel.value = picked().rule;
    sel.onchange = () => PA.setParams({ metodo: sel.value });
  });
  dash.draw('explore-head', (el) => {
    const r = verdict().length ? picked() : null;
    if (!r) { PA.empty(el, MK.s + '_verdict'); return; }
    const full = tab(MK.period, r.rule);
    const out = [PA.node('div', 'pa-verdict-head', PA.node('h3', 'pa-h3', r.label), badge(r.status)), PA.node('p', 'pa-small', r.detail)];
    out.push(PA.node('p', null, evidence(r), r.reason ? PA.node('span', null, ': ', r.reason) : '', '.'));
    const facts = [
      stat(vv(r, 'alpha_2x', PA.spct(r.alpha_2x)), 'ao ano com o dobro do custo'),
      stat(vv(r, 'beta', PA.num(r.beta)), 'beta: quanto acompanha todas as ações'),
      stat(vv(r, 'max_dd', PA.pct(r.max_dd)), 'maior queda a partir de um topo'),
      stat(vv(r, 'turnover', PA.pct(r.turnover)), 'da carteira trocado a cada 20 pregões'),
    ];
    if (full) facts.push(stat(tv(full, 'cagr', PA.pct(full.cagr)), 'ao ano, retorno total (todas as ações: ', (() => { const u = tab(MK.period, 'universo'); return u ? tv(u, 'cagr', PA.pct(u.cagr)) : '—'; })(), ')'));
    const has = (f) => r[f] !== undefined && r[f] !== null;
    if (has('t_other')) facts.push(stat(vv(r, 't_other', PA.num(r.t_other)), `t no outro mercado (${MK.code === 'B3' ? 'Suécia' : 'B3'})`));
    if (has('vs_lowcorr') && r.rule !== 'lowcorr') {
      facts.push(stat(vv(r, 'vs_lowcorr', PA.spct(r.vs_lowcorr)), 'ao ano contra a correlação baixa (t ', vv(r, 't_vs_lowcorr', PA.num(r.t_vs_lowcorr)), ')'));
    }
    if (has('liq')) facts.push(stat(vv(r, 'liq', PA.int(r.liq)), 'liquidez das ações que ele compra (percentil; 50 = a típica)'));
    out.push(PA.node('div', 'pa-stats', ...facts));
    if (r.test13) out.push(PA.node('p', 'pa-small', 'No teste 13: ', r.test13, '.'));
    if (r.test14) out.push(PA.node('p', 'pa-small', 'No teste 14: ', r.test14, ' (t ', vv(r, 't14', PA.num(r.t14)), ').'));
    else if (yes(r.new)) out.push(PA.node('p', 'pa-small', `Novo no teste ${MK.test}: ${r.seen || 'escolhido depois do teste 14'}, sabendo que o baixo risco tinha passado.`));
    el.replaceChildren(...out);
  });
  const curveOf = (rule) => (PA.rows(MK.s + '_curves') || []).filter((d) => d.strategy === rule).map((d) => ({ d: new Date(d.date), v: Number(d.value) })).filter((p) => p.v > 0);
  dash.draw('explore-legend', (el) => {
    const r = verdict().length ? picked() : null;
    if (!r) { el.replaceChildren(); return; }
    const sw = (c, dash_) => { const x = PA.node('span', dash_ ? 'pa-sw pa-sw-dash' : 'pa-sw'); if (dash_) x.style.borderColor = 'var(--color-fg-muted)'; else x.style.background = color(c); return x; };
    el.replaceChildren(PA.node('div', 'pa-legend', PA.node('span', null, sw(0), r.label), PA.node('span', null, sw(null, true), 'Todas as ações (régua)')));
  });
  const lineChart = (el, series, opts) => {
    el.replaceChildren();
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280); const h = 230;
    const vals = series.flatMap((s) => s.pts.map((p) => p.v)).filter(Number.isFinite);
    let y; let yt; let fy;
    if (opts.log) {
      const [lo, hi] = d3.extent(vals.filter((v) => v > 0));
      y = d3.scaleLog().domain([Math.min(lo, 1) / 1.08, hi * 1.08]);
      const steps = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500];
      yt = steps.filter((t) => t >= y.domain()[0] && t <= y.domain()[1]);
      fy = (t) => (t >= 10 ? PA.int(t) : PA.num(t, 1).replace(/,0$/, ''));
    } else {
      y = d3.scaleLinear().domain([Math.min(d3.min(vals), 0), 0]).nice();
      yt = y.ticks(4);
      fy = (t) => PA.int(t * 100) + '%';
    }
    const wl = Math.max(...PA.measure(el, yt.map(fy)));
    const m = { t: 8, r: 10, b: 24, l: Math.ceil(wl * 1.1) + 12 };
    const all = series.flatMap((s) => s.pts.map((p) => p.d));
    const x = d3.scaleTime().domain(d3.extent(all)).range([m.l, width - m.r]);
    y.range([h - m.b, m.t]);
    const svg = svgOf(width, h, opts.aria);
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).tickValues(yt).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues(yt).tickFormat(fy));
    svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 110))));
    const line = d3.line().x((p) => x(p.d)).y((p) => y(p.v));
    series.forEach((s) => {
      const path = svg.append('path').attr('d', line(s.pts)).attr('fill', 'none').attr('stroke-width', 2).style('stroke', s.c === null ? 'var(--color-fg-muted)' : color(s.c));
      if (s.c === null) path.attr('stroke-dasharray', '4 3');
    });
    svg.append('rect').attr('x', m.l).attr('width', width - m.l - m.r).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
      .on('mousemove', (ev) => {
        const when = x.invert(d3.pointer(ev)[0]);
        const out = [];
        series.forEach((s) => {
          if (!s.pts.length) return;
          const p = s.pts[Math.min(s.pts.length - 1, d3.bisector((q) => q.d).left(s.pts, when))];
          if (!out.length) out.push(p.d.toISOString().slice(0, 7).split('-').reverse().join('/'));
          out.push(`${s.name}: ${opts.log ? PA.num(p.v) : PA.pct(p.v * 100)}`);
        });
        tip.show(ev, out);
      })
      .on('mouseleave', () => tip.hide());
    el.append(svg.node());
  };
  dash.draw('explore-curve', (el) => {
    const r = verdict().length ? picked() : null;
    if (!r || !PA.rows(MK.s + '_curves')) { PA.empty(el, MK.s + '_curves'); return; }
    lineChart(el, [{ name: 'Todas as ações', c: null, pts: curveOf('universo') }, { name: r.label, c: 0, pts: curveOf(r.rule) }],
      { log: true, aria: `Valor de 1 investido em ${r.label} e em todas as ações, ${MK.na}, depois de custos, escala logarítmica` });
  });
  const drawdown = (pts) => { let top = 0; return pts.map((p) => { top = Math.max(top, p.v); return { d: p.d, v: p.v / top - 1 }; }); };
  dash.draw('explore-dd', (el) => {
    const r = verdict().length ? picked() : null;
    if (!r || !PA.rows(MK.s + '_curves')) { PA.empty(el, MK.s + '_curves'); return; }
    lineChart(el, [{ name: 'Todas as ações', c: null, pts: drawdown(curveOf('universo')) }, { name: r.label, c: 0, pts: drawdown(curveOf(r.rule)) }],
      { log: false, aria: `Queda a partir do topo de ${r.label} e de todas as ações, ${MK.na}` });
  });
  dash.draw('explore-years', (el) => {
    const r = verdict().length ? picked() : null; const ys = PA.rows(MK.s + '_years');
    if (!r || !ys) { PA.empty(el, MK.s + '_years'); return; }
    const rows = ys.filter((y) => y.strategy === r.rule).sort((a, b) => a.year - b.year);
    el.replaceChildren();
    if (!rows.length) return;
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280); const h = 200;
    const vals = rows.map((y) => Number(y.excess));
    const yS = d3.scaleLinear().domain([Math.min(0, d3.min(vals)), Math.max(0, d3.max(vals))]).nice();
    const fy = (t) => (t > 0 ? '+' : '') + t + '%';
    const wl = Math.max(...PA.measure(el, yS.ticks(4).map(fy)));
    const m = { t: 8, r: 6, b: 22, l: Math.ceil(wl) + 10 };
    const x = d3.scaleBand().domain(rows.map((y) => y.year)).range([m.l, width - m.r]).padding(0.2);
    yS.range([h - m.b, m.t]);
    const svg = svgOf(width, h, `Retorno acima de todas as ações, ano a ano, de ${r.label}`);
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(yS).ticks(4).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(yS).ticks(4).tickFormat(fy));
    const every = Math.ceil(rows.length / Math.max(3, Math.floor((width - m.l) / 42)));
    svg.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).tickValues(rows.map((y) => y.year).filter((_, i) => i % every === 0)).tickFormat((d) => String(d)));
    rows.forEach((y) => {
      const v = Number(y.excess);
      svg.append('rect').attr('x', x(y.year)).attr('width', x.bandwidth()).attr('y', yS(Math.max(0, v))).attr('height', Math.abs(yS(v) - yS(0)))
        .style('fill', v >= 0 ? 'var(--color-ok)' : 'var(--color-bad)')
        .on('mousemove', (ev) => tip.show(ev, [`${y.year}: ${PA.spct(v)} contra todas as ações`])).on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });
  dash.draw('explore-table', (el) => {
    const r = verdict().length ? picked() : null; const rows = PA.rows(MK.s);
    if (!r || !rows) { PA.empty(el, MK.s); return; }
    const mine = [MK.period, ...MK.subs].map((p) => tab(p, r.rule)).filter(Boolean);
    el.replaceChildren(...mine.map((x) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, x.period);
      td('pa-num', tv(x, 'alpha_med', PA.spct(x.alpha_med)));
      td('pa-num', tv(x, 'alpha_t', PA.num(x.alpha_t)));
      td('pa-num', tv(x, 'cagr', PA.pct(x.cagr)));
      td('pa-num', tv(x, 'vol', PA.pct(x.vol)));
      td('pa-num', tv(x, 'max_dd', PA.pct(x.max_dd)));
      td('pa-num', tv(x, 'beta', PA.num(x.beta)));
      td('pa-num', tv(x, 'weight', PA.pct(x.weight)));
      td('pa-num', tv(x, 'n_med', PA.num(x.n_med, 1)));
      return tr;
    }));
  });
  dash.draw('explore-now', (el) => {
    const r = verdict().length ? picked() : null; const now = PA.rows(MK.s + '_now');
    if (!r || !now) { PA.empty(el, MK.s + '_now'); return; }
    const mine = now.filter((x) => x.rule === r.rule).sort((a, b) => d3.ascending(a.ticker, b.ticker));
    const s = state();
    if (!mine.length) { el.replaceChildren(PA.node('p', null, 'Hoje este método ficaria todo em caixa.')); return; }
    const total = d3.sum(mine, (x) => Number(x.weight));
    const equal = mine.every((x) => Number(x.weight) === Number(mine[0].weight));
    el.replaceChildren(PA.node('p', 'pa-small', PA.int(mine.length), ' ações se a carteira fosse formada no fechamento de ', s ? PA.date(s.date) : '—',
      equal ? `, ${PA.pct(mine[0].weight)} cada` : '', total < 99.5 ? `; ${PA.pct(100 - total)} em caixa` : '', '.'),
    PA.node('div', 'pa-chips', ...mine.map((x) => tickerChip(x.ticker, equal ? '' : PA.v(PA.pct(x.weight), MK.s + '_now', 'weight', { rule: x.rule, ticker: x.ticker })))));
  });

  // ---------------------------------------------------------- the ruling test in the tests tab
  dash.draw('s4-stats', (el) => {
    const s = state(); const v = verdict();
    if (!s || !v.length) { PA.empty(el, MK.s + '_state'); return; }
    const best = [...v].sort((a, b) => b.t - a.t)[0];
    el.replaceChildren(
      stat(PA.node('span', null, sv(s, 'n_approved', PA.int(s.n_approved)), ' de ', sv(s, 'n_rules', PA.int(s.n_rules))), 'métodos aprovados; ', sv(s, 'n_promising', PA.int(s.n_promising)), ' promissores'),
      stat(vv(best, 't', PA.num(best.t)), 't do mais forte, ', best.label.toLowerCase(), '; o corte para ele era ', vv(best, 't_needed', PA.num(best.t_needed))),
      stat(sv(s, 'pbo', PA.pct(s.pbo)), 'chance de o melhor numa metade do histórico ficar abaixo da mediana na outra (PBO)'),
      stat(PA.node('span', null, sv(s, 'pbo_best_in', PA.spct(s.pbo_best_in)), ' → ', sv(s, 'pbo_best_out', PA.spct(s.pbo_best_out))), 'alfa ao ano do melhor numa metade, e o que ele fez na outra'));
  });
  dash.draw('s5-checks', (el) => {
    const rows = PA.rows(MK.s + '_checks');
    if (!rows || !rows.length) { PA.empty(el, MK.s + '_checks'); return; }
    const cv = (r, f, t) => PA.v(t, MK.s + '_checks', f, { strategy: r.strategy });
    el.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, yes(r.is_check) ? r.label : PA.node('b', null, r.label), PA.node('div', 'pa-small', yes(r.is_check) ? 'vizinho, só checagem' : 'o método do teste'));
      td('pa-num', cv(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', cv(r, 't', PA.num(r.t)));
      td('pa-num', cv(r, 'alpha_2x', PA.spct(r.alpha_2x)));
      td('pa-num', cv(r, 'n_med', PA.int(r.n_med)));
      td('pa-num', cv(r, 'turnover', PA.pct(r.turnover)));
      return tr;
    }));
  });
  dash.draw('s4-table', (el) => {
    const v = verdict();
    if (!v.length) { PA.empty(el, MK.s + '_verdict'); return; }
    el.replaceChildren(...[...v].sort((a, b) => b.t - a.t).map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.label, PA.node('div', 'pa-small', r.family));
      td('pa-num', vv(r, 'alpha', PA.spct(r.alpha)));
      td('pa-num', vv(r, 't', PA.num(r.t)));
      td('pa-num', vv(r, 'p_rw', PA.num(r.p_rw, 3)));
      td('pa-num', vv(r, 'q_bh', PA.num(r.q_bh, 3)));
      td(null, PA.node('div', 'pa-small', ...subText(r)));
      td('pa-num', vv(r, 'alpha_2x', PA.spct(r.alpha_2x)));
      td('pa-num', vv(r, 'p_rw_block3', PA.num(r.p_rw_block3, 3)), ' · ', vv(r, 'p_rw_block12', PA.num(r.p_rw_block12, 3)));
      td(null, badge(r.status));
      return tr;
    }));
  });
})();
