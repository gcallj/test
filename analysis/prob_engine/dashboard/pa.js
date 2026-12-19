// Shared helpers of both dashboards (window.PA): number formats, marked values,
// tooltips, row fitting for charts. The B3 page's own parts are in app.js.
(function () {
  const loc = d3.formatLocale({ decimal: ',', thousands: '.', grouping: [3], currency: ['R$ ', ''], minus: '-' });
  const f1 = loc.format('.1f');
  const f2 = loc.format('.2f');
  const fInt = loc.format(',d');
  const f3 = loc.format('.3f');
  const PA = (window.PA = {});
  const ok = (v) => v !== null && v !== undefined && v !== '' && !Number.isNaN(Number(v));

  // The market the reader picked (the "mk" filter: B3 or SE). One page holds
  // both: every dataset row carries its market in "mk", and PA.rows keeps the
  // picked market's rows.
  const MARKETS = {
    B3: { code: 'B3', name: 'B3', na: 'na B3', idx: '^BVSP', idxName: 'Ibovespa', idxShort: 'IBOV', series: 'Ibovespa', cash: 'CDI',
      period: '2011–2026', subs: ['2011–2018', '2019–2026'], defTicker: 'PETR4', cur: (b) => 'R$ ' + b,
      momTest: 8, classes: ['Ação', 'FII', 'Cripto'], s: 'search4', test: 14, nRules: 68 },
    SE: { code: 'SE', name: 'Suécia', na: 'na Suécia', idx: '^OMX', idxName: 'OMXS30', idxShort: 'OMXS30', series: 'A média das ações da lista', cash: 'juro do Riksbank',
      period: '2003–2026', subs: ['2003–2010', '2011–2018', '2019–2026'], defTicker: 'VOLV-B', cur: (b) => b + ' kr',
      momTest: 9, classes: ['Ação'], s: 'search5', test: 15, nRules: 102 },
  };
  PA.MARKETS = MARKETS;
  const mkNow = () => ((window.dash && dash.params && (dash.params() || {}).mk) === 'SE' ? 'SE' : 'B3');
  Object.defineProperty(PA, 'MK', { get: () => MARKETS[mkNow()], enumerable: true });
  // For scripts that keep the market in a constant: always the one shown now.
  PA.mk = new Proxy({}, { get: (_, k) => PA.MK[k] });
  // Filters that belong to one market (a Swedish ticker means nothing on the B3).
  const PER_MK = ['ticker', 'metodo', 'carteira'];
  const key = (k) => (mkNow() === 'SE' && PER_MK.includes(k) ? 'se_' + k : k);
  PA.setParams = (o) => dash.setParams(Object.fromEntries(Object.entries(o).map(([k, v]) => [key(k), v])));

  PA.pct = (v) => (ok(v) ? f1(Number(v)) + '%' : '—');
  PA.pp = (v) => (ok(v) ? (Number(v) > 0 ? '+' : '') + f2(Number(v)) + ' p.p.' : '—');
  PA.spct = (v, d = 1) => (ok(v) ? (Number(v) > 0 ? '+' : '') + (d === 2 ? f2 : f1)(Number(v)) + '%' : '—');
  PA.num = (v, d = 2) => (ok(v) ? (d === 1 ? f1 : d === 3 ? f3 : f2)(Number(v)) : '—');
  PA.int = (v) => (ok(v) ? fInt(Math.round(Number(v))) : '—');
  PA.money = (v) => (ok(v) ? f2(Number(v)) : '—');

  PA.enc = (s) => String(s).replace(/%/g, '%25').replace(/&/g, '%26').replace(/=/g, '%3D');
  PA.where = (obj) => Object.entries(obj).map(([k, v]) => PA.enc(k) + '=' + PA.enc(v)).join('&');
  // Rows of both markets share a dataset, so a mark names the market too.

  // A marked value: the smallest element that shows a number from a dataset.
  PA.v = (text, source, field, where) => {
    const s = document.createElement('span');
    s.className = 'pa-v';
    s.textContent = text;
    s.setAttribute('data-source', source);
    s.setAttribute('data-field', field);
    if (where) s.setAttribute('data-where', PA.where({ mk: PA.MK.code, ...where }));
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
      ticker: p[key('ticker')] || PA.MK.defTicker,
      cls: p.cls ?? '',
      sort: p.sort || 'hoje_ord',
      vcls: p.vcls || 'Ação',
      rt: p.rt || 'up_5_20',
      sh: Number(p.sh ?? 60) || 60,
      reco: p.reco ?? '',
      metodo: p[key('metodo')] || '',
      carteira: p[key('carteira')] || '',
      mk: PA.MK.code,
      pk_sort: p.pk_sort || '',
      pk_mm200: p.pk_mm200,
      pk_stage: p.pk_stage,
      pk_acao: p.pk_acao,
    };
  };
  const kept = new Map();
  PA.rows = (id) => {
    const d = dash.data(id);
    if (d.status !== 'ok' || !Array.isArray(d.data)) return null;
    const mk = PA.MK.code;
    const c = kept.get(id);
    if (c && c.src === d.data && c.mk === mk) return c.rows;
    const rows = d.data.length && d.data[0] && 'mk' in d.data[0] ? d.data.filter((r) => r.mk === mk) : d.data;
    kept.set(id, { src: d.data, mk, rows });
    return rows;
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
  // Prices: the market's currency (R$ on the B3, kr in Sweden), US$ for crypto, plain points for the index.
  PA.price = (v, tk) => {
    if (!ok(v)) return '—';
    const n = Number(v);
    const body = n >= 1000 ? fInt(Math.round(n)) : n >= 1 ? f2(n) : loc.format('.4f')(n);
    if (tk && tk.ticker === PA.MK.idx) return body;
    return tk && tk.cls === 'Cripto' ? 'US$ ' + body : PA.MK.cur(body);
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

  // The market switch: show the picked market's marked parts, hide the other's.
  dash.onData(() => {
    const mk = mkNow();
    document.querySelectorAll('[data-mk]').forEach((e) => { e.hidden = e.getAttribute('data-mk') !== mk; });
    document.querySelectorAll('[data-mk-set]').forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute('data-mk-set') === mk)));
  });
  document.querySelectorAll('[data-mk-set]').forEach((b) => b.addEventListener('click', () => dash.setParams({ mk: b.getAttribute('data-mk-set') })));
})();
