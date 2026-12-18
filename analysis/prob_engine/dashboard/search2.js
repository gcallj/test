// Test 12: the second pre-registered batch. Low beta with momentum (B3 and
// Sweden) and 12-1 momentum in the US and Europe, measured as alpha above the
// local cash rate. Every rule appears, candidates and checks alike.
(function () {
  const PA = window.PA;
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const yes = (x) => x === true || x === 'true';
  const yr = (v) => PA.spct(v) + ' ao ano';
  // a fourth series color, if the dashboard's palette has one
  const color = (c) => dash.colors[c] || 'var(--color-fg-muted)';

  // market, full period, color index (B3 and Sweden keep the colors of test 10)
  const MARKETS = [['B3', '2011–2026', 0], ['Suécia', '2003–2026', 1], ['EUA', '2003–2026', 2], ['Europa', '2003–2026', 3]];
  const FULL = Object.fromEntries(MARKETS.map(([m, p]) => [m, p]));
  const SUBS = { B3: ['2011–2018', '2019–2026'], 'Suécia': ['2003–2010', '2011–2018', '2019–2026'], EUA: ['2003–2010', '2011–2018', '2019–2026'], Europa: ['2003–2010', '2011–2018', '2019–2026'] };
  const MK_NAME = { B3: 'B3', 'Suécia': 'Suécia', EUA: 'EUA (S&P 100)', Europa: 'Europa (DAX + CAC)' };
  const CASH_NAME = { B3: 'CDI', 'Suécia': 'taxa do Riksbank', EUA: 'T-bill de 3 meses', Europa: 'depósito do BCE' };

  const row = (market, period, strategy) => PA.find(PA.rows('search2'), { market, period, strategy });
  const rv = (r, field, text) => PA.v(text, 'search2', field, { market: r.market, period: r.period, strategy: r.strategy });
  const ver = (candidate) => PA.find(PA.rows('search2_verdict'), { candidate });
  const vv = (r, field, text) => PA.v(text, 'search2_verdict', field, { candidate: r.candidate });

  // rows of the chart: the two candidate rules first, then the checks
  const RULES = [
    ['lowbeta_mom', 'Beta baixo + momento', 'candidato na B3 e na Suécia'],
    ['mom', 'Momento 12-1', 'candidato nos EUA e na Europa'],
    ['lowbeta', 'Beta baixo', 'checagem: o do teste 10'],
    ['lowbeta_and_mom', 'Beta e momento juntos', 'checagem: outro corte'],
    ['mom_bot', 'Terço de menor momento', 'checagem: o grupo EVITAR'],
    ['ma200', 'Índice acima da MM200', 'checagem: senão caixa'],
    ['halloween', 'Novembro a abril', 'checagem: senão caixa'],
  ];

  dash.draw('search2-stats', (el) => {
    const v = PA.rows('search2_verdict');
    const se = ver('lowbeta_mom_se');
    const us = ver('mom_us'); const eu = ver('mom_eu');
    const lbB3 = row('B3', FULL.B3, 'lowbeta');
    if (!v || !v.length || !se || !us || !eu || !lbB3) { PA.empty(el, 'search2_verdict'); return; }
    const n = v.filter((r) => yes(r.passed)).length;
    el.replaceChildren(
      stat(PA.node('span', null, PA.int(n), ' de ', PA.int(v.length)), 'candidatos passaram no critério fixado antes'),
      stat(vv(se, 'alpha', yr(se.alpha)), 'de alfa acima do caixa do beta baixo + momento na Suécia, 2003–2026 (t = ',
        vv(se, 't', PA.num(se.t)), '; precisava de ', vv(se, 't_needed', PA.num(se.t_needed)), '), positivo nos três períodos. Na B3 deu ',
        vv(se, 'alpha_rep', PA.spct(se.alpha_rep)), ': não se repetiu.'),
      stat(PA.node('span', null, vv(us, 'alpha', PA.spct(us.alpha)), ' e ', vv(eu, 'alpha', PA.spct(eu.alpha))),
        'de alfa ao ano do terço de maior momento nos EUA (t = ', vv(us, 't', PA.num(us.t)), ') e na Europa (t = ', vv(eu, 't', PA.num(eu.t)),
        '), 2003–2026: longe do corte.'),
      stat(PA.node('span', null, rv(lbB3, 'alpha_raw', PA.spct(lbB3.alpha_raw)), ' → ', rv(lbB3, 'alpha_med', PA.spct(lbB3.alpha_med))),
        'de alfa do beta baixo na B3 com o caixa a zero e acima do CDI (t ', rv(lbB3, 'alpha_raw_t', PA.num(lbB3.alpha_raw_t)), ' → ',
        rv(lbB3, 'alpha_t', PA.num(lbB3.alpha_t)), '): o ganho do teste 10 na B3 era quase todo juros.'),
    );
  });

  // ---------------------------------------------------------- the four candidates
  const subText = (r) => (SUBS[r.market] || []).map((p) => {
    const d = row(r.market, p, r.rule);
    return d ? PA.node('span', 'pa-nowrap', p.slice(2, 4) + '–' + p.slice(7) + ' ', rv(d, 'alpha_med', PA.spct(d.alpha_med))) : null;
  }).filter(Boolean).flatMap((x, i) => (i ? [', ', x] : [x]));
  const mark = (ok, word) => {
    const c = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', ok ? '✓' : '✗'), word);
    c.setAttribute('data-tone', ok ? 'ok' : 'bad');
    return c;
  };
  dash.draw('search2-verdict', (el) => {
    const v = PA.rows('search2_verdict');
    if (!v || !v.length) { PA.empty(el, 'search2_verdict'); return; }
    el.replaceChildren(...v.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => { const x = PA.node('td', cls, ...c); tr.append(x); return x; };
      td(null, PA.node('b', null, r.label));
      td(null, MK_NAME[r.market] || r.market, PA.node('div', 'pa-small', r.period));
      td('pa-num', vv(r, 'alpha', PA.spct(r.alpha)), PA.node('div', 'pa-small', 't ', vv(r, 't', PA.num(r.t)), '; precisava de ', vv(r, 't_needed', PA.num(r.t_needed))));
      td(null, mark(yes(r.pass_periods), yes(r.pass_periods) ? 'todos positivos' : 'algum negativo'), PA.node('div', 'pa-small', ...subText(r)));
      const rep = mark(yes(r.pass_rep), r.replication + ' ');
      rep.append(vv(r, 'alpha_rep', PA.spct(r.alpha_rep)));
      td(null, rep, PA.node('div', 'pa-small', 't ', vv(r, 't_rep', PA.num(r.t_rep))));
      const why = [];
      if (!yes(r.pass_holm)) why.push('t abaixo do corte');
      if (!yes(r.pass_periods)) why.push('negativo num período');
      if (!yes(r.pass_rep)) why.push('não se repetiu');
      td(null, mark(yes(r.passed), yes(r.passed) ? 'Passou' : 'Não passou'), why.length ? PA.node('div', 'pa-small', why.join('; ')) : '');
      return tr;
    }));
  });

  // ---------------------------------------------------------- every rule in every market
  dash.draw('search2-legend', (el) => {
    el.replaceChildren(PA.node('div', 'pa-legend', ...MARKETS.map(([mk, p, c]) => {
      const sw = PA.node('span', 'pa-sw');
      sw.style.background = color(c);
      return PA.node('span', null, sw, `${MK_NAME[mk]} ${p}`);
    })));
  });
  dash.draw('search2-chart', (el) => {
    const rows = PA.rows('search2');
    if (!rows || !rows.length) { PA.empty(el, 'search2'); return; }
    el.replaceChildren();
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 300);
    const lines = RULES.map(([, l1, l2]) => [l1, l2]);
    const fit = PA.rowFit(el, width, lines, { rowH: 68, right: 0 });
    const vals = RULES.flatMap(([k]) => MARKETS.flatMap(([mk, p]) => {
      const d = row(mk, p, k);
      return d ? [Number(d.alpha_min), Number(d.alpha_max)] : [];
    })).concat([0]).filter(Number.isFinite);
    const fmt = (t) => (t > 0 ? '+' : '') + t + '%';
    const ticks = Math.max(3, Math.floor((width - fit.l - 14) / 80));
    const x = d3.scaleLinear().domain(d3.extent(vals)).nice();
    // the end tick labels are centered on their ticks: leave half of each one inside the chart
    const tv = x.ticks(ticks);
    const [wl, wr] = PA.measure(el, [fmt(tv[0]), fmt(tv[tv.length - 1])]);
    const m = { t: 4, r: Math.max(14, Math.ceil(wr / 2) + 2), b: 28, l: Math.max(fit.l, Math.ceil(wl / 2) + 2) };
    const h = m.t + m.b + fit.rowH * RULES.length;
    x.range([m.l, width - m.r]);
    const svg = svgOf(width, h, 'Alfa anual acima do caixa de cada regra do teste 12, na B3, na Suécia, nos EUA e na Europa, período inteiro: mediana e faixa das 20 grades de datas');
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(ticks).tickSize(-(h - m.t - m.b)).tickFormat(''))
      .call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(ticks).tickFormat(fmt));
    svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-axis)');
    RULES.forEach(([k, l1, l2], i) => {
      const y0 = m.t + fit.rowH * i;
      const g = svg.append('g');
      const cand = i < 2;
      if (fit.above) {
        g.append('text').attr('class', 'pa-lbl').attr('x', 0).attr('y', fit.ly(y0, 0)).style('font-weight', cand ? 600 : null).text(l1);
        g.append('text').attr('class', 'pa-lbl').attr('x', 0).attr('y', fit.ly(y0, 1)).style('fill', 'var(--color-fg-muted)').text(l2);
      } else {
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 12).attr('y', fit.ly(y0, 0)).attr('text-anchor', 'end').style('font-weight', cand ? 600 : null).text(l1);
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 12).attr('y', fit.ly(y0, 1)).attr('text-anchor', 'end').style('fill', 'var(--color-fg-muted)').text(l2);
      }
      const top = fit.above ? y0 + fit.top + 4 : y0 + 13;
      const step = ((fit.above ? fit.rowH - fit.top : fit.rowH) - 26) / (MARKETS.length - 1);
      MARKETS.forEach(([mk, p, c], j) => {
        const d = row(mk, p, k);
        if (!d) return;
        const y = top + j * step;
        g.append('line').attr('x1', x(d.alpha_min)).attr('x2', x(d.alpha_max)).attr('y1', y).attr('y2', y)
          .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', color(c));
        g.append('circle').attr('cx', x(d.alpha_med)).attr('cy', y).attr('r', 4)
          .style('fill', color(c)).style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5);
      });
      g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', fit.rowH).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const out = [`${l1} (${l2})`];
          MARKETS.forEach(([mk, p]) => {
            const d = row(mk, p, k);
            if (!d) return;
            const subs = (SUBS[mk] || []).map((sp) => row(mk, sp, k)).filter(Boolean).map((s) => PA.spct(s.alpha_med)).join(' / ');
            out.push(`${mk}: ${PA.spct(d.alpha_med)} ao ano (${PA.spct(d.alpha_min)} a ${PA.spct(d.alpha_max)}), t ${PA.num(d.alpha_t)}; por período ${subs}`);
          });
          tip.show(ev, out);
        })
        .on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });

  // ---------------------------------------------------------- how much of low beta was cash
  dash.draw('search2-cash', (el) => {
    const rows = MARKETS.map(([mk, p]) => row(mk, p, 'lowbeta')).filter(Boolean);
    if (!rows.length) { PA.empty(el, 'search2'); return; }
    el.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, MK_NAME[r.market] || r.market, PA.node('div', 'pa-small', r.period));
      td(null, CASH_NAME[r.market] || '—');
      td('pa-num', rv(r, 'cash', PA.pct(r.cash)));
      td('pa-num', rv(r, 'beta', PA.num(r.beta)));
      td('pa-num', rv(r, 'alpha_raw', PA.spct(r.alpha_raw)), PA.node('span', 'pa-muted', ' (t ', rv(r, 'alpha_raw_t', PA.num(r.alpha_raw_t)), ')'));
      td('pa-num', rv(r, 'alpha_med', PA.spct(r.alpha_med)), PA.node('span', 'pa-muted', ' (t ', rv(r, 'alpha_t', PA.num(r.alpha_t)), ')'));
      return tr;
    }));
  });

  // ---------------------------------------------------------- table
  dash.draw('search2-table', (el) => {
    const rows = PA.rows('search2');
    if (!rows || !rows.length) { PA.empty(el, 'search2'); return; }
    const order = ['universo', ...RULES.map(([k]) => k)];
    const mk = MARKETS.map(([m]) => m);
    const sorted = rows.slice().sort((a, b) => mk.indexOf(a.market) - mk.indexOf(b.market) || order.indexOf(a.strategy) - order.indexOf(b.strategy)
      || (a.period === FULL[a.market] ? -1 : b.period === FULL[b.market] ? 1 : String(a.period).localeCompare(String(b.period))));
    el.replaceChildren(...sorted.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      const base = r.strategy === 'universo';
      td(null, r.label);
      td(null, r.market);
      td(null, r.period);
      td('pa-num', base ? '—' : rv(r, 'alpha_med', PA.spct(r.alpha_med)));
      td('pa-num', base ? '—' : rv(r, 'alpha_t', PA.num(r.alpha_t)));
      td('pa-num', base ? '—' : rv(r, 'alpha_raw', PA.spct(r.alpha_raw)));
      td('pa-num', rv(r, 'cagr', PA.pct(r.cagr)));
      td('pa-num', rv(r, 'vol', PA.pct(r.vol)));
      td('pa-num', rv(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', rv(r, 'max_dd', PA.pct(r.max_dd)));
      td('pa-num', rv(r, 'beta', PA.num(r.beta)));
      td('pa-num', rv(r, 'cash', PA.pct(r.cash)));
      td('pa-num', rv(r, 'invested', PA.pct(r.invested)));
      td('pa-num', rv(r, 'n_med', PA.num(r.n_med, 1)));
      return tr;
    }));
  });
})();
