'use strict';

const $ = id => document.getElementById(id);
const stepButtons = Array.from(document.querySelectorAll('button.step'));
const names = {outcome:'Outcome',orchestrator:'Orchestrator',architect:'Architect',
  work:'Native Work',critic:'Critic',root:'Local Root',evidence:'Evidence',memory:'Memory',
  time:'Time in the Loop',effects:'Effect Firewall'};
const roles = new Set(['orchestrator','architect','critic']);
let token = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(token)) {
  sessionStorage.setItem('radik-session',token);
  history.replaceState(null,'','/');
} else {
  token = sessionStorage.getItem('radik-session') || '';
}
let savedNumber = sessionStorage.getItem('radik-recorded') || '0';
let recordedCatalogue = '';

let state, saved, files = [], active = 'outcome', following = true, writing = false;
let rendered = '', reviewId, fileError = '', commandError = '';
const defaultCriterion = $('criterion').value;
let revisionOf = null, showHistory = false, historyStamp = '';

function show(id,value) { $(id).hidden = !value; }
function put(id,value) { $(id).textContent = value || ''; }
function element(tag,text,className) {
  const result = document.createElement(tag);
  if (text) result.textContent = text;
  if (className) result.className = className;
  return result;
}

async function api(path, body) {
  const headers = {'X-Radik-Session':token};
  let options = {headers, cache:'no-store', redirect:'error'};
  if (body !== undefined) {
    options = {...options, method:'POST', body:JSON.stringify(body)};
    headers['Content-Type'] = 'application/json';
  }
  const response = await fetch('/api/'+path,options);
  const value = await response.json();
  if (!response.ok) throw Error(value.error || 'Local request failed.');
  return value;
}

function notice() {
  const live = state?.live;
  const failure = live?.failure;
  const failureText = failure === 'plan_http_status_503'
    ? 'Provider unavailable on this attempt (HTTP 503). '+
      (live.outcome ? 'A saved answer is available below.' : 'No answer was returned for this task.')
    : failure ? 'Live session stopped · '+failure : '';
  const info = commandError || fileError || (savedNumber==='0' && (
    failureText || (state?.setup_error && 'Workspace setup could not complete. Inspect the local launcher output.') ||
    (live?.review_changed && 'A selected file changed. Edit and review it again.') ||
    live?.notice));
  put('notice',info);
  show('notice',Boolean(info));
}

function displayed() {
  return savedNumber==='0' ? state?.live : saved;
}

function setSelection(section, follow=false) {
  active = section;
  following = follow;
  render();
}

function cardRead(card,exact,view,number) {
  const query = new URLSearchParams({number,index:card.index,generation:view.generation,exact:exact?'1':'0'});
  return api('card?'+query);
}

function makeCard(card,view,number,showSummary=true) {
  const region = element('article','', 'card');
  region.append(element('h3',card.title));
  if (showSummary) {
    const content = element('pre','Reading bound evidence…');
    region.append(content);
    cardRead(card,false,view,number).then(value => {
      content.textContent = value.text;
    }).catch(error => { content.textContent = error.message; });
  }
  if (card.exact) {
    const disclosure = element('details','', 'original');
    const summary = element('summary','Open exact payload');
    const raw = element('pre','', 'exact');
    let loaded = false;
    disclosure.append(summary,raw);
    disclosure.addEventListener('toggle',async () => {
      if (!disclosure.open || loaded) return;
      loaded = true;
      raw.textContent = 'Reading bound evidence…';
      try { raw.textContent = (await cardRead(card,true,view,number)).text; }
      catch (error) { raw.textContent = error.message; }
    });
    region.append(disclosure);
  }
  return region;
}

function airfarePanel(airfare) {
  const result = element('section','', 'pane');
  const cases = element('div','', 'fares');
  for (const row of airfare.cases) {
    const card = element('article','', 'fare airfare-case');
    card.append(element('h3',row.label),element('p','Cedar Air · EUR '+row.cedar_total),
      element('p','Harbor Air · EUR '+row.harbor_base+' + '+row.harbor_bag+' = '+row.harbor_total),
      element('strong',row.cheaper+' is EUR '+row.difference+' cheaper.'));
    cases.append(card);
  }
  const limits = element('div','', 'limits');
  limits.append(element('h3','Uncertainty'),element('p',airfare.uncertainty));
  const sources = element('button','Read fare sheets →','jump');
  sources.type='button';
  sources.addEventListener('click',()=>setSelection('evidence'));
  result.append(cases,element('p',airfare.changed),limits,sources);
  return result;
}

