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
        volUp ? 'Acima do normal: stops precisam ser mais largos.' : 'Perto ou abaixo do normal.')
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
      const m = { t: 42, r: 14, b: 42, l: 50 };
      const x = d3.scaleLinear().domain(d3.extent(pts, (d) => Number(d.mom_12m))).nice().range([m.l, width - m.r]);
      const y = d3.scaleLinear().domain([0, d3.max(pts, (d) => d.vol)]).nice().range([h - m.b, m.t]);
      const svg = svgOf(width, h, 'Mapa das ações: momento de 12 meses no eixo horizontal, volatilidade anual no vertical, forma e cor pela recomendação');
      svg.append('g').attr('class', 'pa-grid').attr('transform', `translate(${m.l},0)`)
        .call(d3.axisLeft(y).ticks(5).tickSize(-(width - m.l - m.r)).tickFormat(''))
        .call((g) => g.select('.domain').remove());
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 90))).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
      svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat((v) => v + '%'));
      svg.append('text').attr('class', 'pa-lbl').attr('x', width - m.r).attr('y', h - 6).attr('text-anchor', 'end').text('momento de 12 meses (sem o último mês) →');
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
  dash.draw('plan-title', (el) => {
    const p = PA.params();
    const r = curReco();
    const tk = curTk();
    const zl = PA.zLabel(p.z, tk && tk.cls);
    const t = !r ? 'Plano de operação' : r.reco === 'COMPRAR' ? `Plano de compra para ${zl}`
      : r.reco === 'EVITAR' ? `Se você já tem o ativo: stop de proteção para ${zl}` : `Se for comprar: plano para ${zl}`;
    el.textContent = t;
  });

  dash.draw('plan-cards', (el) => {
    const p = PA.params();
    const tk = curTk();
    const r = tk && planRow(tk.ticker, p.z, 1);
    if (!tk || !r) { PA.empty(el, 'plan'); return; }
    const w = { ticker: r.ticker, z: r.z, mult: r.mult };
    const v = (f, txt) => PA.v(txt, 'plan', f, w);
    const zl = PA.zLabel(p.z, tk.cls);
    const card = (cls, ...kids) => { const k = kpi(...kids); if (cls) k.classList.add(cls); return k; };
    el.replaceChildren(
      card(null, 'Entrada (fechamento de ' + PA.date(tk.date) + ')', PA.v(PA.price(tk.close, tk), 'tickers', 'close', { ticker: tk.ticker })),
      card('pa-kpi-bad', 'Stop sugerido', v('stop_price', PA.price(r.stop_price, tk)),
        PA.node('span', null, v('stop', '−' + PA.pct(r.stop)), ' · 1 desvio-padrão do retorno em ' + zl),
        PA.node('span', null, 'Atingido antes do alvo em ', v('p_stop', PA.pct(r.p_stop)), ' dos casos')),
      card('pa-kpi-ok', 'Alvo (2 × o stop)', v('alvo_price', PA.price(r.alvo_price, tk)),
        PA.node('span', null, v('alvo', '+' + PA.pct(r.alvo))),
        PA.node('span', null, 'Atingido antes do stop em ', v('p_alvo', PA.pct(r.p_alvo)), ' dos casos')),
      card(null, 'Sem stop nem alvo até o fim do prazo', v('p_prazo', PA.pct(r.p_prazo)),
        'Nesses casos, a saída é no fechamento do último dia, quando a recomendação é revista.'),
      card(null, 'Tamanho da posição', PA.node('span', null, v('pos_1pct', PA.num(r.pos_1pct, 1).replace(/,0$/, '')), '% do capital'),
        'Assim, se o stop for atingido, a perda é de 1% do capital (sem contar custos e gaps).')
    );
  });

  const MULT_LABEL = { 0.5: 'Stop curto', 1: 'Stop sugerido', 1.5: 'Stop largo' };
  dash.draw('plan-bars', {
    mount: () => ({}),
    update: (el) => {
      const p = PA.params();
      const tk = curTk();
      const rows = tk ? [0.5, 1, 1.5].map((k) => planRow(tk.ticker, p.z, k)).filter(Boolean) : [];
      if (!rows.length) { PA.empty(el, 'plan'); return; }
      el.replaceChildren(legend([['var(--color-ok)', 'alvo primeiro'], ['var(--cds-chart-muted)', 'nenhum até o fim do prazo'], ['var(--color-bad)', 'stop primeiro']]));
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const labelW = Math.min(150, width * 0.36);
      const rowH = 40;
      const m = { t: 4, r: 8, b: 6, l: labelW };
      const h = m.t + m.b + rowH * rows.length;
      const x = d3.scaleLinear().domain([0, 100]).range([m.l, width - m.r]);
      const svg = svgOf(width, h, `Como terminaram as operações históricas de ${tk.ticker} para três larguras de stop`);
      rows.forEach((r, i) => {
        const cy = m.t + i * rowH + rowH / 2;
        const g = svg.append('g');
        g.append('text').attr('class', 'pa-lbl' + (r.default ? ' pa-lbl-strong' : '')).attr('x', m.l - 8).attr('y', cy - 3).attr('text-anchor', 'end').text(MULT_LABEL[r.mult] || '');
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 8).attr('y', cy + 11).attr('text-anchor', 'end').text(`−${PA.pct(r.stop)} / +${PA.pct(r.alvo)}`);
        let acc = 0;
        [['p_alvo', 'var(--color-ok)'], ['p_prazo', 'var(--cds-chart-muted)'], ['p_stop', 'var(--color-bad)']].forEach(([f, c]) => {
          const v = Math.max(0, Number(r[f]) || 0);
          const x0 = x(acc);
          const x1 = x(Math.min(100, acc + v));
          acc += v;
          if (x1 - x0 < 0.5) return;
          g.append('rect').attr('x', x0 + 1).attr('width', Math.max(0, x1 - x0 - 2)).attr('y', cy - 11).attr('height', 22).attr('rx', 3).style('fill', c);
          if (x1 - x0 > 34) {
            g.append('text').attr('class', 'pa-lbl pa-lbl-on').attr('x', (x0 + x1) / 2).attr('y', cy + 4).attr('text-anchor', 'middle').text(PA.pct(v).replace(',0%', '%'));
          }
        });
        g.append('rect').attr('x', 0).attr('width', width).attr('y', cy - rowH / 2).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => tip.show(ev, [
            `${MULT_LABEL[r.mult]}: stop −${PA.pct(r.stop)} (${PA.price(r.stop_price, tk)}), alvo +${PA.pct(r.alvo)} (${PA.price(r.alvo_price, tk)})`,
            `Alvo primeiro: ${PA.pct(r.p_alvo)} · stop primeiro: ${PA.pct(r.p_stop)} · nenhum: ${PA.pct(r.p_prazo)}`,
            `Para empatar com os custos, o alvo precisa vir primeiro em ${PA.pct(r.breakeven)} das vezes`,
            `Posição para arriscar 1% do capital: ${PA.num(r.pos_1pct, 1)}%`,
          ]))
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });

  // ------------------------------------------------------------ price chart
  dash.draw('price-legend', (el) => {
    el.replaceChildren(legend([
      [dash.colors[0], 'preço', 'line'], [dash.colors[1], 'média de 50 pregões', 'line'], [dash.colors[2], 'média de 200 pregões', 'line'],
      [dash.colors[0], 'faixa provável (10% a 90% dos casos)'], ['var(--color-bad)', 'stop', 'dash'], ['var(--color-ok)', 'alvo', 'dash'],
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
      const plan = planRow(tk.ticker, p.z, 1);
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
        .concat(plan ? [Number(plan.stop_price), Number(plan.alvo_price)] : []).filter((v) => v != null && Number.isFinite(v));
      const y = d3.scaleLinear().domain(d3.extent(vals)).nice();
      const yTicks = y.ticks(5);
      const svg = svgOf(width, h, `Preço de ${tk.ticker} no último ano com as médias de 50 e 200 pregões, a faixa provável até ${PA.zLabel(p.z, tk.cls)} e o stop e o alvo sugeridos`);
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
      // stop and target from today to the end of the horizon
      if (plan) {
        [[Number(plan.stop_price), 'var(--color-bad)', 'stop ' + PA.price(plan.stop_price, tk), 1], [Number(plan.alvo_price), 'var(--color-ok)', 'alvo ' + PA.price(plan.alvo_price, tk), -1]]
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
      const plan = planRow(tk.ticker, p.z, 1);
      const lastUseful = rows.find((r) => Number(r.p_up) < 3 && Number(r.p_down) < 3);
      const maxL = Math.max(10, lastUseful ? Number(lastUseful.level) : Number(rows[rows.length - 1].level), plan ? Math.ceil(Number(plan.alvo)) + 2 : 0);
      const shown = rows.filter((r) => Number(r.level) <= maxL);
      el.replaceChildren(legend([[dash.colors[0], 'tocar +X% (subir)', 'line'], [dash.colors[1], 'tocar −X% (cair)', 'line']]));
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 260);
      const h = Math.round(Math.max(220, Math.min(320, width * 0.6)));
      const m = { t: 12, r: 12, b: 36, l: 44 };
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
        [[Number(plan.stop), 'p_down', 'var(--color-bad)', 'stop'], [Number(plan.alvo), 'p_up', 'var(--color-ok)', 'alvo']].forEach(([lv, f, c, word]) => {
          if (lv > maxL) return;
          const pv = interp(f, lv);
          svg.append('line').attr('x1', x(lv)).attr('x2', x(lv)).attr('y1', y(pv)).attr('y2', h - m.b).style('stroke', c).attr('stroke-dasharray', '4 3');
          svg.append('circle').attr('cx', x(lv)).attr('cy', y(pv)).attr('r', 5).style('fill', c).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
          const label = `${word} ${word === 'stop' ? '−' : '+'}${PA.pct(lv)}: toca em ${PA.pct(pv)}`;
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
  dash.draw('years-chart', {
    mount: () => ({}),
    update: (el) => {
      const rows = (PA.rows('mom_years') || []).slice().sort((a, b) => a.year - b.year);
      if (!rows.length) { PA.empty(el, 'mom_years'); return; }
      el.replaceChildren(legend([[tone('COMPRAR'), '▲ terço superior (COMPRAR)'], [tone('EVITAR'), '▼ terço inferior (EVITAR)']]));
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const h = Math.round(Math.max(220, Math.min(300, width * 0.42)));
      const m = { t: 10, r: 8, b: 26, l: 42 };
      const x = d3.scaleBand().domain(rows.map((r) => r.year)).range([m.l, width - m.r]).paddingInner(0.25).paddingOuter(0.1);
      const inner = d3.scaleBand().domain(['superior', 'inferior']).range([0, x.bandwidth()]).paddingInner(0.12);
      const ext = d3.extent(rows.flatMap((r) => [Number(r.superior), Number(r.inferior), 0]));
      const y = d3.scaleLinear().domain(ext).nice().range([h - m.b, m.t]);
      const svg = svgOf(width, h, 'Retorno acima da média das ações, ano a ano, do terço de maior e do terço de menor momento de 12 meses');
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
    const card = (id, title, verdict, big, text, href) => {
      const [icon, word] = VERD[verdict];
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
      'de ganho de acerto (Brier) nas chances de subir, em ações. É o que move as chances e o stop deste painel.', '#teste-metodos'));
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
    if (!out.length) { PA.empty(el, 'mom_summary'); return; }
    el.replaceChildren(...out);
  });
})();
