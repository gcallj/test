// Shared helpers, the ranking calc and the page controls.
(function () {
  const loc = d3.formatLocale({ decimal: ',', thousands: '.', grouping: [3], currency: ['R$ ', ''], minus: '-' });
  const f1 = loc.format('.1f');
  const f2 = loc.format('.2f');
  const fInt = loc.format(',d');
  const f3 = loc.format('.3f');
  const PA = (window.PA = {});
  const ok = (v) => v !== null && v !== undefined && v !== '' && !Number.isNaN(Number(v));

  PA.pct = (v) => (ok(v) ? f1(Number(v)) + '%' : '—');
  PA.pp = (v) => (ok(v) ? (Number(v) > 0 ? '+' : '') + f2(Number(v)) + ' p.p.' : '—');
  PA.spct = (v, d = 1) => (ok(v) ? (Number(v) > 0 ? '+' : '') + (d === 2 ? f2 : f1)(Number(v)) + '%' : '—');
  PA.num = (v, d = 2) => (ok(v) ? (d === 1 ? f1 : d === 3 ? f3 : f2)(Number(v)) : '—');
  PA.int = (v) => (ok(v) ? fInt(Math.round(Number(v))) : '—');
  PA.money = (v) => (ok(v) ? f2(Number(v)) : '—');

  PA.enc = (s) => String(s).replace(/%/g, '%25').replace(/&/g, '%26').replace(/=/g, '%3D');
  PA.where = (obj) => Object.entries(obj).map(([k, v]) => PA.enc(k) + '=' + PA.enc(v)).join('&');

  // A marked value: the smallest element that shows a number from a dataset.
  PA.v = (text, source, field, where) => {
    const s = document.createElement('span');
    s.className = 'pa-v';
    s.textContent = text;
    s.setAttribute('data-source', source);
    s.setAttribute('data-field', field);
    if (where) s.setAttribute('data-where', PA.where(where));
    return s;
  };
  PA.node = (tag, cls, ...parts) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    parts.flat().forEach((x) => n.append(typeof x === 'string' ? document.createTextNode(x) : x));
    return n;
  };
  PA.p = (...parts) => PA.node('p', null, ...parts);

  PA.params = () => {
    const p = dash.params() || {};
    return {
      y: Number(p.y ?? 5) || 5,
      z: Number(p.z ?? 20) || 20,
      ticker: p.ticker || 'PETR4',
      cls: p.cls ?? '',
      sort: p.sort || 'mom_pct',
      vcls: p.vcls || 'Ação',
      rt: p.rt || 'up_5_20',
      sh: Number(p.sh ?? 60) || 60,
      reco: p.reco ?? '',
    };
  };
  PA.rows = (id) => {
    const d = dash.data(id);
    return d.status === 'ok' && Array.isArray(d.data) ? d.data : null;
  };
  PA.status = (id) => dash.data(id).status;
  PA.find = (rows, cond) => (rows || []).find((r) => Object.entries(cond).every(([k, v]) => String(r[k]) === String(v)));
  PA.zLabel = (z, cls) => (cls === 'Cripto' ? `${z} dias` : `${z} pregões`);

  // A tooltip living inside a chart's own drawing.
  PA.tip = (host) => {
    const t = document.createElement('div');
    t.className = 'pa-tip';
    t.hidden = true;
    host.append(t);
    return {
      show(ev, lines) {
        t.replaceChildren(...lines.map((l) => PA.node('div', null, l)));
        t.hidden = false;
        const box = host.getBoundingClientRect();
        let x = ev.clientX - box.left + 12;
        const y = ev.clientY - box.top + 12;
        const w = t.offsetWidth;
        if (x + w > host.clientWidth) x = Math.max(0, ev.clientX - box.left - w - 12);
        t.style.left = x + 'px';
        t.style.top = y + 'px';
      },
      hide() { t.hidden = true; },
    };
  };
  // Widths of labels as the page draws them, from a throwaway svg inside the drawing.
  PA.measure = (host, texts, cls = 'pa-lbl') => {
    const svg = d3.select(host).append('svg').attr('width', 1).attr('height', 1)
      .style('position', 'absolute').style('left', '0').style('top', '0').style('visibility', 'hidden');
    const out = texts.map((t) => svg.append('text').attr('class', cls).text(t).node().getComputedTextLength());
    svg.remove();
    return out;
  };
  // Where a row chart's left labels go: beside the rows when they fit, else above each row.
  // lines: one [line1, line2] per row. right: room the right-hand labels need.
  PA.rowFit = (host, width, lines, { rowH = 44, right = 0, cls = 'pa-lbl', minPlot = 110 } = {}) => {
    const w = Math.max(0, ...PA.measure(host, lines.flat().filter(Boolean), cls));
    const two = lines.some((x) => x && x[1]);
    if (w + 12 <= width * 0.45 && width - w - 12 - right >= minPlot) {
      return { above: false, l: Math.ceil(w) + 12, rowH, top: 0,
        cy: (y0) => y0 + rowH / 2, ly: (y0, k) => y0 + rowH / 2 + (k ? 11 : -2) };
    }
    const top = two ? 28 : 15;
    return { above: true, l: 0, rowH: rowH - 8 + top, top,
      cy: (y0) => y0 + top + (rowH - 8) / 2, ly: (y0, k) => y0 + (k ? 24 : 11) };
  };
  PA.failed = (el, msg) => el.replaceChildren(PA.node('p', 'pa-small', msg || 'Não foi possível carregar estes dados.'));
  PA.date = (iso) => (iso ? String(iso).split('-').reverse().join('/') : '—');
  // Prices: R$ for B3, US$ for crypto, plain points for the index.
  PA.price = (v, tk) => {
    if (!ok(v)) return '—';
    const n = Number(v);
    const body = n >= 1000 ? fInt(Math.round(n)) : n >= 1 ? f2(n) : loc.format('.4f')(n);
    if (tk && tk.ticker === '^BVSP') return body;
    return (tk && tk.cls === 'Cripto' ? 'US$ ' : 'R$ ') + body;
  };
  // Today's recommendation: icon + word, never color alone.
  PA.RECO = {
    COMPRAR: { icon: '▲', word: 'COMPRAR', tone: 'ok' },
    NEUTRO: { icon: '●', word: 'NEUTRO', tone: 'muted' },
    EVITAR: { icon: '▼', word: 'EVITAR', tone: 'bad' },
    'SEM SINAL': { icon: '–', word: 'SEM SINAL', tone: 'muted' },
  };
  PA.RECO_COLOR = { ok: 'var(--color-ok)', bad: 'var(--color-bad)', muted: 'var(--cds-chart-muted)' };
  PA.badge = (reco, big) => {
    const r = PA.RECO[reco] || PA.RECO['SEM SINAL'];
    const b = PA.node('span', 'pa-badge' + (big ? ' pa-badge-lg' : ''), PA.node('span', 'pa-badge-icon', r.icon), r.word);
    b.setAttribute('data-tone', r.tone);
    return b;
  };
  PA.scrollToAsset = () => {
    if (PA.openTab && PA.openTab('ativo')) return;
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.querySelectorAll('#ativo').forEach((s) => s.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' }));
  };
  PA.empty = (el, id, msg) => el.replaceChildren(PA.node('p', 'pa-small', PA.status(id) === 'error' ? 'Falha ao carregar.' : (msg || '—')));
})();

