let marketReceipt=null,marketBusy=false,marketIdle=false;
function renderMarketEntry(view){
  const visible=Boolean(view && !view.comparison && !state.exhibition);
  show('m9',visible);
  const idle=visible && state.phase==='idle';
  if(marketIdle!==idle){
    marketIdle=idle;
    if(idle)marketAction('view');
    else{
      $('m9-toggle').disabled=true;
      show('m9-content',false);
      put('m9-message','Set up this Green installation below or finish the active session first.');
    }
  }else if(visible && !idle && !marketReceipt){
    put('m9-message','Choose Set up this Green installation below. No provider sign-in is needed.');
  }
}
function marketName(goal){
  return ({price_one:'One lowest price',price_all:'All lowest prices',g4:'Negotiation · G4',risk:'Risk review'})[goal]||'Case opened';
}
function marketHint(){
  const risk=$('m9-goal').value==='risk';
  if(risk)$('m9-fee').value='5';
  $('m9-fee').disabled=risk;
  put('m9-hint','Next decision · '+(risk?'Risk uses X = 5 and checks coverage separately. Try the case where X cannot serve Rye for a processor inquiry.':
    'Rye 365 · Oak 425 · Bank Y 75 · Search 3. Try 51 then 52 for G4, or compare one and all at 75.'));
}
function marketReason(m){
  const f=m.fact===true?'X confirmed coverage for Rye.':m.fact===false?'X confirmed it cannot serve Rye.':'';
  const evidence=m.question==='requested'?'One free coverage question. '+f:
    m.question==='reused'?'Reused the current coverage receipt. '+f:
    m.question==='skipped'?'No question. The requested answer holds with either coverage value.':'';
  let text=({
    NEW:'Choose a decision and fee. The buyer has no coverage receipt yet.',
    READY:'The risk calculation favors a separate processor inquiry. Only the owner can approve its two training units.',
    ALLOWED:'Approved for this plan and attempt only. Send once or turn the lesson off.',
    DECLINED:'The owner declined. No paid processor inquiry was sent.',
    UNKNOWN:'Outcome unknown. Two units stay reserved. Do not send again.',
    CONFIRMED:'An original receipt settled the inquiry once. There was no order.',
    HISTORICAL:'The permission expired. The original receipt is saved. Two training units were settled once. No current advice.'+
      (m.enabled?' Start a new case when ready.':' Enable the lesson to start a new case.'),
    PENDING_USE:m.enabled?'Use the saved receipt once. No new charge or status read.':'Receipt saved. The lesson is off. No automatic action.',
    EXPIRED:'The basis expired. Retain the history and stop here.',
    REVOKED:'Permission is no longer current. The earlier record remains.',
    SKIP:'No paid processor inquiry is justified for this risk profile.',
    TIE:'The risk policies tie. No processor inquiry can be issued.',
    OUTSIDE_PROFILE:'This case is outside the approved risk example. No processor inquiry is permitted.',
    SPENT:'The inquiry was already used. There is no new permission.'
  })[m.status];
  if(m.status==='KNOWN'){
    text=m.goal==='g4'?'G4 compares gains for all parties. '+(m.question==='skipped'?
      'Changing coverage leaves the same leaders.':'Coverage determines which offers enter the comparison.'):
      m.goal==='price_all'?'Every lowest-price pair must be identified.':'One pair is enough, even if a second one could tie.';
  }
  if(m.held){
    text='Outcome unknown. Two training units stay reserved. '+(!m.enabled?
      'The lesson is off. Enable it to inspect any remaining status right. No automatic retry.':
      m.allowed.includes('status')?'Check the original status once. This cannot send the inquiry again.':
      'No status read remains. Keep this case for owner review. Do not send again.');
  }
  return [text||m.reason||'No new permission. Read the saved entry for this step.',evidence].filter(Boolean).join(' ');
}
function marketPaint(receipt){
  marketReceipt=receipt;
  const m=receipt.market,can=k=>m.allowed.includes(k);
  // Initialize once per saved case. A refresh must not discard unsubmitted edits.
  if(m.case && m.case!==marketPaint.savedCase){
    marketPaint.savedCase=m.case;
    if(['g4','price_one','price_all'].includes(m.goal) && [5,51,52,75].includes(m.fee)){
      $('m9-goal').value=m.goal;
      $('m9-fee').value=String(m.fee);
    }else if(m.status==='NEW'){
      $('m9-goal').value='g4';
      $('m9-fee').value='51';
    }
  }
  $('m9').dataset.held=m.held?'yes':'no';
  put('m9-tag',(m.enabled?'On':'Off')+(m.held?' · 2 held':' · Mathematics 3.0'));
  put('m9-toggle',m.enabled?'Turn off':'Enable market');
  $('m9-toggle').disabled=!can(m.enabled?'disable':'enable');
  show('m9-content',Boolean(m.enabled||m.case||m.history.length));
  show('m9-current',Boolean(m.case));
  show('m9-new',m.enabled&&can('new'));
  show('m9-form',m.enabled&&can('plan'));
  show('m9-hint',m.enabled&&can('plan'));
  show('m9-root',m.enabled&&can('root'));
  show('m9-delivery',m.enabled&&can('send'));
  put('m9-status',m.status==='PENDING_USE'?'Use saved receipt':'Check original status');
  show('m9-status',m.enabled&&can('status'));
  marketWarning();
  show('m9-record',Boolean(m.history.length));
  put('m9-help',m.enabled?'Local lesson only. Choose X’s answer for a new case. The buyer must establish it separately. No real orders or payments.':
    'Off. Saved records remain local. Enabling this lesson does not sign you in or approve spending.');
  if(m.case){
    const pair=(m.winners||[]).join('  ·  ');
    put('m9-label','Saved case · '+marketName(m.goal)+(m.fee?' / X = '+m.fee:'')+' / '+m.status);
    put('m9-ref','Case '+m.case.slice(0,10));
    put('m9-answer',m.held?'Outcome unknown':pair?pair+(m.amount!=null?'  ·  '+m.amount+' units':''):
        m.status==='NEW'?'Ready to compare':m.status==='READY'?'Owner choice needed':m.status.replaceAll('_',' '));
    put('m9-why',marketReason(m));
    put('m9-proof',m.head?'Plan '+m.head.slice(0,12)+' · local advice only':'');
    put('m9-balance','Training units · '+m.held+' held · '+m.paid+' settled · Send slots used '+m.sends+' · Status slots used '+m.reads);
    put('m9-receipt',m.receipt?'Original receipt '+m.receipt:'');
  }
  $('m9-history').replaceChildren(...m.history.slice().reverse().map(h=>{
    const row=element('li','');
    row.append(element('span',[h.status,h.goal&&marketName(h.goal),h.fee&&'X = '+h.fee,(h.winners||[]).join(', '),h.question,h.status==='HISTORICAL'?'2 settled · no current advice':null].filter(Boolean).join(' · ')));
    row.append(element('small',[h.case&&'Case '+h.case.slice(0,10),h.receipt&&'Receipt '+h.receipt].filter(Boolean).join(' · ')));
    return row;
  }));
  marketHint();
}
async function marketAction(op,parameters={}){
  if(marketBusy || !marketIdle || (op!=='view'&&!marketReceipt))return;
  marketBusy=true;
  $('m9').setAttribute('aria-busy','true');
  put('m9-message',op==='view'?'':'Checking the saved case…');
  try{
    const value=op==='view'?{op}:{op,stamp:marketReceipt.stamp,...parameters};
    const receipt=await api('home',{action:'training_market',value});
    if(marketIdle)marketPaint(receipt);
    put('m9-message','');
  }catch{
    marketReceipt=null;
    show('m9-content',false);
    $('m9-toggle').disabled=true;
    put('m9-message','The saved state could not be confirmed. Read saved state before doing anything else. Do not repeat an inquiry.');
  }finally{
    marketBusy=false;
    $('m9').removeAttribute('aria-busy');
  }
}
$('m9-refresh').onclick=()=>marketAction('view');
$('m9-toggle').onclick=()=>marketAction(marketReceipt?.market.enabled?'disable':'enable');
$('m9-yes').onclick=()=>marketAction('new',{coverage:true});
$('m9-no').onclick=()=>marketAction('new',{coverage:false});
$('m9-goal').onchange=marketHint;
$('m9-plan').onclick=()=>marketAction('plan',{goal:$('m9-goal').value,fee:Number($('m9-fee').value),caption:'Offer'});
$('m9-approve').onclick=()=>marketAction('root',{approve:true,head:marketReceipt?.market.head});
$('m9-decline').onclick=()=>marketAction('root',{approve:false,head:marketReceipt?.market.head});
function marketWarning(){
  show('m9-warning',$('m9-route').value==='absent');
}
$('m9-route').onchange=marketWarning;
$('m9-send').onclick=()=>marketAction('send',{delivery:$('m9-route').value,head:marketReceipt?.market.head});
$('m9-status').onclick=()=>marketAction('status');
