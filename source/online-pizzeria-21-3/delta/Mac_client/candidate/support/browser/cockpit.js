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

let privateMenuOpen=false, sharedWorldOpen=false, onlineEntry=null;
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
    : failure && /auth|login|grant_expired|owner_reauthorization/i.test(failure)
      ? 'Provider access needs the owner. Return to Ask my Green, prepare the question, and choose Start live session to sign in. '+failure
    : failure && /field_not_sent|field_advice/i.test(failure)
      ? 'The owner permission is no longer current. Open the original room and review a new question. '+failure
    : failure && /http_status|provider|budget/i.test(failure)
      ? 'Check the saved attempt and remaining allowance before choosing a new question. '+failure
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
  if (trace.correction_status==='SHARED_CART_REVISION_READY') {
    panel.append(element('p',trace.feedback));
    const correct=element('button','Correct this cart proposal','jump');
    correct.type='button';
    correct.disabled=state.live?.prompt?.field!=='command';
    correct.onclick=()=>command('file_correct',{ordinal:state.live.prompt.ordinal,task:trace.task_id,
      predecessor_round:trace.predecessor_round});
    panel.append(correct);
  }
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
      if (event.kind==='FOLLOWUP_PROPOSED') ordered.append(element('li',pathOf(event.cell)+(event.operation==='read_quote_recipe' ?
        ' observed stock in mushroom portions. The native runtime requested the admitted recipe.' :
        ' observed a quantity in boxes. The local proposal requests the admitted packing specification.')));
      if (event.kind==='RETAINED_REVALIDATED') ordered.append(element('li',pathOf(event.cell)+' passed fresh checks and reused its saved return.'));
      if (event.kind==='PARENT_CONSUMED') {
        const child=event.child || event.child_cell;
        const parent=event.parent || event.cell;
        ordered.append(element('li',pathOf(parent)+' consumed the return from '+pathOf(child)+
          (tree.profile==='radik.green.stock_quote.v01'?' · '+event.return_id:'')+'.'));
      }
    }
    panel.append(ordered);
    const exact=element('details');exact.append(element('summary','Inspect exact returns and decisions'));
    exact.ontoggle=()=>{if(exact.open && !exact.querySelector('pre'))exact.append(element('pre',JSON.stringify(tree,null,2)));};
    panel.append(exact);
  }
  if (trace.stored_filename) panel.append(element('p','Saved in '+trace.stored_filename));
  if (outcome && trace.result_id && !trace.reason && trace.tree?.profile!=='radik.green.stock_quote.v01') {
    const revise=element('button','Revise this result','jump');revise.type='button';
    revise.onclick=()=>{
      revisionOf=trace.result_id;showHistory=false;$('compose').dataset.new='true';
      $('goal').value=outcome.goal;$('criterion').value=outcome.criterion;$('profile').value='compare';files=[];paintFiles();
      $('choose-files').focus();
    };
    panel.append(revise);
    if(outcome.goal===stockFixture.question){
      const update=element('button','Revise to three boxes','jump');update.type='button';
      update.onclick=async()=>{revise.click();await loadStockFiles('revision');};
      panel.append(update);
    }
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
  const signature = JSON.stringify([savedNumber,view.generation,active,outcomeKey,airfare,cards,trace?.proof_ref?.sha256,view.prompt?.field]);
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

let pizzeriaOpen=false;
const gameTerminal=['NOT_STARTED','PASS_GAME_BANK_ROUTE','PASS_PIZZERIA_FULFILLMENT_ROUTE',
  'PASS_PORTABLE_PIZZERIA','FAILED_NO_AUTOMATIC_RETRY','CLOSED_BY_OPERATOR_NO_RETRY'];

function render() {
  if (!state) return;
  updateCatalogue(state.recordings);
  const view = displayed();
  if (!view) return;
  show('tcp-panel',Boolean(state.network_enabled));
  if(state.network_enabled){
    const net=state.network;put('tcp-status',net.busy?'Discovering the signed reference, then fetching current status and offer directly from the pizzeria…':net.error?`Refused or failed: ${net.error}`:net.drafts.length===2?'Both received revisions saved; no orders or payments.':net.drafts.length===1?'First draft saved. Wait for the pizzeria owner to publish revision 2, then request the next menu.':'Ready. No draft or order yet.');
    $('tcp-fetch').disabled=net.busy||net.drafts.length>=2;
    $('tcp-drafts').replaceChildren(...net.drafts.map(row=>{const node=document.createElement('p');node.textContent=`Revision ${row.output.source_revision}: ${row.output.quantity} × ${(row.output.unit_price_minor/100).toFixed(2)} GAME_EUR = ${(row.output.amount_minor/100).toFixed(2)} GAME_EUR. Draft ${row.draft_id}; consumed return ${row.consumed_work_ref}.`;return node;}));
    put('tcp-json',JSON.stringify(net,null,2));
  }
  renderPrivateMenu();
  renderSharedWorld();
  const portable=Boolean(state.world?.portable_pizzeria);
  show('open-pizzeria',portable);
  $('open-pizzeria').setAttribute('aria-expanded',String(pizzeriaOpen));
  show('world-panel',Boolean(state.world_enabled)&&(!portable||pizzeriaOpen));
  if(state.world_enabled){
    const world=state.world,items=world.worlds||[],current=items.find(x=>x.world_id===world.current_world);
    put('world-current',current?`Game ${current.world_id} · ${current.state}. Current roles are separate from recorded signer evidence.`:'No game started in this local store.');
    const active=!gameTerminal.includes(state.game.status);
    if(portable) {
      put('world-heading','Pizzeria order history');
      put('world-new','Start a new training world');
      show('world-new',false);
      show('world-close',false);
    }
    $('world-new').disabled=Boolean(world.busy)||active||items.some(x=>x.state!=='CLOSED');
    $('world-close').disabled=Boolean(world.busy)||active||!current||current.state!=='FINISHED';
    const selected=$('world-select').value;
    $('world-select').replaceChildren(...items.filter(x=>x.state==='CLOSED').map(x=>{
      const option=document.createElement('option');option.value=x.world_id;option.textContent=`${x.world_id} · CLOSED`;return option;
    }));
    if(items.some(x=>x.world_id===selected && x.state==='CLOSED')) $('world-select').value=selected;
    $('world-read').disabled=Boolean(world.busy)||active||!$('world-select').value;
    const history=world.history;
    put('world-history-status',world.error?`History refused: ${world.error}`:world.busy?'Reading exact closed-game evidence…':history?'Recorded history verified by a fresh passive process. Zero new orders, debits, tickets or Work.':'Select a CLOSED game to inspect its signed outcomes.');
    put('world-history-summary',history?`Recorded ${history.world_id}: bank balance ${(history.game_balance_minor/100).toFixed(2)} GAME_EUR, ${history.game_debits} debit, ${history.kitchen_tickets} kitchen ticket. Original ticket ${history.ticket_id}; bank payment receipt ${history.merchant_receipt_id}.`:'');
    put('world-history-json',history?JSON.stringify(history,null,2):'');
    const refusal=state.game.boundary_refusal;
    put('world-old-request',refusal?`Boundary control (receiver component, not a purchase): genuine old request from ${refusal.from_world} refused by current ${refusal.to_world} bank: ${refusal.reason}. Its current customer key is different. New game's bank remained funded and empty before confirmation.`:'');
  }
  show('game-bank-panel',Boolean(state.game_enabled)&&(!portable||pizzeriaOpen));
  if (state.game_enabled) {
    const game=state.game;
    const labels={NOT_STARTED:'No order has been authorized.',PREPARING:'Preparing a fresh offer and native-checked draft.',
      WAITING_CONFIRM:'Review the exact draft below. No debit is authorized until you confirm.',SUBMITTING:'Confirmed intent sent. Awaiting the bank’s recorded outcome.',
      UNKNOWN_DELIVERY:'Customer has no confirmed receipt. The test cut the first acknowledgement. Reconcile this original order; do not send a new order.',
      RECONCILING:'Restarting the bank on its existing ledger and reading the original outcome.',
      PASS_PIZZERIA_FULFILLMENT_ROUTE:'Complete: one bank debit, one kitchen ticket, exact receipt recovery and one refused unpaid order. All processes closed.',
      PASS_GAME_BANK_ROUTE:'Complete: one simulated debit, one funds refusal, exact duplicate recovery, all processes closed.',
      PASS_PORTABLE_PIZZERIA:'Complete. The training world is closed and saved in order history.',
      STOP_REQUESTED:'Stopping at the next safe boundary. A committed or uncertain outcome will be preserved.',
      CLOSED_BY_OPERATOR_NO_RETRY:'Game closed by the operator. Recorded outcomes remain unchanged.',
      FAILED_NO_AUTOMATIC_RETRY:'Stopped with a retained failure. Inspect the recorded result; do not retry an unknown order.'};
    const kitchenPending=game.pending?.state==='KITCHEN_UNKNOWN_DELIVERY';
    if(kitchenPending && game.status==='UNKNOWN_DELIVERY') labels.UNKNOWN_DELIVERY='Bank POSTED is confirmed. Kitchen outcome is UNKNOWN to the customer: the test withheld its reply. Reconcile the original order; do not request another ticket.';
    if(kitchenPending && game.status==='RECONCILING') labels.RECONCILING='Restarting the pizzeria kitchen on its existing ledger; reading the original ticket and receipt.';
    const progress=game.events.at(-1)?.event?.message;
    put('game-bank-status',portable&&game.status==='PREPARING'&&progress?progress:labels[game.status]||game.status);
    $('game-bank-reconcile').textContent=kitchenPending?'Reconcile kitchen receipt — no new ticket':'Reconcile original order — no new intent';
    $('game-bank-start').disabled=game.status!=='NOT_STARTED';
    const confirm=game.status==='WAITING_CONFIRM';
    show('game-bank-confirm',confirm);show('game-bank-reconcile',game.status==='UNKNOWN_DELIVERY');
    show('game-bank-stop',!gameTerminal.includes(game.status));
    if(portable){
      put('game-mode','Offline training · simulated funds · controlled role responses');
      put('game-intro','Start a local world, approve the bank and merchant terms separately, then confirm the exact basket.');
      show('pizzeria-roles',true);
      const discovery=game.events.find(row=>row.event?.kind==='DISCOVERY_VERIFIED')?.event;
      show('pizzeria-discovery',Boolean(discovery));
      put('pizzeria-discovery',discovery?`DRS: found menu revision ${discovery.revision}. The customer verified the signed menu. Body SHA-256 ${discovery.body_sha256}.`:'');
      put('game-bank-start','Start a new training world');
      $('game-bank-start').disabled=!gameTerminal.includes(game.status)||Boolean(state.world.busy);
      const stage=confirm?game.prompt.stage:null;
      const buttons={enroll:'Continue after Linux directory enrollment',bank:'Bank owner — Activate training tariff',merchant:'Pizzeria owner — Accept merchant fee',
        purchase:'Customer — Buy this basket for 67.00 GAME EUR'};
      put('game-bank-confirm',buttons[stage]||'Confirm');
      const terms='Merchant-funded tariff: 2%, rounded half-up, minimum 0.10 and maximum 0.50 GAME EUR, capped at the order amount.';
      put('game-bank-intent',stage==='enroll'?'Enroll the public roster on the directory host, then continue. '+game.prompt.file+' SHA-256 '+game.prompt.roster_sha256:stage?`4 mushroom pizzas × 14.25 + 4 lemonades × 2.50 = 67.00 GAME EUR. Opening balance 80.00. ${stage==='purchase'?'One purchase. Merchant receives 66.50, bank fee 0.50, customer keeps 13.00.':terms+' Valid until '+new Date(game.prompt.valid_until*1000).toLocaleTimeString()+'.'}`:'');
      const item=game.result?.original;
      show('pizzeria-settlement',Boolean(item));
      put('pizzeria-settlement',item?`Paid 67.00 GAME EUR once. Balance 13.00. Merchant 66.50; fee 0.50. Kitchen issued one signed ticket: ${item.ticket_id}. Order ${item.order_id}.`:'');
    }else{
      put('game-bank-intent',confirm ? `${game.prompt.quantity} × ${game.prompt.item} · ${(game.prompt.amount_minor/100).toFixed(2)} GAME EUR (simulated) · ${game.prompt.draft_id}` : '');
    }
    $('game-bank-receipts').replaceChildren(...game.receipts.map(row=>{
      const node=document.createElement('p');const body=row.receipt.value;
      node.textContent=`Bank ${body.state}: ${(body.amount_minor/100).toFixed(2)} GAME EUR · ${body.reason} · balance ${(body.balance_after_minor/100).toFixed(2)} GAME EUR · ${body.receipt_id}. Merchant: ${row.merchant_observed}.`;
      return node;
    }));
    $('game-kitchen-receipts').replaceChildren(...(game.kitchen_receipts||[]).map(row=>{
      const node=document.createElement('p');
      node.textContent=row.state==='TICKET_ISSUED' ? `Pizzeria accepted the kitchen work: ${row.order_id}. Ticket ${row.ticket_id}. Merchant receipt ${row.merchant_receipt.value.receipt_id}. Kitchen received the order; cooking, handover and delivery have not occurred.` : `Order ${row.order_id}: bank REFUSED; no kitchen ticket created.`;
      return node;
    }));
    put('game-bank-trace',JSON.stringify(game.result||game.events,null,2));
  }
  show('menu-exchange-panel',Boolean(state.menu_enabled));
  if (state.menu_enabled) {
    const menu=state.menu;
    $('menu-exchange-start').disabled=menu.status!=='NOT_STARTED';
    put('menu-exchange-status',menu.status==='PASS_MENU_EXCHANGE'
      ? 'Two drafts accepted and read back. Changed price consumed. Ineligible disclosure refused. All three processes closed. No order or payment submitted.'
      : menu.status==='RUNNING' ? 'Running real local owners and DRS. Native Work uses zero provider calls.' : menu.status);
    $('menu-exchange-drafts').replaceChildren(...(menu.result?.drafts||[]).map(draft=>{
      const node=document.createElement('p');
      node.textContent=`Revision ${draft.output.source_revision}: ${draft.output.quantity} × ${draft.output.unit_price_minor/100} ${draft.output.currency} = ${(draft.output.amount_minor/100).toFixed(2)} ${draft.output.currency} · ${draft.output.state} · ${draft.draft_id}`;
      return node;
    }));
    put('menu-exchange-trace',JSON.stringify(menu.result||menu.events,null,2));
  }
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
  const roleCase=state.shared_world?.advice;
  const roleInput=Boolean(review && roleCase && review.sources.some(s=>s.name==='online-role-'+roleCase.case_id+'.txt'));
  const spend=$('field-spend');
  if(spend.dataset.review!==(review?.review_id||'')){
    spend.checked=false;spend.dataset.review=review?.review_id||'';
  }
  show('field-spend-label',roleInput);
  if(roleInput)put('field-spend-text','I authorize up to three model attempts from my '+state.shared_world.role+' session for this question in this room.');
  $('send').disabled=writing || live.prompt?.field!=='confirmation' || live.review_changed || (roleInput&&!spend.checked);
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
let fieldDraftCase=null;
$('review').addEventListener('click',()=>{
  const profile=$('profile').value;
  command('review',{ordinal:state.live.prompt.ordinal,...(fieldDraftCase?{field_case:fieldDraftCase}:{}),draft:{goal:$('goal').value, profile,
    criterion:$('criterion').value, candidate:profile==='verify'?$('candidate').value:null,
    ...(revisionOf ? {revision_of:revisionOf} : {}),files:files.map(({name,content})=>({name,content}))}});
});
$('accept-profile').addEventListener('click',()=>{
  $('profile').value=state.live.conflict[1];
  $('profile').dispatchEvent(new Event('change'));
  $('review').focus();
});
$('edit-question').addEventListener('click',()=>$('goal').focus());
$('field-spend').onchange=render;
$('send').addEventListener('click',async ()=>{
  const {ordinal,review_id}=state.live.prompt;
  $('compose').dataset.new='';
  following=true;
  active='outcome';
  const consent=$('field-spend-label').hidden?{}:{approve_role_case:state.shared_world.advice.case_id};
  await command('send',{ordinal,review_id,...consent});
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

$('menu-exchange-start').addEventListener('click',()=>command('menu_exchange',{}));
$('open-pizzeria').addEventListener('click',()=>{
  if(document.body.classList.contains('station-mode')) $('switch-view').click();
  pizzeriaOpen=!pizzeriaOpen;
  render();
  if(pizzeriaOpen) $('game-bank-panel').scrollIntoView({block:'start'});
});
$('switch-view').addEventListener('click',()=>{
  if(pizzeriaOpen){pizzeriaOpen=false;render();}
});

$('game-bank-start').addEventListener('click',()=>command(state.world?.portable_pizzeria?'world_new':'game_start',{}));
$('game-bank-confirm').addEventListener('click',()=>command('game_confirm',{intent:state.game.prompt}));
$('game-bank-reconcile').addEventListener('click',()=>command('game_reconcile',{order_id:state.game.pending.order_id}));
$('game-bank-stop').addEventListener('click',()=>command('game_stop',{}));

$('world-new').addEventListener('click',()=>command('world_new',{}));
$('world-close').addEventListener('click',()=>command('world_close',{}));
$('world-read').addEventListener('click',()=>command('world_history',{world_id:$('world-select').value}));

$('tcp-fetch').addEventListener('click',()=>command('tcp_fetch',{}));

function privateAction(action,value) { return command('private_menu',{action,value}); }
function privateInput() {
  try { return JSON.parse($('private-in').value); }
  catch { put('private-menu-status','Paste the JSON from the public exchange file.'); return null; }
}
function savePublic(name,value) {
  const a=document.createElement('a');
  const url=URL.createObjectURL(new Blob([JSON.stringify(value)],{type:'application/json'}));
  a.href=url;a.download=name;a.click();URL.revokeObjectURL(url);
}
function renderPrivateMenu() {
  const p=state.private_menu;
  show('open-private-menu',Boolean(p));
  show('private-menu-panel',Boolean(p)&&privateMenuOpen);
  if(!p||!privateMenuOpen)return;
  const stage=p.stage, host=p.role==='pizzeria', guest=p.role==='customer', ready=stage==='READY';
  const active=!['IDLE','RECORDED','FAILED','CLOSED','REVOKED','STARTING'].includes(stage);
  const labels={IDLE:'Create a merchant world or prepare to join as a customer.',WAITING:'Waiting for the other participant’s public exchange file.',
    INVITATION_ISSUED:'Invitation issued for the selected customer. Enroll the public roster in the directory.',
    STARTING:'Starting this installation’s peer.',CONNECTED:'Membership accepted.',READY:'Merchant menu published.',
    LOOKING_UP:'Looking up the current reference.',READING_MERCHANT:'Directory reference verified. Reading the merchant.',
    VERIFIED:'Menu received and verified.',MERCHANT_UNAVAILABLE:'Directory reference verified. Merchant unavailable.',
    DIRECTORY_UNAVAILABLE:'Directory unavailable. Current menu unknown.',RECORDED:'Saved membership. The displayed menu is historical.',
    REVOKED:'Customer admission revoked.',CLOSED:'Session closed.',FAILED:'Peer stopped. Check this installation’s diagnostic log.'};
  put('private-menu-status',(labels[stage]||stage)+(p.error?' '+p.error:''));
  put('private-menu-identity',p.world?`${host?'Merchant':'Customer'} · ${p.world} · ${p.identity}`:'');
  show('private-setup',['IDLE','WAITING','INVITATION_ISSUED','RECORDED'].includes(stage));
  const initial=['IDLE','RECORDED'].includes(stage);
  for(const id of ['private-host','private-guest','private-bind','private-route'])show(id,initial);
  show('private-issue',host&&stage==='WAITING');show('private-join',guest&&stage==='WAITING');
  show('private-activate',host&&stage==='INVITATION_ISSUED');show('private-copy',Boolean(p.exchange));
  show('private-enrollment',Boolean(p.roster));show('private-merchant',host&&ready);
  show('private-close',active);show('private-discover',guest&&active&&stage!=='WAITING');
  show('private-preview',host&&ready&&p.merchant?.revision===2);
  show('private-price',host&&ready&&p.merchant?.revision===2);
  show('private-publish',Boolean(p.preview));
  put('private-preview-text',p.preview?`Preview: mushroom ${(p.preview.mushroom_minor/100).toFixed(2)} GAME EUR.`:'');
  const lookup=p.lookup, verified=p.verified, current=stage==='VERIFIED';
  put('private-lookup',lookup?`Directory reference · revision ${lookup.revision} · ${lookup.body_sha256}`:'');
  const menu=verified||p.merchant;
  if(menu) {
    const mushroom=menu.items.find(row=>row.item==='mushroom');
    put('private-verified',`${verified?(current?'Verified menu':'Last verified menu'):'Published menu'} · revision ${menu.revision} · Mushroom ${(mushroom.unit_price_minor/100).toFixed(2)} GAME EUR${verified?' · '+menu.publisher+' · SHA-256 '+menu.body_sha256:''}`);
  } else put('private-verified','');
  for(const el of $('private-menu-panel').querySelectorAll('button'))el.disabled=Boolean(p.pending)||writing;
  const box=$('private-history');box.replaceChildren();
  for(const row of p.history||[]) {
    const button=element('button','Open saved '+(row.role==='pizzeria'?'merchant':'customer')+' membership · '+row.world);
    button.addEventListener('click',()=>privateAction('open',row.id));
    box.append(button);
  }
}
$('open-private-menu').addEventListener('click',()=>{privateMenuOpen=!privateMenuOpen;render();});
$('private-host').addEventListener('click',()=>{const directory=privateInput();if(directory)privateAction('host',{
  directory,bind:Number($('private-bind').value),route:{host:'127.0.0.1',port:Number($('private-route').value)}});});
for(const [id,action] of [['private-guest','guest'],['private-issue','issue'],['private-join','join']]){
  $(id).addEventListener('click',()=>{const value=privateInput();if(value)privateAction(action,value);});
}
for(const [id,action] of [['private-activate','activate'],['private-discover','discover'],['private-close','close'],['private-revoke','revoke']]){
  $(id).addEventListener('click',()=>privateAction(action,null));
}
$('private-preview').addEventListener('click',()=>privateAction('preview',{minor:Math.round(Number($('private-price').value)*100)}));
$('private-publish').addEventListener('click',()=>privateAction('publish',{digest:state.private_menu.preview.digest}));
$('private-copy').addEventListener('click',()=>savePublic('green-public-exchange.json',state.private_menu.exchange));
$('private-enrollment').addEventListener('click',()=>savePublic('green-directory-roster.json',state.private_menu.roster));

function shared(action,value=null) { return command('shared_world',{action,value}); }
function sharedJson(id) {
  try { return JSON.parse($(id).value); }
  catch { put('shared-status','Paste the public exchange JSON first.');return null; }
}
function editableMenuItem(item) {
  const row=element('fieldset');
  const title=element('legend',item.item||'New item');
  row.append(title);
  function add(label,field) {
    const wrapper=element('label',label+' ');
    wrapper.append(field);row.append(wrapper);
    return field;
  }
  const name=add('Item name',element('input'));name.value=item.item;name.required=true;name.maxLength=32;name.pattern=String.raw`[a-z][a-z0-9 \-]{0,31}`;
  const category=add('Category',element('select'));
  for(const value of ['pizza','drink']){
    const option=element('option',value);option.value=value;category.append(option);
  }
  category.value=item.category;
  const price=add('Price (GAME EUR)',element('input'));price.type='number';price.min='.01';price.max='1000';price.step='.01';price.required=true;
  price.value=(item.unit_price_minor/100).toFixed(2);
  const available=add('Available',element('input'));available.type='checkbox';available.checked=item.available;
  const remove=element('button','Remove item');remove.type='button';remove.onclick=()=>row.remove();row.append(remove);
  row.readItem=()=>{
    if(![name,price].every(input=>input.reportValidity()))throw Error('Check the item name and price.');
    return {item:name.value,category:category.value,available:available.checked,unit_price_minor:Math.round(Number(price.value)*100)};
  };
  return row;
}
function renderSharedWorld() {
  const s=state.shared_world;
  show('open-shared-world',Boolean(s));show('shared-world-panel',Boolean(s)&&sharedWorldOpen);
  if(!s||!sharedWorldOpen)return;
  const role=s.role, merchant=role==='pizzeria', bank=role==='bank', buyer=role==='customer';
  const stage=s.stage, initial=['IDLE','RECORDED'].includes(stage), waiting=stage==='WAITING';
  const live=!['IDLE','RECORDED','CLOSED','FAILED','STARTING','WAITING','CONNECTING','INVITATION_ISSUED'].includes(stage);
  const money=x=>(x/100).toFixed(2)+' GAME EUR';
  const names={pizzeria:'Pizzeria',bank:'Bank',customer:'Customer'};
  const labels={IDLE:'Choose a role for this training world.',WAITING:'Prepared. Awaiting the world owner’s signed admission.',
    INVITATION_ISSUED:'Admission signed. Enroll the public roster at the directory.',
    MENU_READY:'Menu published.',MENU_VERIFIED:'Signed menu verified at the seller.',ADMITTED:'World admission verified.',
    TARIFF_REVIEW:'Review the exact simulated bank tariff.',BANK_ACTIVE:'Bank tariff activated. Awaiting merchant acceptance.',
    DECLINED:'Proposal declined. No purchase.',BANK_DELIVERY_UNKNOWN:'Bank response unavailable. Check the original outcome.',
    PAYMENT_CONFIRMED:'Original bank payment confirmed. A kitchen ticket can be requested.',
    AUTHOR_INPUT_READY:'Public case ready for an ordinary Green task.',TICKET_RECEIVED:'Kitchen accepted this order.',POSTED:'Bank recorded the settlement.',
    RECORDED:'Recorded history. A fresh owner-approved world is required for new actions.',CLOSED:'Session closed.',
    CONNECTING:'Connecting to the pinned guest relay. You can quit at any time.',STARTING:'Starting the owned role process.',FAILED:'The role stopped. Review the retained local failure.'};
  const nextForError={shared_proposal_menu_changed:'The seller changed the menu. Decline the previous proposal, read the current menu and review a new cart.',
    shared_proposal_tariff_changed:'The fee changed. Decline the previous proposal and review the current terms.',
    shared_wallet_revoked:'The wallet owner withdrew permission. This cart cannot be paid.',
    request_expired:'The signed request expired. Read the current menu before reviewing the cart.',
    source_not_current:'The menu is no longer current. Ask the seller to publish fresh terms.',
    attempt_budget:'The disclosure allowance for this revision has been used. Ask the seller for a new signed revision.',
    shared_payment_already_started:'Check the original bank outcome before starting another order.'};
  put('shared-status',(labels[stage]||stage)+(s.revoked?' Wallet authority revoked.':'')+(s.error?' '+(nextForError[s.error]||s.error):''));
  if(s.trace_warning)put('shared-status',s.trace_warning);
  const historyAdvice=s.recorded_advice||[];
  show('recorded-advice',historyAdvice.length>0);
  $('recorded-advice').replaceChildren(...historyAdvice.map(a=>element('p',a.goal+' — '+a.statement+' · Saved '+a.role+' answer · '+a.task_id)));
  put('shared-identity',role?`${names[role]} · ${s.world} · ${s.identity}`:'');
  show('shared-chooser',initial);
  show('shared-pizzeria',onlineEntry!=='join');show('shared-bank',onlineEntry!=='create');show('shared-customer',onlineEntry!=='create');
  for(const id of ['shared-kitchen-port','shared-kitchen-port-label'])show(id,onlineEntry!=='join');
  put('online-file-label',onlineEntry==='create'?'Open public host setup':onlineEntry==='join'?'Open host offer':'Open host setup or offer');
  put('online-onboarding',onlineEntry==='create'?
    'Open the online-host-setup.json supplied by your relay operator, then create the pizzeria. Your kitchen runs under the same owner.':
    onlineEntry==='join'?'Open the public offer from the pizzeria. Customers can join without a service port. Bank owners enter the listener port provided by their operator.':
    'Get a public host setup file or an offer from your game host. Each player runs the same Green download.');
   show('shared-start-kitchen',merchant&&waiting&&!s.kitchen);
  show('shared-issue',merchant&&waiting&&Boolean(s.kitchen?.exchange));
  show('shared-redeem',(bank||buyer)&&waiting);
  show('shared-redeem-kitchen',merchant&&s.kitchen?.stage==='WAITING'&&!waiting);
  show('shared-activate',merchant&&stage==='INVITATION_ISSUED');
  show('shared-download',Boolean(s.exchange));show('shared-roster',Boolean(s.roster));
  const intake=(bank||buyer)&&waiting||merchant&&waiting&&Boolean(s.kitchen?.exchange)||
      live&&(merchant||bank||buyer);
  show('guest-import-label',intake);show('guest-import-file',intake);
  show('guest-wallet-export',bank&&Boolean(s.wallet_delivery));
  put('shared-download',buyer&&waiting?'Download public invitation request':'Download public exchange');
  show('shared-import',intake);show('shared-exchange-label',intake);
  const canSetRate=bank&&live&&Boolean(s.tariff)&&Boolean(s.offer);
  for(const id of ['shared-rate','shared-rate-label','shared-preview-tariff'])show(id,canSetRate);
  show('shared-approve',bank&&stage==='TARIFF_REVIEW');
  show('shared-accept',merchant&&live);
  show('shared-import-terms',(bank||buyer)&&live&&stage!=='TARIFF_REVIEW');
  show('shared-get-settlement',merchant&&live&&Boolean(s.tariff));
  const editing=merchant&&live&&Boolean(s.menu);
  show('shared-price-label',editing);show('shared-price',editing);show('shared-preview',editing);
  show('online-catalogue',editing);
  const menuRows=$('online-menu-rows');
  const menuStamp=s.world+'-'+s.menu?.revision;
  if(editing&&menuRows.dataset.revision!==menuStamp){
    menuRows.replaceChildren(...s.menu.items.map(editableMenuItem));menuRows.dataset.revision=menuStamp;
    menuRows.dataset.base=String(s.menu.revision);
  }
  show('shared-publish',Boolean(s.preview));
  put('shared-preview-text',s.preview?.items?
    s.preview.items.map(row=>row.item+' · '+money(row.unit_price_minor)+(row.available?'':' · unavailable')).join(' | '):
    Number.isInteger(s.preview?.mushroom_minor)?'Mushroom · '+money(s.preview.mushroom_minor):'');
  show('shared-discover',buyer&&live&&!s.order_id);
  const ask=buyer&&live&&Boolean(s.menu)&&!s.proposal&&!s.order_id;
  show('shared-question-label',ask);show('shared-question',ask);show('shared-propose',ask);
  show('shared-prepare-live',ask&&s.live_author_enrolled);
  show('shared-download-case',Boolean(s.live_case));show('shared-download-document',Boolean(s.live_case));
  show('shared-import-live',Boolean(s.live_case));put('shared-live-criterion',s.live_case?.criterion||'');
  show('shared-confirm',buyer&&stage==='PROPOSAL'&&s.proposal?.body_sha256===s.menu?.body_sha256&&Boolean(s.tariff)&&!s.order_id&&!s.revoked);
  show('shared-decline',buyer&&stage==='PROPOSAL'&&!s.order_id);
  show('shared-reconcile',buyer&&stage==='BANK_DELIVERY_UNKNOWN');
  show('shared-ticket',buyer&&stage==='PAYMENT_CONFIRMED');
  show('shared-next-order',buyer&&stage==='TICKET_RECEIVED'&&Boolean(s.result?.order_id)&&!s.revoked);
  show('shared-revoke',buyer&&live&&!s.revoked);
  put('shared-menu',s.menu?`Menu revision ${s.menu.revision} · ${s.menu.items.filter(x=>x.available).map(x=>x.item+' '+money(x.unit_price_minor)).join(' · ')}${s.menu.body_sha256?' · verified at '+s.menu.publisher+' · '+s.menu.body_sha256:''}`:'');
  const p=s.proposal;
  put('shared-proposal',stage==='CLARIFICATION'?s.clarification:p?`${p.author.author==='VERIFIED_GREEN_PUBLIC_PROPOSAL'?'Verified Green proposal':'Controlled author · zero provider calls'} · menu revision ${p.cart.source_revision} · ${p.cart.lines.map(x=>x.quantity+' × '+x.item+' at '+money(x.unit_price_minor)).join(' · ')} · Total ${money(p.cart.total_minor)}`:'');
  const parts=[];
  if(s.offer&&bank) {
    const t=s.offer.terms;parts.push(`Merchant-funded tariff · ${t.rate_bps/100}% · minimum ${money(t.minimum_minor)} · maximum ${money(t.maximum_minor)}`);
  }
  if(s.account)parts.push(`Bank ledger · ${s.account.debits} debit(s) · balance ${money(s.account.balance_minor)}`);
  if(s.result)parts.push(s.result.gross!==undefined?`Order ${s.result.order_id} · gross ${money(s.result.gross)} · seller ${money(s.result.net)} · fee ${money(s.result.fee)}`:
    `Order ${s.result.order_id} · ${money(s.result.amount_minor)} · kitchen ticket ${s.result.ticket}`);
  if(s.kitchen?.result)parts.push(`Kitchen accepted ${s.kitchen.result.order_id} · ticket ${s.kitchen.result.ticket_id}`);
  put('shared-result',parts.join(' | '));
  $('shared-orders').replaceChildren(...(s.orders||[]).map(order=>{
    const total=order.amount_minor??order.gross;
    const details=[order.order_id];
    if(Number.isInteger(total))details.push(money(total));
    if(Number.isInteger(order.fee))details.push('Bank fee '+money(order.fee));
    if(Number.isInteger(order.net))details.push('Seller '+money(order.net));
    if(order.ticket)details.push('Kitchen ticket '+order.ticket);
    const entry=element('li',details.join(' · '));
    if(order.trace?.status?.startsWith('SAVED')){
      const btn=element('button','Download purchase trace');
      btn.type='button';
      btn.onclick=async()=>{
        try{
          const data=await api('shared_world',{action:'download_trace',value:order.order_id});
          const url=URL.createObjectURL(new Blob([data.text],{type:'application/json'}));
          const link=element('a');link.href=url;link.download=data.name;link.click();
          setTimeout(()=>URL.revokeObjectURL(url),0);
        }catch(e){put('shared-status','Purchase recorded. '+e.message);}
      };
      const gaps=order.trace.status==='SAVED_WITH_GAPS'?' · Missing observations: '+order.trace.missing.join(', '):'';
      entry.append(document.createTextNode(' · Trace '+order.trace.trace_id+gaps+' '),btn);
    }else if(order.trace?.status==='TRACE_UNAVAILABLE')entry.append(document.createTextNode(' · Trace unavailable. The order is recorded.'));
    return entry;
  }));
  const canAsk=live&&(bank?Boolean(s.offer):Boolean(s.menu));
  show('online-advice',canAsk);
  if(canAsk){
    const advice=s.advice,verified=advice?.verified;
    show('online-advice-compose',Boolean(advice)&&!verified&&!advice.revoked);
    show('online-advice-revoke',Boolean(advice?.authorized)&&!advice.revoked&&!verified);
    show('online-advice-read',Boolean(advice)&&!verified&&state.phase==='closed');
    put('online-advice-help',advice&&!verified?'Start your own live session, review this public task, and choose Send. End the session, then return here to verify its answer.':
      bank?'Ask about this bank’s proposed merchant fee.':merchant?'Ask about this pizzeria’s current prices.':'Ask about the current menu and prepare a cart separately.');
    put('online-advice-answer',verified?.statement||'');
    const choose=Boolean(verified?.values?.length);
    for(const id of ['online-advice-choice','online-advice-choice-label','online-advice-preview'])show(id,choose);
    for(const id of ['online-advice-item','online-advice-category','online-advice-item-label','online-advice-category-label'])show(id,choose&&merchant);
    if(choose&&$('online-advice-choice').dataset.result!==verified.result_sha256){
      $('online-advice-item').value='';
      $('online-advice-category').value='pizza';
      $('online-advice-choice').replaceChildren(...verified.values.map(v=>{
        const opt=element('option',bank?(v/100).toFixed(2)+'%':money(v));opt.value=String(v);return opt;
      }));
      $('online-advice-choice').dataset.result=verified.result_sha256;
    }
  }
  for(const b of $('shared-world-panel').querySelectorAll('button'))b.disabled=writing||Boolean(s.pending)||Boolean(s.kitchen?.pending);
  renderField(s);
  const history=$('shared-history');history.replaceChildren();
  for(const row of s.history||[]) {
    const button=element('button',`Open recorded ${names[row.role]} world ${row.world}`);
    button.onclick=()=>shared('open',row.id);
    history.append(button);
  }
}
$('open-shared-world').onclick=()=>{sharedWorldOpen=!sharedWorldOpen;render();};
for(const mode of ['create','join']){
  $('online-'+mode).onchange=()=>{onlineEntry=mode;renderSharedWorld();};
}
for(const role of ['customer','pizzeria','bank']){
  $('shared-'+role).onclick=()=>{
    const v=sharedJson('shared-values');if(!v)return;
    const profile=v.version==='green.online_host_setup.v01';
    if((role==='pizzeria'&&v.version==='green.guest_offer.v01')||(role!=='pizzeria'&&profile)){
      put('shared-status',role==='pizzeria'?'Open the operator host setup file.':'Open the pizzeria’s host offer to join.');return;
    }
    const port=profile?v.ports?.pizzeria:Number($('shared-port').value);
    const kitchenPort=profile?v.ports?.kitchen:Number($('shared-kitchen-port').value);
    const validPort=p=>Number.isInteger(p)&&p>=1024&&p<=65535;
    if((role!=='customer'&&!validPort(port))||(role==='pizzeria'&&(!validPort(kitchenPort)||kitchenPort===port))){
      put('shared-status','Enter the assigned service port. The pizzeria and kitchen need separate ports.');return;
    }
    shared('start',role==='pizzeria'?{role,directory:profile?v.directory:v,port,kitchen_port:kitchenPort}:
      role==='bank'?{role,offer:v.version==='green.guest_offer.v01'?v.offer:v,port}:{role,offer:v});
  };
}
for(const [key,action] of [['redeem','redeem'],['redeem-kitchen','redeem_kitchen'],['accept','accept_tariff'],
  ['import-terms','terms'],['get-settlement','settlement']]){
  $('shared-'+key).onclick=()=>{const v=sharedJson('shared-import');if(v)shared(action,v);};
}
for(const [key,action] of [['start-kitchen','start_kitchen'],['discover','discover'],['reconcile','reconcile'],['ticket','ticket']]){
  $('shared-'+key).onclick=()=>shared(action);
}
$('shared-issue').onclick=()=>{
  const v=sharedJson('shared-import');
  if(v)shared('issue',{...v,kitchen:state.shared_world.kitchen.exchange});
};
$('shared-activate').onclick=()=>{const v=sharedJson('shared-import');if(typeof v==='string')shared('activate',v);};
$('shared-approve').onclick=()=>shared('activate_tariff',state.shared_world.offer_sha256);
$('shared-preview').onclick=()=>shared('preview',Math.round(Number($('shared-price').value)*100));
$('shared-publish').onclick=()=>shared('publish',state.shared_world.preview.digest);
$('online-menu-add').onclick=()=>{
  const rows=$('online-menu-rows');
  if(rows.children.length>=8){put('shared-status','The menu holds up to eight items.');return;}
  rows.append(editableMenuItem({item:'',category:'pizza',available:true,unit_price_minor:100}));
};
$('online-menu-preview').onclick=()=>{
  const rows=$('online-menu-rows');
  try {
    const items=Array.from(rows.children,row=>row.readItem());
    if(!items.length||new Set(items.map(i=>i.item)).size!==items.length)throw Error('Use one to eight different item names.');
    shared('preview_catalogue',{previous_revision:Number(rows.dataset.base),items});
  }catch(error){put('shared-status',error.message);}
};
$('shared-next-order').onclick=()=>shared('next_order',state.shared_world.result.order_id);
$('shared-preview-tariff').onclick=()=>{
  const field=$('shared-rate');
  if(field.value===''||!field.reportValidity())return;
  shared('preview_tariff',Math.round(Number(field.value)*100));
};
$('online-advice-prepare').onclick=()=>shared('prepare_advice',$('online-advice-question').value.trim());
$('online-advice-revoke').onclick=()=>shared('revoke_advice',state.shared_world.advice.case_id);
$('online-advice-read').onclick=()=>shared('verify_advice',state.shared_world.advice.case_id);
$('online-advice-preview').onclick=()=>{
  const advice=state.shared_world.advice;
  const selected={case_id:advice.case_id,result_sha256:advice.verified.result_sha256,value:Number($('online-advice-choice').value)};
  if(state.shared_world.role==='pizzeria'){
    selected.item=$('online-advice-item').value.trim();selected.category=$('online-advice-category').value;
    if(!selected.item){put('shared-status','Enter the exact menu item named in the answer.');return;}
  }
  shared('preview_advice',selected);
};
$('online-advice-compose').onclick=async()=>{
  const advice=state.shared_world.advice;
  if(!advice)return;
  if(files.length&&!(files.length===1&&/^online-role-[a-f0-9]{32}\.txt$/.test(files[0].name))){
    put('shared-status','Finish or remove the current draft attachments before opening this role task.');return;
  }
  if(savedNumber!=='0')await chooseRecorded('0');
  revisionOf=null;showHistory=false;files=[];
  $('compose').dataset.new='true';
  fieldDraftCase=advice.case_id;
  $('goal').value=advice.goal;$('profile').value='explain';$('criterion').value=advice.criterion;
  await addFiles([new File([advice.document],'online-role-'+advice.case_id+'.txt',{type:'text/plain'})]);
  sharedWorldOpen=false;document.body.dataset.space='task';render();
  (state.phase==='unconfigured'?$('create'):state.phase==='idle'?$('start'):$('goal')).focus();
};
$('shared-propose').onclick=()=>shared('propose',$('shared-question').value);
$('shared-prepare-live').onclick=()=>shared('prepare_live',$('shared-question').value);
$('shared-download-case').onclick=()=>savePublic('shared-cart-case.json',state.shared_world.live_case.case);
$('shared-download-document').onclick=()=>{
  const url=URL.createObjectURL(new Blob([state.shared_world.live_case.document],{type:'text/plain'}));
  const link=element('a');link.href=url;link.download='shared-cart-source.txt';link.click();URL.revokeObjectURL(url);
};
$('shared-import-live').onclick=()=>{const v=sharedJson('shared-import');if(v)shared('import_live',v);};
$('shared-decline').onclick=()=>shared('decline',state.shared_world.proposal.proposal_sha256);
$('shared-confirm').onclick=()=>shared('confirm',state.shared_world.proposal.proposal_sha256);
$('shared-revoke').onclick=()=>shared('revoke',state.shared_world.world);
for (const [input, output] of [['guest-offer-file','shared-values'],['guest-import-file','shared-import']]){
  $(input).onchange=async()=>{
    const f=$(input).files[0]; if(!f)return;
    $(output).value='';
    try {
      if(f.size>128*1024)throw Error('File is too large.');
      const bytes=await f.arrayBuffer();const text=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
      JSON.parse(text);$(output).value=text;
      if(input==='guest-offer-file'){
        const hash=await crypto.subtle.digest('SHA-256',bytes);
        put('guest-offer-fingerprint',Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join(''));
      }
    }catch{put('shared-status','Could not open the selected public exchange file.');}
  };
}
$('guest-wallet-export').onclick=()=>savePublic('sealed-guest-instrument.json',state.shared_world.wallet_delivery);
$('shared-download').onclick=()=>savePublic('green-shared-exchange.json',state.shared_world.exchange);
$('shared-roster').onclick=()=>savePublic('green-directory-roster.json',state.shared_world.roster);

const stockFixture={"original": {"bench.txt": "{\"type\": \"stock\", \"item\": \"optical filter\", \"unit\": \"piece\", \"usable\": 7}\n", "packing.txt": "{\"type\": \"packing\", \"item\": \"optical filter\", \"unit\": \"box\", \"pieces_per_unit\": 4}\n", "stores.txt": "{\"type\": \"stock\", \"item\": \"optical filter\", \"unit\": \"box\", \"usable\": 5}\n"}, "original_result": "green-file-result:9adb014ba8c96a257b514b3f3ebe251a75fddf08823d7163852df4d1f8ebc2a5", "revision": {"bench.txt": "{\"type\": \"stock\", \"item\": \"optical filter\", \"unit\": \"piece\", \"usable\": 7}\n", "packing.txt": "{\"type\": \"packing\", \"item\": \"optical filter\", \"unit\": \"box\", \"pieces_per_unit\": 4}\n", "stores.txt": "{\"type\": \"stock\", \"item\": \"optical filter\", \"unit\": \"box\", \"usable\": 3}\n"}, "revision_result": "green-file-result:3b26c53b2c5ee6e678e22fa28101ef99a3d30d85aa941b9227c0eaadbcac4e57", "question": "Compare the optical workshop records. How many usable optical filters are available for the upcoming inspection? Explain the contributions and any uncertainty."};

let movingDomain=false;
function go(space) {
  movingDomain=true;
  if(document.body.classList.contains('station-mode') && space!=='station') $('switch-view').click();
  document.body.dataset.space=space; sharedWorldOpen=space==='room'; movingDomain=false; render();
  window.scrollTo(0,0);
}
$('field-home').onclick=()=>go('home');
$('home-oil').onclick=()=>{go('station');if(!document.body.classList.contains('station-mode'))$('switch-view').click();};
$('switch-view').addEventListener('click',()=>{if(!movingDomain)queueMicrotask(()=>{document.body.dataset.space=document.body.classList.contains('station-mode')?'station':'home';});});
$('open-shared-world').onclick=()=>go('room');
$('home-task').onclick=()=>{go('task');$('new-task').click();};
$('new-task').addEventListener('click',()=>{fieldDraftCase=null;go('task');});
$('home-warehouse').onclick=()=>go('warehouse');
$('stock-example').onclick=()=>{show('stock-record',true);put('stock-docs',JSON.stringify(stockFixture,null,2));};
async function loadStockFiles(version){
  await addFiles(Object.entries(stockFixture[version]).map(([name,body])=>new File([body],name,{type:'text/plain'})));
}
$('stock-task').onclick=async()=>{
  if(files.length || state.live.review){put('warehouse-note','Finish the open draft or remove its attachments before starting another.');return;}
  if(savedNumber!=='0')await chooseRecorded('0');
  revisionOf=null;showHistory=false;go('task');
  $('compose').dataset.new='true';$('goal').value=stockFixture.question;$('criterion').value=defaultCriterion;$('profile').value='compare';
  await loadStockFiles('original');$('goal').focus();
};
let suggestedSeat=null;
let lobbyNextCheck=0;
$('lobby-create').onclick=()=>shared('field_lobby_create');
$('lobby-join').onclick=()=>{
  const input=$('lobby-code');const code=input.value.trim().toLowerCase();
  if(!/^[a-f0-9]{48}$/.test(code)){put('field-error','Paste the full 48-character invitation code.');input.focus();return;}
  shared('field_lobby_join',code);
};
$('lobby-code').onkeydown=e=>{if(e.key==='Enter')$('lobby-join').click();};
$('lobby-check').onclick=()=>{lobbyNextCheck=Date.now()+5000;return shared('field_lobby_check');};
$('lobby-forget').onclick=()=>{
  if(!['closed','expired'].includes(state.shared_world.field.lobby.state) && !window.confirm('Stop checking this enrollment on this Mac? Any invitation already shared remains valid until it closes.'))return;
  return shared('field_lobby_forget');
};
$('lobby-copy').onclick=async()=>{
  const input=$('lobby-share-code');
  try{await navigator.clipboard.writeText(input.value);put('lobby-copied','Invitation code copied.');}
  catch{input.focus();input.select();put('lobby-copied','Press Command-C to copy the selected code.');}
};
setInterval(()=>{
  const lobby=state?.shared_world?.field?.lobby;
  if(document.body.dataset.space!=='room'||document.hidden||writing||!lobby?.auto_check||Date.now()<lobbyNextCheck)return;
  lobbyNextCheck=Date.now()+(lobby.error?15000:5000);
  shared('field_lobby_check');
},1000);

for(const role of ['bank','customer','pizzeria']){
  $('home-'+role).onclick=()=>{suggestedSeat=role;go('room');};
  $('field-'+role).onclick=()=>shared('field_claim',role);
}
$('field-card').onclick=async()=>{if(await shared('field_card'))savePublic('Green-player.radik-player',state.shared_world.field.card);};
$('field-invitation').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  try{if(file.size>16384)throw Error('Invalid invitation size');await shared('field_open',JSON.parse(await file.text()));}
  catch(error){put('field-error',error.message);}
};
for(const action of ['issue','accept','leave','reconnect']){
  $('field-'+action).onclick=()=>{
    const s=state.shared_world;
    if(action==='leave' && (s.stage==='BANK_DELIVERY_UNKNOWN'||s.field?.error)){
      const unknown=s.stage==='BANK_DELIVERY_UNKNOWN';
      if(!window.confirm(unknown?'Keep the original payment outcome unresolved and leave? The purchase will not be sent again.':'Leave locally and keep the last recorded room state?'))return;
      return shared('field_leave',unknown?'LEAVE WITH ORIGINAL OUTCOME UNRESOLVED':'LEAVE LOCALLY WITH ROOM UNCONFIRMED');
    }
    return shared('field_'+action);
  };
}
$('field-history-back').onclick=()=>shared('history_back');
function renderField(s){
  const f=s.field;if(!f)return;
  const active=Boolean(f.world),recorded=s.stage==='RECORDED',closed=Boolean(f.closed)||Date.now()/1000>=f.ends_at;
  show('shared-chooser',false);
  for(const id of ['shared-import','shared-exchange-label','guest-import-label','guest-import-file','guest-wallet-export','shared-download','shared-roster','shared-start-kitchen','shared-issue','shared-redeem','shared-redeem-kitchen','shared-activate','shared-accept','shared-import-terms','shared-get-settlement'])show(id,false);
  show('field-seats',active&&!f.role&&!closed);show('field-issue',f.can_issue&&!closed&&f.transport==='Connected');
  show('field-accept',f.can_accept&&!closed&&f.transport==='Connected');show('field-leave',active);show('field-reconnect',active&&!closed);
  const lobby=f.lobby||{},pending=Boolean(lobby.pending);
  show('field-history-back',recorded);
  show('field-manual',!active&&!pending&&!recorded);
  show('lobby-start',!active&&!pending&&!recorded);
  show('lobby-pending',!active&&pending&&!recorded);
  for(const id of ['lobby-create','lobby-join','lobby-check','lobby-forget'])$(id).disabled=writing;
  const code=lobby.invite||'';
  show('lobby-share',Boolean(code));
  if($('lobby-share-code').value!==code){$('lobby-share-code').value=code;put('lobby-copied','');}
  if(pending||active)$('lobby-code').value='';
  put('lobby-status',lobby.state==='expired'?'The 40-minute enrollment window has expired. Return to room selection to start again.':
    lobby.state==='closed'?'This room has closed. Return to room selection to start again.':
    lobby.state==='ready'?'The room is ready. Connecting this installation…':
    lobby.state==='waiting'?(lobby.players+'/3 installations joined. '+(lobby.players===3?'Preparing your room…':'Waiting for the other players.')):
    'Check room to resume this enrollment.');
  if(['closed','expired'].includes(lobby.state))$('lobby-check').disabled=true;
  for(const role of ['customer','bank','pizzeria'])$('field-'+role).disabled=writing||Boolean(f.seats?.[role])||Date.now()/1000>=f.join_until;
  const seats=['customer','bank','pizzeria'].map(n=>n+': '+(f.seats?.[n]?'Player '+f.seats[n].player:'open')).join(' · ');
  put('field-summary',active?[seats, f.closed||((f.role?'Your seat: '+f.role+' · ':'Choose your seat. ')+f.transport)].join(' | '):
    recorded?'Viewing this installation’s saved round.':(pending?'':('Create a room or paste an invitation code.'+(suggestedSeat?' Selected role: '+suggestedSeat+'.':''))));
  put('field-times',active?'Join by '+new Date(f.join_until*1000).toLocaleTimeString()+' · round ends '+new Date(f.ends_at*1000).toLocaleTimeString()+' · signed menu and payment documents have their own validity.':'');
  put('field-error',commandError||lobby.error||f.error||(recorded&&s.departure?.order?'Original order '+s.departure.order+' · '+s.departure.stage:''));
  if(active && closed)for(const button of $('shared-world-panel').querySelectorAll('button'))if(button.id!=='field-leave')button.disabled=true;
}