function updateCatalogue(entries) {
  const signature = JSON.stringify(entries);
  if (signature===recordedCatalogue) return;
  recordedCatalogue=signature;
  const menu=$('recorded');
  const blank=element('option','Choose a view');
  blank.value='0';
  menu.replaceChildren(blank);
  for (const mode of ['Example','Recorded']) {
    const choices=entries.filter(entry=>entry.mode===mode);
    if (!choices.length) continue;
    const group=element('optgroup');
    group.label=mode;
    for (const item of choices) {
      const option=element('option',item.label);
      option.value=item.number;
      group.append(option);
    }
    menu.append(group);
  }
  if (savedNumber!=='0' && !entries.some(entry=>entry.number===savedNumber)) {
    savedNumber='0';
    saved=null;
    sessionStorage.setItem('radik-recorded','0');
  }
  menu.value=savedNumber;
}

function renderHistory(live, ready) {
  show('history-panel',showHistory);
  const key=JSON.stringify([live.history_rows,ready]);
  if (!showHistory || key===historyStamp) return;
  const list=$('history-list');
  list.replaceChildren();
  for (const row of live.history_rows || []) {
    const item=element('li',row.goal+' · '+row.status+' ');
    if (row.status==='COMPLETED' || row.status==='FAILED_AFTER_ACCEPTANCE') {
      const open=element('button','Read saved answer','jump');
      open.type='button';
      open.disabled=!ready;
      open.onclick=async ()=>{
        if (await command('task_result',{ordinal:state.live.prompt.ordinal,number:row.number})) {
          saved=null;savedNumber='0';sessionStorage.setItem('radik-recorded','0');
          showHistory=false;revisionOf=null;$('compose').dataset.new='';following=true;active='outcome';render();
        }
      };
      item.append(open);
    }
    list.append(item);
  }
  if (!list.children.length) list.append(element('li',ready?'No tasks returned.':'Reading task history…'));
  historyStamp=key;
}

function renderFileWork(trace,outcome) {
  const panel=$('file-work');
  panel.replaceChildren();panel.hidden=!trace;
  if (!trace) return;
  panel.append(element('h3',trace.reason?'Proposal refused':'Verified file contributions'));
  if (trace.reason) panel.append(element('p',trace.reason));
  const tree=trace.tree || trace.partial;
  if (tree) {
    const nodes=Object.values(tree.nodes || {});
    const label=n=>n.path.length?n.path.join(' → '):'Root';
    const pathOf=id=>{const n=tree.nodes[id];return n?label(n):id;};
    const counts=tree.counts || tree;
    if (tree.counts) panel.append(element('p',counts.executed_cells+' cells executed · '+counts.work_invocations+' Work calls · depth '+counts.max_depth+
      ' · '+counts.retained_cells+' retained · peak simultaneous Work '+counts.max_simultaneous_work));
    const ordered=element('ol');
    for (const event of tree.events) {
      if (event.kind==='FOLLOWUP_PROPOSED') ordered.append(element('li',pathOf(event.cell)+' observed a quantity in boxes. The local proposal requests the admitted packing specification.'));
      if (event.kind==='RETAINED_REVALIDATED') ordered.append(element('li',pathOf(event.cell)+' passed fresh checks and reused its saved return.'));
      if (event.kind==='PARENT_CONSUMED') {
        const child=event.child || event.child_cell;
        const parent=event.parent || event.cell;
        ordered.append(element('li',pathOf(parent)+' consumed the return from '+pathOf(child)+'.'));
      }
    }
    panel.append(ordered);
    const exact=element('details');exact.append(element('summary','Inspect exact returns and decisions'));
    exact.ontoggle=()=>{if(exact.open && !exact.querySelector('pre'))exact.append(element('pre',JSON.stringify(tree,null,2)));};
    panel.append(exact);
  }
  if (trace.stored_filename) panel.append(element('p','Saved in '+trace.stored_filename));
  if (outcome && trace.result_id && !trace.reason) {
    const revise=element('button','Revise this result','jump');revise.type='button';
    revise.onclick=()=>{
      revisionOf=trace.result_id;showHistory=false;$('compose').dataset.new='true';
      $('goal').value=outcome.goal;$('criterion').value=outcome.criterion;$('profile').value='compare';files=[];paintFiles();
      $('choose-files').focus();
    };
    panel.append(revise);
  }
}

