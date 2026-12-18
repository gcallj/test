// Tabs: each tab is a <section role="tabpanel">, all but the open one `hidden`.
// Outside drawings this script only listens and sets hidden, aria-selected and
// tabindex, as the page's one-writer rule asks.
(function () {
  const PA = window.PA || (window.PA = {});
  const tabs = () => Array.from(document.querySelectorAll('.pa-tabs [role="tab"]'));
  const panels = () => Array.from(document.querySelectorAll('.pa [role="tabpanel"]'));
  const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const link = (id) => { if (window.dash && typeof dash.setLink === 'function') dash.setLink(id); };
  const openId = () => {
    const t = tabs().find((x) => x.getAttribute('aria-selected') === 'true');
    return t ? t.getAttribute('aria-controls') : null;
  };
  let printing = null;
  let moved = false;
  ['wheel', 'touchmove', 'keydown'].forEach((t) => window.addEventListener(t, () => { moved = true; }, { passive: true }));
  const bring = (el, smooth) => el.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' });

  const show = (panelId) => {
    if (!document.getElementById(panelId)) return;
    tabs().forEach((t) => {
      const on = t.getAttribute('aria-controls') === panelId;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.setAttribute('tabindex', on ? '0' : '-1');
    });
    panels().forEach((p) => { p.hidden = p.id !== panelId; });
  };

  // Open the tab that holds the element with this id and bring the element into view.
  // A tab's own id only scrolls when the reader is already below its top.
  PA.openTab = (id, opts = {}) => {
    const el = id ? document.getElementById(id) : null;
    if (!el) return false;
    const panel = el.getAttribute('role') === 'tabpanel' ? el : el.closest('[role="tabpanel"]');
    if (!panel) return false;
    const settle = opts.settle || openId() !== panel.id;
    show(panel.id);
    if (opts.link !== false) link(id);
    if (opts.scroll === false) return true;
    requestAnimationFrame(() => {
      const nav = document.querySelector('.pa-tabs');
      const navH = nav ? nav.getBoundingClientRect().height : 0;
      if (el === panel && panel.getBoundingClientRect().top >= navH) return;
      if (!settle) { bring(el, !calm()); return; }
      // A tab's drawings fill in once it opens, which moves what sits below them:
      // go there now and again as they settle, unless the reader scrolls first.
      moved = false;
      bring(el, false);
      [300, 900].forEach((ms) => setTimeout(() => { if (!moved) bring(el, false); }, ms));
    });
    return true;
  };

  tabs().forEach((t) => {
    t.addEventListener('click', () => PA.openTab(t.getAttribute('aria-controls')));
    t.addEventListener('keydown', (ev) => {
      const all = tabs();
      const i = all.indexOf(t);
      let j = null;
      if (ev.key === 'ArrowRight') j = (i + 1) % all.length;
      else if (ev.key === 'ArrowLeft') j = (i - 1 + all.length) % all.length;
      else if (ev.key === 'Home') j = 0;
      else if (ev.key === 'End') j = all.length - 1;
      if (j === null) return;
      ev.preventDefault();
      PA.openTab(all[j].getAttribute('aria-controls'));
      all[j].focus();
    });
  });

  // In-page links (#teste-busca, #grupo-ga…) open the tab that holds their target.
  document.addEventListener('click', (ev) => {
    const a = ev.target && ev.target.closest ? ev.target.closest('.pa a[href^="#"]') : null;
    if (!a) return;
    const id = decodeURIComponent(a.getAttribute('href').slice(1));
    if (PA.openTab(id)) ev.preventDefault();
  }, true);

  window.addEventListener('hashchange', () => PA.openTab(decodeURIComponent(location.hash.slice(1)), { link: false }));
  const start = decodeURIComponent((location.hash || '').slice(1));
  if (start) PA.openTab(start, { link: false, settle: true });

  // Printing: every tab on a page of its own, then back to the one that was open.
  window.addEventListener('beforeprint', () => {
    if (printing !== null) return;
    printing = openId() || '';
    panels().forEach((p) => { p.hidden = false; });
  });
  window.addEventListener('afterprint', () => {
    if (printing === null) return;
    const back = printing;
    printing = null;
    const first = panels()[0];
    show(back || (first ? first.id : ''));
  });
})();
