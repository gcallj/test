// Test 10: the pre-registered search for a rule that works on the Swedish
// market, its robustness checks and today's low-beta third in Stockholm.
(function () {
  const PA = window.PA;
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const legend = (items) => PA.node('div', 'pa-legend', ...items.map(([color, text, kind]) => {
    const sw = PA.node('span', 'pa-sw' + (kind ? ' pa-sw-' + kind : ''));
    sw.style.background = kind === 'line' ? 'transparent' : color;
    if (kind === 'line') sw.style.borderTopColor = color;
    return PA.node('span', null, sw, text);
  }));
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const SE = 'Suécia'; const B3 = 'B3'; const OMX = 'Suécia (OMXS30)';
  const SE_FULL = '2003–2026'; const B3_FULL = '2011–2026';
  const row = (market, period, strategy) => PA.find(PA.rows('se_search'), { market, period, strategy });
  const rv = (r, field, text) => PA.v(text, 'se_search', field, { market: r.market, period: r.period, strategy: r.strategy });
  const ver = (strategy) => PA.find(PA.rows('se_search_verdict'), { strategy });
  const vv = (strategy, field, text) => PA.v(text, 'se_search_verdict', field, { strategy });
  const yr = (v) => PA.spct(v) + ' ao ano';
  const passed = () => (PA.rows('se_search_verdict') || []).filter((r) => r.passed === true || r.passed === 'true');

  dash.draw('search-lede', (el) => {
    const v = PA.rows('se_search_verdict');
    if (!v || !v.length) { el.textContent = '—'; return; }
    el.replaceChildren('Testar dezenas de regras e ficar com a melhor acha sorte. Por isso a lista (', PA.int(v.length),
      ' regras conhecidas da literatura, só com preços), a medida e a nota de corte foram fixadas e gravadas no repositório antes da primeira rodada, e todas aparecem abaixo. ',
      'Medida: alfa contra a carteira de todas as ações, isto é, o retorno que sobra depois de descontar o quanto a carteira sobe e cai com o mercado. ',
      'Para passar, a regra precisava de: t acima do limite da correção de Holm para ', PA.int(v.length), ' testes; alfa positivo em 2003–2010, 2011–2018 e 2019–2026 na Suécia; e alfa positivo na B3. ',
      'Mesma régua dos outros testes: troca a cada 20 pregões, 0,55% de custo por ida e volta, 20 grades de datas.');
  });

  dash.draw('search-stats', (el) => {
    const v = PA.rows('se_search_verdict');
    const lb = ver('lowbeta');
    const s = row(SE, SE_FULL, 'lowbeta'); const u = row(SE, SE_FULL, 'universo');
    if (!v || !lb || !s || !u) { PA.empty(el, 'se_search'); return; }
    const n = passed().length;
    const b = row(B3, B3_FULL, 'lowbeta');
    const out = [
      stat(PA.node('span', null, PA.int(n), ' de ', PA.int(v.length)), 'regras passaram no critério fixado antes: ',
        passed().map((r) => r.label.toLowerCase()).join(', ') || 'nenhuma'),
      stat(vv('lowbeta', 'alpha_se', yr(lb.alpha_se)), 'de alfa do terço de menor beta na Suécia, 2003–2026 (t = ',
        vv('lowbeta', 't_se', PA.num(lb.t_se)), '; precisava de ', vv('lowbeta', 't_needed', PA.num(lb.t_needed)), ')'),
      stat(PA.node('span', null, rv(s, 'cagr', PA.pct(s.cagr)), ' × ', rv(u, 'cagr', PA.pct(u.cagr))),
        'retorno ao ano, beta baixo × todas as ações: quase o mesmo, com volatilidade de ', rv(s, 'vol', PA.pct(s.vol)), ' contra ', rv(u, 'vol', PA.pct(u.vol))),
      stat(PA.node('span', null, rv(s, 'max_dd', PA.pct(s.max_dd)), ' × ', rv(u, 'max_dd', PA.pct(u.max_dd))),
        'queda máxima na Suécia; índice de Sharpe ', rv(s, 'sharpe', PA.num(s.sharpe)), ' contra ', rv(u, 'sharpe', PA.num(u.sharpe))),
    ];
    if (b) out.push(stat(rv(b, 'alpha_med', yr(b.alpha_med)), 'de alfa do mesmo terço na B3, 2011–2026 (t = ', rv(b, 'alpha_t', PA.num(b.alpha_t)), '): repetiu em outro mercado'));
    el.replaceChildren(...out);
  });

  // ---------------------------------------------------------- every rule, every period
  // the three Swedish periods share Sweden's hue, lighter = older; the B3 keeps its own
  const SERIES = [
    [SE, '2003–2010', 1, 'Suécia 2003–2010', 0.4],
    [SE, '2011–2018', 1, 'Suécia 2011–2018', 0.7],
    [SE, '2019–2026', 1, 'Suécia 2019–2026', 1],
    [B3, B3_FULL, 0, 'B3 2011–2026', 1],
  ];
  const tint = (c, o) => (o >= 1 ? dash.colors[c] : `color-mix(in srgb, ${dash.colors[c]} ${Math.round(o * 100)}%, var(--color-panel))`);
  const SHORT = {
    ma200: ['Índice acima da MM200', 'senão caixa'],
    halloween: ['Novembro a abril', 'senão caixa'],
    high52: ['Perto da máxima', 'de 52 semanas'],
    trend: ['Ação acima da', 'média de 200 pregões'],
    resmom: ['Momento residual', '12-1'],
  };
  dash.draw('search-legend', (el) => {
    el.replaceChildren(legend(SERIES.map(([, , c, l, o]) => [tint(c, o), l])));
  });
  dash.draw('search-chart', (el) => {
    const v = (PA.rows('se_search_verdict') || []).slice().sort((a, b) => Number(b.alpha_se) - Number(a.alpha_se));
    if (!v.length) { PA.empty(el, 'se_search_verdict'); return; }
    el.replaceChildren();
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 300);
    const narrow = width < 560;
    // narrow screens: the rule's name sits on its own line above the dots
    const rowH = narrow ? 64 : 56;
    const top = narrow ? 22 : 10;
    const m = narrow ? { t: 4, r: 12, b: 28, l: 10 } : { t: 6, r: 112, b: 28, l: Math.min(190, width * 0.36) };
    const h = m.t + m.b + rowH * v.length;
    const vals = v.flatMap((r) => SERIES.flatMap(([mk, p]) => {
      const x = row(mk, p, r.strategy);
      return x ? [Number(x.alpha_min), Number(x.alpha_max)] : [];
    })).concat([0]).filter(Number.isFinite);
    const x = d3.scaleLinear().domain(d3.extent(vals)).nice().range([m.l, width - m.r - (narrow ? 0 : 8)]);
    const svg = svgOf(width, h, 'Alfa anual de cada regra contra a carteira de todas as ações, por período na Suécia e na B3: mediana e faixa das 20 grades de datas');
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - m.l - m.r) / 80))).tickSize(-(h - m.t - m.b)).tickFormat(''))
      .call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - m.l - m.r) / 80))).tickFormat((t) => (t > 0 ? '+' : '') + t + '%'));
    svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-axis)');
    v.forEach((r, i) => {
      const y0 = m.t + rowH * i;
      const g = svg.append('g');
      const ok = r.passed === true || r.passed === 'true';
      const [l1, l2] = SHORT[r.strategy] || [r.label, ''];
      if (narrow) {
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l).attr('y', y0 + 13).style('font-weight', ok ? 600 : null)
          .text(l2 ? `${l1} ${l2}` : l1);
        g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r).attr('y', y0 + 13).attr('text-anchor', 'end')
          .style('fill', ok ? 'var(--color-ok)' : 'var(--color-fg-muted)').style('font-weight', ok ? 600 : null)
          .text(`t ${PA.num(r.t_se)} ${ok ? '✓' : '✗'}`);
      } else {
        const lines = [l1, l2, `t = ${PA.num(r.t_se)} na Suécia`].filter(Boolean);
        lines.forEach((txt, k) => g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 10)
          .attr('y', y0 + rowH / 2 + 4 + (k - (lines.length - 1) / 2) * 13).attr('text-anchor', 'end')
          .style('font-weight', ok && k === 0 ? 600 : null).style('fill', k === lines.length - 1 ? 'var(--color-fg-muted)' : null).text(txt));
      }
      SERIES.forEach(([mk, p, c, , o], j) => {
        const d = row(mk, p, r.strategy);
        if (!d) return;
        const y = y0 + top + j * ((rowH - top - 10) / 3);
        g.append('line').attr('x1', x(d.alpha_min)).attr('x2', x(d.alpha_max)).attr('y1', y).attr('y2', y)
          .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', dash.colors[c]).style('stroke-opacity', o);
        g.append('circle').attr('cx', x(d.alpha_med)).attr('cy', y).attr('r', 4.5)
          .style('fill', tint(c, o)).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
      });
      if (!narrow) {
        g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', y0 + rowH / 2 + 4)
          .style('fill', ok ? 'var(--color-ok)' : 'var(--color-fg-muted)').style('font-weight', ok ? 600 : null)
          .text(ok ? '✓ passou' : '✗ não passou');
      }
      g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', rowH).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const lines = [r.label, r.detail];
          SERIES.forEach(([mk, p, , l]) => {
            const d = row(mk, p, r.strategy);
            if (d) lines.push(`${l}: alfa ${PA.spct(d.alpha_med)} ao ano (de ${PA.spct(d.alpha_min)} a ${PA.spct(d.alpha_max)}), t ${PA.num(d.alpha_t)}`);
          });
          lines.push(`Suécia 2003–2026: t ${PA.num(r.t_se)}, precisava de ${PA.num(r.t_needed)}`);
          const why = [];
          if (!(r.pass_holm === true || r.pass_holm === 'true')) why.push('t abaixo do limite');
          if (!(r.pass_periods === true || r.pass_periods === 'true')) why.push('negativo em algum período sueco');
          if (!(r.pass_b3 === true || r.pass_b3 === 'true')) why.push('negativo na B3');
          lines.push(ok ? 'Passou nos três critérios' : 'Não passou: ' + why.join('; '));
          tip.show(ev, lines);
        })
        .on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });

  dash.draw('search-why', (el) => {
    const v = PA.rows('se_search_verdict');
    if (!v || !v.length) { el.textContent = '—'; return; }
    const items = v.map((r) => {
      const why = [];
      if (!(r.pass_holm === true || r.pass_holm === 'true')) why.push(`t ${PA.num(r.t_se)} abaixo de ${PA.num(r.t_needed)}`);
      if (!(r.pass_periods === true || r.pass_periods === 'true')) {
        const neg = [['2003–2010', r.alpha_p1], ['2011–2018', r.alpha_p2], ['2019–2026', r.alpha_p3]].filter(([, a]) => Number(a) <= 0).map(([p, a]) => `${p} ${PA.spct(a)}`);
        why.push('negativo em ' + neg.join(', '));
      }
      if (!(r.pass_b3 === true || r.pass_b3 === 'true')) why.push(`B3 ${PA.spct(r.alpha_b3)}`);
      const ok = r.passed === true || r.passed === 'true';
      return PA.node('li', null, PA.node('b', null, r.label + ': '), ok ? 'passou nos três critérios.' : why.join('; ') + '.');
    });
    el.replaceChildren(...items);
  });

  // ---------------------------------------------------------- growth of 1
  const curveChart = (market, from) => (el) => {
    const rows = (PA.rows('se_search_curve') || []).filter((r) => r.market === market);
    if (!rows.length) { PA.empty(el, 'se_search_curve'); return; }
    el.replaceChildren();
    const tip = PA.tip(el);
    const parse = (s) => new Date(s + 'T00:00:00Z');
    const by = d3.group(rows, (r) => r.strategy);
    const keys = [['universo', 'var(--cds-chart-axis)', 'todas as ações'], ['lowbeta', dash.colors[market === SE ? 1 : 0], 'beta baixo']];
    const width = Math.max(el.clientWidth, 280);
    const h = Math.round(Math.max(200, Math.min(260, width * 0.5)));
    const m = { t: 10, r: 132, b: 24, l: 40 };
    const all = rows.map((r) => Number(r.value)).filter((d) => d > 0);
    const x = d3.scaleUtc().domain(d3.extent(rows, (r) => parse(r.date))).range([m.l, width - m.r]);
    const [ylo, yhi] = d3.extent(all);
    const y = d3.scaleLog().domain([ylo * 0.9, yhi * 1.1]).range([h - m.b, m.t]);
    const svg = svgOf(width, h, `Crescimento de 1 investido em ${from}, ${market}: carteira de beta baixo e carteira de todas as ações, depois de custos, mediana das 20 grades`);
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).tickValues([0.5, 1, 2, 3, 5, 10, 20, 30, 50, 100].filter((v) => v >= y.domain()[0] && v <= y.domain()[1])).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
    const [lo, hi] = y.domain();
    const tv = [0.5, 1, 2, 3, 5, 10, 20, 30, 50, 100].filter((v) => v >= lo && v <= hi);
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues(tv).tickFormat((v) => PA.num(v, 1).replace(/,0$/, '') + 'x'));
    svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 110))).tickFormat(d3.utcFormat('%Y')));
    const line = d3.line().x((r) => x(parse(r.date))).y((r) => y(Number(r.value)));
    const ends = [];
    keys.forEach(([k, c, l]) => {
      const s = by.get(k);
      if (!s) return;
      svg.append('path').datum(s).attr('d', line).style('fill', 'none').style('stroke', c).attr('stroke-width', 2);
      const last = s[s.length - 1];
      ends.push({ y: y(Number(last.value)), text: `${l} ${Number(last.value) >= 10 ? PA.int(last.value) : PA.num(last.value, 1)}x` });
    });
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i += 1) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
    ends.forEach((e) => svg.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', e.y + 4).text(e.text));
    const hair = svg.append('line').attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-axis)').style('display', 'none');
    const uni = by.get('universo') || [];
    const low = new Map((by.get('lowbeta') || []).map((r) => [r.date, r]));
    const bis = d3.bisector((r) => parse(r.date)).center;
    svg.append('rect').attr('x', m.l).attr('width', width - m.l - m.r).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
      .on('mousemove', (ev) => {
        const [mx] = d3.pointer(ev);
        const r = uni[bis(uni, x.invert(mx))];
        if (!r) return;
        hair.attr('x1', x(parse(r.date))).attr('x2', x(parse(r.date))).style('display', null);
        const lb = low.get(r.date);
        tip.show(ev, [PA.date(r.date), `beta baixo: ${lb ? PA.num(lb.value, 2) + 'x' : '—'}`, `todas as ações: ${PA.num(r.value, 2)}x`]);
      })
      .on('mouseleave', () => { hair.style('display', 'none'); tip.hide(); });
    el.append(svg.node());
  };
  dash.draw('search-curve-se', curveChart(SE, '2003'));
  dash.draw('search-curve-b3', curveChart(B3, '2011'));

  // ---------------------------------------------------------- year by year
  dash.draw('search-years', (el) => {
    const rows = (PA.rows('se_search_years') || []).filter((r) => r.strategy === 'lowbeta');
    if (!rows.length) { PA.empty(el, 'se_search_years'); return; }
    const years = [...new Set(rows.map((r) => r.year))].sort((a, b) => a - b);
    const mk = [[SE, 1], [B3, 0]];
    el.replaceChildren(legend(mk.map(([k, c]) => [dash.colors[c], k === SE ? 'Suécia' : 'B3'])));
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280);
    const h = Math.round(Math.max(220, Math.min(280, width * 0.4)));
    const m = { t: 10, r: 8, b: 26, l: 48 };
    const x = d3.scaleBand().domain(years).range([m.l, width - m.r]).paddingInner(0.25).paddingOuter(0.1);
    const inner = d3.scaleBand().domain(mk.map(([k]) => k)).range([0, x.bandwidth()]).paddingInner(0.12);
    const get = (k, yv) => rows.find((r) => r.market === k && r.year === yv);
    const ext = d3.extent(rows.map((r) => Number(r.excess)).concat([0]));
    const y = d3.scaleLinear().domain(ext).nice().range([h - m.b, m.t]);
    const svg = svgOf(width, h, 'Retorno da carteira de beta baixo menos o da carteira de todas as ações, ano a ano, na Suécia e na B3');
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
    const every = width < 520 ? 4 : width < 900 ? 2 : 1;
    svg.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).tickValues(years.filter((yv, i) => i % every === 0)).tickFormat(String).tickSize(0))
      .call((g) => g.select('.domain').remove());
    svg.append('line').attr('x1', m.l).attr('x2', width - m.r).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-axis)');
    years.forEach((yv) => {
      mk.forEach(([k, c]) => {
        const r = get(k, yv);
        if (!r || !Number.isFinite(Number(r.excess))) return;
        const v = Number(r.excess);
        svg.append('rect').attr('x', x(yv) + inner(k)).attr('width', inner.bandwidth())
          .attr('y', Math.min(y(v), y(0))).attr('height', Math.max(1, Math.abs(y(v) - y(0)))).attr('rx', 2).style('fill', dash.colors[c]);
      });
      svg.append('rect').attr('x', x(yv) - x.step() * x.paddingInner() / 2).attr('width', x.step()).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const s = get(SE, yv); const b = get(B3, yv);
          tip.show(ev, [String(yv), `Suécia: ${s ? PA.spct(s.excess) : '—'}`, `B3: ${b ? PA.spct(b.excess) : '—'}`, 'beta baixo menos todas as ações, mediana das 20 grades']);
        })
        .on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });

  // ---------------------------------------------------------- robustness
  const CHECKS = [
    ['lowbeta', 'Como testado', '252 pregões, terço'],
    ['lowbeta_126', 'Beta em 126 pregões', ''],
    ['lowbeta_504', 'Beta em 504 pregões', ''],
    ['lowbeta_q20', 'Quinto de menor beta', ''],
    ['lowbeta_q50', 'Metade de menor beta', ''],
    ['lowbeta_lowvol', 'Beta e volatilidade', 'os dois no terço baixo'],
  ];
  dash.draw('search-checks', (el) => {
    const ck = PA.rows('se_search_checks');
    if (!ck || !ck.length) { PA.empty(el, 'se_search_checks'); return; }
    const get = (mk, s) => PA.find(ck, { market: mk, period: mk === SE ? SE_FULL : B3_FULL, strategy: s });
    const omx = row(OMX, '2013–2026', 'lowbeta');
    const rowsDef = CHECKS.map(([s, l1, l2]) => ({ l1, l2, pts: [[SE, get(SE, s), 1], [B3, get(B3, s), 0]] }));
    if (omx) rowsDef.push({ l1: 'Índice OMXS30 real', l2: '2013–2026', pts: [[SE, omx, 1]] });
    el.replaceChildren(legend([[dash.colors[1], 'Suécia 2003–2026'], [dash.colors[0], 'B3 2011–2026']]));
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280);
    const wR = Math.max(0, ...PA.measure(el, rowsDef.flatMap((r) => r.pts.filter(([, d]) => d).map(([, d]) => PA.spct(d.alpha_med)))));
    const fit = PA.rowFit(el, width, rowsDef.map((r) => [r.l1, r.l2]), { rowH: 40, right: wR + 12 });
    const rowH = fit.rowH;
    const labelW = Math.max(fit.l, 24);
    const m = { t: 6, r: Math.max(30, Math.ceil(wR) + 12), b: 28, l: labelW };
    const h = m.t + m.b + rowH * rowsDef.length;
    const lx = fit.above ? 0 : m.l - 8;
    const la = fit.above ? 'start' : 'end';
    const vals = rowsDef.flatMap((r) => r.pts.flatMap(([, d]) => (d ? [Number(d.alpha_min), Number(d.alpha_max)] : []))).concat([0]).filter(Number.isFinite);
    const x = d3.scaleLinear().domain(d3.extent(vals)).nice().range([m.l, width - m.r]);
    const svg = svgOf(width, h, 'Alfa anual da carteira de beta baixo com outras janelas e cortes, na Suécia e na B3, e com o índice OMXS30 real');
    svg.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - labelW) / 80))).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
    svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-axis)');
    rowsDef.forEach((r, i) => {
      const y0 = m.t + rowH * i;
      const cy = fit.cy(y0);
      const g = svg.append('g');
      g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 0)).attr('text-anchor', la).text(r.l1);
      if (r.l2) g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 1)).attr('text-anchor', la).style('fill', 'var(--color-fg-muted)').text(r.l2);
      r.pts.forEach(([mk, d, c], j) => {
        if (!d) return;
        const y = r.pts.length === 1 ? cy : cy + (j ? 7 : -7);
        g.append('line').attr('x1', x(d.alpha_min)).attr('x2', x(d.alpha_max)).attr('y1', y).attr('y2', y)
          .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', dash.colors[c]);
        g.append('circle').attr('cx', x(d.alpha_med)).attr('cy', y).attr('r', 4.5)
          .style('fill', dash.colors[c]).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
        g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', y + 4).text(PA.spct(d.alpha_med));
      });
      g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', rowH).style('fill', 'transparent')
        .on('mousemove', (ev) => tip.show(ev, [r.l1 + (r.l2 ? ` (${r.l2})` : ''), ...r.pts.filter(([, d]) => d).map(([mk, d]) =>
          `${mk === SE && d.market === OMX ? 'Suécia com OMXS30' : mk}: alfa ${PA.spct(d.alpha_med)} ao ano (de ${PA.spct(d.alpha_min)} a ${PA.spct(d.alpha_max)}), t ${PA.num(d.alpha_t)}, retorno ${PA.pct(d.cagr)} ao ano, volatilidade ${PA.pct(d.vol)}`)]))
        .on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });

  // ---------------------------------------------------------- today's low-beta third in Stockholm
  dash.draw('search-now-title', (el) => {
    const rows = (PA.rows('se_lowbeta_now') || []).filter((r) => r.low_beta === true || r.low_beta === 'true');
    if (!rows.length) { el.textContent = 'Terço de menor beta na Suécia hoje'; return; }
    el.replaceChildren('Terço de menor beta na Suécia em ', PA.date(rows[0].date), ' (', PA.int(rows.length), ' ações)');
  });
  dash.draw('search-now', (el) => {
    const all = PA.rows('se_lowbeta_now') || [];
    const rows = all.filter((r) => r.low_beta === true || r.low_beta === 'true').sort((a, b) => Number(a.beta) - Number(b.beta));
    if (!rows.length) { PA.empty(el, 'se_lowbeta_now'); return; }
    el.replaceChildren(...rows.map((r) => {
      const c = PA.node('span', 'pa-chip', PA.node('b', null, r.ticker), PA.v('β ' + PA.num(r.beta), 'se_lowbeta_now', 'beta', { ticker: r.ticker }));
      c.style.cursor = 'default';
      c.title = `${r.ticker}: beta ${PA.num(r.beta)} ao índice, volatilidade ${PA.pct(r.vol_year)} ao ano`;
      return c;
    }));
  });

  // ---------------------------------------------------------- table
  dash.draw('search-table', (el) => {
    const rows = PA.rows('se_search');
    if (!rows || !rows.length) { PA.empty(el, 'se_search'); return; }
    const order = ['universo', ...(PA.rows('se_search_verdict') || []).slice().sort((a, b) => Number(b.alpha_se) - Number(a.alpha_se)).map((r) => r.strategy)];
    const mkOrder = [SE, B3, OMX];
    const sorted = rows.slice().sort((a, b) => mkOrder.indexOf(a.market) - mkOrder.indexOf(b.market) || order.indexOf(a.strategy) - order.indexOf(b.strategy) || String(a.period).localeCompare(String(b.period)));
    el.replaceChildren(...sorted.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.label);
      td(null, r.market);
      td(null, r.period);
      td('pa-num', r.strategy === 'universo' ? '—' : rv(r, 'alpha_med', PA.spct(r.alpha_med)));
      td('pa-num', r.strategy === 'universo' ? '—' : rv(r, 'alpha_t', PA.num(r.alpha_t)));
      td('pa-num', rv(r, 'vs_med', PA.spct(r.vs_med)));
      td('pa-num', rv(r, 'cagr', PA.pct(r.cagr)));
      td('pa-num', rv(r, 'vol', PA.pct(r.vol)));
      td('pa-num', rv(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', rv(r, 'max_dd', PA.pct(r.max_dd)));
      td('pa-num', rv(r, 'beta', PA.num(r.beta)));
      td('pa-num', rv(r, 'invested', PA.pct(r.invested)));
      return tr;
    }));
  });
})();