$('read-history').onclick=async ()=>{
  if (showHistory) { showHistory=false;render();return; }
  if (await command('task_history',{ordinal:state.live.prompt.ordinal})) {showHistory=true;historyStamp='';render();}
};

function renderInspection(view) {
  const outcome = active==='outcome' ? view.outcome : null;
  const airfare = active==='outcome' ? view.airfare : null;
  const cards = view.records.filter(card => card.section===active);
  const trace = (active==='outcome' || active==='work') && (view.outcome?.file_trace || view.file_refusal);
  const outcomeKey=outcome?.file_trace ? [outcome.file_trace.result_id,outcome.historical] : outcome;
  const signature = JSON.stringify([savedNumber,view.generation,active,outcomeKey,airfare,cards,trace?.proof_ref?.sha256]);
  if (signature===rendered) return;
  put('panel-role',airfare ? 'Example · before and after' : outcome ? 'Outcome · Accepted result' :
      roles.has(active) ? 'Role · Model proposal' : active==='outcome' ? 'Execution' : 'Evidence & boundaries');
  put('inspection-title',airfare ? airfare.label : outcome ? 'Accepted answer' : names[active]);
  put('pending-card',active==='outcome' ? view.status :
      'This stage can be inspected when a bound record is available.');
  show('pending-card',!airfare && !outcome && !cards.length);
  show('answer',Boolean(outcome));
  show('limits',Boolean(outcome?.uncertainty));
  show('answer-sources',Boolean(outcome?.sources?.length));
  show('outcome-links',Boolean(outcome));
  $('source-links').replaceChildren();
  if (outcome) {
    put('answer',outcome.statement);
    put('uncertainty',outcome.uncertainty);
    for (const name of outcome.sources) $('source-links').append(element('li',name));
  }
  $('cards').replaceChildren();
  if (airfare) $('cards').append(airfarePanel(airfare));
  for (const card of cards) {
    if (outcome && card.title==='Outcome') {
      const rawCard = makeCard(card,view,savedNumber,false);
      rawCard.querySelector('h3').textContent = 'Answer evidence';
      $('cards').append(rawCard);
    } else if (!outcome || card.title!=='Preparing task') {
      $('cards').append(makeCard(card,view,savedNumber));
    }
  }
  renderFileWork(trace,view.outcome);
  rendered = signature;
}

function renderReview(review) {
  if (review.review_id===reviewId) return;
  reviewId = review.review_id;
  put('review-goal',review.goal);
  if (review.revision_of) $('review-goal').append(element('small',' Revising saved result '+review.revision_of));
  put('review-copy','Profile '+review.profile+' · '+review.criterion+
      (review.candidate ? '\nStatement to verify: '+review.candidate : ''));
  $('review-files').replaceChildren();
  for (const source of review.sources) {
    const box = element('section','', 'card');
    box.append(element('h3',source.name+' · '+source.size+' bytes'),element('pre',source.text));
    const exact = element('details');
    exact.append(element('summary','Show source digest'),element('pre',source.sha256));
    box.append(exact);
    $('review-files').append(box);
  }
}