// Recommendation per asset. Only the rule that held up in the tests is used:
// 12-month momentum (skipping the last month) among stocks.
dash.calc('reco', {
  inputs: ['tickers', 'mom_now'],
  title: 'Recomendação de hoje por ativo',
  description: 'COMPRAR = ação no terço de maior momento de 12 meses (sem o último mês) no último pregão; NEUTRO = terço do meio; EVITAR = terço de menor momento. FIIs, cripto, o índice e ações sem 12 meses de preços ficam SEM SINAL: para eles nenhum sinal testado funcionou ou não houve teste.',
  fn: (tickers, mom_now) => {
    const byTicker = new Map(mom_now.map((m) => [m.ticker, m]));
    return tickers.map((t) => {
      const m = byTicker.get(t.ticker);
      const reco = !m ? 'SEM SINAL' : m.third === 'superior' ? 'COMPRAR' : m.third === 'inferior' ? 'EVITAR' : 'NEUTRO';
      return {
        ticker: t.ticker, cls: t.cls, reco,
        third: m ? m.third : null, pct: m ? m.pct : null, mom_12m: m ? m.mom_12m : null,
      };
    });
  },
});

// The market at a glance, from the per-asset rows.
dash.calc('mercado', {
  inputs: ['tickers', 'reco'],
  title: 'Mercado hoje',
  description: 'Ibovespa no último pregão, quantas ações (sem o índice) fecharam acima da própria média de 200 pregões, quantas há em cada recomendação e a volatilidade mediana das ações hoje contra a típica de cada uma.',
  fn: (tickers, reco) => {
    const stocks = tickers.filter((t) => t.cls === 'Ação' && t.ticker !== '^BVSP');
    const ibov = tickers.find((t) => t.ticker === '^BVSP') || {};
    const median = (xs) => {
      const v = xs.map(Number).filter(Number.isFinite).sort((a, b) => a - b);
      if (!v.length) return null;
      const h = Math.floor(v.length / 2);
      return v.length % 2 ? v[h] : (v[h - 1] + v[h]) / 2;
    };
    const above = stocks.filter((t) => Number(t.dist_ma200) > 0).length;
    const n = (r) => reco.filter((x) => x.reco === r && x.cls === 'Ação').length;
    return [{
      date: ibov.date ?? null,
      ibov_close: ibov.close ?? null,
      ibov_dist_ma200: ibov.dist_ma200 ?? null,
      ibov_ret20: ibov.ret20 ?? null,
      ibov_stage: ibov.stage ?? null,
      n_acoes: stocks.length,
      acima_mm200: above,
      pct_acima_mm200: stocks.length ? Math.round((1000 * above) / stocks.length) / 10 : null,
      n_comprar: n('COMPRAR'),
      n_neutro: n('NEUTRO'),
      n_evitar: n('EVITAR'),
      vol_mediana: median(stocks.map((t) => t.vol_ann)),
      vol_tipica_mediana: median(stocks.map((t) => t.vol_hist)),
    }];
  },
});

