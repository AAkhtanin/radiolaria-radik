/* Fictional liquid-transfer bench. Every pressure, parameter and decision band is synthetic. */
(() => {
  'use strict';
  const seconds = 10;
  const channel = (id,label,unit,asset,kind,source='synthetic instrument') => ({id,label,unit,asset,kind,source});
  const channels = [
    channel('suction','Pump inlet pressure','bar','P1','Pressure'),
    channel('discharge','Pump outlet pressure','bar','P1','Pressure'),
    channel('endPressure','Section outlet pressure','bar','Section','Pressure'),
    channel('flowIn','Section inlet mass flow','kg/s','Section','Flow'),
    channel('flowOut','Section outlet mass flow','kg/s','Section','Flow'),
    channel('checkFlow','Outlet check flow','kg/s','Section','Flow','Independent meter or shared upstream, according to the window lineage'),
    channel('inventory','Section inventory estimate','kg','Section','Inventory','Modelled inventory estimate, independently available in this synthetic bench'),
    channel('speed','Drive speed','rpm','P1','Drive'),
    channel('power','Motor input power','kW','P1','Drive'),
    channel('bearingTemp','Bearing temperature','°C','P1','Condition'),
    channel('vibA','Casing vibration A','mm/s','P1','Condition','Synthetic window RMS'),
    channel('vibB','Casing vibration B','mm/s','P1','Condition','Second indication; inspect its physical upstream before treating it as independent'),
    channel('vibCheck','Spot vibration reading','mm/s','P1','Condition','Independent spot RMS, sampled every third window'),
    channel('fluidTemp','Liquid temperature','°C','Section','Temperature'),
    channel('p2Flow','Reference loop mass flow','kg/s','P2','Flow'),
    channel('p2Vib','Reference pump vibration','mm/s','P2','Condition')
  ];
  const scenario = (id,label,description) => ({id,label,description});
  const scenarios = [
    scenario('normal','Routine transfer','Baseline operation with current samples.'),
    scenario('transition','Scheduled load change','Change load on the training bench and observe the transient.'),
    scenario('stale','Frozen pressure reading','Compare missing updates with a genuinely steady temperature.'),
    scenario('condition','Pump condition shift','Change the pump-condition signature in the training data.'),
    scenario('compound','Pump change + pressure dropout','Keep the reference loop running while a P1 condition change and a pressure-channel dropout overlap.'),
    scenario('shared','Shared physical source','Replay the condition shift with different origin records.'),
    scenario('imbalance','Temporary inventory shift','Move liquid into or out of storage during a transient.'),
    scenario('loss','Pressure fall with corroboration','Introduce a synthetic mass deficit and a pressure fall; inspect the independent meter.'),
    scenario('ambiguous','Pressure fall with disputed evidence','Replay a similar signal while the check reading shares its upstream source.'),
    scenario('calibration','Calibration amendment','Deliver an effective-dated correction for recent P1 section outlet measurements.'),
    scenario('service','Maintenance note','Deliver a maintenance note while the process continues.'),
    scenario('recovery','Post-service observation','Observe successive windows after the simulated intervention.'),
    scenario('handover','Shift handover','Capture a read-only handover from the latest evidence.')
  ];
  const overlays = [
    scenario('pressure_rise','Pressure rise','Raise the synthetic P1 discharge and section pressure over four windows.'),
    scenario('liquid_warming','Warmer liquid','Raise the liquid-temperature sample independently of the pump bearing.'),
    scenario('pump_condition','P1 condition change','Change the synthetic casing vibration, bearing temperature and power together.'),
    scenario('stale_outlet','Hold outlet sample','Retain the last section outlet pressure and its sample sequence.'),
    scenario('shared_vibration','Shared vibration origin','Feed the second casing indication from the first instrument.')
  ];
  const round = (x,places=3) => Number(x.toFixed(places));
  const unique = xs => [...new Set(xs)];
  const ref = (id,tick) => id+'@'+tick;
  const note = (title,detail,refs=[]) => ({title,detail,refs});
  const copy = x => JSON.parse(JSON.stringify(x));
  function make(seed=1) {
    const seedValue = Number.isFinite(Number(seed)) ? Number(seed) : 1;
    const wave = (tick,offset=0) => Math.sin((tick+seedValue)*0.61+offset);
    let active = 'normal', pending = null, elapsed = 0, tank = 360;
    let recoveryPending = false, serviceTick = null;
    let recoveryWindows = [];
    let pendingOverlays=null;
    const overlayStarts=new Map(), coordinatorChanges=[], findingEvents=[];
    const revisions = [], handovers = [];
    const reviewItems = new Map();
    const state = {ticks:0,history:[],events:[],values:{},quality:{},evidence:[],assessment:null,scenarios,channels};
    const emit = (kind,title,detail,refs) => {
      const e = {id:'event-'+(state.events.length+1),tick:state.ticks,kind,title,detail,refs:unique(refs||[])};
      state.events.push(e);
      return e;
    };
    const channelsAdjusted = new Map();
    function offsetAt(id,tick) {
      const ramp=channelsAdjusted.get(id);
      if (!ramp) return null;
      const fraction=Math.min(1,Math.max(0,(tick-ramp.start+1)/ramp.steps));
      return ramp.from+(ramp.to-ramp.from)*fraction;
    }
    state.adjust = (id,to,steps) => {
      const limit={pressure:0.84,temperature:5.6}[id];
      if (!limit || !Number.isFinite(to) || Math.abs(to)>limit || ![1,4].includes(steps))
        throw new RangeError('Invalid training adjustment');
      channelsAdjusted.set(id,{from:offsetAt(id,state.ticks) || 0,to,steps,start:state.ticks+1});
    };
    function observe(tick,previous) {
      const pulse = Math.min(elapsed,4)/4, oscillation = wave(tick);
      const transition = active==='transition', storage = active==='imbalance';
      const pumpShift = ['condition','shared','compound'].includes(active) || overlayStarts.has('pump_condition');
      const ramp = id => overlayStarts.has(id) ? Math.min(4,tick-overlayStarts.get(id)+1) : 0;
      const pressureOffset=offsetAt('pressure',tick) ?? .21*ramp('pressure_rise');
      const temperatureOffset=offsetAt('temperature',tick) ?? 1.4*ramp('liquid_warming');
      const loss = active==='loss', disputed = active==='ambiguous';
      const speed = 1460 + (transition ? 90*pulse : 0) + 2*oscillation;
      const flowIn = 5.6 + .005*(speed-1460) + .03*oscillation;
      const inventoryRate = (transition ? .38 : storage ? .75 : 0)*Math.max(0,1-(elapsed-1)/6);
      tank += inventoryRate*seconds;
      const magnitude = (loss||disputed) ? .74 : 0;
      const outlet = flowIn - inventoryRate - magnitude;
      const amplitude = pumpShift ? 1 : active==='recovery' ? Math.max(0,.75-.25*elapsed) : 0;
      const rpmLoad = (speed-1460)/90;
      const vibration = 1.85 + .10*rpmLoad + .035*wave(tick,1) + 1.4*amplitude;
      const seqs = {}, origins = {}, quality = {}, values = {
        suction:round(1.18+.008*oscillation,2), discharge:round(3.54+.16*rpmLoad+.01*oscillation-.20*(loss||disputed)+pressureOffset,2),
        endPressure: round(3.18-.09*(transition ? (1-pulse) : 0)+.12*rpmLoad+.01*wave(tick,2)-.49*(loss||disputed)+pressureOffset*.85,2),
        flowIn:round(flowIn), flowOut:round(outlet), checkFlow:round(outlet + (disputed ? 0 : .015*wave(tick,3))),
        inventory:round(tank), speed:round(speed,0), power:round(2.76+.35*rpmLoad+.52*amplitude+.012*oscillation,2),
        bearingTemp:round(39.3+.3*rpmLoad+3.9*amplitude+.04*oscillation,1),
        vibA:round(vibration,1), vibB:round(vibration,1), vibCheck:round(vibration+.04*wave(tick,1),1),
        fluidTemp:round(32.0+temperatureOffset,1), p2Flow:round(4.52+.02*wave(tick,1),2), p2Vib:round(1.63+.02*wave(tick,3),2)
      };
      for (const c of channels) {
        seqs[c.id]=tick; origins[c.id]='bench-'+c.id; quality[c.id]='current';
      }
      if (active==='shared'||overlayStarts.has('shared_vibration')) {
        origins.vibB=origins.vibA; values.vibB=values.vibA;
      }
      if (disputed) origins.checkFlow=origins.flowOut;
      if ((active==='stale'||active==='compound'||overlayStarts.has('stale_outlet')) && previous) {
        values.endPressure=previous.values.endPressure;
        seqs.endPressure=previous.sequences.endPressure;
        quality.endPressure='stale';
      }
      if (tick%3!==0) {
        values.vibCheck=previous?.values.vibCheck||0;
        seqs.vibCheck=previous?.sequences.vibCheck||0;
        quality.vibCheck=seqs.vibCheck ? 'previous' : 'awaiting';
      }
      const context={asset:'P1 with bounded liquid section',operatingRecord:transition?'scheduled load transition':'steady load requested', massInventoryIntervalSeconds:seconds};
      return {tick,seconds:tick*seconds,values,origins,quality,sequences:seqs,context};
    }
    function balance(row,previous,correction=0) {
      if (!previous) return {residual:null,raw:null,storage:null};
      const raw = round(row.values.flowIn-row.values.flowOut-correction);
      const storage = round((row.values.inventory-previous.values.inventory)/seconds);
      return {residual:round(raw-storage),raw,storage};
    }
    const inBand = v => v.p2Flow>4.35 && v.p2Flow<4.72 && v.p2Vib<1.9;
    function hydraulicCheck(row,previous,correction=0) {
      const balanceResult=balance(row,previous,correction);
      const shared=row.origins.checkFlow===row.origins.flowOut;
      const revisedOutlet=row.values.flowOut+correction;
      const revisedCheck=row.values.checkFlow+(shared?correction:0);
      const fresh=row.quality.checkFlow==='current' && row.quality.flowOut==='current';
      const corroborated=fresh && !shared && Math.abs(revisedCheck-revisedOutlet)<.08;
      const deficit=balanceResult.residual!==null && Math.abs(balanceResult.residual)>.30;
      const pressureLow=row.quality.endPressure==='current' && row.values.endPressure<2.9;
      let label='within example balance band';
      if (balanceResult.residual===null) label='insufficient history';
      else if (deficit) label=(pressureLow?'Pressure fall with ':'Section ')+(corroborated?'corroborated imbalance':'unresolved imbalance');
      return {...balanceResult,corroborated,deficit,pressureLow,label,revisedOutlet,revisedCheck,shared};
    }
    function evaluate(row,previous) {
      const {values:v,quality:q,origins:o,tick} = row;
      const b=hydraulicCheck(row,previous), current = id => q[id]==='current';
      const evidence=[];
      function add(id,title,detail,rawIds,value,status='observed') {
        const e={id:ref(id,tick),title,detail,refs:rawIds.map(k=>row.sequences[k]?ref(k,row.sequences[k]):ref(k+'-availability',tick)),value,status};
        evidence.push(e); return e;
      }
      const qLost=!current('endPressure');
      const temperatureChanged=!!previous && previous.values.fluidTemp!==v.fluidTemp;
      const qualityText=temperatureChanged?'Outlet pressure stopped updating. A fresh liquid-temperature sample changed.':'Outlet pressure stopped updating. Temperature is constant but its sequence advances.';
      const quality=add('quality','Sample continuity',qLost?qualityText:'Primary pressure and flow readings have fresh sequence numbers.', ['endPressure','fluidTemp'],qLost?'pressure stale':'current',qLost?'limited':'observed');
      if(qLost) quality.refs.push(ref('endPressure-availability',tick));
      const mass=add('balance','Interval mass balance',b.residual===null?'A predecessor is required for the inventory-rate estimate.':'Inlet minus outlet '+b.raw.toFixed(3)+' kg/s; inventory change '+b.storage.toFixed(3)+' kg/s; residual '+b.residual.toFixed(3)+' kg/s.', ['flowIn','flowOut','inventory'],b.residual,b.residual!==null && Math.abs(b.residual)>.30?'review':'observed');
      if (previous) mass.refs.push(ref('inventory',previous.tick));
      const vibOrigins = unique([o.vibA,o.vibB]), independentCheck=o.checkFlow!==o.flowOut;
      const lineage=add('lineage','Source independence','Two casing indicators resolve to '+vibOrigins.length+' physical source'+(vibOrigins.length===1?'':'s')+'. The outlet check meter '+(independentCheck?'has its own source.':'shares the outlet indication source.'),['vibA','vibB','flowOut','checkFlow'],{vibrationSources:vibOrigins,outletCheckIndependent:independentCheck},vibOrigins.length===1||!independentCheck?'limited':'observed');
      const condition = v.vibA>2.6 && v.power>3.10 && v.bearingTemp>41;
      const pump=add('pump','Pump-condition checks','Casing RMS '+v.vibA.toFixed(1)+' mm/s; bearing '+v.bearingTemp.toFixed(1)+' °C; motor '+v.power.toFixed(2)+' kW at '+v.speed+' rpm. Compared with the fictional bench envelope at the observed load.', ['vibA','bearingTemp','power','speed'],condition?'condition signature':'within example envelope',condition?'review':'observed');
      const p2=add('p2','Independent reference loop','Reference pump vibration '+v.p2Vib.toFixed(2)+' mm/s; flow '+v.p2Flow.toFixed(2)+' kg/s. The reference loop is hydraulically separate.', ['p2Vib','p2Flow'],inBand(v)?'within reference envelope':'check reference loop');
      const load=(v.speed-1460)/90;
      const dischargeHigh=current('discharge') && v.discharge>3.54+.16*load+.12;
      const outletHigh=current('endPressure') && v.endPressure>3.18+.12*load+.12;
      const warm=current('fluidTemp') && v.fluidTemp>33;
      const findings=[];
      const finding=(id,label,e)=>findings.push({id,label,detail:e.detail,refs:[e.id]});
      if (dischargeHigh||outletHigh) {
        const highChannels=[...(dischargeHigh?['discharge']:[]),...(outletHigh?['endPressure']:[])];
        const observed=highChannels.map(k=>(k==='discharge'?'P1 discharge':'Section outlet')+' reads '+v[k].toFixed(2)+' bar.').join(' ');
        const comparison=highChannels.length===1?'This reading exceeds its synthetic reference for the current load.':'Both readings exceed their respective synthetic references for the current load.';
        const pressure=add('pressure-observation','Pressure above the training range',observed+' '+comparison+(qLost?' Current section outlet pressure is unknown.':''),[...highChannels,'speed'],highChannels,'review');
        if(qLost) pressure.refs.push(quality.id);
        finding('pressure-departure','Elevated pressure',pressure);
      }
      if (warm) {
        const trend=temperatureChanged ? ' The preceding observation was '+previous.values.fluidTemp.toFixed(1)+' °C.' : '';
        const thermal=add('liquid-observation','Liquid temperature above the training range','The current liquid sample is '+v.fluidTemp.toFixed(1)+' °C.'+trend,['fluidTemp'],v.fluidTemp,'review');
        if(temperatureChanged) thermal.refs.push(ref('fluidTemp',previous.sequences.fluidTemp));
        finding('thermal-departure','Warmer liquid',thermal);
      }
      if (condition) finding('condition-change','P1 condition signature',pump);
      if (qLost) finding('stale-sample','Section outlet sample stale',quality);
      if (vibOrigins.length===1) finding('shared-origin','Two casing indications share one source',lineage);
      if (b.deficit) finding('balance-departure','Section mass imbalance',mass);
      let result=note('Routine station window','Available readings are consistent with the training load.',[quality.id,pump.id,p2.id]);
      let unknown='Internal mechanical condition cannot be established from this window alone.', next='Continue the next observation window.';
      if (b.residual===null) {
        result=note('Collecting the first window','Reference and pump observations are available. Section inventory needs a previous window.',[quality.id,p2.id]);
      } else if (b.deficit) {
        const corroborated=b.corroborated;
        result=note(b.label,'Inventory-adjusted residual is '+b.residual.toFixed(3)+' kg/s. '+(current('endPressure')?'Section outlet indicates '+v.endPressure.toFixed(2)+' bar. ':'Section outlet pressure is stale. ')+(corroborated?'A separately sourced outlet meter supports the observed flow.':b.shared?'Both outlet readings come from the same physical source.':'The independent outlet observation does not corroborate the indicated flow.'),[mass.id,lineage.id,p2.id,ref('endPressure',row.sequences.endPressure)]);
        unknown=corroborated?'Measurements support an imbalance in the simulated section; a physical leak and its location are unconfirmed.':'The admitted evidence cannot distinguish a measurement bias from a physical loss.';
        next=corroborated?'Send the evidence and its uncertainty to the duty engineer for review.':'Request an independently sourced, time-aligned observation.';
      } else if (condition) {
        recoveryPending=true; recoveryWindows=[];
        const extra = vibOrigins.length===1;
        const spot = extra && current('vibCheck');
        if (extra) add('spot','Independent vibration follow-up',spot?'A same-window spot reading from a separate source is available.':'The last spot reading cannot independently establish the current window.', ['vibA','vibCheck'],spot?v.vibCheck:null,spot?'observed':'limited');
        result=note(extra?'Pump change with shared-source alerts':'Pump-condition change under observation','Vibration, bearing temperature and drive power changed together. '+(extra?(spot?'Two indicators share one origin; an independent spot observation is now available.':'The two vibration indicators share one physical origin.'):'The two casing indications come from separate instruments.'),[pump.id,lineage.id,p2.id,...(extra?[evidence[evidence.length-1].id]:[])]);
        unknown='These observations do not isolate a specific mechanical defect.';
        next=extra&&!spot?'Wait for the next independent vibration sample.':'Hand off the qualified trend and request an engineering assessment.';
        if (qLost) {
          result.title='Pump-condition change and pressure dropout';
          result.detail+=' Section outlet pressure has stopped updating. Independent reference-loop observations remain current.';
          result.refs.push(quality.id,mass.id);
          unknown='A specific pump defect and the current section outlet pressure are unresolved.';
          next='Review the pump-condition trend and pressure acquisition independently; preserve the usable reference and flow observations.';
        }
      } else if (qLost) {
        result=note('Pressure freshness lost','The outlet pressure value is held from an older sample; it cannot support the current pressure trend. '+(temperatureChanged?'Liquid temperature changed and its sample is current.':'Liquid temperature is steady with fresh updates.'),[quality.id,mass.id,p2.id]);
        unknown='Current outlet pressure is unavailable.'; next='Continue independent observations and review pressure acquisition quality.';
      } else if (Math.abs(b.storage||0)>.05 || row.context.operatingRecord==='scheduled load transition') {
        result=note('Load and section inventory explain this window','After accounting for storage and load, the residual is '+b.residual.toFixed(3)+' kg/s.',[mass.id,quality.id,p2.id]);
        unknown='The comparison holds only for this synthetic interval and instrument basis.'; next='Continue observing across the transition.';
      }
      if (dischargeHigh||outletHigh||warm||vibOrigins.length===1&&!condition&&!b.deficit) {
        const principalRoutine=result.title==='Routine station window';
        const physical=findings.filter(f=>['pressure-departure','thermal-departure','shared-origin'].includes(f.id));
        const first=physical[0];
        if(principalRoutine) {
          result=note(findings.length===1?first.label:'Multiple observations in this window',physical.map(f=>f.detail).join(' '),[p2.id]);
          unknown='Cause and relationships among the indications require independent evidence.';
          next='Inspect the current samples and their physical origins.';
        } else {
          result.detail+=' '+physical.map(f=>f.detail).join(' ');
        }
        result.refs=unique([...result.refs,...findings.flatMap(f=>f.refs)]);
      }
      if (recoveryPending && !condition) {
        const postService=serviceTick!==null;
        const qualifying=result.title==='Routine station window' && (!postService||tick>serviceTick) &&
          ['vibA','power','bearingTemp','endPressure','flowIn','flowOut'].every(current) &&
          v.vibA<=2.2 && v.power<=3.03 && v.bearingTemp<41;
        if (qualifying) recoveryWindows.push(tick); else recoveryWindows=[];
        if (recoveryWindows.length) {
          const measured=recoveryWindows.length===3;
          const refs=[p2.id,...recoveryWindows.flatMap(t=>[ref('pump',t),ref('quality',t),ref('balance',t)])];
          if(postService) refs.push(ref('maintenance-note',serviceTick));
          const headline=postService?(measured?'Post-service condition verified by new windows':'Collecting post-service observations'):(measured?'Recovery supported by new windows':'Collecting recovery evidence');
          const count=recoveryWindows.length;
          result=note(headline,count+' consecutive qualifying window'+(count===1?' shows':'s show')+' pump indicators in the training envelope'+(postService?' after the maintenance note.':'.'),refs);
          unknown='Longer-term recurrence and maintenance effectiveness remain unproven.';
          next=measured?'Pass the measured intervals and remaining uncertainty to the next shift.':'Continue until three qualifying windows are available.';
          if(measured) { recoveryPending=false; serviceTick=null; recoveryWindows=[]; }
        } else if(postService && result.title==='Routine station window') {
          result=note('Post-service observations pending','The maintenance note opens a new verification interval. Three consecutive later qualified windows are required.',[pump.id,quality.id,p2.id,ref('maintenance-note',serviceTick)]);
          unknown='The post-service condition has not yet been verified.'; next='Observe qualified measurements after the note.';
        }
      }
      row.evidence=evidence; row.findings=findings; row.assessment={...result,summary:result.detail,unknown,next};
      row.assessment.refs=unique([...row.assessment.refs,p2.id]);
    }
    function retainEngineeringQuestions(row) {
      const items=new Map(row.evidence.map(e=>[e.title,e]));
      const pump=items.get('Pump-condition checks');
      const mass=items.get('Interval mass balance');
      const quality=items.get('Sample continuity');
      const lineage=items.get('Source independence');
      const retain=(issue,title,refs,basis)=>{
        reviewItems.set(issue,{issue,tick:row.tick,title,status:'Engineering closeout pending',basis,refs});
      };
      if(pump.status==='review') {
        retain('pump-cause','Identify the cause of the earlier P1 condition change',[pump.id,lineage.id],
          'Independent review of the cause is outstanding. Later normal measurements describe the observed recovery.');
      }
      if(mass.status==='review') {
        retain('section-imbalance','Explain the earlier section mass imbalance',[mass.id,lineage.id],
          'The recorded interval shows a mass imbalance. Available measurements establish neither its physical cause nor its location.');
      }
      if(quality.status==='limited') {
        retain('pressure-acquisition','Review the interruption in outlet-pressure acquisition',[quality.id],
          'The missing samples leave a gap in coverage. Later fresh readings do not reconstruct the pressure during that gap.');
      }
      const pressure=items.get('Pressure above the training range'), liquid=items.get('Liquid temperature above the training range');
      if(pressure) retain('discharge-review','Review the measured pressure departure',[pressure.id],'The samples establish the indicated pressure only at the observed instruments.');
      if(liquid) retain('temperature-review','Review the liquid-temperature departure',[liquid.id],'The liquid sample identifies a temperature departure. Its cause is still open.');
    }
    function amend() {
      const rows=state.history.slice(-3).filter(r=>r.tick>1);
      if (!rows.length) { emit('calibration','Calibration amendment awaiting history','No previously completed inventory interval is eligible.',[]); return; }
      const governing={id:'amendment-'+(revisions.length+1),from:rows[0].tick,to:rows.at(-1).tick,deltaKgPerSecond:.18,channel:'flowOut'};
      const result=[];
      for (const row of rows) {
        const previous=state.history[row.tick-2], old=row.evidence.find(e=>e.id===ref('balance',row.tick));
        const p2=row.evidence.find(e=>e.id===ref('p2',row.tick));
        const retained=!!p2 && p2.refs.every(k=>k.endsWith('@'+row.tick)) && inBand(row.values);
        const adjusted=hydraulicCheck(row,previous,governing.deltaKgPerSecond);
        const updatedId=old.id+'/'+governing.id;
        const correctedCheck=ref('outlet-corroboration',row.tick)+'/'+governing.id;
        result.push({tick:row.tick,previousBalance:old.value,revisedBalance:adjusted.residual,correctedResult:updatedId,
          correctedOutlet:adjusted.revisedOutlet,correctedCheckValue:adjusted.revisedCheck,corroboratedAfterRevision:adjusted.corroborated,
          previousHydraulicConclusion:hydraulicCheck(row,previous).label,retainedReference:retained?p2.id:null,
          revisedConclusion:adjusted.label+'; reference '+(retained?p2.value:'requires recheck'),
          consumed:[updatedId,correctedCheck,...(retained?[p2.id]:[])],
          upstreamRefs:unique([...old.refs,ref('endPressure',row.sequences.endPressure),ref('checkFlow',row.sequences.checkFlow),governing.id])});
        const earlier=reviewItems.get('section-imbalance');
        if(earlier && earlier.tick===row.tick) {
          const latest=result.at(-1);
          earlier.revision=governing.id;
          earlier.status='Earlier basis revised';
          earlier.basis='Effective-dated correction gives: '+latest.revisedConclusion+'. Engineering closeout is outstanding.';
          earlier.refs=unique([...earlier.refs,...latest.consumed,governing.id]);
        }
      }
      const amendment={...governing,rows:result}; revisions.push(amendment);
      const last=result.at(-1);
      emit('calibration','Calibration revision applied','Outlet correction '+governing.deltaKgPerSecond.toFixed(2)+' kg/s for windows '+governing.from+'–'+governing.to+'. Recomputed '+rows.length+' balances and conclusions. Latest residual '+last.previousBalance.toFixed(3)+' → '+last.revisedBalance.toFixed(3)+' kg/s. Eligible reference rows were consumed by identity.',result.flatMap(r=>r.consumed));
    }
    state.setScenario = id => {
      if (!scenarios.some(s=>s.id===id)) throw new RangeError('Unknown training intervention');
      pending=id;
    };
    const overlayIds=overlays.map(o=>o.id);
    const selectedOverlays=()=>overlayIds.filter(id=>overlayStarts.has(id));
    Object.defineProperties(state,{
      activeOverlays:{get:selectedOverlays},
      pendingOverlays:{get:()=>pendingOverlays===null?null:[...pendingOverlays]},
      coordinatorChanges:{get:()=>copy(coordinatorChanges)},
      findingEvents:{get:()=>copy(findingEvents)}
    });
    state.setOverlays=ids=>{
      if(!Array.isArray(ids)||ids.some(id=>!overlayIds.includes(id))) throw new RangeError('Unknown intervention selection');
      pendingOverlays=overlayIds.filter(id=>ids.includes(id));
    };
    function applyOverlays(tick) {
      if(pendingOverlays===null) return;
      const active=[...pendingOverlays], prior=selectedOverlays();
      pendingOverlays=null;
      const added=active.filter(id=>!overlayStarts.has(id)), removed=prior.filter(id=>!active.includes(id));
      if(!added.length&&!removed.length) return;
      for(const id of removed) overlayStarts.delete(id);
      for(const id of added) overlayStarts.set(id,tick);
      coordinatorChanges.push({tick,added,removed,active});
    }
    const findingChannels={
      'pressure-departure':['discharge','endPressure','speed'],'thermal-departure':['fluidTemp'],
      'condition-change':['vibA','bearingTemp','power'],'stale-sample':['endPressure'],
      'shared-origin':['vibA','vibB'],'balance-departure':['flowIn','flowOut','inventory']
    };
    function logFindingChanges(row,previous) {
      const prior=previous?.findings||[];
      for(const f of row.findings.filter(f=>!prior.some(p=>p.id===f.id))) {
        findingEvents.push({tick:row.tick,id:f.id,status:'observed',label:f.label,detail:f.detail,refs:[...f.refs]});
      }
      for(const f of prior.filter(f=>!row.findings.some(p=>p.id===f.id))) {
        const refs=findingChannels[f.id].map(k=>row.quality[k]==='current'?ref(k,row.sequences[k]):ref(k+'-availability',row.tick));
        findingEvents.push({tick:row.tick,id:f.id,status:'no longer observed',label:f.label,detail:'The current window no longer establishes this finding. The earlier observation remains in the record.',refs:unique([...f.refs,...refs])});
      }
    }
    state.step=() => {
      const action=pending; pending=null;
      if (action && !['calibration','service','handover'].includes(action)) {
        active=action; elapsed=0;
      }
      if(action==='service') { serviceTick=state.ticks+1; recoveryPending=true; recoveryWindows=[]; }
      elapsed++; state.ticks++;
      applyOverlays(state.ticks);
      const previous=state.history.at(-1);
      if (action==='calibration') amend();
      const row=observe(state.ticks,previous);
      if(action==='service') row.context.maintenance='A maintenance note arrived. Measured recovery requires new observation windows.';
      if(action==='calibration') row.context.calibrationRevision=revisions.at(-1)?.id||null;
      evaluate(row,previous);
      logFindingChanges(row,previous);
      retainEngineeringQuestions(row);
      state.history.push(row); state.values=row.values; state.quality=row.quality; state.evidence=row.evidence; state.assessment=row.assessment;
      if (action==='service') emit('maintenance','Maintenance note received','The note documents an intervention only. Recovery is assessed from subsequent measurements.',[ref('maintenance-note',row.tick)]);
      if (row.assessment.title!==previous?.assessment.title||action) emit('assessment',row.assessment.title,row.assessment.summary,row.assessment.refs);
      if(action==='handover') {
        const handover=state.report(); handovers.push(handover);
        emit('handover','Shift handover captured',handover.conclusion+' '+handover.unknown,[...handover.refs]);
      }
      return row;
    };
    state.report=() => ({
      mode:'Fictional bench • synthetic replay • local numerical checks',tick:state.ticks,
      conclusion:state.assessment.title,summary:state.assessment.summary,unknown:state.assessment.unknown,
      next:state.assessment.next,refs:[...state.assessment.refs],referenceLoop:state.evidence.find(e=>e.id===ref('p2',state.ticks))?.value,
      latestRevision:revisions.at(-1)?.id||null,
      carryover:copy([...reviewItems.values()].filter(item=>item.tick<state.ticks).sort((a,b)=>b.tick-a.tick)),
      providerCalls:0,physicalActions:0
    });
    state.snapshot=() => copy({schema:'radik.station.design-replay.v1',seed:seedValue,mode:'synthetic design replay; independent of native Radik/Codex',secondsPerWindow:seconds,channels,
      ticks:state.ticks,windows:state.history,events:state.events,findingEvents,revisions,handovers,report:state.report(),providerCalls:0,nativeDCells:0,physicalActions:0});
    state.step(); return state;
  }
  globalThis.Plant={channels,scenarios,overlays,secondsPerWindow:seconds,make};
})();
