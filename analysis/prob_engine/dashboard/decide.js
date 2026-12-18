// Decision layer: the market at a glance, today's recommendation per asset,
// the volatility-sized trade plan and the charts behind them.
(function () {
  const PA = window.PA;
  const row0 = (id) => (PA.rows(id) || [])[0];
  const m0 = (id, field, text) => {
    const n = PA.v(text, id, field);
    n.setAttribute('data-row', '0');
    return n;
  };
  const yr = (v) => PA.spct(v) + ' ao ano';
  const ms = (metric) => PA.find(PA.rows('mom_summary'), { metric });
  const msv = (metric, field, text) => PA.v(text, 'mom_summary', field, { metric });
  const curTk = () => PA.find(PA.rows('tickers'), { ticker: PA.params().ticker });
  const curReco = () => PA.find(PA.rows('reco'), { ticker: PA.params().ticker });
  const planRow = (ticker, z, mult) => PA.find(PA.rows('plan'), { ticker, z, mult });
  const tone = (reco) => PA.RECO_COLOR[(PA.RECO[reco] || PA.RECO['SEM SINAL']).tone];
  const kpi = (label, big, ...sub) => PA.node('div', 'pa-kpi',
    PA.node('div', 'pa-kpi-label', label), PA.node('div', 'pa-kpi-num', big), ...sub.filter(Boolean).map((s) => PA.node('div', 'pa-small', s)));
  const svgOf = (width, h, aria) => d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img').attr('aria-label', aria);
  const parseDay = (s) => new Date(s + 'T00:00:00Z');
  const fmtDay = d3.utcFormat('%d/%m/%Y');
  const fmtMonth = (d) => ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'][d.getUTCMonth()] + (d.getUTCMonth() === 0 ? ' ' + d.getUTCFullYear() : '');
  const addSessions = (d, n, crypto) => {
    const out = new Date(d.getTime());
    let k = 0;
    while (k < n) {
      out.setUTCDate(out.getUTCDate() + 1);
      const wd = out.getUTCDay();
      if (crypto || (wd !== 0 && wd !== 6)) k += 1;
    }
    return out;
  };
  const legend = (items) => PA.node('div', 'pa-legend', ...items.map(([color, text, kind]) => {
    const sw = PA.node('span', 'pa-sw' + (kind ? ' pa-sw-' + kind : ''));
    sw.style.background = kind === 'line' || kind === 'dash' ? 'transparent' : color;
    if (kind === 'line' || kind === 'dash') sw.style.borderTopColor = color;
    return PA.node('span', null, sw, text);
  }));

  // ------------------------------------------------------------ headline sentence
  dash.draw('page-lede', (el) => {
    const r = row0('mercado');
    if (!r || r.n_acoes == null) { el.textContent = '—'; return; }
    const below = Number(r.ibov_dist_ma200) < 0;
    el.replaceChildren(
      'Preços até ', m0('mercado', 'date', PA.date(r.date)), '. Hoje ', m0('mercado', 'n_comprar', PA.int(r.n_comprar)),
      ' ações estão em COMPRAR e ', m0('mercado', 'n_evitar', PA.int(r.n_evitar)),
      ' em EVITAR pelo momento de 12 meses, o único sinal de escolha de ações que passou nos testes. O Ibovespa fechou ',
      below ? 'abaixo' : 'acima', ' da média de 200 pregões (', m0('mercado', 'ibov_dist_ma200', PA.spct(r.ibov_dist_ma200)),
      '), e ', m0('mercado', 'pct_acima_mm200', PA.pct(r.pct_acima_mm200)), ' das ações fecharam acima da própria média.'
    );
  });

  // ------------------------------------------------------------ market cards
  dash.draw('mkt-cards', (el) => {
    const r = row0('mercado');
    if (!r || r.n_acoes == null) { PA.empty(el, 'tickers'); return; }
    const good = (v) => (Number(v) >= 0 ? 'ok' : 'bad');
    const delta = (field, v, suffix) => {
      const s = PA.node('span', 'pa-delta', m0('mercado', field, PA.spct(v)), suffix);
      s.setAttribute('data-tone', good(v));
      return s;
    };
    const total = Number(r.n_comprar) + Number(r.n_neutro) + Number(r.n_evitar);
    const bar = PA.node('div', 'pa-stack');
    [['COMPRAR', r.n_comprar], ['NEUTRO', r.n_neutro], ['EVITAR', r.n_evitar]].forEach(([k, n]) => {
      const seg = PA.node('span');
      seg.style.flex = String(Number(n) || 0);
      seg.style.background = tone(k);
      bar.append(seg);
    });
    bar.setAttribute('aria-hidden', 'true');
    const counts = PA.node('div', 'pa-reco-counts',
      ...[['COMPRAR', 'n_comprar'], ['NEUTRO', 'n_neutro'], ['EVITAR', 'n_evitar']].map(([k, f]) =>
        PA.node('span', null, PA.badge(k), ' ', m0('mercado', f, PA.int(r[f])))));
    const volUp = Number(r.vol_mediana) > Number(r.vol_tipica_mediana);
    el.replaceChildren(
      kpi('Ibovespa · fechamento', m0('mercado', 'ibov_close', PA.int(r.ibov_close)),
        PA.node('span', null, delta('ibov_dist_ma200', r.ibov_dist_ma200, ' da média de 200 pregões')),
        PA.node('span', null, delta('ibov_ret20', r.ibov_ret20, ' em 20 pregões'), ' · ', m0('mercado', 'ibov_stage', r.ibov_stage || '—'))),
      kpi('Ações acima da própria média de 200 pregões', m0('mercado', 'pct_acima_mm200', PA.pct(r.pct_acima_mm200)),
        PA.node('span', null, m0('mercado', 'acima_mm200', PA.int(r.acima_mm200)), ' de ', m0('mercado', 'n_acoes', PA.int(r.n_acoes)), ' ações')),
      PA.node('div', 'pa-kpi',
        PA.node('div', 'pa-kpi-label', 'Recomendações de hoje, em ', PA.int(total), ' ações com 12 meses de preços'),
        counts, bar),
      kpi('Volatilidade mediana das ações', m0('mercado', 'vol_mediana', PA.pct(r.vol_mediana)),
        PA.node('span', null, 'ao ano · típica: ', m0('mercado', 'vol_tipica_mediana', PA.pct(r.vol_tipica_mediana))),
        volUp ? 'Acima do normal: oscilações maiores pedem posições menores.' : 'Perto ou abaixo do normal.')
    );
  });

  // ------------------------------------------------------------ opportunity map
  dash.draw('map-legend', (el) => {
    el.replaceChildren(...['COMPRAR', 'NEUTRO', 'EVITAR'].map((k) => PA.node('span', null, PA.badge(k))));
  });

  const SYMBOL = { COMPRAR: d3.symbolTriangle, EVITAR: d3.symbolTriangle, NEUTRO: d3.symbolCircle };
  dash.draw('map-chart', {
    mount: () => ({}),
    update: (el) => {
      const reco = PA.rows('reco');
      const tks = PA.rows('tickers');
      if (!reco || !tks) { PA.empty(el, 'tickers'); return; }
      const byT = new Map(tks.map((t) => [t.ticker, t]));
      const pts = reco.filter((r) => r.mom_12m != null && r.reco !== 'SEM SINAL').map((r) => {
        const t = byT.get(r.ticker) || {};
        return { ...r, vol: Number(t.vol_ann), stage: t.stage };
      }).filter((d) => Number.isFinite(d.vol) && Number.isFinite(Number(d.mom_12m)));
      if (!pts.length) { el.replaceChildren(PA.node('p', 'pa-small', '—')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const cur = PA.params().ticker;
      const width = Math.max(el.clientWidth, 280);
      const h = Math.round(Math.max(280, Math.min(440, width * 0.55)));
      const m = { t: 42, r: 22, b: 42, l: 50 };
      const x = d3.scaleLinear().domain(d3.extent(pts, (d) => Number(d.mom_12m))).nice().range([m.l, width - m.r]);
      const y = d3.scaleLinear().domain([0, d3.max(pts, (d) => d.vol)]).nice().range([h - m.b, m.t]);
      const svg = svgOf(width, h, 'Mapa das ações: momento de 12 meses no eixo horizontal, volatilidade anual no vertical, forma e cor pela recomendação');
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat(''))
        .call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 90))).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => v + '%'));
      svg.append('text').attr('class', 'pa-lbl').attr('x', width - m.r).attr('y', h - 6).attr('text-anchor', 'end').text(width < 420 ? 'momento de 12 meses →' : 'momento de 12 meses (sem o último mês) →');
      svg.append('text').attr('class', 'pa-lbl').attr('x', m.l).attr('y', 12).text('↑ volatilidade ao ano');
      // the two cuts between thirds
      const third = (k) => pts.filter((d) => d.third === k).map((d) => Number(d.mom_12m));
      const cuts = [[d3.max(third('inferior')), d3.min(third('meio'))], [d3.max(third('meio')), d3.min(third('superior'))]]
        .filter(([a, b]) => Number.isFinite(a) && Number.isFinite(b)).map(([a, b]) => (a + b) / 2);
      cuts.forEach((c) => svg.append('line').attr('x1', x(c)).attr('x2', x(c)).attr('y1', m.t).attr('y2', h - m.b)
        .style('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '4 3'));
      if (cuts.length === 2) {
        [['EVITAR', (m.l + x(cuts[0])) / 2], ['NEUTRO', (x(cuts[0]) + x(cuts[1])) / 2], ['COMPRAR', (x(cuts[1]) + width - m.r) / 2]]
          .forEach(([k, cx]) => svg.append('text').attr('class', 'pa-lbl').attr('x', cx).attr('y', m.t - 8).attr('text-anchor', 'middle').text(k));
      }
      const sym = (d) => d3.symbol().type(SYMBOL[d.reco] || d3.symbolCircle).size(d.ticker === cur ? 150 : 70)();
      const g = svg.append('g');
      g.selectAll('path').data(pts.sort((a, b) => (a.ticker === cur) - (b.ticker === cur))).join('path')
        .attr('d', sym)
        .attr('transform', (d) => `translate(${x(d.mom_12m)},${y(d.vol)})${d.reco === 'EVITAR' ? ' rotate(180)' : ''}`)
        .style('fill', (d) => tone(d.reco))
        .style('stroke', (d) => (d.ticker === cur ? 'var(--color-fg)' : 'var(--color-panel)'))
        .attr('stroke-width', (d) => (d.ticker === cur ? 2 : 1.5));
      // labels: the selected stock and the two ends
      const ends = [d3.greatest(pts, (d) => Number(d.mom_12m)), d3.least(pts, (d) => Number(d.mom_12m)), d3.greatest(pts, (d) => d.vol)];
      const named = new Map();
      [pts.find((d) => d.ticker === cur), ...ends].filter(Boolean).forEach((d) => named.set(d.ticker, d));
      named.forEach((d) => {
        const px = x(d.mom_12m);
        const right = px < (m.l + width - m.r) / 2;
        svg.append('text').attr('class', 'pa-lbl pa-halo' + (d.ticker === cur ? ' pa-lbl-strong' : ''))
          .attr('x', px + (right ? 9 : -9)).attr('y', y(d.vol) + 4).attr('text-anchor', right ? 'start' : 'end').text(d.ticker);
      });
      svg.append('g').selectAll('circle').data(pts).join('circle')
        .attr('cx', (d) => x(d.mom_12m)).attr('cy', (d) => y(d.vol)).attr('r', 10).style('fill', 'transparent').style('cursor', 'pointer')
        .on('mousemove', (ev, d) => tip.show(ev, [
          `${d.ticker} · ${d.reco}`,
          `Momento de 12 meses: ${PA.spct(d.mom_12m)} (percentil ${d.pct})`,
          `Volatilidade: ${PA.pct(d.vol)} ao ano`,
          d.stage || '',
          'Clique para abrir o ativo',
        ]))
        .on('mouseleave', () => tip.hide())
        .on('click', (ev, d) => { dash.setParams({ ticker: d.ticker }); PA.scrollToAsset(); });
      el.append(svg.node());
    },
  });

  // ------------------------------------------------------------ recommendation card
  const THIRD_ROWS = [
    ['superior', 'Terço superior', 'top_12m_full', 'COMPRAR'],
    ['meio', 'Terço do meio', 'mid_12m_full', 'NEUTRO'],
    ['inferior', 'Terço inferior', 'bot_12m_full', 'EVITAR'],
  ];

  const thirdsBars = (current) => {
    const rows = THIRD_ROWS.map(([k, label, metric, reco]) => ({ k, label, metric, reco, r: ms(metric) })).filter((d) => d.r);
    if (rows.length < 3) return null;
    const box = PA.node('div', 'pa-thirdbars');
    const max = d3.max(rows, (d) => Math.abs(Number(d.r.value))) || 1;
    rows.forEach((d) => {
      const v = Number(d.r.value);
      const w = (50 * Math.abs(v)) / max;
      const track = PA.node('div', 'pa-thirdbar-track');
      const fill = PA.node('span', 'pa-thirdbar-fill');
      fill.style.width = w + '%';
      fill.style.left = v >= 0 ? '50%' : 50 - w + '%';
      fill.style.background = tone(d.reco);
      track.append(PA.node('span', 'pa-thirdbar-zero'), fill);
      const line = PA.node('div', 'pa-thirdbar' + (current && current !== d.k ? ' pa-faded' : ''),
        PA.node('span', 'pa-thirdbar-label', d.label), track,
        PA.node('span', 'pa-thirdbar-val', msv(d.metric, 'value', PA.spct(d.r.value))));
      box.append(line);
    });
    return box;
  };

  dash.draw('reco-card', (el) => {
    const r = curReco();
    const tk = curTk();
    if (!r || !tk) { PA.empty(el, 'tickers'); return; }
    const out = [PA.node('div', 'pa-kpi-label', 'Recomendação de hoje'), PA.badge(r.reco, true)];
    const nRanked = (PA.rows('mom_now') || []).length;
    if (r.reco !== 'SEM SINAL') {
      const w = { ticker: r.ticker };
      out.push(PA.node('p', 'pa-reco-why', 'Momento de 12 meses (sem o último mês): ', PA.v(PA.spct(r.mom_12m), 'mom_now', 'mom_12m', w),
        ' · percentil ', PA.v(PA.int(r.pct), 'mom_now', 'pct', w), ' entre ', PA.int(nRanked), ' ações'));
      out.push(PA.node('div', 'pa-small', 'Quanto cada terço rendeu por ano acima da média das ações, 2011–2026:'));
      const bars = thirdsBars(r.third);
      if (bars) out.push(bars);
      const top = ms('top_12m_full'); const bot = ms('bot_12m_full'); const mid = ms('mid_12m_full');
      const yp = ms('years_positive'); const yt = ms('years_total'); const yb = ms('years_bottom_negative');
      if (r.reco === 'COMPRAR' && top && yp && yt) {
        out.push(PA.node('p', 'pa-reco-why', 'Ações neste terço ganharam da média em ', msv('years_positive', 'value', PA.int(yp.value)), ' de ',
          msv('years_total', 'value', PA.int(yt.value)), ' anos (t = ', msv('top_12m_full', 't', PA.num(top.t)), ').'));
      } else if (r.reco === 'EVITAR' && bot && yb && yt) {
        out.push(PA.node('p', 'pa-reco-why', 'Ações neste terço ficaram abaixo da média em ', msv('years_bottom_negative', 'value', PA.int(yb.value)), ' de ',
          msv('years_total', 'value', PA.int(yt.value)), ' anos (t = ', msv('bot_12m_full', 't', PA.num(bot.t)), '). Quem tem a ação pode trocá-la por uma do terço superior.'));
      } else if (r.reco === 'NEUTRO' && mid) {
        out.push(PA.node('p', 'pa-reco-why', 'O terço do meio não teve vantagem (t = ', msv('mid_12m_full', 't', PA.num(mid.t)), '): não há motivo de dados para comprar agora.'));
      }
      const ses = ms('se_spread_12m_full');
      if (ses && r.reco !== 'NEUTRO') {
        out.push(PA.node('p', 'pa-small', 'Na bolsa sueca, o mesmo teste não confirmou: diferença entre os terços de ', msv('se_spread_12m_full', 'value', yr(ses.value)),
          ' (t = ', msv('se_spread_12m_full', 't', PA.num(ses.t)), ').'));
      }
      out.push(PA.node('div', 'pa-small', 'Carteira de peso igual, revista a cada 20 pregões, depois de custos e sem stop.'));
    } else {
      const ft = ms('fii_top_12m_full'); const fb = ms('fii_bot_12m_full'); const fs = ms('fii_spread_12m_full');
      if (tk.cls === 'FII' && ft && fb && fs) {
        out.push(PA.node('p', 'pa-reco-why', 'Em FIIs o momento não funcionou: o terço de maior momento rendeu ', msv('fii_top_12m_full', 'value', yr(ft.value)),
          ' e o de menor ', msv('fii_bot_12m_full', 'value', yr(fb.value)), ' em relação à média dos FIIs (diferença com t = ',
          msv('fii_spread_12m_full', 't', PA.num(fs.t)), ').'));
      } else if (tk.cls === 'Cripto') {
        out.push(PA.node('p', 'pa-reco-why', 'Cripto não teve teste de escolha: são só 6 ativos, poucos para separar em terços.'));
      } else {
        out.push(PA.node('p', 'pa-reco-why', tk.ticker === '^BVSP' ? 'O índice não entra no ranking.' : 'Sem 12 meses de preços ou fora do cadastro de ações do GA: não entra no ranking de momento.'));
      }
      out.push(PA.node('div', 'pa-small', 'Use o plano abaixo só para dimensionar o risco.'));
    }
    el.setAttribute('data-tone', (PA.RECO[r.reco] || PA.RECO['SEM SINAL']).tone);
    el.replaceChildren(...out);
  });

  // ------------------------------------------------------------ trade plan
  // The momentum test held each stock to the end of the period. Stops were
  // tested on the same portfolio (test 9) and cost return, so the plan exits at
  // the horizon, sizes the position by volatility and shows the widest stop
  // only as optional protection, with what it cost.
  const stopRow = (market, strategy, period = '2011–2026') => PA.find(PA.rows('stop_test'), { market, strategy, period });
  const sv = (r, f, txt) => PA.v(txt, 'stop_test', f, { market: r.market, period: r.period, strategy: r.strategy });
  const STOP_KEY = { 0.5: 'stop05', 1: 'stop10', 1.5: 'stop15' };
  const multTxt = (k) => PA.num(k, 1).replace(/,0$/, '');
  const protRow = (ticker, z) => PA.find(PA.rows('plan'), { ticker, z, default: true });

  dash.draw('plan-title', (el) => {
    const p = PA.params();
    const r = curReco();
    const tk = curTk();
    const zl = PA.zLabel(p.z, tk && tk.cls);
    el.textContent = !r ? 'Plano de operação' : r.reco === 'COMPRAR' ? `Plano de compra para ${zl}`
      : r.reco === 'EVITAR' ? `Se você já tem o ativo: o que esperar em ${zl}` : `Se for comprar: o que esperar em ${zl}`;
  });

  dash.draw('plan-cards', (el) => {
    const p = PA.params();
    const tk = curTk();
    const one = tk && planRow(tk.ticker, p.z, 1);
    const prot = tk && protRow(tk.ticker, p.z);
    if (!tk || !one || !prot) { PA.empty(el, 'plan'); return; }
    const v1 = (f, txt) => PA.v(txt, 'plan', f, { ticker: one.ticker, z: one.z, mult: one.mult });
    const vp = (f, txt) => PA.v(txt, 'plan', f, { ticker: prot.ticker, z: prot.z, mult: prot.mult });
    const zl = PA.zLabel(p.z, tk.cls);
    const close = Number(tk.close);
    const upPx = (close * close) / Number(one.stop_price); // the same log distance above today's close
    const exit = addSessions(parseDay(tk.date), p.z, tk.cls === 'Cripto');
    const card = (cls, ...kids) => { const k = kpi(...kids); if (cls) k.classList.add(cls); return k; };
    const key = STOP_KEY[prot.mult];
    const b3 = stopRow('B3', key);
    const se = stopRow('Suécia', key);
    el.replaceChildren(
      card(null, 'Entrada (fechamento de ' + PA.date(tk.date) + ')', PA.v(PA.price(tk.close, tk), 'tickers', 'close', { ticker: tk.ticker })),
      card(null, 'Saída: no fim do prazo', '~' + fmtDay(exit),
        `Depois de ${zl}, quando a recomendação é revista. Foi a regra testada; stops custaram retorno (teste 11).`),
      card(null, 'Oscilação típica no prazo (1 desvio-padrão)',
        PA.node('span', null, v1('stop', '−' + PA.pct(one.stop)), ' a +' + PA.pct((upPx / close - 1) * 100)),
        PA.node('span', null, v1('stop_price', PA.price(one.stop_price, tk)), ' a ' + PA.price(upPx, tk) + ', pela volatilidade de hoje')),
      card(null, 'Tamanho da posição', PA.node('span', null, v1('pos_1pct', multTxt(one.pos_1pct)), '% do capital'),
        'Assim, uma oscilação típica no prazo move o patrimônio em cerca de 1%.'),
      card('pa-kpi-bad', `Stop de proteção, opcional (${multTxt(prot.mult)} desvio)`, vp('stop_price', PA.price(prot.stop_price, tk)),
        PA.node('span', null, vp('stop', '−' + PA.pct(prot.stop)), ' · tocado em algum momento do prazo em ', vp('p_stop_any', PA.pct(prot.p_stop_any)), ' dos casos'),
        b3 && se ? PA.node('span', null, 'Na carteira de momento, mudou o retorno em ', sv(b3, 'vs_top_med', PA.spct(b3.vs_top_med)),
          ' ao ano na B3 e ', sv(se, 'vs_top_med', PA.spct(se.vs_top_med)), ' na Suécia.') : null)
    );
  });

  // Each stop width: the chance this asset touches it within the horizon, and
  // what that width did to the momentum portfolio in the test.
  dash.draw('plan-bars', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const tk = curTk();
      const rows = tk ? [0.5, 1, 1.5].map((k) => planRow(tk.ticker, p.z, k)).filter(Boolean) : [];
      if (!rows.length) { PA.empty(el, 'plan'); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 260);
      const effect = (r) => {
        const b3 = stopRow('B3', STOP_KEY[r.mult]);
        const se = stopRow('Suécia', STOP_KEY[r.mult]);
        return b3 && se ? `${PA.spct(b3.vs_top_med)} · ${PA.spct(se.vs_top_med)}` : '';
      };
      const labs = rows.map((r) => [`Stop de ${multTxt(r.mult)} desvio`, `−${PA.pct(r.stop)} · ${PA.price(r.stop_price, tk)}`]);
      const wR = Math.max(0, ...PA.measure(el, rows.map(effect), 'pa-lbl pa-lbl-strong'));
      const fit = PA.rowFit(el, width, labs, { rowH: 40, right: wR + 12, cls: 'pa-lbl pa-lbl-strong', minPlot: 90 });
      const H1 = 'chance de ser tocado no prazo';
      const H2 = 'efeito ao ano: B3 · Suécia';
      const [w1, w2] = PA.measure(el, [H1, H2]);
      const rowH = fit.rowH;
      const m = { r: Math.ceil(wR) + 12, b: 6, l: fit.l };
      const h1x = m.l + w1 <= width ? m.l : 0;
      const stack = h1x + w1 + 16 + w2 > width;
      m.t = stack ? 36 : 22;
      const h = m.t + m.b + rowH * rows.length;
      const x = d3.scaleLinear().domain([0, 100]).range([m.l, width - m.r]);
      const lx = fit.above ? 0 : m.l - 8;
      const la = fit.above ? 'start' : 'end';
      const svg = svgOf(width, h, `Chance de ${tk.ticker} tocar cada largura de stop em ${PA.zLabel(p.z, tk.cls)} e o efeito de cada largura na carteira de momento`);
      svg.append('text').attr('class', 'pa-lbl').attr('x', h1x).attr('y', 12).text(H1);
      svg.append('text').attr('class', 'pa-lbl').attr('x', width).attr('y', stack ? 28 : 12).attr('text-anchor', 'end').text(H2);
      rows.forEach((r, i) => {
        const y0 = m.t + i * rowH;
        const cy = fit.cy(y0);
        const g = svg.append('g');
        const strong = r.default === true || r.default === 'true';
        g.append('text').attr('class', 'pa-lbl' + (strong ? ' pa-lbl-strong' : '')).attr('x', lx).attr('y', fit.ly(y0, 0)).attr('text-anchor', la).text(labs[i][0]);
        g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 1)).attr('text-anchor', la).text(labs[i][1]);
        const v = Math.max(0, Math.min(100, Number(r.p_stop_any) || 0));
        g.append('rect').attr('x', x(0)).attr('width', Math.max(0, x(100) - x(0))).attr('y', cy - 9).attr('height', 18).attr('rx', 3).style('fill', 'var(--cds-chart-grid)');
        g.append('rect').attr('x', x(0)).attr('width', Math.max(1, x(v) - x(0))).attr('y', cy - 9).attr('height', 18).attr('rx', 3).style('fill', 'var(--color-bad)');
        const inside = x(v) - x(0) > 44;
        g.append('text').attr('class', 'pa-lbl ' + (inside ? 'pa-lbl-on' : 'pa-lbl-strong')).attr('x', inside ? x(v) - 6 : x(v) + 6).attr('y', cy + 4)
          .attr('text-anchor', inside ? 'end' : 'start').text(PA.pct(v));
        const b3 = stopRow('B3', STOP_KEY[r.mult]);
        const se = stopRow('Suécia', STOP_KEY[r.mult]);
        if (b3 && se) {
          g.append('text').attr('class', 'pa-lbl pa-lbl-strong').attr('x', width).attr('y', cy + 4).attr('text-anchor', 'end').text(effect(r));
        }
        g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => tip.show(ev, [
            `Stop de ${multTxt(r.mult)} desvio: −${PA.pct(r.stop)} (${PA.price(r.stop_price, tk)})`,
            `${tk.ticker} toca esse nível em algum momento de ${PA.zLabel(p.z, tk.cls)} em ${PA.pct(r.p_stop_any)} dos casos`,
            b3 ? `Carteira de momento, B3: ${PA.spct(b3.vs_top_med)} ao ano (de ${PA.spct(b3.vs_top_min)} a ${PA.spct(b3.vs_top_max)} nas 20 grades); queda máxima ${PA.pct(b3.max_dd)}` : '',
            se ? `Suécia: ${PA.spct(se.vs_top_med)} ao ano (de ${PA.spct(se.vs_top_min)} a ${PA.spct(se.vs_top_max)}); queda máxima ${PA.pct(se.max_dd)}` : '',
            `Posição para uma perda de 1% do capital no stop: ${PA.num(r.pos_1pct, 1)}%`,
          ].filter(Boolean)))
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });

  // ------------------------------------------------------------ price chart
  dash.draw('price-legend', (el) => {
    el.replaceChildren(legend([
      [dash.colors[0], 'preço', 'line'], [dash.colors[1], 'média de 50 pregões', 'line'], [dash.colors[2], 'média de 200 pregões', 'line'],
      [dash.colors[0], 'faixa provável (10% a 90% dos casos)'], ['var(--color-bad)', 'stop de proteção (opcional)', 'dash'],
    ]));
  });

  dash.draw('price-chart', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const tk = curTk();
      const px = (PA.rows('prices') || []).filter((r) => r.ticker === p.ticker);
      if (!tk || !px.length) { PA.empty(el, 'prices'); return; }
      const crypto = tk.cls === 'Cripto';
      const data = px.map((r) => ({ d: parseDay(r.date), c: Number(r.close), m50: r.ma50 == null ? null : Number(r.ma50), m200: r.ma200 == null ? null : Number(r.ma200), date: r.date }))
        .sort((a, b) => a.d - b.d);
      const last = data[data.length - 1];
      const plan = protRow(tk.ticker, p.z);
      const fan = [{ z: 0, d: last.d, q10: last.c, q25: last.c, q50: last.c, q75: last.c, q90: last.c }].concat(
        (PA.rows('dist') || []).filter((r) => r.ticker === p.ticker && Number(r.z) <= p.z).sort((a, b) => a.z - b.z)
          .map((r) => ({ z: Number(r.z), d: addSessions(last.d, Number(r.z), crypto),
            q10: last.c * (1 + r.q10 / 100), q25: last.c * (1 + r.q25 / 100), q50: last.c * (1 + r.q50 / 100), q75: last.c * (1 + r.q75 / 100), q90: last.c * (1 + r.q90 / 100) })));
      const end = fan[fan.length - 1].d;
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const h = Math.round(Math.max(240, Math.min(380, width * 0.45)));
      const m = { t: 12, r: 12, b: 28, l: 12 };
      const vals = data.flatMap((r) => [r.c, r.m50, r.m200]).concat(fan.flatMap((f) => [f.q10, f.q90]))
        .concat(plan ? [Number(plan.stop_price)] : []).filter((v) => v != null && Number.isFinite(v));
      const y = d3.scaleLinear().domain(d3.extent(vals)).nice();
      const yTicks = y.ticks(5);
      const svg = svgOf(width, h, `Preço de ${tk.ticker} no último ano com as médias de 50 e 200 pregões, a faixa provável até ${PA.zLabel(p.z, tk.cls)} e o stop de proteção`);
      const probe = svg.append('text').attr('class', 'pa-lbl').text(PA.price(yTicks[yTicks.length - 1], tk));
      el.append(svg.node());
      m.l = Math.ceil((probe.node().getComputedTextLength() || 50) + 12);
      probe.remove();
      const x = d3.scaleUtc().domain([data[0].d, end]).range([m.l, width - m.r]);
      y.range([h - m.b, m.t]);
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).tickValues(yTicks).tickSize(-(width - m.l - m.r)).tickFormat(''))
        .call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).tickValues(yTicks).tickFormat((v) => PA.price(v, tk)))
        .call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 110))).tickFormat(fmtMonth))
        .call((g) => g.selectAll('.tick').filter((d) => x(d) > width - m.r - 26).remove());
      // projection fan from today's close
      if (fan.length > 1) {
        const area = (lo, hi) => d3.area().x((f) => x(f.d)).y0((f) => y(f[lo])).y1((f) => y(f[hi]));
        svg.append('path').datum(fan).attr('d', area('q10', 'q90')).style('fill', dash.colors[0]).style('fill-opacity', 0.12);
        svg.append('path').datum(fan).attr('d', area('q25', 'q75')).style('fill', dash.colors[0]).style('fill-opacity', 0.22);
        svg.append('path').datum(fan).attr('d', d3.line().x((f) => x(f.d)).y((f) => y(f.q50))).style('fill', 'none')
          .style('stroke', dash.colors[0]).attr('stroke-width', 1.5).attr('stroke-dasharray', '3 3');
      }
      const line = (key) => d3.line().defined((r) => r[key] != null).x((r) => x(r.d)).y((r) => y(r[key]));
      svg.append('path').datum(data).attr('d', line('m200')).style('fill', 'none').style('stroke', dash.colors[2]).attr('stroke-width', 1.5);
      svg.append('path').datum(data).attr('d', line('m50')).style('fill', 'none').style('stroke', dash.colors[1]).attr('stroke-width', 1.5);
      svg.append('path').datum(data).attr('d', line('c')).style('fill', 'none').style('stroke', dash.colors[0]).attr('stroke-width', 2);
      // the optional protective stop, from today to the end of the horizon
      if (plan) {
        [[Number(plan.stop_price), 'var(--color-bad)', 'stop de proteção ' + PA.price(plan.stop_price, tk), 1]]
          .forEach(([v, c, label, below]) => {
            svg.append('line').attr('x1', x(last.d)).attr('x2', x(end)).attr('y1', y(v)).attr('y2', y(v))
              .style('stroke', c).attr('stroke-width', 2).attr('stroke-dasharray', '6 4');
            svg.append('text').attr('class', 'pa-lbl pa-lbl-strong pa-halo').attr('x', x(end)).attr('y', y(v) + (below > 0 ? 14 : -6)).attr('text-anchor', 'end').text(label);
          });
      }
      svg.append('circle').attr('cx', x(last.d)).attr('cy', y(last.c)).attr('r', 4).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
      // crosshair over the history
      const hair = svg.append('line').attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-reference)').style('display', 'none');
      const dot = svg.append('circle').attr('r', 4).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').attr('stroke-width', 2).style('display', 'none');
      const bis = d3.bisector((r) => r.d).center;
      svg.append('rect').attr('x', m.l).attr('width', Math.max(0, x(last.d) - m.l)).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const [mx] = d3.pointer(ev);
          const r = data[bis(data, x.invert(mx))];
          hair.attr('x1', x(r.d)).attr('x2', x(r.d)).style('display', null);
          dot.attr('cx', x(r.d)).attr('cy', y(r.c)).style('display', null);
          tip.show(ev, [fmtDay(r.d), `Fechamento: ${PA.price(r.c, tk)}`, `Média de 50: ${PA.price(r.m50, tk)}`, `Média de 200: ${PA.price(r.m200, tk)}`]);
        })
        .on('mouseleave', () => { hair.style('display', 'none'); dot.style('display', 'none'); tip.hide(); });
      svg.append('rect').attr('x', x(last.d)).attr('width', Math.max(0, x(end) - x(last.d))).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const f = fan[fan.length - 1];
          tip.show(ev, [`Em ${PA.zLabel(f.z, tk.cls)} (a partir de ${PA.price(last.c, tk)})`, `10% piores: até ${PA.price(f.q10, tk)}`,
            `metade central: ${PA.price(f.q25, tk)} a ${PA.price(f.q75, tk)}`, `10% melhores: a partir de ${PA.price(f.q90, tk)}`]);
        })
        .on('mouseleave', () => tip.hide());
    },
  });

  // ------------------------------------------------------------ touch ladder
  dash.draw('ladder-chart', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const tk = curTk();
      const rows = (PA.rows('ladder') || []).filter((r) => r.ticker === p.ticker && Number(r.z) === p.z).sort((a, b) => a.level - b.level);
      if (!tk || !rows.length) { PA.empty(el, 'ladder'); return; }
      const plan = protRow(tk.ticker, p.z);
      const lastUseful = rows.find((r) => Number(r.p_up) < 3 && Number(r.p_down) < 3);
      const maxL = Math.max(10, lastUseful ? Number(lastUseful.level) : Number(rows[rows.length - 1].level), plan ? Math.ceil(Number(plan.stop)) + 2 : 0);
      const shown = rows.filter((r) => Number(r.level) <= maxL);
      el.replaceChildren(legend([[dash.colors[0], 'tocar +X% (subir)', 'line'], [dash.colors[1], 'tocar −X% (cair)', 'line']]));
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 260);
      const h = Math.round(Math.max(220, Math.min(320, width * 0.6)));
      const m = { t: 12, r: 20, b: 36, l: 44 };
      const x = d3.scaleLinear().domain([0, maxL]).range([m.l, width - m.r]);
      const y = d3.scaleLinear().domain([0, 100]).range([h - m.b, m.t]);
      const svg = svgOf(width, h, `Chance de ${tk.ticker} tocar cada nível de alta e de queda em ${PA.zLabel(p.z, tk.cls)}`);
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 70))).tickFormat((v) => v + '%'));
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => v + '%'));
      svg.append('text').attr('class', 'pa-lbl').attr('x', width - m.r).attr('y', h - 4).attr('text-anchor', 'end').text('tamanho do movimento →');
      [['p_up', dash.colors[0]], ['p_down', dash.colors[1]]].forEach(([f, c]) => {
        svg.append('path').datum(shown).attr('d', d3.line().x((r) => x(r.level)).y((r) => y(r[f]))).style('fill', 'none').style('stroke', c).attr('stroke-width', 2);
      });
      const interp = (f, lv) => {
        const i = shown.findIndex((r) => Number(r.level) >= lv);
        if (i <= 0) return Number(shown[Math.max(0, i)][f]);
        const a = shown[i - 1]; const b = shown[i];
        const t = (lv - a.level) / (b.level - a.level);
        return Number(a[f]) + t * (Number(b[f]) - Number(a[f]));
      };
      if (plan) {
        [[Number(plan.stop), 'p_down', 'var(--color-bad)', 'stop de proteção']].forEach(([lv, f, c, word]) => {
          if (lv > maxL) return;
          const pv = interp(f, lv);
          svg.append('line').attr('x1', x(lv)).attr('x2', x(lv)).attr('y1', y(pv)).attr('y2', h - m.b).style('stroke', c).attr('stroke-dasharray', '4 3');
          svg.append('circle').attr('cx', x(lv)).attr('cy', y(pv)).attr('r', 5).style('fill', c).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
          const label = `${word} −${PA.pct(lv)}: toca em ${PA.pct(pv)}`;
          const est = label.length * 6.4;
          const right = x(lv) + 8 + est <= width - m.r;
          const lx = right ? x(lv) + 8 : Math.max(m.l + est, x(lv) - 8);
          svg.append('text').attr('class', 'pa-lbl pa-lbl-strong pa-halo').attr('x', lx).attr('y', y(pv) - 8).attr('text-anchor', right ? 'start' : 'end')
            .text(label);
        });
      }
      const hair = svg.append('line').attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-reference)').style('display', 'none');
      svg.append('rect').attr('x', m.l).attr('width', width - m.l - m.r).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
        .on('mousemove', (ev) => {
          const [mx] = d3.pointer(ev);
          const lv = Math.max(1, Math.round(x.invert(mx)));
          const r = shown.reduce((a, b) => (Math.abs(b.level - lv) < Math.abs(a.level - lv) ? b : a));
          hair.attr('x1', x(r.level)).attr('x2', x(r.level)).style('display', null);
          tip.show(ev, [`Movimento de ${r.level}% em ${PA.zLabel(p.z, tk.cls)}`, `tocar +${r.level}%: ${PA.pct(r.p_up)}`, `tocar −${r.level}%: ${PA.pct(r.p_down)}`]);
        })
        .on('mouseleave', () => { hair.style('display', 'none'); tip.hide(); });
      el.append(svg.node());
    },
  });

  // ------------------------------------------------------------ momentum, year by year
  const yearsChart = (id, where) => ({
    mount: () => ({}),
    update: (el) => {
      const rows = (PA.rows(id) || []).slice().sort((a, b) => a.year - b.year);
      if (!rows.length) { PA.empty(el, id); return; }
      el.replaceChildren(legend([[tone('COMPRAR'), '▲ terço superior (COMPRAR)'], [tone('EVITAR'), '▼ terço inferior (EVITAR)']]));
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const h = Math.round(Math.max(220, Math.min(300, width * 0.42)));
      const m = { t: 10, r: 16, b: 26, l: 48 };
      const x = d3.scaleBand().domain(rows.map((r) => r.year)).range([m.l, width - m.r]).paddingInner(0.25).paddingOuter(0.1);
      const inner = d3.scaleBand().domain(['superior', 'inferior']).range([0, x.bandwidth()]).paddingInner(0.12);
      const ext = d3.extent(rows.flatMap((r) => [Number(r.superior), Number(r.inferior), 0]));
      const y = d3.scaleLinear().domain(ext).nice().range([h - m.b, m.t]);
      const svg = svgOf(width, h, `Retorno acima da média das ações, ano a ano, do terço de maior e do terço de menor momento de 12 meses, ${where}`);
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat('')).call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
      const every = width < 520 ? 3 : width < 760 ? 2 : 1;
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).tickValues(rows.map((r) => r.year).filter((yv, i) => i % every === 0)).tickFormat((v) => String(v)).tickSize(0))
        .call((g) => g.select('.domain').remove());
      svg.append('line').attr('x1', m.l).attr('x2', width - m.r).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-axis)');
      rows.forEach((r) => {
        const g = svg.append('g');
        [['superior', tone('COMPRAR')], ['inferior', tone('EVITAR')]].forEach(([k, c]) => {
          const v = Number(r[k]);
          if (!Number.isFinite(v)) return;
          g.append('rect').attr('x', x(r.year) + inner(k)).attr('width', inner.bandwidth())
            .attr('y', Math.min(y(v), y(0))).attr('height', Math.max(1, Math.abs(y(v) - y(0)))).attr('rx', 2).style('fill', c);
        });
        g.append('rect').attr('x', x(r.year) - x.step() * x.paddingInner() / 2).attr('width', x.step()).attr('y', m.t).attr('height', h - m.t - m.b).style('fill', 'transparent')
          .on('mousemove', (ev) => tip.show(ev, [String(r.year), `terço superior: ${PA.spct(r.superior)}`, `terço do meio: ${PA.spct(r.meio)}`, `terço inferior: ${PA.spct(r.inferior)}`, 'acima da média das ações, mediana das 20 datas de troca']))
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });
  dash.draw('years-chart', yearsChart('mom_years', 'na B3'));
  dash.draw('se-years-chart', yearsChart('se_years', 'na bolsa sueca'));

  dash.draw('years-stats', (el) => {
    const top = ms('top_12m_full'); const bot = ms('bot_12m_full'); const sp = ms('spread_12m_full');
    const yp = ms('years_positive'); const yt = ms('years_total'); const yb = ms('years_bottom_negative');
    if (!top || !bot || !sp || !yp || !yt || !yb) { el.textContent = '—'; return; }
    const stat = (big, label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', label));
    el.replaceChildren(
      stat(msv('top_12m_full', 'value', PA.spct(top.value)), 'ao ano, terço superior acima da média'),
      stat(msv('bot_12m_full', 'value', PA.spct(bot.value)), 'ao ano, terço inferior'),
      stat(PA.node('span', null, msv('years_positive', 'value', PA.int(yp.value)), '/', msv('years_total', 'value', PA.int(yt.value))), 'anos com o superior acima da média'),
      stat(PA.node('span', null, msv('years_bottom_negative', 'value', PA.int(yb.value)), '/', PA.int(yt.value)), 'anos com o inferior abaixo da média')
    );
  });

  // ------------------------------------------------------------ evidence cards
  dash.draw('verdicts', (el) => {
    const vo = PA.find(PA.rows('validation_overview'), { cls: 'Ação', dir: 'up', estimator: 'base_vol' });
    const ic = PA.find(PA.rows('validation_summary'), { metric: 'ic_ticker_mean' });
    const ict = PA.find(PA.rows('validation_summary'), { metric: 'ic_ticker_t' });
    const ga = PA.find(PA.rows('rule_test'), { period: '2019–2026', strategy: 'ga_comprar' });
    const sp = ms('spread_12m_full');
    const fs = ms('fii_spread_12m_full');
    const gf = PA.find(PA.rows('ga_filter_pair'), { period: '2011–2026' });
    const VERD = { ok: ['✓', 'Funciona'], bad: ['✗', 'Não funciona'], warn: ['~', 'Ajuda pouco'] };
    const card = (id, title, verdict, big, text, href, wordOver) => {
      const [icon, w0] = VERD[verdict];
      const word = wordOver || w0;
      const chip = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', icon), word);
      chip.setAttribute('data-tone', verdict);
      const c = PA.node('div', 'pa-kpi pa-verdict-card', PA.node('div', 'pa-verdict-head', PA.node('span', 'pa-kpi-label', title), chip),
        PA.node('div', 'pa-kpi-num', big), PA.node('div', 'pa-small', text));
      if (href) {
        const a = PA.node('a', 'pa-link', 'ver o teste');
        a.href = href;
        c.append(a);
      }
      c.id = id;
      return c;
    };
    const tByT = (t) => (Math.abs(Number(t)) >= 2 ? 'ok' : Math.abs(Number(t)) >= 1 ? 'warn' : 'bad');
    const out = [];
    if (vo) out.push(card('ev-vol', 'Volatilidade de hoje prevê o tamanho do movimento', Number(vo.bss) > 1 ? 'ok' : 'bad',
      PA.v(PA.spct(vo.bss, 2), 'validation_overview', 'bss', { cls: 'Ação', dir: 'up', estimator: 'base_vol' }),
      'de ganho de acerto (Brier) nas chances de subir, em ações. É o que move as chances e o tamanho da posição deste painel.', '#teste-metodos'));
    if (ic && ict) out.push(card('ev-dir', 'Prever a direção (subir ou cair)', Math.abs(Number(ict.value)) >= 2 ? 'ok' : 'bad',
      PA.node('span', null, 'IC ', PA.v(PA.num(ic.value, 3), 'validation_summary', 'value', { metric: 'ic_ticker_mean' })),
      PA.node('span', null, 'correlação de ordem entre o retorno previsto e o real em 20 pregões (t = ', PA.v(PA.num(ict.value), 'validation_summary', 'value', { metric: 'ic_ticker_t' }), '): nenhum método acertou a direção.'), '#teste-ranking'));
    if (ga) out.push(card('ev-ga', 'Regra de COMPRA do GA (estágio Minervini)', Number(ga.vs_med) < 0 ? 'bad' : 'warn',
      PA.v(yr(ga.vs_med), 'rule_test', 'vs_med', { period: ga.period, strategy: ga.strategy }),
      'em relação à média das ações em 2019–2026, abaixo dela em todas as 20 datas de troca.', '#teste-invertida'));
    if (sp) out.push(card('ev-mom', 'Momento de 12 meses em ações', tByT(sp.t),
      msv('spread_12m_full', 'value', yr(sp.value)),
      PA.node('span', null, 'de diferença entre o terço superior e o inferior, 2011–2026 (t = ', msv('spread_12m_full', 't', PA.num(sp.t)), '). Base das recomendações.'), '#teste-momento'));
    if (fs) out.push(card('ev-fii', 'Momento de 12 meses em FIIs', tByT(fs.t),
      msv('fii_spread_12m_full', 'value', yr(fs.value)),
      PA.node('span', null, 'de diferença entre os terços (t = ', msv('fii_spread_12m_full', 't', PA.num(fs.t)), '). Por isso FIIs ficam sem recomendação.'), null));
    if (gf) out.push(card('ev-gaf', 'Filtro de momento nas compras do GA', tByT(gf.t_med),
      PA.v(yr(gf.diff_med), 'ga_filter_pair', 'diff_med', { period: gf.period }),
      PA.node('span', null, 'sobre a regra original (t = ', PA.v(PA.num(gf.t_med), 'ga_filter_pair', 't_med', { period: gf.period }), '). Já ligado no ga_run.py.'), '#teste-filtro-ga'));
    const st = stopRow('B3', 'stop10'); const sst = stopRow('Suécia', 'stop10');
    if (st && sst) out.push(card('ev-stop', 'Stop por volatilidade na carteira de momento', Number(st.vs_top_med) < 0 && Number(sst.vs_top_med) < 0 ? 'bad' : 'warn',
      sv(st, 'vs_top_med', yr(st.vs_top_med)),
      PA.node('span', null, 'com stop de 1 desvio na B3, e ', sv(sst, 'vs_top_med', PA.spct(sst.vs_top_med)), ' na Suécia, contra segurar até o fim do prazo. O plano não usa stop fixo.'), '#teste-stop'));
    const ses = ms('se_spread_12m_full');
    if (ses) out.push(card('ev-se', 'Momento de 12 meses na bolsa sueca', tByT(ses.t), msv('se_spread_12m_full', 'value', yr(ses.value)),
      PA.node('span', null, 'entre o terço superior e o inferior, 2011–2026 (t = ', msv('se_spread_12m_full', 't', PA.num(ses.t)), '). O resultado da B3 não se repetiu: trate a recomendação como sinal moderado.'),
      '#teste-suecia', Math.abs(Number(ses.t)) < 2 ? 'Não se repetiu' : null));
    // low beta, as test 12 measured it: alpha above the local cash rate
    const lbSe = PA.find(PA.rows('search2'), { market: 'Suécia', period: '2003–2026', strategy: 'lowbeta' });
    const lbB3 = PA.find(PA.rows('search2'), { market: 'B3', period: '2011–2026', strategy: 'lowbeta' });
    if (lbSe && lbB3) {
      const lv = (r, f, t) => PA.v(t, 'search2', f, { market: r.market, period: r.period, strategy: 'lowbeta' });
      const both = Number(lbSe.alpha_t) >= 2 && Number(lbB3.alpha_t) >= 2;
      const one = Number(lbSe.alpha_t) >= 2 || Number(lbB3.alpha_t) >= 2;
      out.push(card('ev-search', 'Beta baixo, na Suécia e na B3', both ? 'ok' : one ? 'warn' : 'bad',
        lv(lbSe, 'alpha_med', yr(lbSe.alpha_med)),
        PA.node('span', null, 'de alfa acima do caixa na Suécia, 2003–2026 (t = ', lv(lbSe, 'alpha_t', PA.num(lbSe.alpha_t)),
          '), e ', lv(lbB3, 'alpha_med', PA.spct(lbB3.alpha_med)), ' na B3 acima do CDI (t = ', lv(lbB3, 'alpha_t', PA.num(lbB3.alpha_t)),
          '). Passou no teste 10, que não descontava os juros; na B3 o ganho era quase todo CDI. Menos risco com retorno parecido, não retorno maior.'),
        '#teste-busca2', both ? 'Funciona (risco)' : one ? (Number(lbSe.alpha_t) >= 2 ? 'Só na Suécia' : 'Só na B3') : null));
    }
    if (!out.length) { PA.empty(el, 'mom_summary'); return; }
    el.replaceChildren(...out);
  });

  // ------------------------------------------------------------ scoreboard: every idea, in B3 and Sweden
  // One drawing for every cell of #tabela-placar: data-k names the idea, data-m the
  // column (b3, se or v for the verdict). Each spec says where the numbers live.
  const P = (id, where, vf, tf, opt = {}) => ({ id, where, vf, tf, ...opt });
  const SEARCH_KEYS = ['lowbeta', 'lowvol', 'high52', 'resmom', 'trend', 'lowmax', 'rev1m', 'ma200', 'halloween'];
  const PLACAR = {
    mom: { b3: P('mom_summary', { metric: 'spread_12m_full' }, 'value', 't'), se: P('mom_summary', { metric: 'se_spread_12m_full' }, 'value', 't') },
    fii: { b3: P('mom_summary', { metric: 'fii_spread_12m_full' }, 'value', 't') },
    ga: { b3: P('rule_test', { period: '2019–2026', strategy: 'ga_comprar' }, 'vs_med', 't_med'), se: P('se_test', { period: '2019–2026', strategy: 'ga_comprar' }, 'vs_med', 't_med') },
    gaf: { b3: P('ga_filter_pair', { period: '2011–2026' }, 'diff_med', 't_med') },
    stop: {
      b3: P('stop_test', { market: 'B3', period: '2011–2026', strategy: 'stop10' }, 'vs_top_med', 't_top_med'),
      se: P('stop_test', { market: 'Suécia', period: '2011–2026', strategy: 'stop10' }, 'vs_top_med', 't_top_med'),
    },
    vol: { b3: P('validation_overview', { cls: 'Ação', dir: 'up', estimator: 'base_vol' }, 'bss', null, { fmt: (v) => PA.spct(v, 2) }) },
    dir: { b3: P('validation_summary', { metric: 'ic_ticker_mean' }, 'value', 'value', { fmt: (v) => PA.num(v, 3), tWhere: { metric: 'ic_ticker_t' } }) },
  };
  SEARCH_KEYS.forEach((k) => {
    PLACAR[k] = { search: true, b3: P('se_search_verdict', { strategy: k }, 'alpha_b3', 't_b3'), se: P('se_search_verdict', { strategy: k }, 'alpha_se', 't_se') };
  });
  // Low beta is shown as test 12 measured it: alpha above the local cash rate.
  // Test 10 counted cash as zero, which booked part of the CDI as alpha on the B3.
  const S2_FULL = { B3: '2011–2026', 'Suécia': '2003–2026' };
  const s2 = (market, strategy) => P('search2', { market, period: S2_FULL[market], strategy }, 'alpha_med', 'alpha_t');
  PLACAR.lowbeta = { b3: s2('B3', 'lowbeta'), se: s2('Suécia', 'lowbeta') };
  PLACAR.lowbeta_mom = { search2: ['lowbeta_mom_b3', 'lowbeta_mom_se'],
    b3: P('search2_verdict', { candidate: 'lowbeta_mom_b3' }, 'alpha', 't'), se: P('search2_verdict', { candidate: 'lowbeta_mom_se' }, 'alpha', 't') };
  const has = (x) => x !== null && x !== undefined && x !== '';
  const readP = (s) => {
    if (!s) return null;
    const r = PA.find(PA.rows(s.id), s.where);
    if (!r || !has(r[s.vf])) return null;
    const tw = s.tWhere || s.where;
    const tr = s.tWhere ? PA.find(PA.rows(s.id), s.tWhere) : r;
    const t = s.tf && tr && has(tr[s.tf]) ? Number(tr[s.tf]) : null;
    const node = PA.node('span', null, PA.v((s.fmt || PA.spct)(r[s.vf]), s.id, s.vf, s.where));
    if (t !== null) node.append(PA.node('span', 'pa-muted', ' (t ', PA.v(PA.num(t), s.id, s.tf, tw), ')'));
    return { v: Number(r[s.vf]), t, node };
  };
  const ICON = { ok: '✓', warn: '~', bad: '✗' };
  const chip = (tone, word, ...note) => {
    const c = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', ICON[tone]), word);
    c.setAttribute('data-tone', tone);
    return note.length ? [c, PA.node('div', 'pa-small', ...note)] : [c];
  };
  const strong = (x) => x && x.t !== null && x.t >= 2;
  const byT = (b, s) => {
    if (b && s) {
      if (strong(b) && strong(s)) return ['ok', 'Funciona nos dois'];
      if (strong(b)) return ['warn', 'Só na B3', 'não se repetiu na Suécia'];
      if (strong(s)) return ['warn', 'Só na Suécia', 'não se repetiu na B3'];
      if (b.v < 0 && s.v < 0) return ['bad', 'Perdeu nos dois'];
      return ['bad', 'Não funciona'];
    }
    const x = b || s;
    if (!x) return null;
    if (strong(x)) return ['ok', 'Funciona'];
    if (x.t !== null && x.t >= 1) return ['warn', 'Ajuda pouco'];
    return ['bad', 'Não funciona'];
  };
  const yes = (x) => x === true || x === 'true';
  const searchVerdict = (r) => {
    const w = { strategy: r.strategy };
    if (yes(r.passed)) return ['ok', 'Passou', 'nos três critérios'];
    let why;
    if (!(Number(r.alpha_se) > 0)) why = ['negativa na Suécia'];
    else if (!yes(r.pass_holm)) why = ['t abaixo do corte de ', PA.v(PA.num(r.t_needed), 'se_search_verdict', 't_needed', w)];
    else if (!yes(r.pass_periods)) why = ['perdeu num dos períodos suecos'];
    else why = ['não se repetiu na B3'];
    const near = Number(r.alpha_se) > 0 && yes(r.pass_periods) && yes(r.pass_b3);
    return [near ? 'warn' : 'bad', near ? 'Quase' : 'Não passou', ...why];
  };
  // Test 12: a candidate passes on its own market; the row shows the better of its two.
  const search2Verdict = (ids) => {
    const rs = ids.map((c) => PA.find(PA.rows('search2_verdict'), { candidate: c })).filter(Boolean);
    if (!rs.length) return null;
    const ok = rs.find((r) => yes(r.passed));
    if (ok) return ['ok', 'Passou', 'com ' + ok.market + ' como mercado principal'];
    const near = rs.find((r) => yes(r.pass_holm) && yes(r.pass_periods));
    if (near) return ['warn', 'Só na ' + near.market, 'passou no corte e em cada período, mas não se repetiu na ' + near.replication];
    return ['bad', 'Não passou'];
  };
  const s2row = (market, strategy) => PA.find(PA.rows('search2'), { market, period: S2_FULL[market], strategy });
  const s2v = (r, field, text) => PA.v(text, 'search2', field, { market: r.market, period: r.period, strategy: r.strategy });
  const NOTES = {
    mom: () => {
      const us = PA.find(PA.rows('search2_verdict'), { candidate: 'mom_us' });
      const eu = PA.find(PA.rows('search2_verdict'), { candidate: 'mom_eu' });
      if (!us || !eu) return null;
      const w = (r, f, t) => PA.v(t, 'search2_verdict', f, { candidate: r.candidate });
      return ['Terço superior nos EUA ', w(us, 'alpha', PA.spct(us.alpha)), ' (t ', w(us, 't', PA.num(us.t)), ') e na Europa ',
        w(eu, 'alpha', PA.spct(eu.alpha)), ' (t ', w(eu, 't', PA.num(eu.t)), ') acima do caixa: não passou no teste 12.'];
    },
    lowbeta: () => {
      const r = PA.find(PA.rows('se_search_verdict'), { strategy: 'lowbeta' });
      if (!r) return null;
      const w = (f, t) => PA.v(t, 'se_search_verdict', f, { strategy: 'lowbeta' });
      return ['No teste 10, com o caixa a zero, passou nos dois (B3 ', w('alpha_b3', PA.spct(r.alpha_b3)), ', t ', w('t_b3', PA.num(r.t_b3)),
        '). Descontado o CDI, o ganho na B3 quase some.'];
    },
  };
  ['ma200', 'halloween'].forEach((k) => {
    NOTES[k] = () => {
      const b = s2row('B3', k); const se = s2row('Suécia', k);
      if (!b || !se) return null;
      return ['Com juros no caixa (teste 12): B3 ', s2v(b, 'alpha_med', PA.spct(b.alpha_med)), ' (t ', s2v(b, 'alpha_t', PA.num(b.alpha_t)),
        '), Suécia ', s2v(se, 'alpha_med', PA.spct(se.alpha_med)), ' (t ', s2v(se, 'alpha_t', PA.num(se.alpha_t)), ').'];
    };
  });
  dash.draw('placar-note', (el) => {
    const f = NOTES[el.getAttribute('data-k')];
    const parts = f ? f() : null;
    if (!parts) { el.textContent = '—'; return; }
    el.replaceChildren(...parts);
  });
  dash.draw('placar', (el) => {
    const k = el.getAttribute('data-k');
    const m = el.getAttribute('data-m');
    const spec = PLACAR[k];
    if (!spec) { el.textContent = '—'; return; }
    const ids = [spec.b3, spec.se].filter(Boolean).map((s) => s.id);
    const blank = () => { el.textContent = ids.some((id) => PA.status(id) === 'error') ? 'falhou' : '—'; };
    if (m === 'b3' || m === 'se') {
      const got = readP(spec[m]);
      if (!got) { blank(); return; }
      el.replaceChildren(got.node);
      return;
    }
    const b = readP(spec.b3);
    const s = readP(spec.se);
    let v = null;
    if (spec.search) {
      const r = PA.find(PA.rows('se_search_verdict'), { strategy: k });
      v = r ? searchVerdict(r) : null;
    } else if (spec.search2) v = search2Verdict(spec.search2);
    else if (k === 'vol') v = b ? (b.v > 1 ? ['ok', 'Funciona', 'move as chances e o tamanho da posição'] : ['bad', 'Não ajudou']) : null;
    else if (k === 'dir') v = b && b.t !== null ? (Math.abs(b.t) >= 2 ? ['ok', 'Funciona'] : ['bad', 'Não funciona', 'nenhum método acertou a direção']) : null;
    else v = byT(b, s);
    if (!v) { blank(); return; }
    el.replaceChildren(...chip(...v));
  });

  // ------------------------------------------------------------ test 11: stops on the momentum portfolio
  const MKT = [['B3', 0], ['Suécia', 1]];
  const STOP_ROWS = [
    ['stop05', 'Momento com stop', 'vs_top', 'de 0,5 desvio'],
    ['stop10', 'Momento com stop', 'vs_top', 'de 1 desvio'],
    ['stop15', 'Momento com stop', 'vs_top', 'de 1,5 desvio'],
    ['plan10', 'Momento com stop', 'vs_top', 'de 1 desvio e alvo 2x'],
    ['universo_stop10', 'Todas as ações', 'vs', 'com stop de 1 desvio'],
  ];
  dash.draw('stop-legend', (el) => {
    el.replaceChildren(legend(MKT.map(([mk, c]) => [dash.colors[c], mk === 'B3' ? 'B3' : 'Bolsa sueca'])));
  });
  dash.draw('stop-chart', {
    mount: () => ({}),
    update: (el) => {
      const all = PA.rows('stop_test');
      if (!all || !all.length) { PA.empty(el, 'stop_test'); return; }
      const get = (mk, s) => stopRow(mk, s);
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const wR = Math.max(0, ...PA.measure(el, STOP_ROWS.flatMap(([s, , f]) => MKT.map(([mk]) => get(mk, s)).filter(Boolean).map((r) => PA.spct(r[f + '_med'])))));
      const fit = PA.rowFit(el, width, STOP_ROWS.map(([, l1, , l2]) => [l1, l2]), { rowH: 46, right: wR + 12 });
      const rowH = fit.rowH;
      const labelW = Math.max(fit.l, 24);
      const m = { t: 6, r: Math.max(30, Math.ceil(wR) + 12), b: 28, l: labelW };
      const h = m.t + m.b + rowH * STOP_ROWS.length;
      const lx = fit.above ? 0 : m.l - 8;
      const la = fit.above ? 'start' : 'end';
      const vals = STOP_ROWS.flatMap(([s, , f]) => MKT.flatMap(([mk]) => {
        const r = get(mk, s);
        return r ? [Number(r[f + '_min'] ?? r[f + '_med']), Number(r[f + '_max'] ?? r[f + '_med'])] : [];
      })).concat([0]).filter(Number.isFinite);
      const x = d3.scaleLinear().domain(d3.extent(vals)).nice().range([m.l, width - m.r]);
      const svg = svgOf(width, h, 'Efeito anual de cada stop na carteira de momento, na B3 e na bolsa sueca, 2011–2026: mediana e faixa das 20 grades de datas');
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - labelW) / 80))).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
      svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-reference)');
      STOP_ROWS.forEach(([s, l1, f, l2], i) => {
        const y0 = m.t + rowH * i;
        const cy = fit.cy(y0);
        const g = svg.append('g');
        g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 0)).attr('text-anchor', la).text(l1);
        g.append('text').attr('class', 'pa-lbl').attr('x', lx).attr('y', fit.ly(y0, 1)).attr('text-anchor', la)
          .text(l2 || '');
        MKT.forEach(([mk, c], j) => {
          const r = get(mk, s);
          if (!r) return;
          const y = cy + (j ? 7 : -7);
          const lo = r[f + '_min'] ?? r[f + '_med'];
          const hi = r[f + '_max'] ?? r[f + '_med'];
          g.append('line').attr('x1', x(lo)).attr('x2', x(hi)).attr('y1', y).attr('y2', y)
            .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', dash.colors[c]);
          g.append('circle').attr('cx', x(r[f + '_med'])).attr('cy', y).attr('r', 5)
            .style('fill', dash.colors[c]).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
          g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', y + 4).text(PA.spct(r[f + '_med']));
        });
        g.append('rect').attr('x', 0).attr('width', width).attr('y', y0).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => {
            const out = [l1 + ' ' + (l2 || (f === 'vs_top' ? 'na carteira de momento' : '')), f === 'vs_top' ? 'Contra a mesma carteira sem stop, 2011–2026:' : 'Contra todas as ações sem stop, 2011–2026:'];
            MKT.forEach(([mk]) => {
              const r = get(mk, s);
              if (r) out.push(`${mk}: ${PA.spct(r[f + '_med'])} ao ano (de ${PA.spct(r[f + '_min'] ?? r[f + '_med'])} a ${PA.spct(r[f + '_max'] ?? r[f + '_med'])}), t ${PA.num(f === 'vs_top' ? r.t_top_med : r.t_med)}, queda máxima ${PA.pct(r.max_dd)}, ${PA.pct(r.left)} das posições saem antes`);
            });
            tip.show(ev, out);
          })
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });

  const posRow = (market, strategy) => PA.find(PA.rows('stop_pos'), { market, strategy });
  const pv = (r, f, txt) => PA.v(txt, 'stop_pos', f, { market: r.market, strategy: r.strategy });
  const stat = (big, ...label) => PA.node('div', 'pa-stat', PA.node('div', 'pa-stat-num', big), PA.node('div', 'pa-small', ...label));

  dash.draw('stop-stats', (el) => {
    const b = stopRow('B3', 'stop10'); const s = stopRow('Suécia', 'stop10');
    const b0 = stopRow('B3', 'top_12m'); const s0 = stopRow('Suécia', 'top_12m');
    const pb = posRow('B3', 'stop10'); const ps = posRow('Suécia', 'stop10');
    if (!b || !s || !b0 || !s0 || !pb || !ps) { PA.empty(el, 'stop_test'); return; }
    el.replaceChildren(
      stat(sv(b, 'vs_top_med', yr(b.vs_top_med)), 'com stop de 1 desvio na B3 (Suécia: ', sv(s, 'vs_top_med', PA.spct(s.vs_top_med)), '). Pior em todas as 20 grades nos dois mercados.'),
      stat(PA.node('span', null, sv(b0, 'max_dd', PA.pct(b0.max_dd)), ' → ', sv(b, 'max_dd', PA.pct(b.max_dd))),
        'queda máxima da carteira na B3, sem → com stop; quase toda pelo crash de out/2026 (Suécia: ', sv(s0, 'max_dd', PA.pct(s0.max_dd)), ' → ', sv(s, 'max_dd', PA.pct(s.max_dd)), ').'),
      stat(pv(pb, 'recovered', PA.pct(pb.recovered)), 'das ações stopadas terminariam o prazo acima do preço de saída (Suécia: ', pv(ps, 'recovered', PA.pct(ps.recovered)), ').'),
      stat(PA.node('span', null, pv(pb, 'worst_pos_plain', PA.pct(pb.worst_pos_plain)), ' → ', pv(pb, 'worst_pos', PA.pct(pb.worst_pos))),
        'pior posição em 20 pregões na B3, sem → com stop: o stop corta a cauda, mas o custo nas demais é maior.')
    );
  });

  dash.draw('stop-note', (el) => {
    const pb = posRow('B3', 'stop10'); const b15 = stopRow('B3', 'stop15'); const s15 = stopRow('Suécia', 'stop15');
    const b1826 = stopRow('B3', 'stop10', '2011–2018');
    const b0_1826 = stopRow('B3', 'top_12m', '2011–2018');
    if (!pb || !b15 || !s15 || !b1826 || !b0_1826) { el.textContent = '—'; return; }
    el.replaceChildren(
      PA.p('Por que o stop custa: com stop de 1 desvio, ', pv(pb, 'stopped', PA.pct(pb.stopped)), ' das posições saem antes do fim do prazo. A saída média dessas foi ',
        pv(pb, 'stopped_ret', PA.spct(pb.stopped_ret)), ', contra ', pv(pb, 'stopped_would_be', PA.spct(pb.stopped_would_be)),
        ' se tivessem ficado até o fim: o stop não poupou perda nelas. E o dinheiro fica parado até a próxima troca, que muitas vezes recompra a mesma ação, pagando custo de novo.'),
      PA.p('Quanto mais largo, menos custou: 1,5 desvio mudou o retorno em ', sv(b15, 'vs_top_med', yr(b15.vs_top_med)), ' na B3 e ',
        sv(s15, 'vs_top_med', yr(s15.vs_top_med)), ' na Suécia. A queda máxima menor na B3 vem do circuit breaker de 26/10/2026; em 2011–2018 a carteira com stop de 1 desvio caiu mais (',
        sv(b1826, 'max_dd', PA.pct(b1826.max_dd)), ' contra ', sv(b0_1826, 'max_dd', PA.pct(b0_1826.max_dd)), ' sem stop).'),
      PA.p('Por isso o plano deste painel sai no fim do prazo e controla o risco pelo tamanho da posição. O stop de 1,5 desvio aparece só como proteção opcional contra um evento extremo, com o custo medido aqui.')
    );
  });

  dash.draw('stop-table', (el) => {
    const rows = PA.rows('stop_test');
    if (!rows) { el.replaceChildren(); return; }
    const order = ['top_12m', 'stop05', 'stop10', 'stop15', 'plan10', 'universo_stop10'];
    const out = [];
    MKT.forEach(([mk]) => order.forEach((s) => {
      const r = stopRow(mk, s);
      if (!r) return;
      const plain = s === 'top_12m';
      const f = s === 'universo_stop10' ? 'vs' : 'vs_top';
      out.push(PA.node('tr', null,
        PA.node('td', null, mk), PA.node('td', 'pa-wrap', r.label),
        PA.node('td', 'pa-num', plain ? '—' : [sv(r, f + '_med', PA.spct(r[f + '_med'])), ' (', sv(r, f + '_min', PA.spct(r[f + '_min'])), ' a ', sv(r, f + '_max', PA.spct(r[f + '_max'])), ')']),
        PA.node('td', 'pa-num', sv(r, 'cagr', PA.pct(r.cagr))), PA.node('td', 'pa-num', sv(r, 'vol', PA.pct(r.vol))),
        PA.node('td', 'pa-num', sv(r, 'max_dd', PA.pct(r.max_dd))), PA.node('td', 'pa-num', sv(r, 'worst', PA.pct(r.worst))),
        PA.node('td', 'pa-num', sv(r, 'left', PA.pct(r.left)))));
    }));
    el.replaceChildren(...out);
  });

  // ------------------------------------------------------------ test 9: momentum in Stockholm
  dash.draw('se-stats', (el) => {
    const top = ms('se_top_12m_full'); const bot = ms('se_bot_12m_full'); const sp = ms('se_spread_12m_full');
    const yp = ms('se_years_positive'); const yt = ms('se_years_total');
    const ga = PA.find(PA.rows('se_test'), { period: '2019–2026', strategy: 'ga_comprar' });
    if (!top || !bot || !sp || !yp || !yt) { PA.empty(el, 'mom_summary'); return; }
    const out = [
      stat(msv('se_top_12m_full', 'value', PA.spct(top.value)), 'ao ano, terço superior acima da média (t = ', msv('se_top_12m_full', 't', PA.num(top.t)), '; B3: ',
        ms('top_12m_full') ? msv('top_12m_full', 'value', PA.spct(ms('top_12m_full').value)) : '—', ')'),
      stat(msv('se_spread_12m_full', 'value', PA.spct(sp.value)), 'ao ano entre o terço superior e o inferior (t = ', msv('se_spread_12m_full', 't', PA.num(sp.t)), '; B3: ',
        ms('spread_12m_full') ? msv('spread_12m_full', 'value', PA.spct(ms('spread_12m_full').value)) : '—', ')'),
      stat(PA.node('span', null, msv('se_years_positive', 'value', PA.int(yp.value)), '/', msv('se_years_total', 'value', PA.int(yt.value))), 'anos com o terço superior acima da média'),
    ];
    if (ga) out.push(stat(PA.v(PA.spct(ga.vs_med), 'se_test', 'vs_med', { period: ga.period, strategy: ga.strategy }), 'ao ano, regra de COMPRA do GA em 2019–2026 na Suécia: abaixo da média, como na B3'));
    el.replaceChildren(...out);
  });

  dash.draw('se-lede', (el) => {
    const n = ms('se_n_stocks'); const n11 = ms('se_n_2011');
    if (!n || !n11) { el.textContent = '—'; return; }
    el.replaceChildren('Mesmo código, regras e custos do teste 8, em ', msv('se_n_stocks', 'value', PA.int(n.value)),
      ' ações de grande e média capitalização listadas hoje em Estocolmo (', msv('se_n_2011', 'value', PA.int(n11.value)),
      ' com preços desde 2011), contra a carteira de todas elas. Calendário e mercado pelo índice OMXS30. Só empresas listadas hoje, como na B3.');
  });
})();