function render() {
  if (!state) return;
  updateCatalogue(state.recordings);
  const view = displayed();
  if (!view) return;
  const live = state.live, recorded = savedNumber!=='0';
  const review = !recorded && live.review;
  const inspection = recorded || (!review && live.generation>0 && !$('compose').dataset.new);
  const command = live.prompt?.field==='command';
  $('read-history').disabled=writing || !command;
  renderHistory(live,command);
  show('revision-label',Boolean(revisionOf));
  if (revisionOf) put('revision-label','Revision of '+revisionOf+'. Attach the current files, including unchanged contributions.');
  show('compose',!inspection && !review);
  show('review-pane',Boolean(review));
  show('inspection',inspection);
  if (review) renderReview(review);
  if (inspection) {
    if (following) active = (view.outcome || view.file_refusal) ? 'outcome' : (view.active || 'outcome');
    renderInspection(view);
  }
  const badges = {unconfigured:'Create a local workspace',idle:'Ready to start a live session',
    installing:'Creating the owned workspace',quitting:'Closing the local cockpit'};
  const closure = view.closure;
  const status = recorded ? view.status : closure
    ? 'Session '+(closure.disposition || closure.status)+ (closure.verified ? ' · closure verified' : '')
    : badges[state.phase] || view.status;
  put('mode',view.mode || 'Workspace');
  put('status',status);
  put('route-label',view.mode==='Example' ? 'Airfare example' : recorded ? 'Recorded task' : 'Informational cockpit');
  put('task-title',inspection ? (view.goal || 'Task execution') : (review ? 'Review task' : 'New task'));
  put('task-text',inspection ? view.goal : (review ? review.goal : $('goal').value));
  put('session-measurement',[view.duration,view.mode && view.budget].filter(Boolean).join(' · '));
  for (const step of stepButtons) {
    const section=step.dataset.view;
    step.setAttribute('aria-current',inspection && section===active ? 'true' : 'false');
    step.classList.toggle('stage-active',!recorded && live.mode==='Live' && section===live.active);
    step.disabled=!view.mode || (view.mode==='Example' && !['outcome','evidence'].includes(section));
  }
  const setup = state.phase==='unconfigured';
  show('setup',setup);
  put('policy',state.maximum+' cumulative role attempts · up to 9 per session · E0 / SAVE0 · expires '+state.expiry);
  $('create').disabled=writing || !$('approval').checked;
  show('start',state.phase==='idle');
  $('start').disabled=writing || Boolean(state.pending_unknown);
  $('review').disabled=writing || !command || !files.length || !$('goal').value.trim();
  $('send').disabled=writing || live.prompt?.field!=='confirmation' || live.review_changed;
  $('back').disabled=writing || live.prompt?.field!=='confirmation';
  $('end').disabled=writing || !command || state.phase!=='starting';
  $('quit').disabled=writing || !['idle','unconfigured','closed'].includes(state.phase);
  $('new-task').disabled=writing || (state.phase==='starting' && !command && !recorded);
  show('follow',inspection && !recorded && !following);
  show('ready-result',inspection && !recorded && Boolean(view.outcome) && active!=='outcome');
  show('conflict',Boolean(!recorded && live.conflict));
  if (live.conflict) {
    const [chosen,detected]=live.conflict;
    put('conflict-text','You chose '+chosen+'. The question reads as '+detected+
        '. Your draft is kept. No model attempt was sent.');
    put('accept-profile','Use '+detected);
  }
  notice();
  station.dispatchEvent(new Event('station-state'));
}

async function command(action,body) {
  if (writing) return false;
  writing = true;
  commandError = '';
  render();
  try {
    state = await api(action,body);
    return true;
  } catch (error) {
    commandError = error.message+' Check the current session before taking another action.';
    return false;
  } finally {
    writing = false;
    render();
  }
}

async function addFiles(incoming) {
  fileError = '';
  for (const file of incoming) {
    if (files.length===4) { fileError='Choose up to four files.'; break; }
    if (file.size<1 || file.size>16384) { fileError='Each file must contain 1–16,384 bytes.'; continue; }
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const text = new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
      if (text.includes('\0')) throw Error('NUL');
      const data=btoa(String.fromCharCode(...bytes));
      if (files.some(item => item.name===file.name && item.content===data)) continue;
      files.push({name:file.name,content:data,size:bytes.length});
    } catch (_) { fileError='Choose valid UTF-8 text files.'; }
  }
  paintFiles();
}

function paintFiles() {
  $('file-list').replaceChildren();
  files.forEach((file,index) => {
    const row=element('li','', 'file');
    const label=element('span',file.name);
    const remove=element('button','Remove', 'back');
    label.append(element('small',file.size+' bytes'));
    remove.type='button';
    remove.setAttribute('aria-label','Remove '+file.name);
    remove.addEventListener('click',()=>{files.splice(index,1);paintFiles();});
    row.append(label,remove);
    $('file-list').append(row);
  });
  render();
}

async function chooseRecorded(number) {
  savedNumber=number;
  saved=null;
  commandError='';
  sessionStorage.setItem('radik-recorded',number);
  $('recorded').value=number;
  active='outcome';
  following=true;
  if (number!=='0') {
    try {
      const view=await api('recorded?'+new URLSearchParams({number}));
      if (savedNumber===number) saved=view;
    } catch(error) { commandError=error.message;notice(); }
  }
  render();
}

