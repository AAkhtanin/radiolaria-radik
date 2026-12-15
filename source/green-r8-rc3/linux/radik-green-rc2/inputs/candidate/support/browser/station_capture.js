/* Station observation selection for the existing Green document review. */
(async () => {
  'use strict';
  const root = document.querySelector('#station');
  const plant = globalThis.Plant;
  const make = id => document.querySelector('#station-' + id);
  const key = 'radik.station.exhibition.shift.v01';
  const cadence = 10;
  const historyBound = 6;
  const questions = [
    "What changed, what evidence can we trust, and what still needs a duty engineer's review?",
    "Which observations form a usable baseline for the next handover?",
    "What changed during the last recorded operating transition?",
    "How much of the inlet and outlet difference is explained by the inventory change?",
    "Is the evidence sufficient to characterize the latest flow difference?",
    "Which observations share an upstream source, and which are independent?",
    "Do the pressure and pump observations cover the same interval?",
    "Which stable-looking values were actually measured again?",
    "What did the effective-dated amendment change about the earlier window?",
    "Which conclusions remain open after the second amendment?",
    "What coverage is available after maintenance?",
    "What should the next duty engineer verify before closing this investigation?"
  ];
  let ownsSampler=false;
  let saved;
  try { saved = JSON.parse(localStorage.getItem(key)); } catch (_) { saved = null; }
  // A restarted local server can have a different browser origin. Rebuild from recorded sampling steps.
  if(token){
    try{
      let cursor=0, restored;
      for(;;){
        const page=await api('station_cursor?after='+cursor);
        if(!page.steps.length)break;
        if(!restored)restored={id:page.shift,acquired:[page.steps[0][2]],changes:[],finalized:1};
        for(const [tick,stamp,,change] of page.steps){
          if(page.shift!==restored.id || tick!==restored.acquired.length+1)throw Error('Sampling cursor has a gap');
          restored.acquired.push(stamp);if(change)restored.changes.push(change);
          restored.finalized=cursor=tick;
        }
        if(page.steps.length<128)break;
      }
      if(restored && (saved?.id!==restored.id || saved.finalized<=restored.finalized))saved=restored;
    }catch(error){make('status').textContent='Sampler unavailable · '+error.message;return;}
  }
  if (!saved || !/^[a-f0-9-]{36}$/.test(saved.id) || !Array.isArray(saved.acquired) ||
      !Array.isArray(saved.changes) || saved.acquired.some(stamp => !Number.isInteger(stamp))) {
    saved = {id:crypto.randomUUID(), acquired:[], changes:[], finalized:1};
  }
  const sim = plant.make(1);
  const initialAcquisition = Math.floor(Date.now()/1000);
  if (!saved.acquired.length) saved.acquired.push(initialAcquisition);

  function store() {
    if(!ownsSampler) return;
    try { localStorage.setItem(key, JSON.stringify(saved)); }
    catch (_) { make('status').textContent = 'The browser could not persist the station cursor.'; }
  }

  function step() {
    const next = saved.changes.find(change => change.tick === sim.ticks+1);
    if(next?.scenario) sim.setScenario(next.scenario);
    if (next) {
      sim.setOverlays(next.overlays);
      for (const [id,target] of Object.entries(next.targets || {})) sim.adjust(id,target.to,target.steps);
    }
    sim.step();
  }
  function sync() {
    let cursor;
    try {cursor=JSON.parse(localStorage.getItem(key));}catch(_){return;}
    if(cursor && cursor.id===saved.id && cursor.acquired.length>=sim.ticks){
      saved=cursor;
      while(sim.ticks<saved.acquired.length)step();
    }else if(cursor && cursor.id!==saved.id){location.reload();return;}
  }
  while (sim.ticks < saved.acquired.length) step();
  function clock() {
    make('identity').textContent = saved.id;
    make('time').textContent = (sim.ticks * cadence).toLocaleString() + ' modeled seconds';
    make('attach').disabled = sim.history.length < 2;
    const data = sim.history.at(-1);
    const values = plant.channels.map(channel => {
      const term = document.createElement('dt');
      term.textContent = channel.label;
      const desc = document.createElement('dd');
      desc.textContent = (data.quality[channel.id]==='awaiting'?'Unavailable':data.values[channel.id]+' '+channel.unit)+' · '+data.quality[channel.id]+' · '+data.origins[channel.id];
      return [term, desc];
    }).flat();
    make('readings').replaceChildren(...values);
    root.dispatchEvent(new CustomEvent('station-sample',{detail:{shift:saved.id, row:JSON.parse(capture()).rows.at(-1)}}));
  }
  for (const question of questions) {
    const option = document.createElement('option');
    option.textContent = question;
    make('questions').append(option);
  }
  make('questions').addEventListener('change', () => {
    if (make('questions').selectedIndex)
      $('floor-question').value = make('questions').value;
    document.querySelector('#goal').dispatchEvent(new Event('input'));
  });
  function capture(tick = sim.ticks) {
    const selected = sim.history.slice(Math.max(0,tick-historyBound),tick).map(row => ({
      tick:row.tick,
      scenario_seconds:row.tick * cadence,
      acquired_at:saved.acquired[row.tick - 1],
      operational_context:{operating_record:row.context.operatingRecord, inventory_window_seconds:cadence},
      observations:plant.channels.map(channel => ({
        channel:channel.id, unit:channel.unit,
        value:row.values[channel.id], sequence:row.sequences[channel.id],
        acquired_at:saved.acquired[row.sequences[channel.id] - 1] || null,
        origin:row.origins[channel.id], quality:row.quality[channel.id]
      }))
    }));
    const observed = {schema:'radik.station.observed_window.v01', data_origin:'synthetic_training_bench',
      shift_id:saved.id, rows:selected};
    return JSON.stringify(observed)+'\n';
  }
  make('attach').addEventListener('click', () => {
    const file = new File([capture()], 'station-' + saved.id.slice(0,8) + '-' + sim.ticks + '.txt', {type:'text/plain'});
    root.dispatchEvent(new CustomEvent('radik-station-file', {bubbles:true,detail:file}));
    root.dispatchEvent(new CustomEvent('radik-station-focus', {detail:{shift:saved.id,tick:sim.ticks,name:file.name}}));
    make('status').textContent = 'Station window selected for exact review. The bench continues to advance.';
  });
  const instructor = make('interventions');
  const limits = {pressure:.84,temperature:5.6};
  const units = {pressure:'bar',temperature:'°C'};
  const knobs = {pressure:'pressure_rise',temperature:'liquid_warming'};
  const nextTick = () => sim.ticks+1;
  const selected = () => [...instructor.querySelectorAll(':checked')].map(el=>el.value);
  function commit(targets={}) {
    if(!ownsSampler)return;
    const tick=nextTick(), prior=saved.changes.at(-1);
    const entry={tick,overlays:selected(),targets:{...(prior?.tick===tick ? prior.targets : {}),...targets}};
    if (prior?.tick===tick) saved.changes.pop();
    saved.changes.push(entry);
    store();
    $('applied-window').textContent='Pending · W'+tick;
  }
  function label(id) {
    const value=Number($(id+'-target').value);
    $(id+'-value').value=(value>0?'+':'')+value+' '+units[id];
  }
  for (const {id,label:title} of plant.overlays) {
    const wrapper=document.createElement('label'), box=document.createElement('input');
    box.type='checkbox';box.value=id;box.checked=(saved.changes.at(-1)?.overlays || sim.activeOverlays).includes(id);
    const key=Object.keys(knobs).find(key=>knobs[key]===id);
    wrapper.append(box,' '+(key==='pressure'?'Pressure offset':key==='temperature'?'Temperature offset':title));
    instructor.append(wrapper);
    box.addEventListener('change',()=>{
      if (!key) return commit();
      $(key+'-target').value=box.checked?limits[key]:0;
      label(key);
      commit({[key]:{to:Number($(key+'-target').value),steps:Number($('transition').value)}});
    });
  }
  for (const key of Object.keys(knobs)) {
    const input=$(key+'-target');
    input.value=saved.changes.findLast(entry=>entry.targets?.[key])?.targets[key].to || 0;
    label(key);
    input.addEventListener('input',()=>label(key));
    input.addEventListener('change',()=>{
      const to=Number(input.value);
      instructor.querySelector('[value="'+knobs[key]+'"]').checked=to!==0;
      commit({[key]:{to,steps:Number($('transition').value)}});
    });
  }
  function all(active) {
    for (const box of instructor.querySelectorAll('input')) box.checked=active;
    const targets={};
    for (const key of Object.keys(knobs)) {
      const to=active?limits[key]:0;
      $(key+'-target').value=to;label(key);
      targets[key]={to,steps:Number($('transition').value)};
    }
    commit(targets);
  }
  $('armageddon').onclick=()=>all(true);
  $('clear-all').onclick=()=>all(false);
  let transmitting = false;
  const captureEvent = new CustomEvent('radik-station-shift',{detail:{shift:saved.id}});
  root.dispatchEvent(captureEvent);
  async function finalize() {
    if (!ownsSampler || state?.phase==='quitting' || transmitting || saved.finalized >= sim.ticks) return;
    transmitting = true;
    const tick = Math.max(2,saved.finalized+1);
    root.dispatchEvent(new CustomEvent('radik-station-observation',{detail:{
      capture:capture(tick), sampler:{setting:saved.changes.find(change=>change.tick===tick) || null}, done: ok => {
        if (ok) { saved.finalized=tick;store(); if (awaitingCapture) submitQuestion(); }
        transmitting=false;
      }
    }}));
  }
  let pendingQuestion=null, awaitingCapture=false, questionSending=false;
  function submitQuestion() {
    if (questionSending || !pendingQuestion) return;
    awaitingCapture=saved.finalized<JSON.parse(pendingQuestion.capture).rows.at(-1).tick;
    if (awaitingCapture) {
      make('status').textContent='Waiting for this frozen observation to be recorded.';
      return;
    }
    questionSending=true;
    root.dispatchEvent(new CustomEvent('radik-station-question',{detail:{
      request:pendingQuestion,done:ok=>{
        questionSending=false;
        if (ok) {pendingQuestion=null;make('status').textContent='Visitor question queued.';}
      }
    }}));
  }
  make('question').addEventListener('click',()=>{
    if(!pendingQuestion){
      if(sim.ticks<2 || !$('floor-question').value.trim()) return;
      pendingQuestion={capture:capture(),submission:crypto.randomUUID(),question:$('floor-question').value};
    }
    submitQuestion();
  });
  store();
  clock();
  const speeds=[.25,.5,1,2,4,8];
  let speed=2, paused=false, timer;
  function advance() {
    if (!ownsSampler || state?.phase==='quitting') return;
    // Record simulated changes for deterministic reconstruction. These settings are never captured as evidence.
    const tick=sim.ticks+1;
    if(tick>120 && tick%53===0 && saved.changes.at(-1)?.tick!==tick){
      const possibilities=['normal','condition','shared','transition','stale','imbalance'];
      const random=crypto.getRandomValues(new Uint32Array(1))[0];
      saved.changes.push({tick,scenario:possibilities[random%possibilities.length],overlays:selected(),targets:{}});
    }
    step();
    saved.acquired.push(Math.floor(Date.now()/1000));
    if (saved.changes.at(-1)?.tick===sim.ticks) $('applied-window').textContent='Applied · W'+sim.ticks;
    store();clock();finalize();
  }
  function schedule() {
    clearInterval(timer);
    if (ownsSampler && !paused) timer=setInterval(advance,1000/speeds[speed]);
    $('sample-speed').value=speeds[speed]+'× simulation';
    $('sample-mode').textContent=ownsSampler?(paused?'Paused':'Live'):'Following sampling tab';
    $('sample-pause').textContent=paused?'Resume':'Pause';
    $('sample-step').disabled=!paused;
    $('slower').disabled=speed===0;
    $('faster').disabled=speed===speeds.length-1;
  }
  $('sample-pause').onclick=()=>{paused=!paused;schedule();};
  $('sample-step').onclick=advance;
  $('slower').onclick=()=>{speed=Math.max(0,speed-1);schedule();};
  $('faster').onclick=()=>{speed=Math.min(speeds.length-1,speed+1);schedule();};
  // Drain pending finalized observations even while sample acquisition is paused.
  setInterval(finalize,250);
  function enableOwnerControls(on){
    for(const node of document.querySelectorAll('#station-interventions input,#pressure-target,#temperature-target,#armageddon,#clear-all,#transition,#sample-step,#sample-pause,#slower,#faster'))
      node.disabled=!on;
    if(on)schedule();
  }
  enableOwnerControls(false);
  window.addEventListener('storage',e=>{if(!ownsSampler && e.key===key){sync();clock();}});
  navigator.locks.request('radik.station.sampling.v02',async()=>{
    sync();ownsSampler=true;store();clock();enableOwnerControls(true);
    try {await new Promise(resolve=>window.addEventListener('pagehide',resolve,{once:true}));}
    finally {ownsSampler=false;clearInterval(timer);}
  }).catch(()=>{make('status').textContent='Sampling requires a browser with local Web Locks.';});
})();
