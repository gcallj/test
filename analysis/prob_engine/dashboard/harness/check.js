// Local check of the dashboard on harness/page.html (build it with build_page.py first).
//   node check.js                 # widths 420 and 1200, screenshots in shots/
//   node check.js --caption 13.5  # same, with a larger caption font (a wider real font)
//   node check.js --hash teste13  # the Swedish page (build_page.py --page se.html): open on its own card
// Reports, per width and tab: script errors, elements past the page's right edge,
// drawings left at "—", and SVG text that sticks out of its chart. Then checks the
// tabs: links to a card, group chips, a map click, opening on a #hash, print and keys.
// Exit code 1 if anything is wrong.
const path = require('path');
const fs = require('fs');
const { chromium } = require('playwright');

const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const caption = opt('--caption', null);
const widths = opt('--widths', '420,1200').split(',').map(Number);
const HASH = opt('--hash', 'teste-busca');
const MKT = opt('--mk', 'B3');  // the market switched on after opening (B3 or SE)
const PAGE = 'file://' + path.join(__dirname, 'page.html');
const SHOTS = path.join(__dirname, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });

(async () => {
  const b = await chromium.launch();
  let bad = 0;
  const open = async (w, hash = '') => {
    const p = await b.newPage({ viewport: { width: w, height: 900 } });
    const errs = [];
    p.on('pageerror', (e) => errs.push(e.message));
    p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
    await p.goto(PAGE + hash);
    if (MKT !== 'B3') { await p.evaluate((m) => window.dash.setParams({ mk: m }), MKT); await p.waitForTimeout(300); }
    if (caption) await p.addStyleTag({ content: `:root{--cds-font-size-caption:${caption}px}` });
    await p.waitForTimeout(800);
    return { p, errs };
  };
  const visible = (p) => p.evaluate(() => [...document.querySelectorAll('[role="tabpanel"]')].filter((x) => !x.hidden).map((x) => x.id));
  const report = (label, list) => { if (list.length) { bad += 1; console.log('  ✗', label, list.slice(0, 10)); } };

  for (const w of widths) {
    const { p, errs } = await open(w);
    const tabs = await p.evaluate(() => [...document.querySelectorAll('[role="tab"]')].map((t) => t.getAttribute('aria-controls')));
    console.log(`width ${w}: tabs ${tabs.join(', ')}; open at start: ${(await visible(p)).join(', ')}`);
    for (const t of tabs) {
      await p.click(`[role="tab"][aria-controls="${t}"]`);
      await p.waitForTimeout(450);
      const r = await p.evaluate((id) => {
        const panel = document.getElementById(id);
        const W = document.documentElement.clientWidth;
        const over = [...panel.querySelectorAll('*')].filter((e) => e.getBoundingClientRect().right > W + 1 && !e.closest('.pa-table-wrap'))
          .map((e) => `${e.tagName}.${e.className} ${Math.round(e.getBoundingClientRect().right)}`);
        const dashes = [...panel.querySelectorAll('[data-draw]')].filter((e) => e.textContent.trim() === '—' && !e.querySelector('svg') && !e.closest('[hidden]'))
          .map((e) => e.getAttribute('data-draw') + (e.dataset.k ? `:${e.dataset.k}:${e.dataset.m}` : ''));
        const cut = [];
        panel.querySelectorAll('[data-draw] svg').forEach((svg) => {
          const sb = svg.getBoundingClientRect();
          svg.querySelectorAll('text').forEach((tx) => {
            const q = tx.getBoundingClientRect();
            if (!q.width) return;
            const d = Math.max(sb.left - q.left, q.right - sb.right, sb.top - q.top, q.bottom - sb.bottom);
            if (d > 0.5) cut.push(`${svg.closest('[data-draw]').getAttribute('data-draw')} "${tx.textContent.slice(0, 40)}" by ${Math.round(d)}px`);
          });
        });
        return { over, dashes, cut };
      }, t);
      console.log(`  tab ${t}`);
      report('past the right edge', r.over);
      report('drawings left at —', r.dashes);
      report('labels cut', r.cut);
      await p.screenshot({ path: path.join(SHOTS, `${w}_${t}.png`), fullPage: true });
    }
    // Behaviour of the tabs.
    const evTab = await p.$('[role="tab"][aria-controls="evidencias"]');
    if (evTab) { await evTab.click(); await p.waitForTimeout(400); }
    const ev = evTab ? await p.$('.pa-verdict-card a.pa-link') : null;
    if (ev) {
      const href = await ev.getAttribute('href');
      await ev.click(); await p.waitForTimeout(1400);
      const top = await p.evaluate((h) => Math.round(document.getElementById(h.slice(1)).getBoundingClientRect().top), href);
      console.log(`  card link ${href}: open ${(await visible(p)).join(', ')}, target top ${top}px`);
      if (top < 0 || top > 120) report('card link did not bring its target into view', [href]);
    }
    // the map of the old method sits, collapsed, at the end of Ativos: a dot opens its asset there
    await p.click('[role="tab"][aria-controls="ativos"]'); await p.waitForTimeout(300);
    await p.evaluate(() => { const d = document.getElementById('metodo-anterior'); if (d) d.open = true; });
    await p.waitForTimeout(700);
    const dot = await p.$('#metodo-anterior [data-draw="map-chart"] circle');
    if (dot) {
      await dot.click({ force: true }); await p.waitForTimeout(900);
      const v = await visible(p);
      console.log(`  map click: open ${v.join(', ')}`);
      if (!v.includes('ativos')) report('map click did not open Ativos', v);
    }
    await p.evaluate(() => { window.dispatchEvent(new Event('beforeprint')); window.dispatchEvent(new Event('beforeprint')); });
    const pv = await visible(p);
    await p.evaluate(() => { window.dispatchEvent(new Event('afterprint')); window.dispatchEvent(new Event('afterprint')); });
    const av = await visible(p);
    console.log(`  print: ${pv.length} tabs shown, after: ${av.join(', ')}`);
    if (pv.length !== tabs.length || av.length !== 1) report('print layout', [pv, av]);
    await p.focus('[role="tab"][aria-selected="true"]'); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(300);
    console.log(`  arrow right: open ${(await visible(p)).join(', ')}`);
    const all = errs.concat(await p.evaluate(() => window.__ERR || []));
    report('script errors', all);
    await p.close();
  }
  const { p, errs } = await open(1200, '#' + HASH);
  await p.waitForTimeout(800);
  const top = await p.evaluate((h) => { const e = document.getElementById(h); return e ? Math.round(e.getBoundingClientRect().top) : null; }, HASH);
  console.log(`opening on #${HASH}: open ${(await visible(p)).join(', ')}, top ${top}px`);
  if (top === null || top < 0 || top > 120) report('opening on a #hash', [top]);
  report('script errors on #hash', errs);
  await b.close();
  console.log(bad ? `${bad} problem(s)` : 'all checks passed');
  process.exit(bad ? 1 : 0);
})();
