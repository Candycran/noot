'use strict';
const viewport=window.matchMedia('(max-width: 1023px)');
// Only automatic layout selection before editing, never discard a submitted form or reset token URL.
let dirty=document.querySelector('[aria-invalid="true"]')!==null;
document.addEventListener('input',()=>{dirty=true;});
function syncLayout(){const wanted=viewport.matches?'mobile':'desktop';if(dirty||document.querySelector('.errorlist,[role="alert"],[data-income-preview],[data-expense-preview],[data-capital-preview],[data-journal-preview]')||document.body.dataset.liveVariant===wanted)return;const u=new URL(window.location.href);u.searchParams.set('layout',wanted);window.location.replace(u.href);}
if(!document.querySelector('input[type=password]') && !document.querySelector('#live-setup')){syncLayout();viewport.addEventListener('change',syncLayout);}else if(!location.search.includes('layout=')&&!document.querySelector('.errorlist')){syncLayout();}
for(const a of document.querySelectorAll('nav[aria-label="Primary"] a[href],nav[aria-label="Mobile primary"] a[href],nav[aria-label="Account access"] a[href],#more-menu-drawer a[href],#desktop-sidebar a[href]')){if(a.querySelector('img'))continue;const u=new URL(a.href,location.href);if(u.origin===location.origin&&u.pathname===location.pathname)a.setAttribute('aria-current','page');}
const sidebar=document.getElementById('desktop-sidebar'), toggle=document.getElementById('sidebar-toggle');
if(sidebar&&toggle){
  const setCollapsed=collapsed=>{
    sidebar.classList.toggle('noot-sidebar-collapsed',collapsed);
    toggle.setAttribute('aria-expanded',String(!collapsed));
    toggle.setAttribute('aria-label',collapsed?'Expand navigation sidebar':'Collapse navigation sidebar');
    toggle.title=collapsed?'Expand navigation':'Collapse navigation';
    const glyph=toggle.querySelector('.material-symbols-outlined');if(glyph)glyph.textContent=collapsed?'menu':'menu_open';
  };
  setCollapsed(false);
  toggle.addEventListener('click',()=>setCollapsed(!sidebar.classList.contains('noot-sidebar-collapsed')));
}
const drawer=document.getElementById('more-menu-drawer'), opener=document.getElementById('open-more-menu'), closer=document.getElementById('close-more-menu');
if(drawer&&opener&&closer){
  opener.setAttribute('aria-expanded','false');
  const outside=[...drawer.parentElement.children].filter(x=>x!==drawer);
  const skip=document.querySelector('.noot-skip-link');if(skip)outside.push(skip);
  const previous=new Map();let wasOverflow='';
  const isOpen=()=>!drawer.classList.contains('hidden');
  const focusables=()=>[...drawer.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]')].filter(el=>el.tabIndex>=0&&el.getClientRects().length);
  function show(on){
    if(on===isOpen())return;
    if(on){for(const el of outside){previous.set(el,el.inert);el.inert=true;}wasOverflow=document.body.classList.contains('noot-drawer-open');document.body.classList.add('noot-drawer-open');}
    drawer.classList.toggle('hidden',!on);opener.setAttribute('aria-expanded',String(on));
    if(!on){for(const [el,value] of previous)el.inert=value;previous.clear();if(!wasOverflow)document.body.classList.remove('noot-drawer-open');}
    (on?closer:opener).focus();
  }
  opener.addEventListener('click',()=>show(true));closer.addEventListener('click',()=>show(false));
  drawer.addEventListener('click',e=>{if(e.target===drawer)show(false);});
  document.addEventListener('keydown',e=>{
    if(!isOpen())return;
    if(e.key==='Escape'){e.preventDefault();show(false);return;}
    if(e.key!=='Tab')return;
    const links=focusables(),first=links[0],last=links[links.length-1];
    if(!first){e.preventDefault();closer.focus();return;}
    if(e.shiftKey&&(document.activeElement===first||!drawer.contains(document.activeElement))){e.preventDefault();last.focus();}
    else if(!e.shiftKey&&(document.activeElement===last||!drawer.contains(document.activeElement))){e.preventDefault();first.focus();}
  });
}

const form=document.getElementById('live-setup');
if(form){const fields=[...form.querySelectorAll('[data-share]')];const total=document.getElementById('live-total');function calc(){const cents=fields.map(x=>Math.round(Number(x.value)*100));const sum=cents.reduce((a,b)=>a+b,0);total.textContent=`Total: ${(sum/100).toFixed(2)}% ${sum===10000?'— valid':'— must equal 100%'}`;return sum===10000;}fields.forEach(x=>x.addEventListener('input',calc));calc();
const steps=[...form.querySelectorAll('[data-step]')],next=document.getElementById('live-next'),back=document.getElementById('live-back'),finish=document.getElementById('live-finish');let step=0;
function show(){steps.forEach((x,i)=>{x.hidden=i!==step;});form.querySelectorAll('[data-step-dot]').forEach((x,i)=>x.classList.toggle('current',i===step));back.hidden=step===0;next.hidden=step===2;finish.hidden=step!==2;}
function focusStep(){const h=steps[step].querySelector('h1,h2');if(h){h.setAttribute('tabindex','-1');h.focus();}}
if(!form.querySelector('.noot-live-error,.errorlist')){show();next.addEventListener('click',()=>{for(const x of steps[step].querySelectorAll('input,select')){if(!x.reportValidity())return;}if(step===1&&!calc())return;step++;show();focusStep();});back.addEventListener('click',()=>{step--;show();focusStep();});form.addEventListener('submit',()=>steps.forEach(x=>{x.hidden=false;}));}}
