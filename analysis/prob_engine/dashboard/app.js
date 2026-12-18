// Page-specific parts of the B3 dashboard; the shared helpers (window.PA) are in pa.js.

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
