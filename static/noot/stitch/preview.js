'use strict';
// Local visual-preview navigation; never submits or persists account/financial information.
const viewport = window.matchMedia('(max-width: 1023px)');
function syncLayout() {
  const wanted = viewport.matches ? 'mobile' : 'desktop';
  if (document.body.dataset.previewVariant !== wanted) {
    const url = new URL(window.location.href);
    url.searchParams.set('layout', wanted);
    window.location.replace(url.href);
  }
}
viewport.addEventListener('change', syncLayout);
syncLayout();
document.addEventListener('submit', event => event.preventDefault(), true);
for (const button of document.querySelectorAll('[data-preview-route]')) {
  button.addEventListener('click', () => window.location.assign(button.dataset.previewRoute));
}
const sidebar = document.getElementById('desktop-sidebar');
const toggle = document.getElementById('sidebar-toggle');
if (sidebar && toggle) {
  toggle.setAttribute('aria-expanded','true');
  toggle.addEventListener('click', () => {
    const collapsed = sidebar.classList.toggle('w-[72px]');
    sidebar.classList.toggle('w-64', !collapsed);
    document.querySelectorAll('.sidebar-label').forEach(el => el.classList.toggle('hidden', collapsed));
    toggle.setAttribute('aria-expanded', String(!collapsed));
  });
}
const drawer = document.getElementById('more-menu-drawer');
const openMore = document.getElementById('open-more-menu');
const closeMore = document.getElementById('close-more-menu');
if (drawer && openMore && closeMore) {
  openMore.setAttribute('aria-expanded','false');
  const show = visible => { drawer.classList.toggle('hidden', !visible); openMore.setAttribute('aria-expanded',String(visible)); if(visible) closeMore.focus(); else openMore.focus(); };
  openMore.addEventListener('click',()=>show(true)); closeMore.addEventListener('click',()=>show(false));
  document.addEventListener('keydown',e=>{ if(e.key==='Escape' && !drawer.classList.contains('hidden')) show(false); });
}
// Only view transitions: no mocked sign-in or security success messages.
const authPanels = ['signin','signup','reset'];
const mobile = document.body.dataset.previewVariant === 'mobile';
function authShow(mode) {
  for (const name of authPanels) {
    const panel=document.getElementById((mobile?'m-panel-':'panel-')+name);
    if(panel) panel.classList.toggle('hidden', name!==mode);
    const tab=document.getElementById((mobile?'m-tab-':'tab-')+name);
    if(tab){const active=name===mode || name==='signin'&&mode==='reset';tab.setAttribute('aria-selected',String(active));tab.classList.toggle('bg-surface-elevated',active);tab.classList.toggle('border',active);tab.classList.toggle('text-primary',active);}
  }
}
for(const [id,mode] of Object.entries({'tab-signin':'signin','tab-signup':'signup','open-reset':'reset','back-to-signin':'signin','m-tab-signin':'signin','m-tab-signup':'signup','m-open-reset':'reset','m-back-signin':'signin'})) document.getElementById(id)?.addEventListener('click',()=>authShow(mode));
let step=1;
const prev=document.getElementById(mobile?'m-prev':'wizard-prev');
const next=document.getElementById(mobile?'m-next':'wizard-next');
function wizardShow(){for(let i=1;i<=3;i++)document.getElementById((mobile?'m-step-':'wizard-step-')+i)?.classList.toggle('hidden',i!==step);const badge=document.getElementById(mobile?'m-step-badge':'step-indicator-badge');if(badge)badge.textContent=mobile?`${step} / 3`:`Step ${step} of 3`;if(prev)prev.disabled=step===1;if(next){next.disabled=step===3;const label=next.querySelector('span:not(.material-symbols-outlined)');if(label)label.textContent=step===3?'Complete Setup (not active)':mobile?'Continue':step===1?'Continue to Allocations':'Continue to Priorities';}}
if(prev&&next){prev.addEventListener('click',()=>{step=Math.max(1,step-1);wizardShow();});next.addEventListener('click',()=>{step=Math.min(3,step+1);wizardShow();});wizardShow();}
const emptyButton=document.querySelector('[data-toggle-empty="dash-alloc"]');
const chart=document.getElementById('dash-alloc-chart-wrap');const empty=document.getElementById('dash-alloc-empty');
if(emptyButton&&chart&&empty) emptyButton.addEventListener('click',()=>{const show=empty.classList.contains('hidden');empty.classList.toggle('hidden',!show);chart.classList.toggle('hidden',show);emptyButton.textContent=show?'Show Data':'Empty State';});
const cLabel=document.getElementById('dash-alloc-center-label');const cVal=document.getElementById('dash-alloc-center-val');const cPct=document.getElementById('dash-alloc-center-pct');
if(cLabel&&cVal&&cPct){const initial=[cLabel.textContent,cVal.textContent,cPct.textContent];document.querySelectorAll('[data-seg-label]').forEach(seg=>{const show=()=>{cLabel.textContent=seg.dataset.segLabel;cVal.textContent=seg.dataset.segAmount;cPct.textContent=seg.dataset.segPct;};seg.addEventListener('mouseenter',show);seg.addEventListener('focus',show);seg.addEventListener('click',show);seg.addEventListener('mouseleave',()=>{[cLabel.textContent,cVal.textContent,cPct.textContent]=initial;});});}
