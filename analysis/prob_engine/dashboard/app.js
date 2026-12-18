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
      sort: p.sort || 'p_up',
      vcls: p.vcls || 'Ação',
      rt: p.rt || 'up_5_20',
      sh: Number(p.sh ?? 60) || 60,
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
  PA.failed = (el, msg) => el.replaceChildren(PA.node('p', 'pa-small', msg || 'Não foi possível carregar estes dados.'));
})();

dash.calc('ranking', {
  inputs: ['snapshot', 'tickers', 'dist', 'mom_now'],
  title: 'Ranking no movimento e prazo escolhidos',
  description: 'Uma linha por ativo com as chances do movimento e prazo selecionados, o estágio, o percentil de momento de 12 meses entre as ações, a volatilidade e o resultado do teste fora da amostra.',
  fn: (snapshot, tickers, dist, mom_now) => {
    const p = dash.params() || {};
    const y = Number(p.y ?? 5) || 5;
    const z = Number(p.z ?? 20) || 20;
    const byTicker = new Map(tickers.map((t) => [t.ticker, t]));
    const closeUp = new Map(dist.filter((d) => Number(d.z) === z).map((d) => [d.ticker, d.p_close_up]));
    const mom = new Map(mom_now.map((m) => [m.ticker, m]));
    return snapshot
      .filter((r) => Number(r.y) === y && Number(r.z) === z)
      .map((r) => {
        const t = byTicker.get(r.ticker) || {};
        return {
          ticker: r.ticker, cls: r.cls, stage: t.stage ?? null,
          mom_pct: mom.get(r.ticker)?.pct ?? null, mom_third: mom.get(r.ticker)?.third ?? null,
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

dash.draw('asof', (el) => {
  const r = window.PA.find(window.PA.rows('tickers'), { ticker: '^BVSP' });
  el.textContent = r ? r.date.split('-').reverse().join('/') : '—';
});

dash.draw('n-forecasts', (el) => {
  const r = window.PA.find(window.PA.rows('validation_summary'), { metric: 'forecasts' });
  el.textContent = r ? window.PA.int(r.value) : '—';
});
