// Minimal stand-in for the Data type runtime, enough to execute the page scripts.
window.__DATA = window.__DATA || {};
const params = { y: 5, z: 20, cls: '', sort: 'hoje_ord', vcls: 'Ação', rt: 'up_5_20', sh: 60 };  // sort as in the dashboard's dash/params  // the ticker: each page's own default (pa.js)
const draws = []; const calcs = {}; const onDatas = [];
window.dash = {
  colors: ['#2370cd', '#e8743b', '#19a979'],
  params: () => ({ ...params }),
  setParams: (o) => { Object.assign(params, o); window.dash.__rerun(); },
  setLink: (id) => { (window.__LINKS = window.__LINKS || []).push(id); },
  data: (id) => {
    if (calcs[id]) { const c = calcs[id]; const ins = c.inputs.map((i) => window.dash.data(i).data || []); return { status: 'ok', data: c.fn(...ins) }; }
    const d = window.__DATA[id]; return d ? { status: 'ok', data: d } : { status: 'missing', data: [] };
  },
  calc: (id, spec) => { calcs[id] = spec; },
  draw: (name, spec) => { draws.push([name, spec]); },
  onData: (fn) => { onDatas.push(fn); fn(); },
  __watch: () => new MutationObserver((ms) => { if (ms.some((m) => m.target.getAttribute && m.target.getAttribute('role') === 'tabpanel' && !m.target.hidden)) window.dash.__rerun(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['hidden'], subtree: true }),
  __rerun: () => {
    onDatas.forEach((f) => f());
    for (const [name, spec] of draws) {
      document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => {
        if (el.closest('[hidden]')) return;
        try {
          if (typeof spec === 'function') spec(el);
          else { if (!el.__made) { el.replaceChildren(); el.__made = spec.mount(el) || {}; } spec.update(el, el.__made); }
        } catch (e) { window.__ERR = (window.__ERR || []).concat([name + ': ' + e.message]); console.error(name, e); }
      });
    }
  },
};
