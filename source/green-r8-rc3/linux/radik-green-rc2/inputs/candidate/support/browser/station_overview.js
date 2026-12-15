/* The exhibition is a view of the existing capture, explicit Green confirmation and public receipts. */
(() => {
  'use strict';
  const root=$('station');
  const archive=new Map(), cases=new Map(), samples=[], capacities=new Map();
  let pageIds=[], selected=null, pinned=false, currentShift='', recording=null, busy=false, scope='';
  let caseSignature='', listSignature='', rawText='', openTimeline=false;
  const seenTraces=new Map(), seenCaptures=new Map(), seenRoles=new Map();
  const channels=globalThis.Plant.channels;
  const text=(id,value)=>{if ($(id).textContent!==value) $(id).textContent=value;};
  const stamp=value=>typeof value==='number'?new Date(value*1000).toLocaleTimeString('en-GB',{timeZone:'UTC'})+' UTC':value || '';
  const lookup=(row,id)=>row?.observations.find(item=>item.channel===id);
  function reading(item) {
    if (!item || item.quality==='awaiting') return 'Unavailable';
    return item.value+' '+item.unit+(item.quality==='current'?'':' · '+item.quality+' W'+item.sequence);
  }
  function observation(row) {
    if (row.kind==='MANUAL') return row.body.question;
    const labels={'pressure-departure':'Pressure','thermal-departure':'Liquid temperature','condition-change':'Pump indicators',
      'stale-sample':'Held outlet reading','shared-origin':'Shared vibration origin','balance-departure':'Interval imbalance'};
    return (row.body.changes || []).map(c=>{
      if (c.current==='CLEAR' && c.previous==='PRESENT' && c.finding==='pressure-departure') return 'The pressure reading returned to the training range.';
      const name=labels[c.finding] || c.finding;
      if (c.current==='UNKNOWN') return name+' can no longer be assessed with the available coverage.';
      if (c.finding==='pressure-departure' || c.finding==='thermal-departure')
        return name+(c.current==='PRESENT'?' moved outside the training range.':' is within the training range.');
      return name+(c.current==='PRESENT'?' observed.':c.current==='CLEAR'?' cleared in this window.':' · '+c.current);
    }).join(' ') || 'Evidence revision requires review.';
  }
  function item() {return archive.get(selected) || cases.get(selected);}
  function traceFor(c) {return c.trace || seenTraces.get(c.row.identity);}
  function captureFor(c) {return c.capture || seenCaptures.get(c.row.identity);}
  function closed() {return ['closed','quitting'].includes(state?.phase);}
  function currentRole(c) {
    const role=seenRoles.get(c.row.identity);
    return role && c.row.attempts?.some(a=>a.id===role.reservation_id)?role:null;
  }
  function productFor(c,tr) {
    if (tr) return tr.proposal;
    const role=currentRole(c);
    return role?{public_response:role.public_response}:null;
  }
  function publicFields(text) {
    try { return JSON.parse(text); } catch { return null; }
  }
  function refusalText(r) {
    const f=r.refusal;
    if (r.status==='UNKNOWN_CLOSED') return 'Remote outcome unknown. The charged attempt was retained and the case was closed without resending.';
    if (['plan_response_failed','plan_response_incomplete','plan_explicit_model_refusal'].includes(f.reason)) {
      return 'Provider reported '+f.reason.replace(/^plan_(response_)?/, '').replaceAll('_',' ')+'. Retained native returns: '+f.native_cells+'.';
    }
    if (f.deferred && f.reason==='no_reviewable_claims') return 'Case deferred. Native Work returned '+f.native_cells+' cells. The Architect response supplied no grounded claim for the Critic to review.';
    if (f.deferred && f.reason==='local_measurement_capacity') return 'Case deferred. The available local cell allowance could not fund a complete measurement.';
    if (f.deferred) return 'Case deferred. The response was recorded. No available measurement was supported within this case.';
    const reason={
      dynamic_role_architect_projected_span:'a quotation crossed an admitted fragment boundary',
      station_architect_duplicate_fragment:'the same admitted fragment was selected twice',
      dynamic_role_duplicate_span:'the same evidence claim was selected twice',
      plan_completed_proposal_schema_invalid:'the complete response did not match the offered choices',
      dynamic_role_critic_reads:'the assessment cited a missing claim'
    }[f.reason] || f.reason;
    const detail=f.product_path?.length?' ('+f.product_path.join('.')+')':'';
    const replies=r.attempts.filter(a=>a.terminal).map(a=>a.role).join(', ');
    return f.role+' proposal refused: '+reason+detail+'. Responded: '+replies+'. Native cells returned: '+f.native_cells+'.';
  }
  function status(c) {
    const r=c.row, tr=traceFor(c), role=currentRole(c);
    if (tr?.result_id && tr.consumed?.disposition==='USED') return 'Saved answer';
    if (r.auth_wait && r.status.startsWith('CRITIC_')) {
      if (r.auth_wait.phase==='STOPPED') return 'Critic not sent · '+(r.auth_wait.reason==='OWNER_DECLINED_LOGIN'?'sign-in declined':r.auth_wait.reason);
      if (r.auth_wait.phase==='LOGIN_CONFIRMED') return 'Sign-in confirmed · checking Critic dispatch';
      return r.auth_wait.phase==='LOGIN_STARTED'?'Critic waiting · sign-in started':'Critic waiting for owner sign-in';
    }
    if (r.status==='UNKNOWN_CLOSED') return 'Delivery unknown · closed without retry';
    if (r.status==='REQUEST_NOT_SENT') {
      const reason = {station_not_sent_model_unavailable:'selected model unavailable',
        station_not_sent_permission:'permission no longer valid', station_not_sent_catalog_unavailable:'catalogue check failed',
        station_not_sent_catalog_expired:'refreshed catalogue expired', station_not_sent_scope_changed:'request checks changed'};
      return 'Request not sent · '+(reason[r.reason] || 'see receipt');
    }
    if (r.status==='UNKNOWN') return 'Delivery unknown · operator review';
    if (r.decision==='DENIED') return 'Intake refused';
    if (r.refusal?.deferred) return 'Case deferred · '+r.refusal.role;
    if (r.refusal) return 'Case refused · '+r.refusal.role;
    if (role && publicFields(role.public_response)?.station_check==='defer') return 'Deferred · further evidence requested';
    if (r.task_status?.startsWith('FAILED') || r.attempts?.some(a=>a.outcome==='FAILED')) return 'Investigation failed';
    if (r.history_number) return 'Saved answer available';
    if (r.attempts?.length) return r.attempts.at(-1).outcome==='PENDING'?'Role attempt pending':'Role returned · checking result';
    if (r.decision==='ADMITTED') return 'Intake admitted';
    if (r.operation) return 'Claim recorded';
    return 'Awaiting review and Send';
  }
  function select(id,pin=true) {
    if (!id) return;
    selected=id;pinned=pin;caseSignature='';listSignature='';
    const c=item();
    if (c && !c.recorded && !captureFor(c)) api('station_capture?id='+id).then(value=>{
      if (value.shift_id!==c.shift || value.rows.at(-1).tick!==Number(c.row.window.slice(1))) throw Error('Capture identity changed');
      seenCaptures.set(id,value);if(selected===id){draw();render();}
    }).catch(e=>text('station-status',e.message));
    render();draw();
  }
  function activate(id) {
    openTimeline=true;$('case-events').hidden=false;$('case-timeline').textContent='Hide timeline';
    select(id);
  }
  function renderCases() {
    const recent=pageIds.map(id=>cases.get(id)).filter(Boolean).reverse();
    const all=[...recent,...archive.values()];
    const key=JSON.stringify([selected,all.map(c=>[c.row.identity,status(c)])]);
    if (key===listSignature) return;
    listSignature=key;
    $('floor-cases').replaceChildren(...all.map(c=>{
      const b=element('button',(c.recorded?'Recorded ':'')+c.row.window+' · '+status(c));
      b.type='button';b.dataset.case=c.row.identity;b.setAttribute('aria-pressed',String(c.row.identity===selected));
      b.onclick=()=>activate(c.row.identity);return b;
    }));
  }
  function line(label,value) {
    const node=element('p','','case-line');node.append(element('strong',label),document.createTextNode(value));return node;
  }
  function render() {
    const c=item(), phase=state?.phase, live=state?.live;
    text('floor-session',(closed()?'Session closed':live?.status || 'Monitoring')+(live?.budget?' · '+live.budget:''));
    text('floor-notice',commandError || live?.failure || live?.notice || (phase==='unconfigured'?'Monitoring locally. Approve a workspace below to record incoming windows.':''));
    const grant=state?.shift_grant, cap=capacities.get(currentShift);
    const left=cap && Math.max(0,cap.limit-cap.used);
    const current=phase==='starting' && live?.prompt?.field==='command';
    $('shift-start').disabled=!current || !currentShift || !!grant || left==null || left<3;
    $('shift-stop').disabled=!grant;
    const pendingLogin=live?.station_access;
    $('station-access').hidden=!pendingLogin;
    if (pendingLogin) text('station-access-detail',pendingLogin.window+' · '+pendingLogin.code+' · '+pendingLogin.completed_roles+
      ' completed role calls, '+pendingLogin.returned_cells+' returned cells. Waiting before '+pendingLogin.role+' dispatch.');
    $('shift-cap').max = state?.exhibition ? String(Math.min(99,left ?? state.maximum)) : '9';
    if (state?.exhibition && Number($('shift-cap').value)>Number($('shift-cap').max)) $('shift-cap').value=$('shift-cap').max;
    const uncertain=state?.pending_unknown;
    $('prior-unknown').hidden=!uncertain;
    $('prior-unknown-close').disabled=!uncertain || writing;
    if(uncertain) text('prior-unknown-detail',uncertain.window+' · '+uncertain.role+' delivery remains unknown. Closing the case preserves its charge and unlocks new investigations.');
    $('mock-consent').hidden=$('unknown-consent').hidden=$('renewal-notice').hidden=!state?.exhibition;
    $('continue-after-unknown').disabled=!!grant;
    if(grant) $('continue-after-unknown').checked=grant.continue_after_unknown===true;
    $('export-case').hidden=$('export-shift').hidden=!state?.exhibition;
    const availability=cap?' · '+left+' installation attempts remaining · policy expires '+new Date(cap.expiry*1000).toLocaleString():'';
    text('shift-state',(grant?'Automatic · '+Math.max(0,grant.cap+grant.counted-(cap?.used ?? grant.counted))+' shift attempts remaining':state?.shift_notice || 'Manual mode')+availability);
    renderCases();
    if (!c) return;
    const r=c.row,tr=traceFor(c),product=productFor(c,tr),capture=captureFor(c);
    const literal=product?.public_response,fields=product?.accepted_fields;
    const returned=literal ? publicFields(literal):null;
    const capacity=capacities.get(c.shift);
    const exhausted=capacity && (capacity.used>=capacity.limit || Date.now()/1000>=capacity.expiry);
    const prompt=live?.prompt,ready=phase==='starting' && prompt?.field==='command' && !writing;
    const confirm=live?.review?.sources?.some(s=>s.sha256===r.body.observation_sha256 && s.name==='station-'+r.identity+'.txt');
    const slot=$('station-inline-review');
    if (live?.review && !confirm && document.body.classList.contains('station-mode')) {
      const own=Array.from(cases.values()).find(v=>live.review.sources?.some(s=>s.name==='station-'+v.row.identity+'.txt'));
      if(own && !pinned && selected!==own.row.identity){select(own.row.identity);return;}
    }
    if (document.body.classList.contains('station-mode')) slot.hidden=!confirm;
    $('case-review').hidden=c.recorded || Boolean(r.operation || confirm);
    $('case-review').disabled=!ready || exhausted || capacity?.occupied;
    $('case-history').hidden=c.recorded || !r.history_number || !!tr;
    $('case-history').disabled=!ready;
    if(confirm && exhausted) $('send').disabled=true;
    const waiting=r.attempts?.find(a=>a.outcome==='PENDING');
    let wait='';
    if (!c.recorded && !closed() && waiting && !tr) wait='Reserved · '+Math.max(0,Math.floor(Date.now()/1000-waiting.started_at))+' s wall time since reservation'+(live?.current_task===r.task_id?' · '+live.status:'');
    else if(r.status==='SHIFT_DELIVERY_RECORDED_AWAITING_TASK') wait='Shift delivery recorded. Waiting for a linked task or operator reconciliation.';
    else if (!c.recorded && !r.operation && !confirm) wait=exhausted?'Waiting for capacity or renewed owner policy. Monitoring continues.':!ready?'Start a live session or wait for the current operation.':'Review this frozen window before sending.';
    if (closed() && !c.recorded) wait='Session closed · '+status(c);
    if (r.observed_recovery) wait += ' · Observed return to baseline at '+r.observed_recovery.window;
    text('case-wait',wait);
    text('case-mode',c.recorded?'Recorded owner investigation':tr?'Recorded result · current workspace':'Current investigation');
    text('case-title',r.kind==='MANUAL'?'Visitor question':observation(r));
    $('amend-case').hidden=!!c.recorded || r.revision>2;
    const last=capture?.rows.at(-1);
    text('case-window',(state?.exhibition?'Window '+r.window.slice(1)+' · frozen ten-second observation':r.window)+' · revision '+r.revision+(pinned?' · pinned':'')+(last?' · acquired '+stamp(last.acquired_at):''));
    const key=JSON.stringify([selected,r,tr?.result_id,product?.reservation_id,Boolean(product),last?.tick,exhausted,phase,grant?.id,left,openTimeline]);
    if(key!==caseSignature){
      caseSignature=key;
      const lines=[];
      if(r.kind==='MANUAL') lines.push(line('Question',observation(r)));
      if(tr?.tree){
        for(const role of tr.roles){
          const p=role.accepted_fields;
          lines.push(line(role.role[0].toUpperCase()+role.role.slice(1),p.station_needs?.join(', ') || p.station_checks?.join(', ') || [p.verdict,p.uncertainty].filter(Boolean).join(' · ')));
        }
        lines.push(line('Conclusion',tr.conclusion));
      } else if(live?.station_roles?.length && live.current_task===r.task_id && !c.recorded && live.station_roles.some(v=>r.attempts?.some(a=>a.id===v.reservation_id)) && !tr){
        for(const role of live.station_roles){
          if(!r.attempts?.some(a=>a.id===role.reservation_id))continue;
          let p;
          try { p=JSON.parse(role.public_response); } catch { p={}; }
          lines.push(line(role.role+' · public response',p.station_needs?.join(', ') || p.station_checks?.join(', ') || p.verdict || p.station_check || role.public_response));
        }
      } else if(product) lines.push(line('Codex proposed',(fields?.station_check ?? returned?.station_check)==='interval_balance'?'Check the balance between inlet flow, outlet flow and the change in stored liquid.':returned?.station_check==='defer'?'Defer the check until further evidence is available.':literal));
      if(tr?.root) lines.push(line('Radik decision',tr.root.decision==='ACCEPT'?'Root admitted the proposed check.':String(tr.root.decision)));
      if(tr?.result_id && tr.consumed?.disposition==='USED' && Number.isFinite(tr.summary?.residual))
        lines.push(line('Measured result','The remaining difference was '+(tr.summary.residual/10000).toFixed(3)+' kg/s.'));
      if(returned?.uncertainty) lines.push(line('Still uncertain',returned.uncertainty));
      if(!tr || !product) lines.push(line('Last recorded stage',status(c)));
      if(state?.exhibition) {
        const a=tr?.roles?.find(role=>role.role==='architect')?.accepted_fields;
        const progress=a?.station_checks?.length?'Architect proposed '+a.station_checks.join(', ')+'. '+(tr.root?.decision==='ACCEPT'?'Local Root admitted the scoped work.':''):
          tr?.root?.decision==='ACCEPT'?'Local Root admitted the proposed check.':
          waiting?'Waiting for the '+waiting.role+' response.':status(c);
        const reading=tr?.summary?.checks?.find(v=>Number.isFinite(v.value_milli));
        const measured=tr?.conclusion ? (reading?reading.check+' · '+reading.value_milli+' '+reading.unit+'. ':'')+tr.conclusion:
          Number.isFinite(tr?.summary?.residual)?'Balance residual '+(tr.summary.residual/10000).toFixed(3)+' kg/s.':null;
        const openSession=phase==='starting';
        const unclaimed=r.status==='PENDING' && !r.operation && !(r.attempts?.length);
        const queueState=!openSession?'Start a new live session and authorize the shift.':
          !grant?'Automatic review needs current shift permission.':
          exhausted || grant.cap+grant.counted-(cap?.used ?? grant.counted)<3?'Waiting for capacity for the next case.':
          'The active shift may take the next independent case.';
        const next=r.refusal?queueState:unclaimed && !openSession?
          'Observation saved. A new live session is needed for review.':
          r.status==='UNKNOWN'?'Operator reconciliation of the uncertain attempt.':wait||'The next recorded decision.';
        $('case-lines').replaceChildren(line('What happened',observation(r)),line('What Radik is doing',r.refusal?refusalText(r):progress),
          line(measured?'Result':'Waiting for',measured || next));
      } else $('case-lines').replaceChildren(...lines);
      for(const item of r.measurement_followups || []){
        const box=$('case-lines'), q=item.question, t=q.target, ret=item.returned, final=item.followup;
        box.append(line('Measurement requested',t.asset+' '+t.point+' '+t.quantity+' ('+t.unit+')'),
          line('Receiver acknowledged','W'+item.ack.tick+' · '+q.request));
        if(ret?.comparison){
          const v=ret.comparison;
          for(const s of v.readings) box.append(line(s.channel,(s.milli/1000).toFixed(3)+' '+s.unit+
            ' · '+s.quality+' · '+s.origin+' · sample '+s.sequence));
          const delta=v.delta_milli_kg_s;
          box.append(line('Measurement returned',v.sample_window+' · '+stamp(v.sample_utc)),
            line('Scoped comparison',(delta==null?'':(delta>=0?'+':'')+(delta/1000).toFixed(3)+' kg/s. ')+v.conclusion),
            line('Scope',v.scope));
        }else if(!ret){
          box.append(line('Awaiting acquisition','No diagnostic reading has returned.'));
          const skip=element('button','Decline this measurement');
          skip.onclick=()=>api('exhibition_decline_measurement',{case:r.identity,id:q.request}).catch(e=>text('station-status',e.message));
          box.append(skip);
        }
        box.append(line('Diagnostic follow-up',final?.disposition || ret?.disposition || 'Pending'));
        if(final?.citation) box.append(line('Earlier local measurement',final.citation.window+' · '+final.citation.case+
          ' · '+final.citation.disposition+' · historical evidence only'));
      }
      const panel=$('shift-tree');panel.hidden=!tr?.tree;panel.replaceChildren();
      if(tr?.tree){
        const branch=id=>{
          const n=tr.tree.nodes[id],box=document.createElement('details');
          const head=element('summary',n.operation.replaceAll('_',' ')+' · '+(n.value.status || n.value.conclusion));
          const questions={investigation:'What can these scoped measurements establish?',balance:'Do the observed flows and inventory balance?',pressure:'How do the two pressure readings compare?',temperature:'What temperature difference was measured?',vibration:'Do the two P1 measurements provide independent evidence?',p1_reference:'Does a separate P1 reading corroborate the shared-origin observation?',reference:'What did the independent P2 loop observe?'};
          box.append(head,line('Question',questions[n.operation] || n.operation),
            line('Basis',['p1_reference','outlet_measurement'].includes(n.operation)?'Requested locally after the parent observed a shared origin.':n.parent?'Architect proposed this check for the frozen window.':'Architect response '+tr.roles[1].response_id),
            line('Root decision',n.decision.result.decision),
            line('Observed value',n.value.value_milli==null?'See evidence and coverage':n.value.value_milli+' '+n.value.unit),
            line('Returned',n.return_id),line('Evidence source',n.memory?'Revalidated LocalDRS return '+n.memory.prior_return:'Measured from selected window'),line('Consumed by',n.parent || 'Critic and final local Root'));
          for(const child of n.children)box.append(branch(child.cell));
          return box;
        };
        panel.append(element('h3','Admitted branches'),branch(tr.tree.root_cell));
      }
      const events=[];
      function event(title,time,ref){const node=element('li',title);if(time)node.append(element('small',time));if(ref)node.title=ref;events.push(node);}
      if(last) event('Observation window frozen · '+r.window,stamp(last.acquired_at),r.body.observation_sha256);
      if(r.operation || r.claimed_operation) event('Investigation claimed for its operation','',r.operation || r.claimed_operation);
      if(r.decision) event('Intake Root · '+(r.decision==='ADMITTED'?'admitted':'refused'),'',r.reason);
      for(const a of r.attempts || []) event('Role attempt reserved',stamp(a.started_at),a.id);
      if(tr?.transport?.send_returned || currentRole(c)) event('Role request sent · confirmed by transport receipt','',tr?.references?.transport?.sha256 || currentRole(c).transport_ref.sha256);
      if(product) event('Codex public proposal returned',tr?.transport?.finished,product.response_id);
      if(tr?.root)event('Work Root · '+tr.root.decision,'',tr.root.decision_id);
      for(const e of tr?.tree?.events || [])event(e.kind.replaceAll('_',' ').toLowerCase()+' · '+tr.tree.nodes[e.cell].operation,e.utc,e.return_id || e.returned || e.result || e.decision);
      for(const e of tr?.native_events || []) {
        const titles={CELL_START:'Native cell started',WORK:'Native Work performed',CELL_RETURN:'Cell returned its result',PARENT_CONSUMED:'Immediate parent consumed the return'};
        if(titles[e.kind]) event(titles[e.kind]+' · '+(e.payload.scope.kind || 'cell'),'Recorded batch · event '+e.payload.sequence,e.event_id);
      }
      if(tr?.consumed?.disposition==='USED')event('Parent used the checked Work result','',tr.consumed.source_artifact_id);
      if(tr?.result_id)event('Answer saved and read back',stamp(tr.accepted_at),tr.result_id);
      if(r.refusal) {
        for(const n of r.refusal.returned || []) event('Native return · '+n.operation,'',n.returned);
        event('Case closed without an accepted answer','',refusalText(r));
      } else if(r.status==='UNKNOWN' || r.decision==='DENIED' || r.task_status?.startsWith('FAILED')) event(status(c),'',r.reason);
      $('case-events').replaceChildren(...events);
      const roots=new Set([r.decision==='ADMITTED'?r.reason:null,tr?.root?.decision_id].filter(Boolean)).size;
      const na='unavailable';
      text('case-counts','This case · role attempts '+(r.attempts?.length ?? (r.operation?na:0))+' · intake / Work admission decisions '+roots+' · native D cells '+(tr?.native_cells ?? na)+' · Work '+(tr?.native_work ?? na)+' · external effects '+na);
      rawText=JSON.stringify({journal:r,window:capture,public_response:literal,accepted_fields:fields,receipts:tr || currentRole(c),saved_answer:c.answer},null,2);
      if($('case-exact').open) text('case-json',rawText);
    }
    const total=c.recorded?recording:null;
    text('shift-counts',total?'Recorded shift · '+total.cases.reduce((n,v)=>n+v.row.attempts.length,0)+' role attempts · '+total.cases.reduce((n,v)=>n+v.trace.native_cells,0)+' native D cells · '+total.cases.reduce((n,v)=>n+v.trace.native_work,0)+' Work · '+total.omitted_captures+' earlier captures omitted.':capacity?'This shift · '+capacity.shift_attempts+' role attempts · '+capacity.shift_intake_roots+' intake admissions. Installation · '+capacity.used+'/'+capacity.limit+' attempts. Native and effect totals unavailable.':'Shift totals unavailable.');
  }
  function draw() {
    if(!samples.length) return;
    const c=item(),id=$('trend-channel').value || 'discharge';
    const tick=c?Number(c.row.window.slice(1)):null;
    let rows=samples.slice(-48), label='Live · latest samples';
    if(c?.recorded){rows=recording.trend;label='Recorded owner shift · retained coverage';}
    else if(c && c.shift!==currentShift){rows=captureFor(c)?.rows || [];label='Recorded shift · frozen window';}
    else if(c && captureFor(c)){rows=[...new Map([...captureFor(c).rows,...rows].map(r=>[r.tick,r])).values()].sort((a,b)=>a.tick-b.tick);}
    if(c?.recorded) rows=rows.filter(r=>Math.abs(r.tick-tick)<=24);
    text('trend-scope',label);
    const canvas=$('trend-plot'),box=canvas.getBoundingClientRect();
    if(box.width<1 || !rows.length) return;
    const dpr=window.devicePixelRatio||1,w=box.width,h=box.height;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);
    const pts=rows.map(row=>({row,v:lookup(row,id)}));
    const ok=pts.filter(p=>p.v?.quality==='current');
    const unit=channels.find(ch=>ch.id===id).unit;
    let low=Math.min(...ok.map(p=>p.v.value)),high=Math.max(...ok.map(p=>p.v.value));
    if(!ok.length){low=0;high=1;}const pad=Math.max((high-low)*.14,.02);low-=pad;high+=pad;
    const first=rows[0].tick,end=rows.at(-1).tick;
    const x=t=>48+(w-64)*(t-first)/Math.max(1,end-first),y=v=>12+(h-38)*(high-v)/(high-low);
    ctx.font='11px monospace';ctx.lineWidth=1;
    for(let i=0;i<3;i++) {const v=low+(high-low)*i/2;ctx.fillStyle='#bdccbe';ctx.fillText(v.toFixed(2),1,y(v)+4);ctx.strokeStyle='#344138';ctx.beginPath();ctx.moveTo(47,y(v));ctx.lineTo(w-10,y(v));ctx.stroke();}
    let prior;ctx.strokeStyle='#bcea95';ctx.fillStyle='#bcea95';ctx.lineWidth=2;
    for(const p of pts) {
      if(p.v?.quality!=='current'){prior=null;continue;}
      if(prior && p.row.tick===prior.row.tick+1){ctx.beginPath();ctx.moveTo(x(prior.row.tick),y(prior.v.value));ctx.lineTo(x(p.row.tick),y(p.v.value));ctx.stroke();}
      ctx.fillRect(x(p.row.tick)-1.5,y(p.v.value)-1.5,3,3);prior=p;
    }
    if(tick!==null && tick>=first && tick<=end){ctx.strokeStyle='#ffcf80';ctx.setLineDash([3,3]);ctx.beginPath();ctx.moveTo(x(tick),6);ctx.lineTo(x(tick),h-18);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle='#ffcf80';ctx.fillText('W'+tick,Math.min(w-43,x(tick)+3),12);}
    ctx.fillStyle='#c2d0c5';ctx.fillText('W'+first,44,h-3);if(end!==first)ctx.fillText('W'+end,w-43,h-3);
    text('trend-note',unit+' · '+(c?'selected '+c.row.window+' · ':'')+'latest shown '+reading(pts.at(-1)?.v)+(c?.recorded?' · gaps outside retained coverage':' · gaps mark missing or held samples'));
    canvas.dataset.marker=tick===null?'':String(tick);canvas.dataset.shift=c?.recorded?recording.shift:c?.shift || currentShift;
  }
  for(const ch of channels){const option=element('option',ch.label+' ('+ch.unit+')');option.value=ch.id;$('trend-channel').append(option);}
  $('trend-channel').value='discharge';$('trend-channel').onchange=draw;
  for(const b of root.querySelectorAll('[data-inspect]')) b.onclick=()=>{$('trend-channel').value=b.dataset.inspect;draw();};
  root.addEventListener('station-sample',({detail})=>{
    currentShift=detail.shift;const row=detail.row;samples.push(row);if(samples.length>96)samples.shift();
    text('latest-window','W'+row.tick);
    for(const node of root.querySelectorAll('[data-reading]')) node.textContent=reading(lookup(row,node.dataset.reading));
    draw();
  });
  const homes=new Map();
  for(const id of ['setup','start','review-pane']) {
    const node=$(id), anchor=document.createComment(id);node.before(anchor);homes.set(id,anchor);
  }
  function position(){
    const showFloor=document.body.classList.contains('station-mode');
    for(const [id,anchor] of homes) {
      if(showFloor) $(id==='review-pane'?'station-inline-review':'floor-session-controls').append($(id));else anchor.after($(id));
    }
    text('switch-view',showFloor?'Open Green cockpit':'Liquid Transfer Station');draw();render();
  }
  $('switch-view').onclick=()=>{document.body.classList.toggle('station-mode');position();};
  $('case-timeline').onclick=()=>{openTimeline=!openTimeline;$('case-events').hidden=!openTimeline;text('case-timeline',openTimeline?'Hide timeline':'Show timeline');};
  $('case-exact').ontoggle=()=>text('case-json',$('case-exact').open?rawText:'');
  $('copy-evidence').onclick=async()=>{try{await navigator.clipboard.writeText(rawText);text('station-status','Evidence copied.');}catch(_){$('case-json').focus();const range=document.createRange();range.selectNodeContents($('case-json'));getSelection().removeAllRanges();getSelection().addRange(range);text('station-status','Evidence selected. Press Copy.');}};
  $('calibration-apply').onclick=()=>{const c=item();if(c&&!c.recorded)command('station_amend',{identity:c.row.identity,predecessor:c.row.body.observation_sha256,offset_milli:$('calibration-offset').valueAsNumber});};
  $('prior-unknown-close').onclick=()=>{
    const prior=state?.pending_unknown;
    if(prior) command('exhibition_close_unknown',{attempt_id:prior.attempt_id,approval:prior.approval});
  };
  $('shift-start').onclick=()=>{
    if(currentShift && Number.isInteger($('shift-cap').valueAsNumber)){
      command('station_shift_start',{shift:currentShift,cap:$('shift-cap').valueAsNumber,approval:'AUTHORIZE STATION SHIFT',...(state.exhibition?{mock:$('mock-effects').checked,continue_after_unknown:$('continue-after-unknown').checked}:{})});
    }
  };
  function accessChoice(choice) {
    const prompt=state?.live?.prompt;
    if(prompt?.field==='station_access') command('station_access',{ordinal:prompt.ordinal,checkpoint:prompt.review_id,choice});
  }
  $('station-login').onclick=()=>accessChoice('AUTHORIZE BROWSER LOGIN');
  $('station-keep').onclick=()=>accessChoice('KEEP EVIDENCE AND STOP');
  $('shift-stop').onclick=()=>{if(state?.shift_grant) command('station_shift_stop',{id:state.shift_grant.id});};
  $('case-review').onclick=()=>{const c=item(),ordinal=state?.live.prompt?.ordinal;if(c && !c.recorded && Number.isInteger(ordinal)){select(c.row.identity);command('station_review',{ordinal,identity:c.row.identity});}};
  $('export-case').onclick=async()=>{
    const c=item();if(!c || c.recorded)return;
    try{const r=await api('exhibition_export',{case:c.row.identity});text('station-status','Downloads/Radik/'+r.filename);}
    catch(e){text('station-status',e.message);}
  };
  $('export-shift').onclick=async()=>{
    try{const r=await api('exhibition_export',{case:null});text('station-status','Downloads/Radik/'+r.filename);}
    catch(e){text('station-status',e.message);}
  };
  $('case-history').onclick=()=>{const c=item(),ordinal=state?.live.prompt?.ordinal;if(!c?.recorded && c.row.history_number && Number.isInteger(ordinal))command('station_history',{ordinal,number:c.row.history_number});};
  $('follow-case').onclick=()=>{pinned=false;const current=[...cases.values()].filter(c=>c.shift===scope).at(-1);select(current?.row.identity || [...archive.keys()].at(-1),false);};
  root.addEventListener('station-state',()=>{
    const tr=state?.live.outcome?.station_trace;if(tr)seenTraces.set(tr.request.identity,tr);
    const role=state?.live.station_product;
    if(role)for(const c of cases.values()) if(c.row.task_id===role.task) seenRoles.set(c.row.identity,role);
    render();
  });
  root.addEventListener('station-page',async({detail})=>{
    scope=detail.shift;
    pageIds=detail.rows.map(r=>r.identity);
    const keep=new Set([...pageIds,selected]);
    for(const id of cases.keys())if(!keep.has(id)){
      cases.delete(id);seenRoles.delete(id);seenTraces.delete(id);seenCaptures.delete(id);
    }
    for(const row of detail.rows) cases.set(row.identity,{row,shift:scope});
    if(!pinned && detail.rows.length && selected!==detail.rows.at(-1).identity) select(detail.rows.at(-1).identity,false);
    if(!busy){busy=true;try{capacities.set(scope,await api('station_capacity?shift='+encodeURIComponent(scope)));}catch(_){capacities.delete(scope);}finally{busy=false;}}
    render();
  });
  position();
  window.addEventListener('resize',draw);
  if(token) api('station_recording').then(data=>{
    recording=data;
    for(const c of data.cases)archive.set(c.row.identity,{...c,shift:data.shift,recorded:true,capture:JSON.parse(c.capture)});
    if(!selected) select([...archive.keys()][0],false);else render();
  }).catch(e=>text('station-status','Recorded evidence unavailable · '+e.message));
})();