$('compose').addEventListener('submit',e=>e.preventDefault());
$('goal').addEventListener('input',render);
$('profile').addEventListener('change',()=>show('verify-input',$('profile').value==='verify'));
$('approval').addEventListener('change',render);
$('choose-files').addEventListener('click',()=>$('files').click());
$('files').addEventListener('change',async e=>{await addFiles(Array.from(e.target.files));e.target.value='';});
for (const type of ['dragenter','dragover']) $('drop').addEventListener(type,e=>{
  e.preventDefault();$('drop').classList.add('drag');
});
$('drop').addEventListener('dragleave',()=>$('drop').classList.remove('drag'));
$('drop').addEventListener('drop',e=>{
  e.preventDefault();$('drop').classList.remove('drag');addFiles(Array.from(e.dataTransfer.files));
});
$('station').addEventListener('radik-station-file', event => {
  if (event.detail instanceof File) addFiles([event.detail]);
});
const station = $('station');
let stationShift, stationCursor = 0, stationPrevious = [], stationCursorNext = null;
let stationReading = false;
station.addEventListener('radik-station-shift', ({detail}) => {stationShift=detail.shift;});
async function persistStation(detail, request) {
  if (!state || ['unconfigured','installing','quitting'].includes(state.phase)) {
    detail.done(false);
    return;
  }
  try {
    await api('station_observation',request);
    detail.done(true);
  } catch (error) {
    $('station-status').textContent=error.message;
    detail.done(false);
  }
}
station.addEventListener('radik-station-observation', ({detail}) =>
  persistStation(detail,{capture:detail.capture,sampler:detail.sampler}));
station.addEventListener('radik-station-question', ({detail}) => persistStation(detail,detail.request));

