// "What the tests showed" drawings.
(function () {
  const PA = window.PA;
  const EST = [
    ['base', 'Frequência histórica do ativo'],
    ['base_vol', 'Frequência ajustada pela volatilidade de hoje'],
    ['knn_tk', 'Situações parecidas, só o ativo'],
    ['knn_pool', 'Situações parecidas, toda a classe'],
    ['blend', 'Média das duas situações parecidas'],
  ];

  dash.draw('skill-table', (el) => {
    const p = PA.params();
    const rows = PA.rows('validation_overview');
    if (!rows) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('validation_overview') === 'error' ? 'Falha ao carregar.' : '—')); return; }
    const t = PA.node('table', 'pa-table');
    t.append(PA.node('thead', null, PA.node('tr', null, PA.node('th', null, 'Método'), PA.node('th', 'pa-num', 'Subir X%'), PA.node('th', 'pa-num', 'Cair X%'), PA.node('th', 'pa-num', 'Fechar acima'))));
    const body = PA.node('tbody');
    EST.forEach(([e, label]) => {
      const cells = ['up', 'down', 'close'].map((d) => {
        const r = PA.find(rows, { cls: p.vcls, dir: d, estimator: e });
        return PA.node('td', 'pa-num', r ? PA.v(PA.spct(r.bss, 2), 'validation_overview', 'bss', { cls: p.vcls, dir: d, estimator: e }) : '—');
      });
      const chosen = PA.find(rows, { cls: p.vcls, dir: 'up', estimator: e });
      const name = PA.node('td', 'pa-wrap', label);
      if (chosen && chosen.chosen === true) name.append(' ', PA.node('span', 'pa-tag', 'usado no painel'));
      const tr = PA.node('tr', chosen && chosen.chosen === true ? 'pa-sel' : null, name, ...cells);
      tr.style.cursor = 'default';
      body.append(tr);
    });
    t.append(body);
    el.replaceChildren(t);
  });

  dash.draw('rel-chart', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const rows = (PA.rows('reliability') || []).filter((r) => r.cls === p.vcls && r.target === p.rt).sort((a, b) => a.bin - b.bin);
      if (!rows.length) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('reliability') === 'error' ? 'Falha ao carregar.' : 'Sem previsões suficientes nesta classe para este gráfico.')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 260);
      const size = Math.min(width, 360);
      const m = { t: 10, r: 22, b: 40, l: 48 };
      const x = d3.scaleLinear().domain([0, 100]).range([m.l, size - m.r]);
      const y = d3.scaleLinear().domain([0, 100]).range([size - m.b, m.t]);
      const svg = d3.create('svg').attr('viewBox', `0 0 ${size} ${size}`).attr('height', size).style('max-width', size + 'px')
        .attr('role', 'img').attr('aria-label', 'Probabilidade prevista contra frequência observada');
      svg.append('g').attr('transform', `translate(0,${size - m.b})`).call(d3.axisBottom(x).ticks(5).tickFormat((v) => v + '%'));
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => v + '%'));
      svg.append('text').attr('class', 'pa-lbl').attr('x', (m.l + size - m.r) / 2).attr('y', size - 6).attr('text-anchor', 'middle').text('previsto');
      svg.append('text').attr('class', 'pa-lbl').attr('transform', `translate(12,${(size - m.b + m.t) / 2}) rotate(-90)`).attr('text-anchor', 'middle').text('aconteceu');
      svg.append('line').attr('x1', x(0)).attr('y1', y(0)).attr('x2', x(100)).attr('y2', y(100)).style('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '3 3');
      const c = dash.colors[0];
      svg.append('path').datum(rows).attr('d', d3.line().x((r) => x(r.p_mean)).y((r) => y(r.freq))).style('fill', 'none').style('stroke', c).attr('stroke-width', 2);
      svg.append('g').selectAll('circle').data(rows).join('circle').attr('cx', (r) => x(r.p_mean)).attr('cy', (r) => y(r.freq)).attr('r', 5)
        .style('fill', c).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
      svg.append('g').selectAll('circle').data(rows).join('circle').attr('cx', (r) => x(r.p_mean)).attr('cy', (r) => y(r.freq)).attr('r', 14)
        .style('fill', 'transparent')
        .on('mousemove', (ev, r) => tip.show(ev, [`Previsto: ${PA.pct(r.p_mean)}`, `Aconteceu: ${PA.pct(r.freq)}`, `${PA.int(r.n)} previsões`]))
        .on('mouseleave', () => tip.hide());
      el.append(svg.node());
    },
  });

  dash.draw('stage-chart', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const rows = (PA.rows('stages') || []).filter((r) => r.cls === p.vcls);
      if (!rows.length) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('stages') === 'error' ? 'Falha ao carregar.' : 'Teste de estágio feito só para ações e FIIs.')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const f = `exc${p.sh}_diff`;
      const tf = `exc${p.sh}_t`;
      const data = rows.map((r) => {
        const v = Number(r[f]);
        const t = Number(r[tf]);
        const se = t ? Math.abs(v / t) : 0;
        return { r, v, t, lo: v - 1.96 * se, hi: v + 1.96 * se };
      });
      const width = Math.max(el.clientWidth, 280);
      const labs = data.map((d) => [d.r.stage.replace('Stage 2 Alta - ', 'Stage 2 '), 'GA: ' + d.r.action]);
      const wR = Math.max(0, ...PA.measure(el, data.map((d) => PA.pp(d.v).replace(' p.p.', ''))));
      const fit = PA.rowFit(el, width, labs, { rowH: 34, right: wR + 12 });
      const rowH = fit.rowH;
      const labelW = Math.max(fit.l, 30);
      const m = { t: 6, r: Math.max(36, Math.ceil(wR) + 12), b: 28, l: labelW };
      const h = m.t + m.b + rowH * data.length;
      const lx = fit.above ? 0 : m.l - 8;
      const la = fit.above ? 'start' : 'end';
      const ext = d3.extent(data.flatMap((d) => [d.lo, d.hi, 0]));
      const x = d3.scaleLinear().domain(ext).nice().range([m.l, width - m.r]);
      const svg = d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img')
        .attr('aria-label', `Retorno acima do IBOV em ${p.sh} pregões por estágio, comparado à média`);
      svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - labelW) / 80))).tickFormat((v) => (v > 0 ? '+' : '') + v + ' p.p.'));
      svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-reference)');
      data.forEach((d, i) => {
        const y0 = m.t + rowH * i;
        const cy = fit.cy(y0);
        const g = svg.append('g');
        g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 0)).attr('text-anchor', la).text(labs[i][0]);
        g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 1)).attr('text-anchor', la).text(labs[i][1]);
        const x0 = Math.min(x(0), x(d.v));
        g.append('rect').attr('x', x0).attr('width', Math.max(2, Math.abs(x(d.v) - x(0)))).attr('y', cy - 7).attr('height', 14).attr('rx', 4)
          .style('fill', dash.colors[0]);
        g.append('line').attr('x1', x(d.lo)).attr('x2', x(d.hi)).attr('y1', cy).attr('y2', cy).style('stroke', 'var(--color-fg)').attr('stroke-width', 1.5);
        g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', cy + 4).text(PA.pp(d.v).replace(' p.p.', ''));
        g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => tip.show(ev, [d.r.stage, `Diferença vs média: ${PA.pp(d.v)}`, `Intervalo 95%: ${PA.pp(d.lo)} a ${PA.pp(d.hi)}`, `t = ${PA.num(d.t)}`, `${PA.int(d.r.n_obs)} dias-ativo`]))
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });

  dash.draw('stage-note', (el) => {
    const p = PA.params();
    const rows = PA.rows('stages');
    const ideal = PA.find(rows, { cls: p.vcls, stage: 'Stage 2 Alta - ideal' });
    const late = PA.find(rows, { cls: p.vcls, stage: 'Stage 2 Alta - atrasado' });
    if (!ideal || !late) { el.textContent = ''; return; }
    const f = `exc${p.sh}_diff`;
    const tf = `exc${p.sh}_t`;
    el.replaceChildren(
      '“Ideal”, que o GA trata como COMPRAR: ',
      PA.v(PA.pp(ideal[f]), 'stages', f, { cls: p.vcls, stage: ideal.stage }), ' (t = ',
      PA.v(PA.num(ideal[tf]), 'stages', tf, { cls: p.vcls, stage: ideal.stage }), '). “Atrasado”, que o GA manda AGUARDAR: ',
      PA.v(PA.pp(late[f]), 'stages', f, { cls: p.vcls, stage: late.stage }), ' (t = ',
      PA.v(PA.num(late[tf]), 'stages', tf, { cls: p.vcls, stage: late.stage }),
      '). |t| acima de 2 indica diferença dificilmente explicada por acaso.'
    );
  });

  const ga = () => (PA.rows('ga_trades') || [])[0];
  dash.draw('ga-from', (el) => { const r = ga(); el.textContent = r ? r.first_date.split('-').reverse().join('/') : '—'; });
  dash.draw('ga-to', (el) => { const r = ga(); el.textContent = r ? r.last_date.split('-').reverse().join('/') : '—'; });
  dash.draw('ga-claimed', (el) => { const r = ga(); el.textContent = r ? PA.pct(r.uniq_claimed_wr) : '—'; });
  dash.draw('ga-real', (el) => { const r = ga(); el.textContent = r ? PA.pct(r.uniq_realized_wr) : '—'; });
  dash.draw('ga-ret', (el) => { const r = ga(); el.textContent = r ? PA.spct(r.uniq_mean_ret, 2) : '—'; });
  dash.draw('ga-real-band', (el) => {
    const r = ga();
    if (!r) { el.textContent = '—'; return; }
    el.replaceChildren('intervalo de 95%: ', PA.v(PA.pct(r.uniq_wr_lo), 'ga_trades', 'uniq_wr_lo', null), ' a ', PA.v(PA.pct(r.uniq_wr_hi), 'ga_trades', 'uniq_wr_hi', null),
      ' · bateu o alvo antes do stop em ', PA.v(PA.pct(r.hit_alvo), 'ga_trades', 'hit_alvo', null), ' dos sinais');
    el.querySelectorAll('[data-source]').forEach((s) => s.setAttribute('data-row', '0'));
  });
  dash.draw('ga-n', (el) => {
    const r = ga();
    if (!r) { el.textContent = '—'; return; }
    el.replaceChildren(PA.v(PA.int(r.uniq_n), 'ga_trades', 'uniq_n', null), ' operações distintas, de ', PA.v(PA.int(r.n_signals), 'ga_trades', 'n_signals', null), ' sinais de compra');
    el.querySelectorAll('[data-source]').forEach((s) => s.setAttribute('data-row', '0'));
  });

  dash.draw('ga-groups', (tb) => {
    const rows = PA.rows('ga_groups');
    if (!rows) { tb.replaceChildren(PA.node('tr', null, Object.assign(PA.node('td', null, PA.status('ga_groups') === 'error' ? 'Falha ao carregar.' : '—'), { colSpan: 5 }))); return; }
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', null, PA.node('td', null, r.signal), PA.node('td', 'pa-num', PA.int(r.n)), PA.node('td', 'pa-num', PA.spct(r.exc20, 2)),
        PA.node('td', 'pa-num', PA.spct(r.exc60, 2)), PA.node('td', 'pa-num', PA.pct(r.up20)));
      tr.setAttribute('data-key', r.signal);
      tr.style.cursor = 'default';
      return tr;
    }));
  });

  dash.draw('ic-note', (el) => {
    const rows = PA.rows('validation_summary');
    const m = PA.find(rows, { metric: 'ic_ticker_mean' });
    const t = PA.find(rows, { metric: 'ic_ticker_t' });
    const months = PA.find(rows, { metric: 'months' });
    if (!m || !t || !months) { el.textContent = '—'; return; }
    el.replaceChildren(
      'Todo mês, ordenamos as ações pelo retorno esperado das situações parecidas e comparamos com o retorno real de 20 pregões. Correlação média de ordem: ',
      PA.v(PA.num(m.value, 3), 'validation_summary', 'value', { metric: 'ic_ticker_mean' }), ' (t = ',
      PA.v(PA.num(t.value), 'validation_summary', 'value', { metric: 'ic_ticker_t' }), ', em ',
      PA.v(PA.int(months.value), 'validation_summary', 'value', { metric: 'months' }),
      ' meses). Em termos práticos, zero: essas probabilidades servem para dimensionar risco e alvo, não para escolher vencedores. Para escolher, o que mostrou algum resultado foi o momento de 12 meses (teste 8).'
    );
  });

  const skippedList = (id) => (el) => {
    const rows = PA.rows(id);
    if (!rows) { el.textContent = '—'; return; }
    if (!rows.length) { el.textContent = 'nenhuma'; return; }
    const parts = [];
    rows.forEach((r, i) => {
      if (i) parts.push('; ');
      parts.push(PA.v(r.ticker, id, 'ticker', { ticker: r.ticker }), ' (', PA.v(r.reason, id, 'reason', { ticker: r.ticker }), ')');
    });
    el.replaceChildren(...parts);
  };
  dash.draw('skipped', skippedList('skipped'));
  dash.draw('se-skipped', skippedList('se_skipped'));
})();
