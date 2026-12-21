// Personal fields never enter the item form. Any edit invalidates the selected package.
let itemKey=null;
function resetItem(){
  itemKey=null; show('rc-exam',false);show('rc-admit',false);put('rc-summary','');
}
const itemFields=Array.from($('rc-new').querySelectorAll('input'));
for(const input of itemFields)input.addEventListener('input',resetItem);
async function itemStep(action){
  if(domainBusy)return;
  for(const input of itemFields)input.disabled=true;
  try{
    if(action==='item_preview'){
      resetItem();
      const [name,words,item,label,total]=itemFields.map(el=>el.value.trim());
      if(!name||!words||!item||!label||!/^\d+$/.test(total)){
        put('rc-summary','Complete every field. Use a whole number for stock.');return;
      }
      const result=await domainCommand(action,{name,words,item,label,total:Number(total)});
      if(!result?.id){put('rc-summary','Check the item code, search words and quantity.');return;}
      itemKey=result.id;
      put('rc-summary',[name,label,item,total+' units',result.implementation.terms.join(' · '),itemKey.slice(0,12)].join(' — '));
      show('rc-exam',true);
    }else if(itemKey){
      const result=await domainCommand(action,itemKey);
      if(!result||result.reason){put('rc-summary','Stopped. '+($('domain-feedback').textContent||'Check setup and item.'));return;}
      if(action==='exam'){
        show('rc-exam',false);show('rc-admit',true);
        put('rc-summary','Exam complete · '+itemKey.slice(0,12)+' · Local admission only.');
      }else{
        show('rc-admit',false);firstChoice.value=itemKey;
        firstChoice.dispatchEvent(new Event('change'));
        put('rc-summary','Admitted locally. Check the selected service, unit and price before publishing.');
        firstUnit.focus();
      }
    }
  }finally{for(const input of itemFields)input.disabled=false;}
}
$('rc-prepare').onclick=()=>itemStep('item_preview');
$('rc-exam').onclick=()=>itemStep('exam');
$('rc-admit').onclick=()=>itemStep('admit');
