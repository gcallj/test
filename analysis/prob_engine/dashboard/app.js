// The computed datasets and the controls of the dashboard (B3 and Sweden in
// one page); the shared helpers (window.PA) are in pa.js. Every stored row
// carries its market in "mk": each calc keeps the market picked now and
// marks its rows with it.
const ownRows = (rows) => {
  const mk = window.PA.MK.code;
  return rows.filter((r) => !r || !('mk' in r) || r.mk === mk);
};

// Recommendation per asset, by the market's method (reco_now, from the
// report): on the B3, the 12-month momentum third of the GA's ranking; in
// Sweden, whether the month's portfolio of the approved method holds it.
dash.calc('reco', {
  inputs: ['tickers', 'reco_now'],
  title: 'Recomendação de hoje por ativo',
  description: 'Uma linha por ativo com a recomendação do método do painel (reco_now). Ativos sem nota no método (FIIs, cripto, o índice, ações com pouco histórico) ficam SEM SINAL.',
  fn: (tickers, reco_now) => {
    const mk = window.PA.MK.code;
    const byTicker = new Map(ownRows(reco_now).map((m) => [m.ticker, m]));
    return ownRows(tickers).map((t) => {
      const m = byTicker.get(t.ticker);
      return {
        mk, ticker: t.ticker, cls: t.cls, reco: m ? m.reco : 'SEM SINAL', group: m ? m.group : null,
        pct: m ? m.pct : null, score: m ? m.score : null, rank: m ? m.rank : null, method: m ? m.method : null,
      };
    });
  },
});

// The market at a glance, from the per-asset rows.
dash.calc('mercado', {
  inputs: ['tickers', 'reco'],
  title: 'Mercado hoje',
  description: 'O índice do mercado no último pregão, quantas ações (sem o índice) fecharam acima da própria média de 200 pregões, quantas há em cada recomendação e a volatilidade mediana das ações hoje contra a típica de cada uma.',
  fn: (tickers, reco) => {
    const idx = window.PA.MK.idx;
    const own = ownRows(tickers);
    reco = ownRows(reco);
    const stocks = own.filter((t) => t.cls === 'Ação' && t.ticker !== idx);
    const ibov = own.find((t) => t.ticker === idx) || {};
    const median = (xs) => {
      const v = xs.map(Number).filter(Number.isFinite).sort((a, b) => a - b);
      if (!v.length) return null;
      const h = Math.floor(v.length / 2);
      return v.length % 2 ? v[h] : (v[h - 1] + v[h]) / 2;
    };
    const above = stocks.filter((t) => Number(t.dist_ma200) > 0).length;
    const n = (r) => reco.filter((x) => x.reco === r && x.cls === 'Ação').length;
    return [{
      mk: window.PA.MK.code,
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
  inputs: ['snapshot', 'tickers', 'dist', 'reco', 'plan', 'today_rule'],
  title: 'Ranking no movimento e prazo escolhidos',
  description: 'Uma linha por ativo com o que a regra de hoje (o cartão da aba Hoje) faz com ele (posição, nota, compra ou motivo de ficar fora), o sinal do método anterior, as chances do movimento e prazo selecionados, o estágio, o percentil do ativo na nota do método do painel, o stop de proteção opcional para o prazo (1,5 desvio-padrão do retorno do prazo), a volatilidade e o resultado do teste fora da amostra.',
  fn: (snapshot, tickers, dist, reco, plan, todayRule) => {
    const p = dash.params() || {};
    const y = Number(p.y ?? 5) || 5;
    const z = Number(p.z ?? 20) || 20;
    const mk = window.PA.MK.code;
    const byTicker = new Map(ownRows(tickers).map((t) => [t.ticker, t]));
    const closeUp = new Map(ownRows(dist).filter((d) => Number(d.z) === z).map((d) => [d.ticker, d.p_close_up]));
    const rec = new Map(ownRows(reco).map((r) => [r.ticker, r]));
    const stop = new Map(ownRows(plan).filter((r) => Number(r.z) === z && r.default === true).map((r) => [r.ticker, r.stop]));
    const today = new Map(ownRows(todayRule).map((r) => [r.ticker, r]));
    return ownRows(snapshot)
      .filter((r) => Number(r.y) === y && Number(r.z) === z)
      .map((r) => {
        const t = byTicker.get(r.ticker) || {};
        const h = today.get(r.ticker);
        return {
          hoje_ord: h && h.pos ? (h.compra ? 2000 : 1000) - Number(h.pos) : null, hoje_pos: h ? h.pos : null, hoje_nota: h ? h.nota : null,
          hoje_compra: h ? h.compra : null, hoje_peso: h ? h.peso : null, hoje_motivo: h ? h.motivo : null,
          mk, ticker: r.ticker, cls: r.cls, stage: t.stage ?? null,
          mom_pct: rec.get(r.ticker)?.pct ?? null,
          reco: rec.get(r.ticker)?.reco ?? null, stop: stop.get(r.ticker) ?? null,
          p_up: r.p_up, p_down: r.p_down, close_up: closeUp.get(r.ticker) ?? null,
          vol_ann: t.vol_ann ?? null, reliability: t.reliability ?? null,
        };
      });
  },
});

// Controls: listen, and keep each select showing the value in use.
(function () {
  const bind = (id, name, conv) =>
    document.querySelectorAll('#' + id).forEach((sel) => {
      sel.addEventListener('change', () => window.PA.setParams({ [name]: conv(sel.value) }));
    });
  bind('sel-y', 'y', Number);
  bind('sel-z', 'z', Number);
  bind('sel-cls', 'cls', (v) => v);
  bind('sel-sort', 'sort', (v) => v);
  bind('sel-vcls', 'vcls', (v) => v);
  bind('sel-rt', 'rt', (v) => v);
  bind('sel-sh', 'sh', Number);
  bind('sel-reco', 'reco', (v) => v);
  bind('sel-metodo', 'metodo', (v) => v);
  bind('sel-carteira', 'carteira', (v) => v);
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
    sync('sel-metodo', p.metodo);
    sync('sel-carteira', p.carteira);
  });
})();

dash.draw('ticker-select', (sel) => {
  const PA = window.PA;
  const rows = PA.rows('tickers');
  const p = PA.params();
  if (!rows) { sel.replaceChildren(new Option(p.ticker, p.ticker)); return; }
  const groups = d3.group([...rows].sort((a, b) => d3.ascending(a.ticker, b.ticker)), (r) => r.cls);
  const kids = [];
  const MK = PA.MK;
  for (const cls of MK.classes) {
    const g = groups.get(cls);
    if (!g) continue;
    const og = document.createElement('optgroup');
    og.label = cls === 'Ação' ? 'Ações e índice' : cls === 'FII' ? 'FIIs' : 'Cripto';
    g.forEach((r) => og.append(new Option(r.ticker === MK.idx ? `${MK.idx} (${MK.idxName})` : r.ticker, r.ticker)));
    kids.push(og);
  }
  sel.replaceChildren(...kids);
  sel.value = p.ticker;
  sel.onchange = () => window.PA.setParams({ ticker: sel.value });
});

dash.draw('n-forecasts', (el) => {
  const r = window.PA.find(window.PA.rows('validation_summary'), { metric: 'forecasts' });
  el.textContent = r ? window.PA.int(r.value) : '—';
});
