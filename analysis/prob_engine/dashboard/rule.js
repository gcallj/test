// Tests 4 and 5: stage rules and 3-12 month momentum, read on 2011-2018 and judged on 2019-2026.
(function () {
  const PA = window.PA;
  const TEST = '2019–2026';
  const TRAIN = '2011–2018';
  const SHORT = {
    ga_comprar: ['Regra do GA', '(COMPRAR)'],
    so_atrasado: ['Invertida:', 'só “atrasado”'],
    sem_ideal: ['Invertida:', 'sem “ideal”'],
    sem_s4: ['Sem Stage 4', '(EVITAR do GA)'],
    atrasado_10: ['“Atrasado”', 'corte em 10%'],
    atrasado_20: ['“Atrasado”', 'corte em 20%'],
    atrasado_25: ['“Atrasado”', 'corte em 25%'],
    top_3m: ['Maior momento', '3 meses'],
    top_6m: ['Maior momento', '6 meses'],
    top_12m: ['Maior momento', '12 meses'],
    bot_12m: ['Menor momento', '12 meses'],
    abs_12m: ['Momento 12 meses', 'acima de zero'],
  };
  const lines = (r) => SHORT[r.strategy] || [r.label, ''];
  const yr = (v) => PA.spct(v) + ' ao ano';
  const share = (v) => PA.int(v) + '%';
  const count = (v) => (Number.isInteger(Number(v)) ? PA.int(v) : PA.num(v, 1));
  const summary = (metric) => PA.find(PA.rows('rule_summary'), { metric });
  const markIn = (id) => (r, field, text) => PA.v(text, id, field, { period: r.period, strategy: r.strategy });
  const mark = markIn('rule_test');

  dash.draw('rule-caption', (el) => {
    const hold = summary('hold_sessions');
    const cost = summary('cost_round_trip_pct');
    if (!hold || !cost) { el.textContent = '—'; return; }
    el.replaceChildren(
      'Carteiras de peso igual, trocadas a cada ',
      PA.v(PA.int(hold.value), 'rule_summary', 'value', { metric: 'hold_sessions' }),
      ' pregões e compradas no fechamento seguinte ao sinal, com custo de ',
      PA.v(PA.num(cost.value), 'rule_summary', 'value', { metric: 'cost_round_trip_pct' }),
      '% por ida e volta. Eixo: quanto cada regra rendeu por ano acima da carteira com todas as ações. Cada regra roda em todas as datas de troca possíveis: o ponto é a mediana, a linha vai da pior à melhor data. Quando a regra não acha nenhuma ação, a carteira fica com todas.'
    );
  });

  const chartFor = (id, aria) => ({
    mount: () => ({}),
    update: (el) => {
      const rows = PA.rows(id);
      if (!rows || !rows.length) { el.replaceChildren(PA.node('p', 'pa-small', PA.status(id) === 'error' ? 'Falha ao carregar.' : '—')); return; }
      el.replaceChildren();
      const tip = PA.tip(el);
      const order = [...new Set(rows.map((r) => r.strategy))];
      const by = (s, per) => rows.find((r) => r.strategy === s && r.period === per);
      const color = { [TEST]: dash.colors[0], [TRAIN]: dash.colors[1] };

      const legend = PA.node('div', 'pa-legend');
      [[TEST, 'testado em 2019–2026'], [TRAIN, 'lido em 2011–2018']].forEach(([per, txt]) => {
        const sw = PA.node('span', 'pa-sw');
        sw.style.background = color[per];
        legend.append(PA.node('span', null, sw, txt));
      });
      el.append(legend);

      const width = Math.max(el.clientWidth, 300);
      const labelW = Math.min(170, width * 0.34);
      const rowH = 44;
      const m = { t: 6, r: 64, b: 28, l: labelW };
      const h = m.t + m.b + rowH * order.length;
      const ext = d3.extent(rows.flatMap((r) => [Number(r.vs_min), Number(r.vs_max), 0]));
      const x = d3.scaleLinear().domain(ext).nice().range([m.l, width - m.r]);
      const svg = d3.create('svg').attr('viewBox', `0 0 ${width} ${h}`).attr('height', h).attr('role', 'img')
        .attr('aria-label', aria);
      svg.append('g').attr('transform', `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).ticks(Math.max(3, Math.floor((width - labelW) / 80))).tickFormat((v) => (v > 0 ? '+' : '') + v + '%'));
      svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', m.t).attr('y2', h - m.b).style('stroke', 'var(--cds-chart-reference)');

      order.forEach((s, i) => {
        const cy = m.t + rowH * i + rowH / 2;
        const g = svg.append('g');
        const [l1, l2] = lines(by(s, TEST) || by(s, TRAIN));
        g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 8).attr('y', cy - 2).attr('text-anchor', 'end').text(l1);
        if (l2) g.append('text').attr('class', 'pa-lbl').attr('x', m.l - 8).attr('y', cy + 11).attr('text-anchor', 'end').text(l2);
        [[TRAIN, -7], [TEST, 7]].forEach(([per, dy]) => {
          const r = by(s, per);
          if (!r) return;
          const y = cy + dy;
          g.append('line').attr('x1', x(r.vs_min)).attr('x2', x(r.vs_max)).attr('y1', y).attr('y2', y)
            .attr('stroke-width', 2).attr('stroke-linecap', 'round').style('stroke', color[per]);
          g.append('circle').attr('cx', x(r.vs_med)).attr('cy', y).attr('r', 5)
            .style('fill', color[per]).style('stroke', 'var(--color-panel)').attr('stroke-width', 2);
        });
        const t = by(s, TEST);
        if (t) g.append('text').attr('class', 'pa-lbl').attr('x', width - m.r + 6).attr('y', cy + 11).text(PA.spct(t.vs_med));
        g.append('rect').attr('x', 0).attr('width', width).attr('y', cy - rowH / 2).attr('height', rowH).style('fill', 'transparent')
          .on('mousemove', (ev) => {
            const out = [(by(s, TEST) || by(s, TRAIN)).label];
            [TEST, TRAIN].forEach((per) => {
              const r = by(s, per);
              if (r) out.push(`${per}: mediana ${yr(r.vs_med)} (de ${PA.spct(r.vs_min)} a ${PA.spct(r.vs_max)}), ganhou em ${share(r.pos_share)} das datas, t mediano ${PA.num(r.t_med)}, ${count(r.n_med)} ações na carteira (mediana)`);
            });
            tip.show(ev, out);
          })
          .on('mouseleave', () => tip.hide());
      });
      el.append(svg.node());
    },
  });
  dash.draw('rule-chart', chartFor('rule_test', 'Retorno anual acima da carteira com todas as ações, por regra de estágio, em 2011–2018 e 2019–2026'));
  dash.draw('mom-chart', chartFor('mom_test', 'Retorno anual acima da carteira com todas as ações, por regra de momento, em 2011–2018 e 2019–2026'));

  const tableFor = (id) => (el) => {
    const rows = PA.rows(id);
    const mk = markIn(id);
    if (!rows || !rows.length) { el.replaceChildren(); return; }
    const order = [...new Set(rows.map((r) => r.strategy))];
    const cell = (r) => {
      if (!r) return PA.node('td', 'pa-num', '—');
      return PA.node('td', 'pa-num', mk(r, 'vs_med', PA.spct(r.vs_med)), ' (',
        mk(r, 'vs_min', PA.spct(r.vs_min)), ' a ', mk(r, 'vs_max', PA.spct(r.vs_max)), ')');
    };
    el.replaceChildren(...order.map((s) => {
      const tr = rows.find((r) => r.strategy === s && r.period === TRAIN);
      const te = rows.find((r) => r.strategy === s && r.period === TEST);
      return PA.node('tr', null,
        PA.node('td', 'pa-wrap', (te || tr).label),
        cell(tr), cell(te),
        PA.node('td', 'pa-num', te ? mk(te, 'pos_share', share(te.pos_share)) : '—'),
        PA.node('td', 'pa-num', te ? mk(te, 'n_med', count(te.n_med)) : '—'));
    }));
  };
  dash.draw('rule-table', tableFor('rule_test'));
  dash.draw('mom-table', tableFor('mom_test'));

  dash.draw('rule-note', (el) => {
    const split = PA.rows('rule_split');
    const rt = PA.rows('rule_test');
    const late = (per) => PA.find(split, { period: per, stage: 'Stage 2 Alta - atrasado' });
    const a0 = late(TRAIN);
    const a1 = late(TEST);
    const s0 = PA.find(rt, { period: TRAIN, strategy: 'so_atrasado' });
    const s1 = PA.find(rt, { period: TEST, strategy: 'so_atrasado' });
    const ga = PA.find(rt, { period: TEST, strategy: 'ga_comprar' });
    const ad = summary('adaptive_atrasado');
    const an = summary('adaptive_periods');
    if (!a0 || !a1 || !s0 || !s1 || !ga || !ad || !an) { el.textContent = '—'; return; }
    const sp = (r, f, txt) => PA.v(txt, 'rule_split', f, { period: r.period, stage: r.stage });
    el.replaceChildren(
      PA.p('Comparado dia a dia com a média, “atrasado” rendeu ', sp(a0, 'exc60_diff', PA.pp(a0.exc60_diff)),
        ' em 60 pregões entre 2011 e 2018 (t = ', sp(a0, 'exc60_t', PA.num(a0.exc60_t)), ') e ',
        sp(a1, 'exc60_diff', PA.pp(a1.exc60_diff)), ' de 2019 em diante (t = ', sp(a1, 'exc60_t', PA.num(a1.exc60_t)), ').'),
      PA.p('Em carteira, só “atrasado” rendeu na mediana ', mark(s0, 'vs_med', yr(s0.vs_med)),
        ' acima da carteira com todas as ações e ganhou dela em ', mark(s0, 'pos_share', share(s0.pos_share)),
        ' das datas de troca em 2011–2018. Em 2019–2026: ', mark(s1, 'vs_med', yr(s1.vs_med)), ', ganhando em ',
        mark(s1, 'pos_share', share(s1.pos_share)), ' das datas, com ', mark(s1, 'n_med', count(s1.n_med)),
        ' ações na carteira na mediana. Um ganho perto de zero, positivo em pouco mais de metade das datas, é o que o acaso produz.'),
      PA.p('O walk-forward, que a cada troca escolhe o estágio que mais rendeu até ali, escolheu “atrasado” em ',
        PA.v(PA.int(ad.value), 'rule_summary', 'value', { metric: 'adaptive_atrasado' }), ' de ',
        PA.v(PA.int(an.value), 'rule_summary', 'value', { metric: 'adaptive_periods' }),
        ' trocas, então chega ao mesmo resultado. A regra de COMPRA do GA ganhou da carteira com todas as ações em ',
        mark(ga, 'pos_share', share(ga.pos_share)), ' das datas desde 2019, com mediana de ', mark(ga, 'vs_med', yr(ga.vs_med)), '.')
    );
  });

  dash.draw('mom-note', (el) => {
    const rows = PA.rows('mom_summary');
    const g = (metric) => PA.find(rows, { metric });
    const need = ['top_12m_full', 'bot_12m_full', 'spread_12m_full', 'top_3m_full', 'years_positive', 'years_total', 'worst_year', 'worst_year_excess'];
    if (!rows || need.some((k) => !g(k))) { el.textContent = '—'; return; }
    const v = (k, f, txt) => PA.v(txt, 'mom_summary', f, { metric: k });
    const top = g('top_12m_full');
    const bot = g('bot_12m_full');
    const sp = g('spread_12m_full');
    const m3 = g('top_3m_full');
    const stronger = Math.abs(Number(bot.t)) > Math.abs(Number(top.t))
      ? 'A evidência é mais forte para evitar as ações de menor momento do que para escolher as de maior.'
      : 'A evidência é mais forte para escolher as ações de maior momento do que para evitar as de menor.';
    el.replaceChildren(
      PA.p('No período inteiro, na mediana das datas de troca, o terço com maior momento de 12 meses rendeu ',
        v('top_12m_full', 'value', yr(top.value)), ' acima da carteira com todas as ações (t = ', v('top_12m_full', 't', PA.num(top.t)),
        '), e o terço com menor momento, ', v('bot_12m_full', 'value', yr(bot.value)), ' (t = ', v('bot_12m_full', 't', PA.num(bot.t)),
        '). A diferença entre os dois foi de ', v('spread_12m_full', 'value', yr(sp.value)), ' (t = ', v('spread_12m_full', 't', PA.num(sp.t)),
        '). O momento de 3 meses não funcionou: ', v('top_3m_full', 'value', yr(m3.value)), '.'),
      PA.p('O terço de maior momento ganhou da carteira com todas as ações em ', v('years_positive', 'value', PA.int(g('years_positive').value)),
        ' de ', v('years_total', 'value', PA.int(g('years_total').value)), ' anos. No pior, ', v('worst_year', 'value', String(g('worst_year').value)),
        ', rendeu ', v('worst_year_excess', 'value', PA.spct(g('worst_year_excess').value)), ' em relação a ela. ', stronger)
    );
  });
})();
