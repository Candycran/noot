'use strict';
const viewport=window.matchMedia('(max-width: 1023px)');
// Only automatic layout selection before editing, never discard a submitted form or reset token URL.
let dirty=false;
document.addEventListener('input',()=>{dirty=true;});
function syncLayout(){const wanted=viewport.matches?'mobile':'desktop';if(dirty||document.querySelector('.errorlist,[data-income-preview],[data-expense-preview],[data-capital-preview],[data-journal-preview]')||document.body.dataset.liveVariant===wanted)return;const u=new URL(window.location.href);u.searchParams.set('layout',wanted);window.location.replace(u.href);}
if(!document.querySelector('input[type=password]') && !document.querySelector('#live-setup')){syncLayout();viewport.addEventListener('change',syncLayout);}else if(!location.search.includes('layout=')&&!document.querySelector('.errorlist')){syncLayout();}
for(const a of document.querySelectorAll('a[href]')){const u=new URL(a.href,location.href);if(u.origin===location.origin&&u.pathname===location.pathname)a.setAttribute('aria-current','page');}
const sidebar=document.getElementById('desktop-sidebar'), toggle=document.getElementById('sidebar-toggle');
if(sidebar&&toggle){toggle.setAttribute('aria-expanded','true');toggle.addEventListener('click',()=>{const collapsed=sidebar.classList.toggle('w-[72px]');sidebar.classList.toggle('w-64',!collapsed);document.querySelectorAll('.sidebar-label').forEach(x=>x.classList.toggle('hidden',collapsed));toggle.setAttribute('aria-expanded',String(!collapsed));});}
const drawer=document.getElementById('more-menu-drawer'), opener=document.getElementById('open-more-menu'), closer=document.getElementById('close-more-menu');
if(drawer&&opener&&closer){opener.setAttribute('aria-expanded','false');function show(on){drawer.classList.toggle('hidden',!on);opener.setAttribute('aria-expanded',String(on));(on?closer:opener).focus();}opener.addEventListener('click',()=>show(true));closer.addEventListener('click',()=>show(false));document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!drawer.classList.contains('hidden'))show(false);});}
const form=document.getElementById('live-setup');
if(form){const fields=[...form.querySelectorAll('[data-share]')];const total=document.getElementById('live-total');function calc(){const cents=fields.map(x=>Math.round(Number(x.value)*100));const sum=cents.reduce((a,b)=>a+b,0);total.textContent=`Total: ${(sum/100).toFixed(2)}% ${sum===10000?'— valid':'— must equal 100%'}`;return sum===10000;}fields.forEach(x=>x.addEventListener('input',calc));calc();
const steps=[...form.querySelectorAll('[data-step]')],next=document.getElementById('live-next'),back=document.getElementById('live-back'),finish=document.getElementById('live-finish');let step=0;
function show(){steps.forEach((x,i)=>{x.hidden=i!==step;});form.querySelectorAll('[data-step-dot]').forEach((x,i)=>x.classList.toggle('current',i===step));back.hidden=step===0;next.hidden=step===2;finish.hidden=step!==2;}
if(!form.querySelector('.noot-live-error,.errorlist')){show();next.addEventListener('click',()=>{for(const x of steps[step].querySelectorAll('input,select')){if(!x.reportValidity())return;}if(step===1&&!calc())return;step++;show();});back.addEventListener('click',()=>{step--;show();});form.addEventListener('submit',()=>steps.forEach(x=>{x.hidden=false;}));}}
