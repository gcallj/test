// The Swedish dashboard's own parts: the earlier Swedish tests (9, 10 and the
// Swedish candidate of 12) in brief. Test 13 is drawn by search3.js.
(function () {
  const PA = window.PA;
  const yes = (x) => x === true || x === 'true';
  const mark = (ok, word) => {
    const c = PA.node('span', 'pa-verdict', PA.node('span', 'pa-badge-icon', ok ? '✓' : '✗'), word);
    c.setAttribute('data-tone', ok ? 'ok' : 'bad');
    return c;
  };
  const t9 = (period, strategy) => PA.find(PA.rows('mom_test'), { period, strategy });
  const t9v = (r, field, text) => PA.v(text, 'mom_test', field, { period: r.period, strategy: r.strategy });
  const t10v = (r, field, text) => PA.v(text, 'se_search_verdict', field, { strategy: r.strategy });
  const t12v = (r, field, text) => PA.v(text, 'search2_verdict', field, { candidate: r.candidate });

  dash.draw('se-earlier', (el) => {
    const a = t9('2011–2018', 'top_12m'); const b = t9('2019–2026', 'top_12m');
    const a6 = t9('2011–2018', 'top_6m'); const b6 = t9('2019–2026', 'top_6m');
    const lb = PA.find(PA.rows('se_search_verdict'), { strategy: 'lowbeta' });
    const v10 = PA.rows('se_search_verdict') || [];
    const s12 = PA.find(PA.rows('search2_verdict'), { candidate: 'lowbeta_mom_se' });
    const s3 = (PA.rows('search3_verdict') || []).filter((r) => yes(r.passed));
    if (!a || !b || !lb || !s12) { PA.empty(el, 'mom_test'); return; }
    el.replaceChildren(
      PA.node('li', null, PA.node('b', null, 'Teste 9, momento de 12 meses:'), ' o terço de maior alta ficou ', t9v(a, 'vs_med', PA.spct(a.vs_med)),
        ' ao ano acima da carteira com todas as ações em 2011–2018 (t ', t9v(a, 't_med', PA.num(a.t_med)), ') e ', t9v(b, 'vs_med', PA.spct(b.vs_med)),
        ' em 2019–2026 (t ', t9v(b, 't_med', PA.num(b.t_med)), '). Com 6 meses foi pior: ', a6 ? t9v(a6, 'vs_med', PA.spct(a6.vs_med)) : '—', ' e ',
        b6 ? t9v(b6, 'vs_med', PA.spct(b6.vs_med)) : '—', '. O momento que funcionou na B3 não se repetiu aqui.'),
      PA.node('li', null, PA.node('b', null, 'Teste 10, busca com critério fixado antes:'), ' nove regras de preço, com a B3 como mercado de repetição e o caixa a zero. ',
        PA.int(v10.filter((r) => yes(r.passed)).length), ' passou: beta baixo, com ', t10v(lb, 'alpha_se', PA.spct(lb.alpha_se)), ' ao ano (t ',
        t10v(lb, 't_se', PA.num(lb.t_se)), ') e ', t10v(lb, 'alpha_b3', PA.spct(lb.alpha_b3)), ' na B3. O teste 12 mostrou depois que, na B3, quase todo esse ganho era o CDI ganho pela parte que não oscila.'),
      PA.node('li', null, PA.node('b', null, 'Teste 12, beta baixo + momento:'), ' ', t12v(s12, 'alpha', PA.spct(s12.alpha)), ' ao ano acima do caixa na Suécia (t ',
        t12v(s12, 't', PA.num(s12.t)), ', acima do corte de ', t12v(s12, 't_needed', PA.num(s12.t_needed)), '), mas ', t12v(s12, 'alpha_rep', PA.spct(s12.alpha_rep)),
        ' na B3, o mercado de repetição daquele lote: reprovado.'),
      PA.node('li', null, PA.node('b', null, 'Teste 13:'), ' a repetição passou a ser feita em mercados parecidos e nunca usados, Noruega, Dinamarca e Finlândia, em vez da B3. ',
        s3.length ? PA.node('span', null, 'Passaram ', s3.map((r) => r.label).join(', '), '.') : 'Nenhum método passou.'),
    );
  });

  dash.draw('se-t10-table', (el) => {
    const v = PA.rows('se_search_verdict');
    if (!v || !v.length) { PA.empty(el, 'se_search_verdict'); return; }
    el.replaceChildren(...v.map((r) => {
      const tr = PA.node('tr');
      const td = (cls, ...c) => tr.append(PA.node('td', cls, ...c));
      td(null, r.label, PA.node('div', 'pa-small', r.detail));
      td('pa-num', t10v(r, 'alpha_se', PA.spct(r.alpha_se)), PA.node('div', 'pa-small', 't ', t10v(r, 't_se', PA.num(r.t_se)), '; precisava de ', t10v(r, 't_needed', PA.num(r.t_needed))));
      td('pa-num', t10v(r, 'alpha_b3', PA.spct(r.alpha_b3)));
      td(null, mark(yes(r.passed), yes(r.passed) ? 'Passou' : 'Não passou'));
      return tr;
    }));
  });
})();