dash.calc('ranking', {
  inputs: ['snapshot', 'tickers', 'dist', 'mom_now', 'reco', 'plan'],
  title: 'Ranking no movimento e prazo escolhidos',
  description: 'Uma linha por ativo com a recomendação de hoje, as chances do movimento e prazo selecionados, o estágio, o percentil de momento de 12 meses entre as ações, o stop de proteção opcional para o prazo (1,5 desvio-padrão do retorno do prazo), a volatilidade e o resultado do teste fora da amostra.',
  fn: (snapshot, tickers, dist, mom_now, reco, plan) => {
    const p = dash.params() || {};
    const y = Number(p.y ?? 5) || 5;
    const z = Number(p.z ?? 20) || 20;
    const byTicker = new Map(tickers.map((t) => [t.ticker, t]));
    const closeUp = new Map(dist.filter((d) => Number(d.z) === z).map((d) => [d.ticker, d.p_close_up]));
    const mom = new Map(mom_now.map((m) => [m.ticker, m]));
    const rec = new Map(reco.map((r) => [r.ticker, r.reco]));
    const stop = new Map(plan.filter((r) => Number(r.z) === z && r.default === true).map((r) => [r.ticker, r.stop]));
    return snapshot
      .filter((r) => Number(r.y) === y && Number(r.z) === z)
      .map((r) => {
        const t = byTicker.get(r.ticker) || {};
        return {
          ticker: r.ticker, cls: r.cls, stage: t.stage ?? null,
          mom_pct: mom.get(r.ticker)?.pct ?? null, mom_third: mom.get(r.ticker)?.third ?? null,
          reco: rec.get(r.ticker) ?? null, stop: stop.get(r.ticker) ?? null,
          p_up: r.p_up, p_down: r.p_down, close_up: closeUp.get(r.ticker) ?? null,
          vol_ann: t.vol_ann ?? null, reliability: t.reliability ?? null,
        };
      });
  },
});

