// Selected-asset drawings and the ranking table.
(function () {
  const PA = window.PA;
  const cur = () => {
    const p = PA.params();
    const tk = PA.find(PA.rows('tickers'), { ticker: p.ticker });
    const snap = PA.find(PA.rows('snapshot'), { ticker: p.ticker, y: p.y, z: p.z });
    return { p, tk, snap };
  };
  const W = (p) => ({ ticker: p.ticker, y: p.y, z: p.z });

  dash.draw('tk-name', (el) => {
    const { p, tk } = cur();
    el.textContent = tk ? (tk.ticker === PA.MK.idx ? `${PA.MK.idxName} (${PA.MK.idx})` : `${tk.ticker} · ${tk.cls}`) : p.ticker;
  });

  // Today's state as small chips: price, trend stage, volatility, RSI, drawdown, momentum.
  dash.draw('tk-state', (el) => {
    const { tk } = cur();
    if (!tk) { el.textContent = '—'; return; }
    const w = { ticker: tk.ticker };
    const chip = (...parts) => PA.node('span', 'pa-tag', ...parts);
    const m = PA.find(PA.rows('reco_now'), w);
    const volHi = Number(tk.vol_ann) > Number(tk.vol_hist);
    el.replaceChildren(
      chip('Fechamento ', PA.v(PA.price(tk.close, tk), 'tickers', 'close', w), ' em ', PA.v(PA.date(tk.date), 'tickers', 'date', w)),
      chip(PA.v(tk.stage || '—', 'tickers', 'stage', w)),
      chip('Volatilidade ', PA.v(PA.pct(tk.vol_ann), 'tickers', 'vol_ann', w), ' ao ano ', volHi ? '↑' : '↓', ' típica ', PA.v(PA.pct(tk.vol_hist), 'tickers', 'vol_hist', w)),
      chip('RSI ', PA.v(PA.num(tk.rsi, 1), 'tickers', 'rsi', w)),
      chip(PA.v(PA.spct(tk.dd52), 'tickers', 'dd52', w), ' da máxima de 52 semanas'),
      chip(PA.v(PA.spct(tk.ret20), 'tickers', 'ret20', w), ' em 20 pregões'),
      ...(m ? [chip(m.method === 'mom' ? 'Momento 12m: percentil ' : 'Nota do método: percentil ', PA.v(PA.int(m.pct), 'reco_now', 'pct', w))] : [])
    );
  });

  dash.draw('lbl-y', (el) => { el.textContent = PA.params().y + '%'; });
  dash.draw('lbl-z', (el) => {
    const { p, tk } = cur();
    el.textContent = PA.zLabel(p.z, tk && tk.cls);
  });

  const kpi = (dir) => (el) => {
    const { p, snap } = cur();
    el.replaceChildren(snap ? PA.v(PA.pct(snap['p_' + dir]), 'snapshot', 'p_' + dir, W(p)) : '—');
  };
  const band = (dir) => (el) => {
    const { p, snap } = cur();
    if (!snap) { el.textContent = '—'; return; }
    el.replaceChildren(
      'faixa ', PA.v(PA.pct(snap[`p_${dir}_lo`]), 'snapshot', `p_${dir}_lo`, W(p)),
      ' a ', PA.v(PA.pct(snap[`p_${dir}_hi`]), 'snapshot', `p_${dir}_hi`, W(p)),
      ' · em todos os dias: ', PA.v(PA.pct(snap['base_' + dir]), 'snapshot', 'base_' + dir, W(p))
    );
  };
  dash.draw('kpi-up', kpi('up'));
  dash.draw('kpi-down', kpi('down'));
  dash.draw('kpi-up-band', band('up'));
  dash.draw('kpi-down-band', band('down'));
  dash.draw('kpi-close', (el) => {
    const p = PA.params();
    const d = PA.find(PA.rows('dist'), { ticker: p.ticker, z: p.z });
    el.replaceChildren(d ? PA.v(PA.pct(d.p_close_up), 'dist', 'p_close_up', { ticker: p.ticker, z: p.z }) : '—');
  });

  // ---------------------------------------------------------------- narrative
  dash.draw('why', (el) => {
    const { p, tk, snap } = cur();
    const dist = PA.find(PA.rows('dist'), { ticker: p.ticker, z: p.z });
    const facs = (PA.rows('factors') || []).filter((r) => r.ticker === p.ticker && Number(r.z) === p.z);
    if (!tk || !snap) { el.textContent = '—'; return; }
    const w = W(p);
    const wt = { ticker: tk.ticker };
    const zl = PA.zLabel(p.z, tk.cls);
    const name = tk.ticker === PA.MK.idx ? 'o ' + PA.MK.idxName : tk.ticker;
    const out = [];

    out.push(PA.p(
      `${name.charAt(0).toUpperCase() + name.slice(1)} tem `, PA.v(PA.pct(snap.p_up), 'snapshot', 'p_up', w),
      ` de chance de subir ${p.y}% ou mais em algum momento dos próximos ${zl}, e `,
      PA.v(PA.pct(snap.p_down), 'snapshot', 'p_down', w), ` de chance de cair ${p.y}% ou mais no mesmo período. As duas coisas podem acontecer na mesma janela, por isso a soma pode passar de 100%.`
    ));

    if (tk.method === 'base') {
      out.push(PA.p(
        'De onde vem: é a frequência histórica do próprio ativo desde ', PA.v(tk.since.split('-').reverse().join('/'), 'tickers', 'since', wt),
        ', em ', PA.v(PA.int(tk.n_hist), 'tickers', 'n_hist', wt),
        ' pregões. Para FIIs, ajustar pela volatilidade de hoje piorou as previsões nos testes, então o número é a taxa histórica pura.'
      ));
    } else {
      const ratio = Number(tk.vol_ann) / Number(tk.vol_hist);
      const more = ratio > 1.1 ? 'mais' : ratio < 0.9 ? 'menos' : null;
      out.push(PA.p(
        'De onde vem: desde ', PA.v(tk.since.split('-').reverse().join('/'), 'tickers', 'since', wt), ', em ',
        PA.v(PA.int(tk.n_hist), 'tickers', 'n_hist', wt), ` pregões, ${name} tocou +${p.y}% dentro de ${zl} em `,
        PA.v(PA.pct(snap.base_up), 'snapshot', 'base_up', w), ' das vezes e −' + p.y + '% em ',
        PA.v(PA.pct(snap.base_down), 'snapshot', 'base_down', w),
        '. Esses movimentos foram reescalados para a volatilidade de hoje, ', PA.v(PA.pct(tk.vol_ann), 'tickers', 'vol_ann', wt),
        ' ao ano, contra ', PA.v(PA.pct(tk.vol_hist), 'tickers', 'vol_hist', wt), ' típica do ativo. ',
        more ? `Com o preço oscilando ${more} que o normal, movimentos de ${p.y}% ficam ${more} prováveis nos dois sentidos.`
             : 'Como a volatilidade está perto do normal, o ajuste muda pouco.',
        ' Esse ajuste foi o único que melhorou as previsões nos testes fora da amostra.'
      ));
    }

    out.push(PA.p(
      'Segunda opinião, situações parecidas: nos ', PA.v(PA.int(snap.analog_n), 'snapshot', 'analog_n', w),
      ' pregões históricos mais parecidos com hoje (cerca de ', PA.v(PA.int(snap.analog_ne), 'snapshot', 'analog_ne', w),
      ' episódios independentes, do próprio ativo e de outros da mesma classe), a frequência foi ',
      PA.v(PA.pct(snap.analog_up), 'snapshot', 'analog_up', w), ` para +${p.y}% e `,
      PA.v(PA.pct(snap.analog_down), 'snapshot', 'analog_down', w),
      ` para −${p.y}%. Nos testes, olhar situações parecidas não acertou mais que o número principal: use como contexto, não como sinal.`
    ));

    // Factors that differ most from the ticker's all-days rate (words only).
    const yk = p.y;
    const base = { up: Number(snap.base_up) / 100, down: Number(snap.base_down) / 100 };
    const scored = facs.map((f) => {
      const zs = ['up', 'down'].map((d) => {
        const r = Number(f[`${d}_${yk}`]) / 100;
        const b = base[d];
        const se = Math.sqrt(Math.max(b * (1 - b), 1e-4) / Math.max(Number(f.ne), 1));
        return (r - b) / se;
      });
      return { f, zs, score: Math.max(Math.abs(zs[0]), Math.abs(zs[1])) };
    }).sort((a, b) => b.score - a.score).slice(0, 3);
    if (scored.length) {
      out.push(PA.p(`Condições de hoje que mais se destacam no histórico de ${name} (${p.y}% em ${zl}):`));
      const ul = PA.node('ul');
      scored.forEach(({ f, zs, score }) => {
        const wf = { ticker: f.ticker, z: f.z, factor: f.factor };
        const word = (zz) => (zz > 2 ? 'acima' : zz < -2 ? 'abaixo' : 'perto');
        ul.append(PA.node('li', null,
          PA.v(f.bucket, 'factors', 'bucket', wf), ': subiu ', PA.v(PA.pct(f[`up_${yk}`]), 'factors', `up_${yk}`, wf),
          ` (${word(zs[0])} do normal) e caiu `, PA.v(PA.pct(f[`down_${yk}`]), 'factors', `down_${yk}`, wf),
          ` (${word(zs[1])} do normal), em `, PA.v(PA.int(f.ne), 'factors', 'ne', wf), ' episódios.',
          score < 2 ? ' Diferença pequena demais para não ser acaso.' : ''
        ));
      });
      out.push(ul);
    }

    if (dist) {
      out.push(PA.p(
        `Direção: ao fim de ${zl}, ${name} terminou acima do preço inicial em `,
        PA.v(PA.pct(dist.p_close_up), 'dist', 'p_close_up', { ticker: p.ticker, z: p.z }),
        ' das vezes. Nenhum método testado (estágio, RSI, momento, situações parecidas) previu a direção melhor que essa frequência.'
      ));
    }

    const rel = tk.reliability;
    if (rel && rel !== 'sem teste') {
      out.push(PA.p(
        'Confiança neste ativo: em ', PA.v(PA.int(tk.oos_months), 'tickers', 'oos_months', wt),
        ' meses de teste fora da amostra, o método ficou ', PA.v(rel, 'tickers', 'reliability', wt),
        ' (ganho de acerto de ', PA.v(PA.spct(tk.oos_bss), 'tickers', 'oos_bss', wt), ' sobre a frequência simples).'
      ));
    }
    if (tk.notes) {
      const n = PA.p('Dados: ', PA.v(tk.notes, 'tickers', 'notes', wt), '.');
      n.className = 'pa-warn';
      out.push(n);
    }
    el.replaceChildren(...out);
  });

  // ---------------------------------------------------------------- heat grids
  const grid = (dir) => (el) => {
    const p = PA.params();
    const rows = PA.rows('snapshot');
    const tk = PA.find(PA.rows('tickers'), { ticker: p.ticker });
    if (!rows) { el.textContent = PA.status('snapshot') === 'error' ? 'Falha ao carregar.' : '—'; return; }
    const mine = rows.filter((r) => r.ticker === p.ticker);
    if (!mine.length) { el.textContent = '—'; return; }
    const Ys = [3, 5, 10, 15, 20];
    const Zs = [5, 10, 20, 60];
    const color = dir === 'up' ? dash.colors[0] : dash.colors[1];
    const t = PA.node('table', 'pa-heat');
    t.append(PA.node('caption', null, dir === 'up' ? 'Chance de subir (linhas: movimento; colunas: prazo)' : 'Chance de cair (linhas: movimento; colunas: prazo)'));
    const head = PA.node('tr', null, PA.node('th', null, ''));
    Zs.forEach((z) => head.append(PA.node('th', null, PA.zLabel(z, tk && tk.cls).replace(' pregões', ' preg.'))));
    t.append(PA.node('thead', null, head));
    const body = PA.node('tbody');
    Ys.forEach((y) => {
      const tr = PA.node('tr', null, PA.node('th', 'pa-rowh', (dir === 'up' ? '+' : '−') + y + '%'));
      Zs.forEach((z) => {
        const r = mine.find((m) => Number(m.y) === y && Number(m.z) === z);
        const v = r ? Number(r['p_' + dir]) : NaN;
        const td = PA.node('td', y === p.y && z === p.z ? 'pa-sel' : null);
        td.style.background = `color-mix(in srgb, ${color} ${Number.isFinite(v) ? Math.round(6 + v * 0.5) : 0}%, transparent)`;
        td.append(r ? PA.v(PA.pct(v), 'snapshot', 'p_' + dir, { ticker: p.ticker, y, z }) : '—');
        td.tabIndex = 0;
        td.setAttribute('aria-label', `${dir === 'up' ? 'subir' : 'cair'} ${y}% em ${z}: ${PA.pct(v)}`);
        td.addEventListener('click', () => PA.setParams({ y, z }));
        td.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); PA.setParams({ y, z }); } });
        tr.append(td);
      });
      body.append(tr);
    });
    t.append(body);
    el.replaceChildren(t);
  };
  dash.draw('grid-up', grid('up'));
  dash.draw('grid-down', grid('down'));

  // ---------------------------------------------------------------- distribution
  dash.draw('dist-chart', {
    mount: (el) => ({ tip: null }),
    update: (el, made) => {
      const p = PA.params();
      const rows = (PA.rows('dist') || []).filter((r) => r.ticker === p.ticker).sort((a, b) => a.z - b.z);
      const tk = PA.find(PA.rows('tickers'), { ticker: p.ticker });
      if (!rows.length) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('dist') === 'error' ? 'Falha ao carregar.' : '—')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const width = Math.max(el.clientWidth, 280);
      const rowH = 44;
      const m = { t: 8, r: 22, b: 28, l: 84 };
      const h = m.t + m.b + rowH * rows.length;
      const lo = d3.min(rows, (r) => Number(r.q10));
      const hi = d3.max(rows, (r) => Number(r.q90));
      const x = d3.scaleLinear().domain([Math.min(lo, 0), Math.max(hi, 0)]).nice().range([m.l, width - m.r]);
      const svg = d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img')
        .attr('aria-label', `Faixa de retornos de ${p.ticker} ao fim de cada prazo`);
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor(width / 90))).tickFormat((v) => PA.spct(v, 1).replace(',0%', '%')));
      svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b)
        .style('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '3 3');
      const c = dash.colors[0];
      rows.forEach((r, i) => {
        const cy = m.t + rowH * i + rowH / 2;
        const g = svg.append('g');
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 8).attr('y', cy + 4).attr('text-anchor', 'end').text(PA.zLabel(r.z, tk && tk.cls));
        g.append('line').attr('x1', x(r.q10)).attr('x2', x(r.q90)).attr('y1', cy).attr('y2', cy).style('stroke', c).attr('stroke-width', 2).attr('stroke-linecap', 'round');
        g.append('rect').attr('x', x(r.q25)).attr('width', Math.max(2, x(r.q75) - x(r.q25))).attr('y', cy - 6).attr('height', 12).attr('rx', 4).style('fill', c).style('fill-opacity', 0.55);
        g.append('circle').attr('cx', x(r.q50)).attr('cy', cy).attr('r', 5).style('fill', c).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
        g.append('text').attr('class', 'pa-lbl').attr('x', x(r.q50)).attr('y', cy - 10).attr('text-anchor', 'middle').text('mediana ' + PA.spct(r.q50));
        g.append('rect').attr('x', m.l).attr('width', width - m.l - m.r).attr('y', cy - rowH / 2).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => tip.show(ev, [PA.zLabel(r.z, tk && tk.cls), `10% piores: até ${PA.spct(r.q10)}`, `metade central: ${PA.spct(r.q25)} a ${PA.spct(r.q75)}`, `mediana: ${PA.spct(r.q50)}`, `10% melhores: a partir de ${PA.spct(r.q90)}`]))
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });

  // ---------------------------------------------------------------- setups
  dash.draw('setups', (el) => {
    const p = PA.params();
    const rows = (PA.rows('setups') || []).filter((r) => r.ticker === p.ticker).sort((a, b) => a.z - b.z || a.alvo - b.alvo || a.stop - b.stop);
    const tk = PA.find(PA.rows('tickers'), { ticker: p.ticker });
    if (!rows.length) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('setups') === 'error' ? 'Falha ao carregar.' : '—')); return; }
    const t = PA.node('table', 'pa-table');
    const hd = ['Alvo', 'Stop', 'Prazo', 'Bate o alvo antes', 'Bate o stop antes', 'Nenhum no prazo', 'Precisa bater o alvo em', 'Retorno esperado', 'Mesmo setup, todos os dias'];
    t.append(PA.node('thead', null, PA.node('tr', null, hd.map((h, i) => PA.node('th', i > 2 ? 'pa-num' : null, h)))));
    const body = PA.node('tbody');
    rows.forEach((r) => {
      const w = { ticker: r.ticker, alvo: r.alvo, stop: r.stop, z: r.z };
      const td = (txt, f, num = true) => PA.node('td', num ? 'pa-num' : null, PA.v(txt, 'setups', f, w));
      const tr = PA.node('tr', null,
        td('+' + r.alvo + '%', 'alvo', false), td(r.stop + '%', 'stop', false), td(PA.zLabel(r.z, tk && tk.cls), 'z', false),
        td(PA.pct(r.p_alvo), 'p_alvo'), td(PA.pct(r.p_stop), 'p_stop'), td(PA.pct(r.p_prazo), 'p_prazo'),
        td(PA.pct(r.breakeven), 'breakeven'), td(PA.spct(r.ev, 2), 'ev'), td(PA.spct(r.ev_base, 2), 'ev_base'));
      tr.style.cursor = 'default';
      body.append(tr);
    });
    t.append(body);
    el.replaceChildren(t);
  });

  // ---------------------------------------------------------------- factors
  dash.draw('factors', (el) => {
    const p = PA.params();
    const facs = (PA.rows('factors') || []).filter((r) => r.ticker === p.ticker && Number(r.z) === p.z);
    const snap = PA.find(PA.rows('snapshot'), { ticker: p.ticker, y: p.y, z: p.z });
    if (!facs.length || !snap) { el.replaceChildren(PA.node('p', 'pa-small', PA.status('factors') === 'error' ? 'Falha ao carregar.' : 'Sem histórico suficiente para este prazo.')); return; }
    const t = PA.node('table', 'pa-table');
    t.append(PA.node('thead', null, PA.node('tr', null,
      PA.node('th', null, 'Condição'), PA.node('th', null, 'Hoje'), PA.node('th', 'pa-num', `Subiu ${p.y}%`),
      PA.node('th', 'pa-num', `Caiu ${p.y}%`), PA.node('th', 'pa-num', 'Pregões'), PA.node('th', 'pa-num', 'Episódios'))));
    const body = PA.node('tbody');
    const w0 = W(p);
    body.append(PA.node('tr', null, PA.node('td', null, 'Todos os dias'), PA.node('td', 'pa-muted', 'referência'),
      PA.node('td', 'pa-num', PA.v(PA.pct(snap.base_up), 'snapshot', 'base_up', w0)),
      PA.node('td', 'pa-num', PA.v(PA.pct(snap.base_down), 'snapshot', 'base_down', w0)),
      PA.node('td', 'pa-num', '—'), PA.node('td', 'pa-num', '—')));
    facs.forEach((f) => {
      const w = { ticker: f.ticker, z: f.z, factor: f.factor };
      body.append(PA.node('tr', null,
        PA.node('td', null, PA.v(f.factor_label, 'factors', 'factor_label', w)),
        PA.node('td', null, PA.v(f.bucket, 'factors', 'bucket', w)),
        PA.node('td', 'pa-num', PA.v(PA.pct(f['up_' + p.y]), 'factors', 'up_' + p.y, w)),
        PA.node('td', 'pa-num', PA.v(PA.pct(f['down_' + p.y]), 'factors', 'down_' + p.y, w)),
        PA.node('td', 'pa-num', PA.v(PA.int(f.n), 'factors', 'n', w)),
        PA.node('td', 'pa-num', PA.v(PA.int(f.ne), 'factors', 'ne', w))));
    });
    t.append(body);
    el.replaceChildren(t);
  });

  // ---------------------------------------------------------------- ranking table
  dash.draw('ranking-body', (tb) => {
    const p = PA.params();
    const d = dash.data('ranking');
    if (d.status !== 'ok' || !Array.isArray(d.data)) {
      tb.replaceChildren(PA.node('tr', null, Object.assign(PA.node('td', null, d.status === 'error' ? 'Falha ao carregar.' : '—'), { colSpan: 12 })));
      return;
    }
    let rows = d.data.filter((r) => (!p.cls || r.cls === p.cls) && (!p.reco || r.reco === p.reco));
    const key = p.sort;
    const num = (v) => (v === null || v === undefined || v === '' || Number.isNaN(Number(v)) ? null : Number(v));
    rows = [...rows].sort((a, b) => {
      if (key === 'ticker') return d3.ascending(a.ticker, b.ticker);
      const x = num(a[key]);
      const y = num(b[key]);
      if (x === null || y === null) return (x === null) - (y === null) || d3.ascending(a.ticker, b.ticker);
      return y - x || d3.ascending(a.ticker, b.ticker);
    });
    // What today's rule (the card in tab Hoje) does with the asset: buys it, or its place in the rule's order, or why it is out.
    const hoje = (r) => {
      if (r.hoje_compra === true) {
        return [PA.node('b', null, '✓ compra, ', PA.pct(r.hoje_peso)), PA.node('div', 'pa-small', `${PA.int(r.hoje_pos)}ª na ordem · nota ${PA.int(r.hoje_nota)}`)];
      }
      if (r.hoje_pos !== null && r.hoje_pos !== undefined) {
        return [`${PA.int(r.hoje_pos)}ª · nota ${PA.int(r.hoje_nota)}`, PA.node('div', 'pa-small', r.hoje_motivo || '')];
      }
      return [PA.node('span', 'pa-muted', 'fora'), PA.node('div', 'pa-small', r.hoje_motivo || (r.cls === 'Ação' ? '' : 'não é ação'))];
    };
    tb.replaceChildren(...rows.map((r) => {
      const tr = PA.node('tr', r.ticker === p.ticker ? 'pa-sel' : null,
        PA.node('td', null, r.ticker), PA.node('td', 'pa-wrap', ...hoje(r)), PA.node('td', 'pa-muted', r.reco ? String(r.reco).toLowerCase() : '—'), PA.node('td', null, r.cls), PA.node('td', null, r.stage ?? '—'),
        PA.node('td', 'pa-num', r.mom_pct === null ? '—' : PA.int(r.mom_pct)),
        PA.node('td', 'pa-num', PA.pct(r.p_up)), PA.node('td', 'pa-num', PA.pct(r.p_down)),
        PA.node('td', 'pa-num', PA.pct(r.close_up)), PA.node('td', 'pa-num', r.stop === null ? '—' : '−' + PA.pct(r.stop)),
        PA.node('td', 'pa-num', PA.pct(r.vol_ann)),
        PA.node('td', null, r.reliability ?? '—'));
      tr.setAttribute('data-key', PA.enc(r.ticker));
      tr.tabIndex = 0;
      const pick = () => {
        PA.setParams({ ticker: r.ticker });
        PA.scrollToAsset();
      };
      tr.addEventListener('click', pick);
      tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') pick(); });
      return tr;
    }));
  });
})();
