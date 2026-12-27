/* Validate available target type/frequency pairs before posting; server remains authoritative. */
(()=>{'use strict';
 const form=document.querySelector('[data-target-create]');if(!form)return;
 const subtype=form.querySelector('[name="subtype"]'),kind=form.querySelector('[name="kind"]'),cat=form.querySelector('[name="category"]');
 const allowed={ordinary:['monthly','annual','rolling','one_time'],bill:['monthly','annual'],debt:['rolling'],savings:['rolling'],rent:['annual'],purchase:['one_time']};
 function update(){
   const permitted=allowed[subtype.value]||[];
   for(const option of kind.options)option.disabled=!permitted.includes(option.value);
   if(!permitted.includes(kind.value))kind.value=permitted[0]||'';
 }
 if(cat){cat.addEventListener('change',()=>{
   const role=cat.selectedOptions[0]?.dataset.role;
   if(['debt','rent','savings'].includes(role) && subtype.querySelector(`option[value="${role}"]`))subtype.value=role;
   update();
 });}
 subtype.addEventListener('change',update);update();
})();