dash.calc('mom_now_resumo', {
  inputs: ['mom_now'],
  title: 'Resumo do ranking de momento de hoje',
  description: 'Quantas ações entraram no ranking de momento de 12 meses no último pregão, quantas há em cada terço e o maior momento dentro do terço inferior (o corte).',
  fn: (mom_now) => {
    if (!mom_now.length) return [];
    const third = (t) => mom_now.filter((r) => r.third === t);
    const low = third('inferior');
    return [{
      date: mom_now[0].date,
      n_ranked: mom_now.length,
      n_inferior: low.length,
      n_meio: third('meio').length,
      n_superior: third('superior').length,
      corte: low.length ? Math.max(...low.map((r) => Number(r.mom_12m))) : null,
    }];
  },
});

// Controls: listen, and keep each select showing the value in use.
(function () {
  const bind = (id, name, conv) =>
    document.querySelectorAll('#' + id).forEach((sel) => {
      sel.addEventListener('change', () => dash.setParams({ [name]: conv(sel.value) }));
    });
  bind('sel-y', 'y', Number);
  bind('sel-z', 'z', Number);
  bind('sel-cls', 'cls', (v) => v);
  bind('sel-sort', 'sort', (v) => v);
  bind('sel-vcls', 'vcls', (v) => v);
  bind('sel-rt', 'rt', (v) => v);
  bind('sel-sh', 'sh', Number);
  bind('sel-reco', 'reco', (v) => v);
  dash.onData(() => {
    const p = window.PA.params();
    const sync = (id, v) =>
      document.querySelectorAll('#' + id).forEach((s) => {
        if (document.activeElement !== s) s.value = String(v);
      });
    sync('sel-y', p.y);
    sync('sel-z', p.z);
    sync('sel-cls', p.cls);
    sync('sel-sort', p.sort);
    sync('sel-vcls', p.vcls);
    sync('sel-rt', p.rt);
    sync('sel-sh', p.sh);
    sync('sel-reco', p.reco);
  });
})();

dash.draw('ticker-select', (sel) => {
  const PA = window.PA;
  const rows = PA.rows('tickers');
  const p = PA.params();
  if (!rows) { sel.replaceChildren(new Option(p.ticker, p.ticker)); return; }
  const groups = d3.group([...rows].sort((a, b) => d3.ascending(a.ticker, b.ticker)), (r) => r.cls);
  const kids = [];
  for (const cls of ['Ação', 'FII', 'Cripto']) {
    const g = groups.get(cls);
    if (!g) continue;
    const og = document.createElement('optgroup');
    og.label = cls === 'Ação' ? 'Ações e índice' : cls === 'FII' ? 'FIIs' : 'Cripto';
    g.forEach((r) => og.append(new Option(r.ticker === '^BVSP' ? '^BVSP (Ibovespa)' : r.ticker, r.ticker)));
    kids.push(og);
  }
  sel.replaceChildren(...kids);
  sel.value = p.ticker;
  sel.onchange = () => dash.setParams({ ticker: sel.value });
});

dash.draw('n-forecasts', (el) => {
  const r = window.PA.find(window.PA.rows('validation_summary'), { metric: 'forecasts' });
  el.textContent = r ? window.PA.int(r.value) : '—';
});
