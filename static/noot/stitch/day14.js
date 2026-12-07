/* All chart inputs come from Django's safely escaped application/json data block. */
(() => {
  'use strict';
  const source = document.getElementById('noot-report-charts');
  if (!source) return;
  const fallback = node => { node.textContent = 'Interactive chart unavailable. Exact data is listed below.'; node.classList.add('nr-chart-unavailable'); node.removeAttribute('aria-hidden'); };
  let charts;
  try { charts = JSON.parse(source.textContent); } catch (_) { document.querySelectorAll('[data-report-chart]').forEach(fallback); return; }
  document.querySelectorAll('[data-report-chart]').forEach(node => {
    const figure = charts[node.dataset.reportChart];
    if (!figure || !window.Plotly) { fallback(node); return; }
    try { window.Plotly.newPlot(node, figure.data, figure.layout, {responsive:true,displayModeBar:false,displaylogo:false,scrollZoom:false}).catch(() => fallback(node)); } catch (_) { fallback(node); }
  });
})();