async function stationPage() {
  if (!stationShift || stationReading || !state || ['unconfigured','installing','quitting'].includes(state.phase))
    return;
  stationReading=true;
  try {
    const selector = $('station-history-shift');
    const chosen = selector.value;
    const shifts = await api('station_shifts');
    const choices = shifts.filter(id=>id!==stationShift);
    const choicesKey = JSON.stringify(choices);
    if (selector.dataset.choices!==choicesKey) {
      selector.dataset.choices=choicesKey;
      const options = choices.map(id=>{const choice=element('option',id);choice.value=id;return choice;});
      const live = element('option','Current sampling shift');live.value='';
      selector.replaceChildren(live,...options);
      if (choices.includes(chosen)) selector.value=chosen;
    }
    const pageShift=selector.value || stationShift;
    const page=await api('station_page?shift='+encodeURIComponent(pageShift)+'&before='+stationCursor);
    if(pageShift!==(selector.value || stationShift)) return;
    const rows=page.rows;
    stationCursorNext=page.older;
    $('station-older').disabled=stationCursorNext===null;
    $('station-newer').disabled=!stationPrevious.length;
    const ready = state.live.prompt?.field==='command';
    const renderKey = JSON.stringify([rows,ready,writing]);
    if ($('station-requests').dataset.render !== renderKey) {
      $('station-requests').dataset.render = renderKey;
      $('station-requests').replaceChildren(...rows.map(row => {
        const changes = row.body.changes?.map(change=>change.finding+' '+change.transition).join(', ');
        const item = element('li', row.window+' · '+row.kind+' · '+row.status+' · '+
          (row.body.question || changes || 'Material evidence change'));
        if (row.task_status)
          item.append(' · Task '+row.task_status);
        if (row.attempts?.length)
          item.append(' · '+row.attempts.map(attempt=>attempt.id+' '+attempt.outcome).join(', '));
        if ((!row.operation && row.status==='PENDING') || row.history_number) {
          const button = element('button',row.history_number ? 'Open saved answer' : 'Review investigation','jump');
          button.disabled=!ready || writing;
          button.addEventListener('click',()=> {
            const ordinal=state.live.prompt?.ordinal;
            if (!Number.isInteger(ordinal) || ordinal < 0) return;
            if (row.history_number) command('station_history',{ordinal,number:row.history_number});
            else command('station_review',{ordinal,identity:row.identity});
          });
          item.append(' ',button);
        }
        return item;
      }));
    }
    station.dispatchEvent(new CustomEvent('station-page',{detail:{rows,shift:selector.value || stationShift}}));
  } catch (error) {
    put('station-status',error.message);
  } finally {
    stationReading=false;
  }
}
$('station-newer').addEventListener('click',()=> {
  if (stationPrevious.length) stationCursor=stationPrevious.pop();
  stationPage();
});
$('station-older').addEventListener('click',()=> {
  if (stationCursorNext!==null) {stationPrevious.push(stationCursor);stationCursor=stationCursorNext;}
  stationPage();
});
$('station-history-shift').addEventListener('change',()=> {
  stationCursor=0;stationPrevious=[];stationCursorNext=null;stationPage();
});
setInterval(stationPage,1000);
$('choose-files').addEventListener('click',()=>$('files').click());
$('files').addEventListener('change',async e=>{await addFiles(Array.from(e.target.files));e.target.value='';});
for (const type of ['dragenter','dragover']) $('drop').addEventListener(type,e=>{
  e.preventDefault();$('drop').classList.add('drag');
});
$('drop').addEventListener('dragleave',()=>$('drop').classList.remove('drag'));
$('drop').addEventListener('drop',e=>{
  e.preventDefault();$('drop').classList.remove('drag');addFiles(Array.from(e.dataTransfer.files));
});
$('create').addEventListener('click',()=>command('setup',{approval:'APPROVE '+state.maximum}));
$('start').addEventListener('click',()=>command('start',{}));
$('review').addEventListener('click',()=>{
  const profile=$('profile').value;
  command('review',{ordinal:state.live.prompt.ordinal,draft:{goal:$('goal').value, profile,
    criterion:$('criterion').value, candidate:profile==='verify'?$('candidate').value:null,
    ...(revisionOf ? {revision_of:revisionOf} : {}),files:files.map(({name,content})=>({name,content}))}});
});
$('accept-profile').addEventListener('click',()=>{
  $('profile').value=state.live.conflict[1];
  $('profile').dispatchEvent(new Event('change'));
  $('review').focus();
});
$('edit-question').addEventListener('click',()=>$('goal').focus());
$('send').addEventListener('click',async ()=>{
  const {ordinal,review_id}=state.live.prompt;
  $('compose').dataset.new='';
  following=true;
  active='outcome';
  await command('send',{ordinal,review_id});
});
$('back').addEventListener('click',()=>{
  const {ordinal,review_id}=state.live.prompt;
  command('back',{ordinal,review_id});
});
$('end').addEventListener('click',()=>command('end',{ordinal:state.live.prompt.ordinal}));
$('quit').addEventListener('click',async ()=>{
  if (await command('quit',{})) {
    put('status','Cockpit closed');
    show('compose',false);
    token='';
  }
});
$('new-task').addEventListener('click',async ()=>{
  revisionOf=null;
  showHistory=false;
  if (savedNumber!=='0') await chooseRecorded('0');
  if (state.live.generation>0 && state.live.prompt?.field==='command') {
    $('compose').dataset.new='true';
    $('goal').value='';
    $('profile').value='compare';
    $('criterion').value=defaultCriterion;
    $('candidate').value='';
    show('verify-input',false);
    files=[];
    paintFiles();
  }
  $('goal').focus();
});
$('recorded').addEventListener('change',e=>chooseRecorded(e.target.value));
$('follow').addEventListener('click',()=>setSelection(state.live.active,true));
$('ready-result').addEventListener('click',()=>setSelection('outcome'));
for (const step of stepButtons) step.addEventListener('click',()=>setSelection(step.dataset.view));
for (const button of document.querySelectorAll('[data-jump]'))
  button.addEventListener('click',()=>setSelection(button.dataset.jump));
$('inspector').addEventListener('focusin',()=>{
  if (!$('inspection').hidden && savedNumber==='0') following=false;
});
for (const [index,step] of stepButtons.entries()) step.addEventListener('keydown',e=>{
  const direction=e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0;
  if (direction) {
    e.preventDefault();
    stepButtons[(index+direction+stepButtons.length)%stepButtons.length].focus();
  }
});

async function poll() {
  if (!token) return;
  try {
    const now = await api('state');
    if (!writing) {
      state=now;
      updateCatalogue(state.recordings);
      if (savedNumber!=='0' && !saved) await chooseRecorded(savedNumber);
      render();
    }
  } catch(error) {
    put('status','Local cockpit disconnected · '+error.message);
  }
  if (token) window.setTimeout(poll,500);
}
if (token) poll();
else put('status','Open this cockpit from its local launch link.');
