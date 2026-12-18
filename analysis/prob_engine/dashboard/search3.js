// Test 13: twenty-three methods, screened in this dashboard's home market and
// confirmed on markets the search never used. One script for both dashboards:
// the B3 page's datasets hold the B3 and Mexico + Chile, the Swedish page's
// hold Sweden and Norway + Denmark + Finland. Headings stay in each page's HTML.
(function () {
  const PA = window.PA;
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));
  const yes = (x) => x === true || x === 'true';
  const color = (c) => dash.colors[c] || 'var(--color-fg-muted)';
  const yr = (v) => PA.spct(v) + ' ao ano';

  const NAME = { B3: 'B3', 'Suécia': 'Suécia', 'Nórdicos': 'Noruega + Dinamarca + Finlândia', 'América Latina': 'México + Chile' };
  const nm = (mk) => NAME[mk] || mk;
  const full = (mk) => (mk === 'B3' ? '2011–2026' : '2003–2026');
  const subs = (mk) => (mk === 'B3' ? ['2011–2018', '2019–2026'] : ['2003–2010', '2011–2018', '2019–2026']);
  const short = (p) => p.slice(2, 4) + '–' + p.slice(7);

  const state = () => (PA.rows('search3_state') || [])[0];
  const verdict = () => PA.rows('search3_verdict') || [];
  const approved = () => verdict().filter((r) => yes(r.passed));
  const row = (market, period, strategy) => PA.find(PA.rows('search3'), { market, period, strategy });
  const rv = (r, field, text) => PA.v(text, 'search3', field, { market: r.market, period: r.period, strategy: r.strategy });
  const vv = (r, field, text) => PA.v(text, 'search3_verdict', field, { candidate: r.candidate });
  const sv = (s, field, text) => PA.v(text, 'search3_state', field, { market: s.market });
  const nv = (r, field, text) => PA.v(text, 'search3_now', field, { ticker: r.ticker });
  const mark = (ok, word) => {
    const c = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', ok ? '✓' : '✗'), word);
    c.setAttribute('data-tone', ok ? 'ok' : 'bad');
    return c;
  };
  const list = (parts) => parts.flatMap((x, i) => (i === 0 ? [x] : [i === parts.length - 1 ? ' e ' : ', ', x]));

  // ---------------------------------------------------------- one-line result
  dash.draw('s3-lede', (el) => {
    const v = verdict(); const s = state();
    if (!v.length || !s) { PA.empty(el, 'search3_verdict'); return; }
    const ok = approved();
    const surv = v.filter((r) => yes(r.pass_screen)).length;
    el.replaceChildren(ok.length
      ? PA.node('span', null, PA.int(ok.length), ' de ', PA.int(v.length), ' métodos passaram: ', ...list(ok.map((r) => PA.node('b', null, r.label))),
        '. Cada um passou na triagem na ', nm(s.home), ' (', PA.int(surv), ' de ', PA.int(v.length), ' passaram) e foi confirmado em ', nm(s.pool),
        ', mercados que a busca nunca tinha usado, com o corte de Holm para ', PA.int(surv), ' testes.')
      : PA.node('span', null, 'Nenhum dos ', PA.int(v.length), ' métodos passou: ', PA.int(surv), ' passaram na triagem na ', nm(s.home),
        ' e nenhum se confirmou em ', nm(s.pool), '.'));
  });

  // ---------------------------------------------------------- what to hold today
  const SCORE = {
    lowbeta: ['beta', (r) => 'β ' + PA.num(r.beta)],
    lowbeta_mom: ['beta', (r) => 'β ' + PA.num(r.beta)],
  };
  const chip = (r, rule) => {
    const [field, fmt] = SCORE[rule] || ['mom_12_1', (x) => PA.spct(x.mom_12_1)];
    const c = PA.node('span', 'pa-chip', PA.node('b', null, r.ticker), nv(r, field, fmt(r)));
    c.style.cursor = 'default';
    c.title = `${r.ticker}: ${PA.int(r.rank_mom)}º em momento 12-1 (${PA.spct(r.mom_12_1)}), beta ${PA.num(r.beta)}, volatilidade ${PA.pct(r.vol_year)} ao ano, dividendos ${PA.pct(r.dividend_yield)} em 12 meses`;
    return c;
  };
  dash.draw('s3-now', (el) => {
    const s = state(); const now = (PA.rows('search3_now') || []).slice().sort((a, b) => Number(a.rank_mom) - Number(b.rank_mom));
    const ok = approved();
    if (!s || !now.length) { PA.empty(el, 'search3_now'); return; }
    if (!ok.length) { el.replaceChildren(PA.node('p', null, 'Nenhum método passou no teste 13: não há carteira para montar a partir dele.')); return; }
    el.replaceChildren(...ok.map((v) => {
      const home = row(s.home, full(s.home), v.rule); const pool = row(s.pool, full(s.pool), v.rule);
      const box = PA.node('div', 'pa-now');
      box.append(PA.node('h3', 'pa-h3', v.label), PA.node('p', 'pa-small', v.detail));
      box.append(PA.node('p', null, 'Alfa acima do caixa: ', vv(v, 'alpha', yr(v.alpha)), ' na ', nm(s.home), ' (t ', vv(v, 't', PA.num(v.t)), ') e ',
        vv(v, 'alpha_pool', yr(v.alpha_pool)), ' em ', nm(s.pool), ' (t ', vv(v, 't_pool', PA.num(v.t_pool)), '; precisava de ',
        vv(v, 't_needed', PA.num(v.t_needed)), ').',
        home && pool ? PA.node('span', 'pa-muted', ' Beta ', rv(home, 'beta', PA.num(home.beta)), '; queda máxima ', rv(home, 'max_dd', PA.pct(home.max_dd)),
          ' contra ', (() => { const u = row(s.home, full(s.home), 'universo'); return u ? rv(u, 'max_dd', PA.pct(u.max_dd)) : '—'; })(), ' de todas as ações.') : ''));
      if (v.rule === 'rot_mom_ma200') {
        const on = yes(s.ma200);
        box.append(PA.node('p', null, mark(on, on ? 'Investido' : 'Em caixa'), ' ',
          'índice ', sv(s, 'index_vs_ma200', PA.spct(s.index_vs_ma200)), ' ', on ? 'acima' : 'abaixo', ' da média de 200 pregões no fechamento de ', PA.date(s.date), '.'));
        const top = now.filter((r) => Number(r.rank_mom) <= 10);
        const keep = now.filter((r) => Number(r.rank_mom) > 10 && Number(r.rank_mom) <= 20);
        box.append(PA.node('div', 'pa-small', on ? 'Comprar, em pesos iguais:' : 'Se o índice voltar acima da média, as 10 seriam:'),
          PA.node('div', 'pa-chips', ...top.map((r) => chip(r, 'rot_mom'))),
          PA.node('div', 'pa-small', 'Já tem uma destas (11ª a 20ª em momento)? Mantenha. Abaixo da 20ª, venda e troque pela melhor que falta:'),
          PA.node('div', 'pa-chips', ...keep.map((r) => chip(r, 'rot_mom'))));
      } else {
        const held = now.filter((r) => yes(r[v.rule]));
        box.append(PA.node('div', 'pa-small', PA.int(held.length), ' ações hoje, em pesos iguais, revistas a cada 20 pregões:'),
          PA.node('div', 'pa-chips', ...held.map((r) => chip(r, v.rule))));
      }
      return box;
    }), PA.node('p', 'pa-small', 'Ações elegíveis no fechamento de ', PA.date(s.date), ': ', sv(s, 'n', PA.int(s.n)),
      ', com pelo menos 777 pregões de história. Ordem: maior momento 12-1 primeiro.'));
  });

  // ---------------------------------------------------------- headline numbers
  dash.draw('s3-stats', (el) => {
    const v = verdict(); const s = state();
    if (!v.length || !s) { PA.empty(el, 'search3_verdict'); return; }
    const ok = approved().sort((a, b) => Number(b.t_pool) - Number(a.t_pool));
    const strev = PA.find(v, { rule: 'strev' }); const season = PA.find(v, { rule: 'season' });
    const out = [stat(PA.node('span', null, PA.int(ok.length), ' de ', PA.int(v.length)), 'métodos passaram nas duas etapas')];
    if (ok[0]) {
      const b = ok[0];
      out.push(stat(vv(b, 'alpha_pool', yr(b.alpha_pool)), b.label, ' em ', nm(s.pool), ' (t ', vv(b, 't_pool', PA.num(b.t_pool)),
        '), a confirmação mais forte; na ', nm(s.home), ' ', vv(b, 'alpha', PA.spct(b.alpha)), '.'));
    }
    if (strev) out.push(stat(vv(strev, 'alpha', yr(strev.alpha)), 'comprando as que mais caíram no último mês (', vv(strev, 'alpha_pool', PA.spct(strev.alpha_pool)),
      ' em ', nm(s.pool), '): o pior método, quase todo custo de giro.'));
    if (season) out.push(stat(vv(season, 'alpha', yr(season.alpha)), 'na sazonalidade (mesmas semanas dos 3 anos anteriores); ',
      vv(season, 'alpha_pool', PA.spct(season.alpha_pool)), ' em ', nm(s.pool), '.'));
    el.replaceChildren(...out);
  });

  // ---------------------------------------------------------- the 23 candidates
  const subText = (mk, rule) => subs(mk).map((p) => {
    const d = row(mk, p, rule);
    return d ? PA.node('span', 'pa-nowrap', short(p) + ' ', rv(d, 'alpha_med', PA.spct(d.alpha_med))) : null;
  }).filter(Boolean).flatMap((x, i) => (i ? [', ', x] : [x]));
  dash.draw('s3-verdict', (el) => {
    const v = verdict(); const s = state();
    if (!v.length || !s) { PA.empty(el, 'search3_verdict'); return; }
    el.replaceChildren(...v.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => { const x = PA.node('td', cls, ...c); tr.append(x); return x; };
      td(null, yes(r.passed) ? PA.node('b', null, r.label) : r.label, PA.node('div', 'pa-small', r.family + ': ' + r.detail));
      td('pa-num', vv(r, 'alpha', PA.spct(r.alpha)), PA.node('div', 'pa-small', 't ', vv(r, 't', PA.num(r.t))), PA.node('div', 'pa-small', ...subText(s.home, r.rule)));
      td(null, mark(yes(r.pass_screen), yes(r.pass_screen) ? 'passou' : 'não'));
      const pc = td('pa-num', vv(r, 'alpha_pool', PA.spct(r.alpha_pool)), PA.node('div', 'pa-small', 't ', vv(r, 't_pool', PA.num(r.t_pool)),
        yes(r.pass_screen) ? PA.node('span', null, '; precisava de ', vv(r, 't_needed', PA.num(r.t_needed))) : ''),
      PA.node('div', 'pa-small', ...subText(s.pool, r.rule)));
      if (!yes(r.pass_screen)) pc.classList.add('pa-muted');
      const why = [];
      if (!yes(r.pass_screen)) why.push('parou na triagem');
      else {
        if (!yes(r.pass_holm)) why.push('t abaixo do corte');
        if (!yes(r.pass_pool_periods)) why.push('negativo num período');
      }
      td(null, mark(yes(r.passed), yes(r.passed) ? 'Passou' : 'Não passou'), why.length ? PA.node('div', 'pa-small', why.join('; ')) : '');
      return tr;
    }));
  });

  // ---------------------------------------------------------- every rule, both markets
  dash.draw('s3-legend', (el) => {
    const s = state();
    if (!s) { PA.empty(el, 'search3_state'); return; }
    el.replaceChildren(PA.node('div', 'pa-legend', ...[[s.home, 0], [s.pool, 1]].map(([mk, c]) => {
      const sw = PA.node('span', 'pa-sw');
      sw.style.background = color(c);
      return PA.node('span', null, sw, `${nm(mk)} ${full(mk)}`);
    })));
  });
  dash.draw('s3-chart', (el) => {
    const v = verdict(); const s = state(); const rows = PA.rows('search3');
    if (!v.length || !s || !rows) { PA.empty(el, 'search3'); return; }
    el.replaceChildren();
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 300);
    const mk = [[s.home, 0], [s.pool, 1]];
    const lines = v.map((r) => [r.label, r.family]);
    const fit = PA.rowFit(el, width, lines, { rowH: 40, right: 0 });
    const vals = v.flatMap((r) => mk.flatMap(([m]) => {
      const d = row(m, full(m), r.rule);
      return d ? [Number(d.alpha_min), Number(d.alpha_max)] : [];
    })).concat([0]).filter(Number.isFinite);
    const fmt = (t) => (t > 0 ? '+' : '') + t + '%';
    const ticks = Math.max(3, Math.floor((width - fit.l - 14) / 80));
    const x = d3.scaleLinear().domain(d3.extent(vals)).nice();
    const tv = x.ticks(ticks);
    const [wl, wr] = PA.measure(el, [fmt(tv[0]), fmt(tv[tv.length - 1])]);
    const m = { t: 4, r: Math.max(14, Math.ceil(wr / 2) + 2), b: 28, l: Math.max(fit.l, Math.ceil(wl / 2) + 2) };
    const h = m.t + m.b + fit.rowH * v.length;
    x.range([m.l, width - m.r]);
    const svg = svgOf(width, h, `Alfa anual acima do caixa de cada um dos 23 métodos do teste 13, na ${nm(s.home)} e em ${nm(s.pool)}, período inteiro: mediana e faixa das 20 grades de datas`);
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).ticks(ticks).tickSize(-(h - m.t - m.b)).tickFormat(''))
      .call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(ticks).tickFormat(fmt));
    svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-axis)');
    v.forEach((r, i) => {
      const y0 = m.t + fit.rowH * i;
      const g = svg.append('g');
      const bold = yes(r.passed) ? 600 : null;
      if (fit.above) {
        g.append('text').attr('class', 'pa-lbl').attr('x', 0).attr('y', fit.ly(y0, 0)).style('font-weight', bold).text(r.label);
        g.append('text').attr('class', 'pa-lbl').attr('x', 0).attr('y', fit.ly(y0, 1)).style('fill', 'var(--color-fg-muted)').text(r.family);
      } else {
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 12).attr('y', fit.ly(y0, 0)).attr('text-anchor', 'end').style('font-weight', bold).text(r.label);
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 12).attr('y', fit.ly(y0, 1)).attr('text-anchor', 'end').style('fill', 'var(--color-fg-muted)').text(r.family);
      }
      const top = fit.above ? y0 + fit.top + 5 : y0 + fit.rowH / 2 - 5;
      mk.forEach(([market, c], j) => {
        const d = row(market, full(market), r.rule);
        if (!d) return;
        const y = top + j * 10;
        g.append('line').attr('x1', x(d.alpha_min)).attr('x2', x(d.alpha_max)).attr('y1', y).attr('y2', y)
          .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', color(c));
        g.append('circle').attr('cx', x(d.alpha_med)).attr('cy', y).attr('r', 4)
          .style('fill', color(c)).style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5);
      });
      g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', fit.rowH).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const out = [`${r.label} (${r.family})`];
          mk.forEach(([market]) => {
            const d = row(market, full(market), r.rule);
            if (!d) return;
            const ss = subs(market).map((p) => row(market, p, r.rule)).filter(Boolean).map((q) => PA.spct(q.alpha_med)).join(' / ');
            out.push(`${nm(market)}: ${PA.spct(d.alpha_med)} ao ano (${PA.spct(d.alpha_min)} a ${PA.spct(d.alpha_max)}), t ${PA.num(d.alpha_t)}; por período ${ss}`);
          });
          tip.show(ev, out);
        })
        .on('mouseleave', () => tip.hide());
    });
    el.append(svg.node());
  });

  // ---------------------------------------------------------- growth of 1, approved rules against all stocks
  dash.draw('s3-curve-legend', (el) => {
    const ok = approved();
    if (!ok.length) { el.replaceChildren(); return; }
    const sw = (c, cls) => { const x = PA.node('span', cls || 'pa-sw'); if (c !== null) x.style.background = color(c); return x; };
    const base = PA.node('span', 'pa-sw pa-sw-dash');
    base.style.borderColor = 'var(--color-fg-muted)';
    el.replaceChildren(PA.node('div', 'pa-legend', ...ok.map((r, i) => PA.node('span', null, sw(i), r.label)), PA.node('span', null, base, 'Todas as ações (régua)')));
  });
  const curve = (key, which) => dash.draw(key, (el) => {
    const s = state(); const ok = approved(); const all = PA.rows('search3_curves');
    if (!s || !all) { PA.empty(el, 'search3_curves'); return; }
    if (!ok.length) { el.replaceChildren(); return; }
    const market = which === 'home' ? s.home : s.pool;
    const series = [['universo', null], ...ok.map((r, i) => [r.rule, i])].map(([k, c]) => ({
      k, c, pts: all.filter((d) => d.market === market && d.strategy === k).map((d) => ({ d: new Date(d.date), v: Number(d.value) })),
    })).filter((x) => x.pts.length);
    if (!series.length) { PA.empty(el, 'search3_curves'); return; }
    el.replaceChildren();
    const tip = PA.tip(el);
    const width = Math.max(el.clientWidth, 280); const h = 240;
    const vals = series.flatMap((x) => x.pts.map((p) => p.v)).filter((z) => z > 0);
    const [lo, hi] = d3.extent(vals);
    const y = d3.scaleLog().domain([Math.min(lo, 1) / 1.08, hi * 1.08]);
    const steps = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
    let yt = steps.filter((t) => t >= y.domain()[0] && t <= y.domain()[1]);
    if (yt.length > 6) yt = yt.filter((t) => String(t).replace(/0+$/, '').replace('0.', '').match(/^[15]$/) || t === 1);
    const fy = (t) => (t >= 10 ? PA.int(t) : PA.num(t, 1).replace(/,0$/, ''));
    const wl = Math.max(...PA.measure(el, yt.map(fy)));
    const m = { t: 8, r: 10, b: 24, l: Math.ceil(wl * 1.1) + 12 };
    const x = d3.scaleTime().domain(d3.extent(series[0].pts, (p) => p.d)).range([m.l, width - m.r]);
    y.range([h - m.b, m.t]);
    const svg = svgOf(width, h, `Valor de 1 investido no início, depois de custos, em ${nm(market)}: métodos aprovados e todas as ações`);
    svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).tickValues(yt).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues(yt).tickFormat(fy));
    svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 110))));
    const line = d3.line().x((p) => x(p.d)).y((p) => y(p.v));
    series.forEach((sr) => {
      const path = svg.append('path').attr('d', line(sr.pts)).attr('fill', 'none').attr('stroke-width', 2)
        .style('stroke', sr.c === null ? 'var(--color-fg-muted)' : color(sr.c));
      if (sr.c === null) path.attr('stroke-dasharray', '4 3');
    });
    svg.append('rect').attr('x', m.l).attr('width', width - m.l - m.r).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
      .on('mousemove', (ev) => {
        const [px] = d3.pointer(ev);
        const when = x.invert(px);
        const out = [];
        series.forEach((sr) => {
          const i = Math.min(sr.pts.length - 1, d3.bisector((p) => p.d).left(sr.pts, when));
          const p = sr.pts[i];
          if (!out.length) out.push(p.d.toISOString().slice(0, 7).split('-').reverse().join('/'));
          const label = sr.k === 'universo' ? 'Todas as ações' : (PA.find(ok, { rule: sr.k }) || {}).label;
          out.push(`${label}: ${PA.num(p.v)}`);
        });
        tip.show(ev, out);
      })
      .on('mouseleave', () => tip.hide());
    el.append(svg.node());
  });
  curve('s3-curve-home', 'home');
  curve('s3-curve-pool', 'pool');

  // ---------------------------------------------------------- full table
  dash.draw('s3-table', (el) => {
    const rows = PA.rows('search3'); const s = state(); const v = verdict();
    if (!rows || !s) { PA.empty(el, 'search3'); return; }
    const order = ['universo', ...v.map((r) => r.rule)];
    const mks = [s.home, s.pool];
    const per = (r) => (r.period === full(r.market) ? '0' : r.period);
    const sorted = rows.slice().sort((a, b) => mks.indexOf(a.market) - mks.indexOf(b.market) || order.indexOf(a.strategy) - order.indexOf(b.strategy) || per(a).localeCompare(per(b)));
    el.replaceChildren(...sorted.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      const base = r.strategy === 'universo';
      td(null, r.label);
      td(null, nm(r.market));
      td(null, r.period);
      td('pa-num', base ? '—' : rv(r, 'alpha_med', PA.spct(r.alpha_med)));
      td('pa-num', base ? '—' : rv(r, 'alpha_t', PA.num(r.alpha_t)));
      td('pa-num', rv(r, 'beta', PA.num(r.beta)));
      td('pa-num', rv(r, 'cagr', PA.pct(r.cagr)));
      td('pa-num', rv(r, 'vol', PA.pct(r.vol)));
      td('pa-num', rv(r, 'sharpe', PA.num(r.sharpe)));
      td('pa-num', rv(r, 'max_dd', PA.pct(r.max_dd)));
      td('pa-num', rv(r, 'turnover', PA.pct(r.turnover)));
      td('pa-num', rv(r, 'invested', PA.pct(r.invested)));
      td('pa-num', rv(r, 'n_med', PA.num(r.n_med, 1)));
      return tr;
    }));
  });
})();
