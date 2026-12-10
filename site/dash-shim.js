// Minimal stand-in for the dashboard runtime so site/page.html also runs as a
// plain standalone page (docs/index.html). Data comes from window.T2K_CSV.
(function () {
  const sources = {};
  const calcs = [];
  const draws = [];
  const listeners = [];
  const colors = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];
  const dark = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];
  const isDark = matchMedia('(prefers-color-scheme: dark)').matches;
  function data(id) {
    return sources[id] || { status: 'loading', data: [] };
  }
  function runDraw(d) {
    document.querySelectorAll('[data-draw="' + d.name + '"]').forEach((el) => {
      if (typeof d.spec === 'function') return d.spec(el);
      if (!el.__made) { el.replaceChildren(); el.__made = d.spec.mount ? d.spec.mount(el) : null; }
      d.spec.update && d.spec.update(el, el.__made);
    });
  }
  window.dash = {
    colors: isDark ? dark : colors,
    data,
    calc(id, spec) { calcs.push([id, spec]); },
    loader() {},
    onData(fn) { listeners.push(fn); fn(); },
    draw(name, spec) {
      if (spec === undefined) { draws.filter((d) => d.name === name).forEach(runDraw); return; }
      draws.push({ name, spec });
    },
    params: () => ({}), setParams() {}, resetParams() {}, setLink() {}, refresh() {},
  };
  function all() { listeners.forEach((f) => f()); draws.forEach(runDraw); }
  window.addEventListener('DOMContentLoaded', () => {
    const rows = d3.csvParse(window.T2K_CSV, (r) => { for (const k in r) if (r[k] === '') r[k] = null; return r; });
    sources.top2000 = { status: 'ok', data: rows };
    if (window.T2K_TOP10) sources.top10_2026 = { status: 'ok', data: d3.csvParse(window.T2K_TOP10) };
    for (const [id, spec] of calcs) sources[id] = { status: 'ok', data: spec.fn(...spec.inputs.map((i) => sources[i].data)) };
    all();
    let w = innerWidth;
    addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; all(); } });
  });
})();
