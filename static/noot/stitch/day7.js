'use strict';
const day7Form=document.getElementById('day7-rules');
if(day7Form){
 const fields=[...day7Form.querySelectorAll('[data-weight-group]')];
 const groups=new Map();
 for(const f of fields){const key=f.dataset.weightGroup;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(f);}
 function bps(v){if(!/^\d{1,3}(\.\d{1,2})?$/.test(v))return null;const [a,b='']=v.split('.');const n=Number(a)*100+Number(b.padEnd(2,'0'));return n<=10000?n:null;}
 function validate(){let ok=true;for(const [key,items] of groups){const vals=items.map(x=>bps(x.value));const sum=vals.reduce((a,b)=>a+(b??0),0);const valid=vals.every(x=>x!==null)&&sum===10000;const output=[...day7Form.querySelectorAll('[data-total-for]')].find(x=>x.dataset.totalFor===key);if(output){output.textContent=`Draft total: ${(sum/100).toFixed(2)}% ${valid?'· Valid':'· Must equal 100%'}`;output.classList.toggle('invalid',!valid);}ok=ok&&valid;}return ok;}
 fields.forEach(x=>x.addEventListener('input',validate));validate();
 day7Form.addEventListener('submit',e=>{if(!validate()){e.preventDefault();const invalid=day7Form.querySelector('.day7-total.invalid');if(invalid){invalid.scrollIntoView({block:'center'});const field=fields.find(x=>x.dataset.weightGroup===invalid.dataset.totalFor);if(field)field.focus();}}});
}
// Progressive enhancement: ordered destinations can be edited without typing codes.
const choices=[...document.querySelectorAll('#day7-destinations [data-code]')].map(x=>({code:x.dataset.code,name:x.dataset.name}));
for(const field of document.querySelectorAll('[data-route-editor]')){
 const wrapper=document.createElement('div');wrapper.className='day7-route-editor';
 const list=document.createElement('ol');list.className='day7-route-list';
 const select=document.createElement('select');select.className='noot-live-input';select.setAttribute('aria-label','Choose redistribution destination');
 const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose a destination';select.append(placeholder);
 for(const c of choices.filter(x=>x.code!==field.dataset.routeEditor)){const opt=document.createElement('option');opt.value=c.code;opt.textContent=c.name;select.append(opt);}
 const add=document.createElement('button');add.type='button';add.className='noot-live-tab';add.textContent='Add destination';
 function values(){return field.value.split(',').map(x=>x.trim()).filter(Boolean);}
 function write(v){field.value=v.join(', ');field.dispatchEvent(new Event('input',{bubbles:true}));}
 function render(){list.replaceChildren();const codes=values();for(const [i,code] of codes.entries()){const item=document.createElement('li');const label=document.createElement('span');label.textContent=`${i+1}. ${choices.find(c=>c.code===code)?.name??code}`;item.append(label);for(const [title,action,disabled] of [['↑',()=>{const v=values();[v[i-1],v[i]]=[v[i],v[i-1]];write(v);},i===0],['↓',()=>{const v=values();[v[i],v[i+1]]=[v[i+1],v[i]];write(v);},i===codes.length-1],['Remove',()=>write(values().filter((_,j)=>j!==i)),false]]){const button=document.createElement('button');button.type='button';button.className='noot-live-tab';button.textContent=title;button.setAttribute('aria-label',`${title==='↑'?'Move up':title==='↓'?'Move down':'Remove'} ${code}`);button.disabled=disabled;button.addEventListener('click',action);item.append(button);}list.append(item);}}
 add.addEventListener('click',()=>{if(select.value&&!values().includes(select.value))write([...values(),select.value]);});field.addEventListener('input',render);wrapper.append(list,select,add);field.after(wrapper);render();
}
