/* Exhibition tabs project the service journal. Command identity survives a dropped HTTP response. */
(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const root=by('station'), strip=by('station-interventions');
  const text=(id,v)=>{by(id).textContent=v;};
  let head=null, after=0, pending=false;
  const rates=[.25,.5,1,2,4,8,16];
  const labels={pressure_rise:'Pressure sensor offset',liquid_warming:'Liquid temperature offset',pump_condition:'P1 condition change',
    stale_outlet:'Held outlet pressure',shared_vibration:'Shared vibration origin',low_supply:'Low inlet supply',held_inlet:'Held inlet flow',
    drive_unavailable:'Drive unavailable',section_fill:'Section filling',mass_deficit:'Section mass deficit',outlet_restriction:'Outlet restriction',
    outlet_demand:'Raised outlet demand',outlet_bias:'Outlet flow bias',shared_meter:'Shared outlet meter',spot_unavailable:'Spot meter unavailable',site_alarm:'Site training alarm'};
  const checkboxes={};
  by('shift-cap').value='99';
  function button(parent,label,fn) {
    const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=fn;parent.append(b);return b;
  }
  function notify(error){text('station-status',error.message);}
  const serviceFeed=document.createElement('ol');strip.after(serviceFeed);
  async function deliver(path,body){
    const storage='exhibition-submission-'+body.id;
    sessionStorage.setItem(storage,JSON.stringify({path,body}));
    try {
      const receipt=await api(path,body);
      sessionStorage.removeItem(storage);
      if(receipt.sequence) text('applied-window','Requested · command '+receipt.sequence);
      return receipt;
    } catch(error){notify(error);}
  }
  function cmd(kind,value=null){
    if(head) return deliver('exhibition_command',{id:crypto.randomUUID(),kind,value});
  }
  for(const [name,label] of Object.entries(labels)){
    const tag=document.createElement('label'),box=document.createElement('input');
    box.type='checkbox';box.value=name;box.onchange=()=>cmd('overlay',{name,active:box.checked});
    tag.append(box,document.createTextNode(label));strip.append(tag);checkboxes[name]=box;
  }
  button(by('armageddon').parentElement,'Next episode',()=>cmd('next'));
  const presentation=button(strip,'Presentation: sequential',()=>cmd('presentation',
    head?.presentation==='independent'?'sequential':'independent'));
  by('armageddon').onclick=()=>cmd('all');by('clear-all').onclick=()=>cmd('clear');
  by('sample-pause').onclick=()=>cmd(head?.paused?'resume':'pause');
  by('sample-step').onclick=()=>cmd('step');
  const speed=d=>{if(head)cmd('speed',rates[Math.max(0,Math.min(rates.length-1,rates.indexOf(head.speed)+d))]);};
  by('faster').onclick=()=>speed(1);by('slower').onclick=()=>speed(-1);
  for(const key of ['pressure','temperature']){
    const input=by(key+'-target');
    input.oninput=()=>text(key+'-value',input.value+(key==='pressure'?' bar':' °C'));
    input.onchange=()=>cmd('target',{name:key,to:input.valueAsNumber,steps:Number(by('transition').value)});
    input.oninput();
  }
  let question=null;
  by('station-question').onclick=async()=>{
    if(!head||head.tick<2||!by('floor-question').value.trim())return;
    question??={shift:head.shift,window:'W'+head.tick,submission:crypto.randomUUID(),question:by('floor-question').value.trim()};
    try{await api('exhibition_question',question);question=null;text('station-status','Question queued for its frozen window.');}
    catch(e){notify(e);}
  };
  let observed=[], observedShift=null;
  const attach=by('station-attach');
  attach.disabled=true;
  attach.onclick=()=>{
    if(observed.length<2 || head?.shift!==observedShift)return;
    const capture={schema:'radik.station.observed_window.v01',data_origin:'synthetic_training_bench',
      shift_id:observedShift,rows:observed};
    const tick=observed.at(-1).tick;
    const file=new File([JSON.stringify(capture)+'\n'],'station-'+observedShift.slice(0,8)+'-'+tick+'.txt',{type:'text/plain'});
    root.dispatchEvent(new CustomEvent('radik-station-file',{bubbles:true,detail:file}));
    root.dispatchEvent(new CustomEvent('radik-station-focus',{detail:{shift:observedShift,tick,name:file.name}}));
    text('station-status','Observation W'+tick+' attached to the local draft.');
  };
  async function update(){
    if(pending)return;pending=true;
    try{
      const v=await api('exhibition_state?after='+after);
      if(!v.ready){text('station-status',v.fault || 'Waiting for workspace setup.');return;}
      head=v;root.dispatchEvent(new CustomEvent('radik-station-shift',{detail:{shift:v.shift}}));
      for(const row of v.rows){
        if(observedShift!==v.shift || (observed.length && observed.at(-1).tick+1!==row.tick))observed=[];
        observedShift=v.shift;observed.push(row);if(observed.length>6)observed.shift();
        attach.disabled=observed.length<2;
        root.dispatchEvent(new CustomEvent('station-sample',{detail:{shift:v.shift,row}}));after=row.tick;
      }
      for(const [k,b] of Object.entries(checkboxes)) b.checked=v.active.includes(k);
      text('station-identity',v.shift);text('station-time','Window '+v.tick+' · '+(v.tick*10)+' modeled seconds · '+v.controller);
      text('sample-speed',v.speed+'×');text('sample-pause',v.paused?'Resume simulation':'Pause simulation');
      text('sample-mode',v.fault?'Acquisition paused':v.paused?'Paused':'Live');
      presentation.textContent='Presentation: '+v.presentation+(v.waiting_case?' · next episode waits for case '+v.waiting_case.slice(0,8):'');
      const last=v.commands[0];
      if(last)text('applied-window',last.applied===null?'Requested · command '+last.sequence:
        'Command '+last.sequence+' · effective W'+last.applied+(last.applied>v.tick?' (next sample)':''));
      text('station-status',v.fault || (v.episodes?'Shift running · automatic episodes enabled':'Monitoring · automatic episodes off')+' · 1 concurrent case · 3 roles/case · awaiting intake '+v.queued);
      serviceFeed.replaceChildren(...v.events.filter(e=>e.kind.startsWith('TRAINING_')||['SPONTANEOUS_EPISODE','OBSERVED_RECOVERY','ACQUISITION_GAP','BALANCE_COVERAGE_RESTORED'].includes(e.kind)).slice(0,5).map(e=>{
        const li=document.createElement('li');li.textContent='W'+e.window+' · '+e.kind.toLowerCase().replaceAll('_',' ')+(e.detail.controls?' '+e.detail.slot+' · '+e.detail.controls.map(c=>labels[c]).join(', '):e.detail.after?' · '+e.detail.after:'');return li;
      }));
      const row=v.rows.at(-1);
      if(row){
        const nodes=row.observations.flatMap(x=>{
          const a=document.createElement('dt'),b=document.createElement('dd');a.textContent=x.channel;
          b.textContent=(x.quality==='awaiting'?'Unavailable':x.value+' '+x.unit)+' · '+x.quality+' · '+x.origin;return [a,b];
        });
        const dest=by('station-readings')||by('station-values');if(dest)dest.replaceChildren(...nodes);
      }
    }catch(e){notify(e);}finally{pending=false;}
  }
  button(strip,'Lose next ticket acknowledgement (exercise)',()=>cmd('lose_ticket_ack'));
  button(strip,'Check last unconfirmed training ticket',async()=>{
    const ev=head?.events.find(x=>x.kind==='TRAINING_ACK_UNKNOWN');
    if(!ev)return text('station-status','No unconfirmed ticket in the recent feed.');
    try{const r=await api('exhibition_reconcile',{id:ev.detail.id});text('station-status',r.status);}
    catch(e){notify(e);}
  });
  button(strip,'Resume acquisition after storage repair',()=>api('exhibition_recover',{}).catch(notify));
  button(strip,'Recheck pending command receipts',async()=>{
    for(const k of Object.keys(sessionStorage).filter(k=>k.startsWith('exhibition-submission-'))){
      const {path,body}=JSON.parse(sessionStorage.getItem(k));await deliver(path,body);
    }
  });
  update();setInterval(update,1000);
})();

