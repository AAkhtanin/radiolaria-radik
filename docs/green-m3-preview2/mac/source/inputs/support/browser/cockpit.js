'use strict';

const $ = id => document.getElementById(id);
const stepButtons = Array.from(document.querySelectorAll('button.step'));
const names = {outcome:'Outcome',orchestrator:'Orchestrator',architect:'Architect',
  work:'Native Work',critic:'Critic',root:'Local Root',evidence:'Evidence',memory:'Memory',
  time:'Time in the Loop',effects:'Effect Firewall'};
const roles = new Set(['orchestrator','architect','critic']);
// A duplicate tab can inherit sessionStorage. Each loaded document gets its own binding.
const homeWindow=crypto.randomUUID();
let commandGeneration=0;
let token = location.hash.slice(1);
if (/^[A-Za-z0-9_-]{43}$/.test(token)) {
  sessionStorage.setItem('radik-session',token);
  history.replaceState(null,'','/');
} else {
  token = sessionStorage.getItem('radik-session') || '';
}
let savedNumber = sessionStorage.getItem('radik-recorded') || '0';
let recordedCatalogue = '';

let localOperatorRoom=false;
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
  if(path==='home'||path==='home_work')headers['X-Green-Window']=homeWindow;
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
  if(state.profile==='open_estimate'){renderEstimate(state.home);return;}
  renderHome(state.home);
  if(state.home?.comparison)return;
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
  put('policy',state.maximum==null?'Set up Personal Home. Provider access and model use require separate decisions.':
    state.maximum+' cumulative role attempts · up to 9 per session · E0 / SAVE0 · expires '+state.expiry);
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
  commandGeneration++;
  writing = true;
  commandError = '';
  render();
  try {
    state = await api(action,body);
    return true;
  } catch (error) {
    commandError = error.message+' Your request has not been retried. See the current status below.';
    return false;
  } finally {
    commandGeneration++;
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
function setupHome(){
  const approval=state.maximum==null?'APPROVE PERSONAL HOME':'APPROVE '+state.maximum;
  return command('setup',{approval});
}
$('create').addEventListener('click',setupHome);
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
  const observedGeneration=commandGeneration;
  try {
    const now = await api('state');
    if (!writing&&observedGeneration===commandGeneration) {
      state=now;
      if(now.profile==='open_estimate'){render();return;}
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
  const name=add('Item name',element('input'));name.value=item.item;name.required=true;name.maxLength=32;name.pattern=String.raw`[\p{Ll}][\p{Ll}0-9 \-]{0,31}`;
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
    STOCK_RESERVATION_UNKNOWN:'Stock reservation response missing. Read the original kitchen receipt.',
    STOCK_REFUSED:'The kitchen refused the reservation. Payment was not sent.',
    STOCK_RESERVED_NO_PAYMENT:'Original reservation found. Payment was not sent.',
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
  const intake=merchant&&stage==='INVITATION_ISSUED'||(bank||buyer)&&waiting||merchant&&waiting&&Boolean(s.kitchen?.exchange)||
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
  $('shared-reconcile').textContent=stage==='STOCK_RESERVATION_UNKNOWN'?'Read original stock reservation':'Check original bank outcome';
  show('shared-reconcile',buyer&&['BANK_DELIVERY_UNKNOWN','STOCK_RESERVATION_UNKNOWN'].includes(stage));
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
  $('home-'+role).onclick=()=>{localOperatorRoom=false;suggestedSeat=role;go('room');};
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
  show('field-panel',!localOperatorRoom);
  if(localOperatorRoom)return;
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

let homeStamp='';
function homeAction(action,value){return command('home',{action,value});}
function homeError(e){put('home-error',String(e.message||e));}
function homeButton(parent,text,fn){
  const node=element('button',text);node.type='button';node.onclick=()=>Promise.resolve().then(fn).catch(homeError);
  parent.append(node);return node;
}
function renderSupplierPackages(peer){
  const packages=peer.packages,preview=packages.preview,exam=packages.exam;
  put('stock-package-details',preview?[
    'Declared publisher · '+preview.publisher,'Version · '+preview.version,
    'Public contract · '+preview.contract+' / '+preview.contract_version,
    'Manifest SHA-256 · '+preview.package,'Handler SHA-256 · '+preview.handler_sha256,
    'Stock basis SHA-256 · '+preview.basis_sha256,'Archive SHA-256 · '+preview.archive_sha256
  ].join('\n'):'');
  put('stock-package-results',exam?'Exam passed\n'+JSON.stringify(exam.controls,null,2):'');
  const select=$('stock-package-select'),previous=select.value;
  select.replaceChildren(new Option('Built-in mushroom supplier','builtin'));
  for(const record of packages.installed){
    const info=record.implementation;
    select.add(new Option(info.publisher+' · '+info.version+' · '+info.archive_sha256,info.archive_sha256));
  }
  const admitted=packages.installed.some(record=>record.implementation.archive_sha256===preview?.archive_sha256);
  select.value=admitted?preview.archive_sha256:previous||packages.active;
  if(!select.value)select.value=packages.active;
  $('stock-package-exam').disabled=!preview;
  $('stock-package-admit').disabled=!exam?.passed||admitted;
  $('stock-package-activate').disabled=Boolean(peer.role);
  const active=packages.installed.find(record=>record.implementation.archive_sha256===packages.active);
  put('stock-package-active','Active supplier · '+(packages.active==='builtin'?'Built-in mushroom supplier':
    active?active.implementation.publisher+' · '+active.implementation.version+' · '+packages.active:packages.active));
}
function receiveKey(provider){return 'green.supplier.pending.'+state.home.owner+'.'+provider;}
let stockStamp='';
function renderStock(peer,stock){
  if(!peer||!stock)return;
  const stamp=JSON.stringify([peer,stock]);
  if(stamp===stockStamp)return;
  stockStamp=stamp;
  put('stock-status',peer.running?(peer.role==='provider'?'Supplier connected':'Kitchen connected'):
    peer.waiting?'Waiting for the directory roster':'Disconnected');
  renderSupplierPackages(peer);
  const card={card:peer.card,until:peer.until};
  if(peer.implementation)card.implementation=peer.implementation;
  $('stock-card').value=peer.card?JSON.stringify(card):'';
  for(const id of ['supplier','kitchen'])$('stock-'+id).disabled=Boolean(peer.role);
  $('stock-enroll').disabled=!peer.waiting;
  $('stock-stop').disabled=!(peer.running||peer.waiting||peer.role);
  const canRelease=peer.running&&peer.role==='provider'&&peer.policy?.release&&!peer.release_revocation;
  $('stock-revoke_release').disabled=!canRelease;
  $('stock-issue').disabled=!canRelease;
  if(peer.release_revocation&&peer.running)put('stock-status','Supplier connected · document release revoked');
  const unresolved=(peer.receive_journal||[]).filter(r=>r.state==='UNKNOWN');
  const blocked=unresolved.some(r=>r.provider===peer.receive_provider);
  const recent=(peer.receive_journal||[]).find(r=>r.provider===peer.receive_provider);
  const needsPermission=recent?.current&&['pair_other_request','peer_read_not_allowed'].includes(recent.reason);
  $('stock-receive').disabled=blocked||needsPermission||!(peer.running&&peer.role==='station');
  $('stock-receive').textContent=recent&&['REFUSED','NOT_SENT'].includes(recent.state)&&!needsPermission
    ?'Start a new delivery request':'Receive signed delivery';
  $('stock-manage').disabled=stock.managed||!(peer.running&&peer.role==='station');
  $('stock-order').disabled=!stock.managed;
  put('stock-document',peer.issued?'Issued delivery '+peer.issued.delivery_id+' to '+peer.issued.kitchen_root:'');
  const docs=$('stock-deliveries');docs.replaceChildren();
  const meanings={
    pair_other_request:'The supplier allows only the original Home question. Open that conversation. A different request needs separate permission.',
    peer_read_not_allowed:'The supplier has not authorized this read. Ask its owner to authorize a new connection before requesting again.',
    supplier_delivery_not_issued:'The supplier has not issued a delivery yet. Start a new request only after the supplier issues it.',
    peer_directory_unavailable:'The directory was unavailable. Restore the connection before starting a new request.'
  };
  for(const item of peer.receive_journal||[]){
    if(item.state==='UNKNOWN')continue;
    const key=receiveKey(item.provider);
    if(sessionStorage.getItem(key)?.replaceAll('-','').toLowerCase()===item.id)sessionStorage.removeItem(key);
    const pane=element('article');
    pane.dataset.request=item.id;
    pane.setAttribute('role','status');
    const title={NOT_SENT:'Not sent to the supplier',REFUSED:'Supplier declined the request',VERIFIED:'Original response verified'};
    pane.append(element('strong',title[item.state]),element('p',item.state==='VERIFIED'?
      'Verification did not add stock. Acceptance is a separate kitchen decision.':
      meanings[item.reason]||'Check the original decision.'),element('small','Request '+item.id));
    docs.append(pane);
  }
  for(const pending of unresolved){
    const pane=element('article');
    pane.append(element('strong','Delivery response unconfirmed · UNKNOWN'),
      element('p','Request '+pending.id+'. Do not send it again. Checking reads only the saved response.'));
    homeButton(pane,'Check original request',async()=>{
      if(await homeAction('stock_receive_check',pending.id)){
        const key=receiveKey(pending.provider);
        if(sessionStorage.getItem(key)?.replaceAll('-','').toLowerCase()===pending.id)sessionStorage.removeItem(key);
      }else{
        put('stock-status','No verified original available. The request remains blocked. No new request was sent.');
      }
    });
    docs.append(pane);
  }
  for(const d of peer.received){
    const row=element('article');row.dataset.delivery=d.delivery_id;
    row.append(element('strong',d.quantity+' '+d.unit+' · '+d.ingredient),
      element('p','From '+d.supplier_root+' to '+d.kitchen_root),
      element('p','Delivery '+d.delivery_id+' · SHA-256 '+d.document_sha256));
    const original=element('pre');original.hidden=true;
    homeButton(row,'Open signed original',async()=>{
      const envelope=await api('home',{action:'stock_document',value:d.delivery_id});
      original.textContent=JSON.stringify(envelope,null,2);original.hidden=false;
    });
    row.append(original);
    const accept=homeButton(row,'Accept delivery',()=>homeAction('stock_accept',d.delivery_id));
    accept.disabled=!stock.managed||!peer.running||peer.role!=='station'||blocked||
      peer.card?.root!==d.kitchen_root||unresolved.some(r=>r.delivery===d.delivery_id);
    docs.append(row);
  }
  put('stock-balance','Mushroom portions · received '+stock.received+' · available '+stock.available+' · reserved '+stock.reserved);
  put('stock-recipe','Recipe · '+stock.recipe.per_item+' mushroom portions per mushroom pizza');
  const history=$('stock-history');history.replaceChildren();
  for(const receipt of [...stock.deliveries,...stock.orders]){
    const v=receipt.body;
    const line=element('details');
    line.append(element('summary',[v.state,v.event_id,v.reason].filter(Boolean).join(' · ')),
      element('pre',JSON.stringify(receipt,null,2)));
    history.append(line);
  }
}
const deliveryChecks=new Map();
const unconfirmedDeliveries=new Set();
function renderHomeDelivery(entry,view,job){
  if(job.state==='READING_SUPPLIER_DOCUMENT'){
    entry.append(element('p','Finding the supplier and requesting a signed document…'));
    return;
  }
  if(job.state==='SUPPLIER_DOCUMENT_UNAVAILABLE'){
    if(job.reason==='public_peer_pair_status_only'){
      entry.append(element('p','Supplier found · status verified. Only discovery and status are authorized. No delivery or stock change.'));
      const check=homeButton(entry,'Read authorized document',async()=>{
        if(writing)return;
        check.disabled=writing=true;
        try{await api('home',{action:'supplier_home_resume',value:job.turn});state=await api('state');}
        catch(e){entry.append(element('p',e.message));}
        finally{check.disabled=writing=false;homeStamp='';render();}
      });
      return;
    }
    const reasons={supplier_receive_unknown_no_retry:'A previous request is unconfirmed. In Kitchen stock and supplier deliveries, choose Check original request. Do not resend.',
      public_peer_pair_other_request:'The supplier allows only the original question. Open its Home conversation.',
      public_peer_peer_directory_unavailable:'The supplier directory is unavailable.',public_peer_peer_supplier_unavailable:'The supplier is unavailable.',
      supplier_peer_not_ready:'Connect the kitchen to its trusted supplier directory.',public_peer_peer_policy_expired:'The supplier permission has expired.',
      public_peer_peer_stopped:'The supplier disconnected.',public_peer_peer_read_not_allowed:'The supplier is reachable. Its owner revoked document release or did not grant it.',supplier_home_lookup_permission_required:'Owner permission for this request has ended.',
      public_peer_supplier_delivery_not_issued:'The supplier has no issued delivery for this kitchen.'};
    entry.append(element('p',(reasons[job.reason]||'The request did not return a verified document.')+
      ' Earlier verified deliveries remain in their original conversations.'));
    return;
  }
  const d=job.delivery;
  const receipt=view.stock?.deliveries.find(row=>row.body.event_id===d.delivery_id);
  const status=element('p',receipt&&!unconfirmedDeliveries.has(job.turn)?'Accepted · '+receipt.body.available+' portions available · receipt '+receipt.receipt_sha256:
    (deliveryChecks.get(job.turn)||'Signed document verified. Stock is unchanged.'));
  status.setAttribute('role','status');
  entry.append(status,element('p','Supplier '+(job.publisher||d.supplier_root)
    +' · '+d.quantity+' portions of '+d.ingredient+' · recipient '+d.kitchen_root));
  const details=element('details');
  details.append(element('summary','Signed document and request'),element('p','Request '+job.request+' · delivery '+d.delivery_id));
  const body=element('pre','');details.append(body);entry.append(details);
  details.ontoggle=async()=>{
    if(!details.open||body.textContent)return;
    try{body.textContent=JSON.stringify(await api('home',{action:'supplier_home_document',value:job.turn}),null,2);}
    catch(e){body.textContent=e.message;}
  };
  async function act(action){
    if(writing)return;
    writing=true;
    try{
      const result=await api('home',{action,value:job.turn});
      const text=result.receipt?'Original receipt '+result.receipt.receipt_sha256:'No receipt recorded for this delivery.';
      if(action==='supplier_home_receipt')unconfirmedDeliveries.delete(job.turn);
      if(action==='supplier_home_receipt'&&!result.receipt)deliveryChecks.delete(job.turn);
      else deliveryChecks.set(job.turn,text);
      status.textContent=text;
      state=await api('state');
    }catch(e){
      const text=action==='supplier_home_accept'?'Acceptance is unconfirmed. Check the original receipt before trying again.':e.message;
      if(action==='supplier_home_accept')unconfirmedDeliveries.add(job.turn);
      deliveryChecks.set(job.turn,text);status.textContent=text;
    }finally{writing=false;homeStamp='';render();}
  }
  if(unconfirmedDeliveries.has(job.turn)){
    homeButton(entry,'Check original receipt',async()=>{await act('supplier_home_receipt');});
  }else if(!receipt){
    const accept=homeButton(entry,'Accept on my kitchen',()=>act('supplier_home_accept'));
    accept.disabled=!view.stock?.managed;
    if(accept.disabled)entry.append(element('p','Authorize kitchen stock management to accept this delivery.'));
  }else{
    const observed=element('details');observed.append(element('summary','Original kitchen receipt'),
      element('pre',JSON.stringify({receipt:receipt.receipt,trace:view.stock.traces[receipt.body.sequence-1]},null,2)));
    entry.append(observed);
  }
}
let domainStamp='';
let domainBusy=false;
const domainError={
  public_directory_identity:'Address and identity do not match.',
  public_directory_check_first:'Outcome uncertain. Check the exact listing first.',
  public_directory_scope:'Permission ended. Verify this directory again.',
  public_terms_contract:'Enter a unit and a price in whole cents.',
  public_directory_verify_target:'Check visibility in the destination before withdrawal.',
  public_directory_key_changed:'This directory key changed. Access remains closed.',
  public_domain_reserve_right:'This visitor may read the offer. The owner has not granted this visitor reservation permission.',
  public_domain_exact_admission_required:'Examine and admit this exact package and data before starting the service.',
  public_domain_withdrawal_pending:'Confirm withdrawal of the prior listing before starting a new one.',
  public_domain_exam_required:'Examine this exact package before admitting it.',
  public_domain_original_required:'Check the outcome of the pending reservation before starting another.',
  public_domain_offer_stale:'The stock has changed. Read a fresh offer.',
  public_directory_setup_required:'Start or import a directory and confirm trust first.',
  public_visitor_card:'Open a fresh visitor card for this directory.',
  public_domain_reserve_right:'Reading is allowed. The service owner has not granted this visitor reservation access.',
  ORIGINAL_RECEIPT_REQUIRED:'The outcome is uncertain. Check the original reservation by its existing ID.',
  INSUFFICIENT_STOCK:'There is no stock available for this reservation.',
};
const domainFeedback=text=>put('domain-feedback',text);
async function domainCommand(action,value){
  if(domainBusy)return;
  domainBusy=true;
  try{
    const result=await api('home',{action:'domain_'+action,value});
    domainFeedback(domainError[result.reason]||(result.reason||''));
    state=await api('state');
    render();
    return result;
  }catch(error){
    domainFeedback(domainError[error.message]||error.message);
  }finally{domainBusy=false;}
}
function domainButton(parent,text,action,value){
  homeButton(parent,text,()=>domainCommand(action,typeof value==='function'?value():value));
}
function exactEvidence(elementContainer,title,value){
  const details=element('details');
  details.append(element('summary',title),element('pre',JSON.stringify(value,null,2)));
  elementContainer.append(details);
}
const dsView=()=>state.home.domains.discovery;
const dsAction=(action,value)=>domainCommand('discovery_'+action,value);
const dsSay=text=>put('ds-notice',text);
const dsMoney=n=>(n/100).toFixed(2)+' GAME EUR';
const dsSource=card=>'Directory · port '+card.port+' · '+codeFor(card.signer);
const dsUntil=t=>new Date(t*1000).toLocaleTimeString();
const dsLine=(parent,text)=>parent.append(element('p',text));
const dsRule=v=>v.quantity+' × '+v.product+' · '+v.unit+' · local pickup · ceiling '+dsMoney(v.ceiling_minor)+
  ' · requires '+v.attribute+' · issuer '+codeFor(v.issuer);
function dsFile(input,ready){
  input.onchange=async()=>{
    ready(null);
    const f=input.files[0];
    if(!f)return;
    try{
      if(f.size>16384)throw Error();
      const data=JSON.parse(await f.text());
      if(input.files[0]===f)await ready(data,f);
    }catch{dsSay('Check the format and identity of this public file.');}
  };
}
let dsCard=null,dsPolicy=null,dsContact=null;
dsFile($('ds-rule'),v=>{
  dsPolicy=v;show('ds-apply',false);
  put('ds-rule-info',v?'Review · '+dsRule(v):'Open the reading rule supplied by your organization.');
  show('ds-apply',!!v);
});
$('ds-apply').onclick=async()=>{if(dsPolicy&&await dsAction('policy',dsPolicy))show('ds-apply',false);};
$('ds-export').onclick=()=>{if(dsView().hosting)savePublic('Directory-identity.green',dsView().hosting);};
dsFile($('ds-card'),async(v,f)=>{
  dsCard=null;show('ds-decide',false);put('ds-key','');
  if(!v)return;
  const data=await dsAction('inspect',v);
  if(!data||$('ds-card').files[0]!==f)return;
  dsCard=v;
  if(!$('ds-address').value)$('ds-address').value=data.address;
  put('ds-key','Check this host · '+dsSource(v));show('ds-decide',true);
});
dsFile($('ds-contact'),async(v,f)=>{
  dsContact=null;show('ds-direct',false);put('ds-who','');
  if(!v)return;
  const info=await dsAction('contact',v);
  if(!info||$('ds-contact').files[0]!==f)return;
  dsContact=v;put('ds-who',info.owner+' · compare contact code '+codeFor(info.key)+'. No directory will be queried.');
  show('ds-direct',true);
});
for(const [id,action] of [['ds-trust','SEARCH'],['ds-publish','PLACE']]){
  $(id).onclick=async()=>{
    if(!dsCard)return;
    const result=await dsAction('trust',{address:$('ds-address').value.trim(),card:dsCard,action});
    if(result){show('ds-decide',false);dsSay('Verified this directory · '+dsSource(result.card));}
    else dsSay('Directory identity not confirmed. Check address, key and running host. Existing sources are unchanged.');
  };
}
function dsChoice(){
  const selected=dsView().events.find(x=>x.kind==='POLICY');
  if(!selected||!$('ds-words').value.trim()){dsSay('Choose a reading rule and enter search words.');return;}
  return {policy:selected.id,words:$('ds-words').value.trim()};
}
$('ds-only').onclick=()=>{
  const choice=dsChoice();
  if(choice)dsAction('address',{address:$('ds-address').value.trim(),choice});
};
$('ds-direct').onclick=()=>{
  const choice=dsChoice();if(choice&&dsContact)dsAction('read',{contact:dsContact,choice});
};
// A fresh result is created by a gesture in this page only. Polling and
// restoration populate the historical index without initiating a request.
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
      const [name,words,item,label,total,count]=itemFields.map(el=>el.value.trim());
      if(!name||!words||!item||!label||!/^\d+$/.test(total)||!$('rc-quantity').checkValidity()){
        put('rc-summary','Complete every field. Use whole numbers for stock and units per offer.');return;
      }
      const details={name,words,item,label,total:Number(total)};
      if(Number(count)!==1)details.quantity=Number(count);
      const result=await domainCommand(action,details);
      if(!result?.id){put('rc-summary','Check the item code, search words and quantity.');return;}
      itemKey=result.id;
      put('rc-summary',[name,label,item,total+' in stock',count+' per offer',result.implementation.terms.join(' · '),itemKey.slice(0,12)].join(' — '));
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

const firstPanel=$('first-discovery');
const firstWords=()=>$('first-words').value.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
const firstReset=()=>{
  for(const id of ['first-result','first-detail','ds-detail'])$(id).replaceChildren();
  put('first-status','');
};
const firstQuantity=$('first-quantity');
$('first-words').oninput=firstQuantity.oninput=()=>{
  firstReset();
  const words=firstWords();
  const ok=words.length>0&&words.length<=8&&words.every(t=>new TextEncoder().encode(t).length<=64);
  $('first-search').disabled=!ok||!firstQuantity.checkValidity();
  put('first-preview',!firstQuantity.checkValidity()?'Choose a whole quantity from 1 to 1440.':
    ok?'Words to send · '+words.join(' · ')+(firstQuantity.value?' · Quantity '+firstQuantity.valueAsNumber:''):'Enter one to eight short words.');
};
$('first-local').onclick=()=>{firstReset();firstPanel.open=false;$('home-message').focus();};
$('first-other').onclick=()=>{localPanel();$('discovery').open=true;$('discovery').scrollIntoView();};
$('first-package').onclick=()=>{
  localPanel();
  const box=$('domain-package-file').closest('details');
  box.open=true;box.scrollIntoView({block:'center'});
};
const firstFault={
  DIRECTORY_UNAVAILABLE:'The directory is unavailable. No results were confirmed.',
  DIRECTORY_IDENTITY_UNCONFIRMED:'Green could not confirm the directory identity. Check for an updated release.',
  PERMISSION_ENDED:'Search permission ended. Search again to check the directory.',
  SERVICE_UNAVAILABLE:'The listing was confirmed but the service is unavailable. No new answer.',
  SERVICE_UNVERIFIED:'The service response could not be verified. No new answer.'
};
async function firstRequest(action,value){
  if(domainBusy)return;
  firstReset();
  put('first-status','Checking the directory…');
  $('first-words').disabled=firstQuantity.disabled=true;
  $('first-local').disabled=true;
  let row;
  try{row=await dsAction(action,value);}
  finally{$('first-words').disabled=firstQuantity.disabled=false;$('first-local').disabled=false;}
  const box=$('first-result');
  let msg=firstFault[row?.status]||'No verified result. Check the directory and try again.';
  if(row?.kind==='SEARCH'){
    const ads=row.proof.reply.value.result.advertisements;
    msg=ads.length?'Signed directory reply · choose a service.':'Signed directory reply · no matches for this search.';
    for(const [i,ad] of ads.entries()){
      const line=element('article');dsLine(line,ad.value.owner+' · '+ad.value.terms.join(', '));
      if(ad.value.descriptor.reserve===null)
        homeButton(line,'Read signed offer',()=>firstRequest('read',{search:row.id,listing:row.matches[i]}));
      else dsLine(line,'This service uses another reading contract.');
      box.append(line);
    }
    if(ads.length)dsLine(box,'Reading checks the listing again and sends the chosen service your public visitor identity and a signed request for '+
      (row.quantity>1?row.quantity+' units.':'one unit.'));
    exactEvidence(box,'Directory and search proof',row);
  }else if(row?.kind==='READ'){
    msg='Signed reply received at '+dsUntil(row.checked)+'. Stock may change. No order placed.';
    dsShow(box,row,dsView().events.find(e=>e.id===row.opened));
  }else if(row?.kind==='STALE')msg='Listing withdrawn or changed. Search again.';
  else if(row?.kind==='DECLINED')msg='The selected service declined to answer.';
  put('first-status',msg);
}
$('first-search').onclick=()=>{
  if(!firstQuantity.reportValidity())return;
  const request={words:firstWords()};
  if(firstQuantity.value)request.quantity=firstQuantity.valueAsNumber;
  return firstRequest('browse',request);
};
let millRule=null, millSearch=null, millReads=new Map();
function clearMillSearch(){
  millSearch=null;
  millReads.clear();
  $('mill-proof').value='';
  $('mill-list').replaceChildren();
  $('mill-result').replaceChildren();
  $('mill-compare').disabled=true;
  put('mill-status','');
}
function editMillRule(){
  clearMillSearch();
  millRule=null;
  $('mill-find').disabled=true;
  put('mill-rule','Save the rule before searching.');
}
$('mill-attribute').oninput=$('mill-issuer').oninput=$('mill-limit').oninput=$('mill-time').oninput=editMillRule;
$('mill-save').onclick=async()=>{
  if(domainBusy)return;
  editMillRule();
  const limit=$('mill-limit').value, seconds=$('mill-time').value;
  if(!/^[0-9]+$/.test(limit)||+limit<1||+limit>100000||!/^[0-9]+$/.test(seconds)||+seconds>3600){
    put('mill-rule','Enter 1 to 100000 cents and 0 to 3600 seconds, in whole numbers.');return;
  }
  const input={ceiling_minor:+limit,min_seconds:+seconds};
  const attribute=$('mill-attribute').value.trim(), issuer=$('mill-issuer').value.trim();
  if(attribute||issuer){
    if(!attribute||!/^[0-9a-f]{64}$/.test(issuer)){
      put('mill-rule','Enter a supplier class and its trusted issuer key.');return;
    }
    input.supplier={attribute,issuer};
  }
  const rule=await dsAction('kitchen',input);
  if(attribute!==$('mill-attribute').value.trim()||issuer!==$('mill-issuer').value.trim())return;
  $('mill-proof-label').hidden=!input.supplier;
  if(rule?.kind!=='KITCHEN'||limit!==$('mill-limit').value||seconds!==$('mill-time').value)return;
  millRule=rule.id;
  put('mill-rule','Saved · up to '+dsMoney(+limit)+' · at least '+seconds+' seconds remaining.'+
    (attribute?' Required class: '+attribute+' · issuer '+codeFor(issuer):' Prices only.'));
  $('mill-find').disabled=false;
};
$('mill-find').onclick=async()=>{
  if(domainBusy||!millRule)return;
  clearMillSearch();
  const row=await dsAction('browse',{words:['flour']});
  if(!millRule||row?.kind!=='SEARCH'||row.kitchen!==millRule){
    put('mill-status',firstFault[row?.status]||'Search unavailable or rule changed. Save the rule and search again.');return;
  }
  millSearch=row.id;
  const box=$('mill-list');
  for(const [i,ad] of row.proof.reply.value.result.advertisements.entries()){
    const line=element('article');
    box.append(line);
    dsLine(line,ad.value.owner+' · revision '+ad.value.revision+' · '+codeFor(ad.value.endpoint.signer));
    if(ad.value.descriptor.reserve!==null){dsLine(line,'Different reading contract.');continue;}
    const btn=homeButton(line,'Read signed offer',async()=>{
      if(domainBusy||row.id!==millSearch||btn.disabled)return;
      $('mill-result').replaceChildren();
      const result=await dsAction('read',{search:row.id,listing:row.matches[i]});
      if(row.id!==millSearch)return;
      if(result?.kind!=='READ'){
        put('mill-status',firstFault[result?.status]||'No verified answer. If the listing changed, search again.');return;
      }
      btn.disabled=true;
      millReads.set(row.matches[i],result.id);
      const doc=result.proof.reply.value.result.document.value;
      dsLine(line,doc.product+' · '+doc.terms.unit+' · '+dsMoney(doc.terms.price_minor)+
        (doc.terms.basis==='ALL_IN_AT_PICKUP'?' in full at pickup':' · full price unconfirmed'));
      if(!$('mill-proof-label').hidden)exactEvidence(line,'Issuer request references',{
        rule:millRule,search:millSearch,read:result.id,document:result.verdict.document,
        signedOffer:result.proof.reply.value.result.offer});
      $('mill-compare').disabled=millReads.size<2;
      put('mill-status',millReads.size+' read out of '+row.matches.length+' listings.');
    });
  }
  put('mill-status',row.matches.length+' listings received. Read at least two different offers.');
};
$('mill-compare').onclick=async()=>{
  if(domainBusy||millReads.size<2)return;
  const search=millSearch, box=$('mill-result');
  box.replaceChildren();
  const request={search,rule:millRule,reads:[...millReads.values()]};
  if(!$('mill-proof-label').hidden){
    try{request.statements=JSON.parse($('mill-proof').value.trim()||'{}');}
    catch{put('mill-status','Check the JSON for the signed issuer statements.');return;}
  }
  const result=await dsAction('compare',request);
  if(search!==millSearch)return;
  if(result?.kind!=='COMPARISON'){
    put('mill-status','Cannot verify this set of offers. Search and read again.');return;
  }
  showMillResult(box,result,'mill-status');
};
function showMillResult(box,result,status){
  const why={SUPPLIER_ATTRIBUTE_MISMATCH:'supplier class differs',SUPPLIER_UNCONFIRMED:'supplier class unconfirmed',
    SUPPLIER_TOO_LITTLE_TIME:'supplier statement expires too soon',PRODUCT_MISMATCH:'wrong product',UNIT_MISMATCH:'wrong unit',QUANTITY_MISMATCH:'wrong quantity',
    CURRENCY_MISMATCH:'different currency',DELIVERY_MISMATCH:'different delivery',ABOVE_LIMIT:'over budget',
    ALL_IN_NOT_CONFIRMED:'full pickup price unconfirmed',PRICE_UNAVAILABLE:'price missing',
    INSUFFICIENT_STOCK:'not enough stock',OUTSIDE_VALIDITY:'outside validity window',
    TOO_LITTLE_TIME:'too little time left',NO_LONGER_LISTED:'absent from the last directory check'};
  const verdict={TIE:'lowest prices tied',LOWEST_COST:'one lowest price',NO_ELIGIBLE:'none met the rule'};
  const message='Among the offers received · '+verdict[result.status]+' at '+dsUntil(result.checked_ns/1e9)+'.';
  if(status)put(status,message);else dsLine(box,'Historical only · '+message);
  if(result.required)dsLine(box,'Required class: '+result.required.attribute+' · issuer '+codeFor(result.required.issuer));
  for(const r of result.candidates){
    const label=r.reasons.length?r.reasons.map(k=>why[k]||k).join(', '):
      (result.lowest.includes(r.seller)?'lowest price':'higher price');
    dsLine(box,r.owner+' · '+codeFor(r.seller)+' · '+dsMoney(r.price_minor)+' · '+label+
      (r.supplier?' · verified class: '+r.supplier.attribute:''));
  }
  dsLine(box,'Public information only. Stock and prices can change. No supplier approval or purchase authority.');
  exactEvidence(box,'Signed document references and comparison',result);
}
function savedMillResults(view){
  const list=$('mill-past');
  const entries=view.discovery.events.filter(x=>x.kind==='COMPARISON');
  const stamp=JSON.stringify(entries.map(x=>x.id));
  if(list.dataset.stamp===stamp)return;
  list.dataset.stamp=stamp;
  list.replaceChildren();
  for(const row of entries){
    homeButton(list,'Recheck saved comparison · '+new Date(row.at_ns/1e6).toLocaleString()+' · '+codeFor(row.id),async()=>{
      if(domainBusy)return;
      const box=$('mill-saved');
      box.replaceChildren();
      const result=await dsAction('comparison',row.id);
      if(result?.kind==='COMPARISON'&&result.id===row.id)showMillResult(box,result);
      else dsLine(box,'Cannot verify this saved comparison.');
    });
  }
}

const firstStatus={
  CONNECTED:'Connected', DISCONNECTED:'Disconnected. Your listing may still appear in search.',
  UNCONFIRMED:'Confirmation missing. Check the original listing before continuing.',
  STOP_PENDING:'Stopped here. The directory has not confirmed removal.',
  EXPIRED:'Listing expired. Close the old listing before starting a new one.'
};
function firstEligible(pkg,view){
  const info=pkg.implementation;
  const q=info.descriptor?.query;
  return !$('first-owner').hidden && pkg.admitted && info.runtime==='bounded_relation.v01' && q &&
    (q.default===1||(q.default===q.minimum&&q.default===q.maximum)) && !view.services.some(s=>s.domain===info.domain) &&
    !(view.recovery||[]).some(s=>s.domain===info.domain);
}
const firstChoice=$('first-choice'), firstUnit=$('first-unit'), firstPrice=$('first-price');
function firstOpen(id){
  firstPanel.open=true;
  $('first-owner').open=true;
  if(id&&Array.from(firstChoice.options).some(o=>o.value===id)){
    firstChoice.value=id;
    firstSelect();
    firstUnit.focus();
  }else $('first-list').focus();
}
function firstCents(){
  const n=Number(firstPrice.value);
  return /^[0-9]+$/.test(firstPrice.value)&&Number.isInteger(n)&&n>=1&&n<=100000?n:null;
}
firstPrice.oninput=()=>{
  const n=firstCents(),qty=Number(firstChoice.selectedOptions[0]?.dataset.quantity);
  put('first-amount',n?dsMoney(n)+(qty>1?' total for '+qty+' units':' per unit')+' · Local pickup':'Enter 1 to 100000 whole cents. Local pickup only.');
};
function firstSelect(){
  const id=firstChoice.value;
  if(firstChoice.dataset.selected!==id){
    firstUnit.value=firstPrice.value='';
    $('mill-all-in').checked=false;
    firstChoice.dataset.selected=id;
    put('first-placement','');
  }
  firstPrice.oninput();
  put('first-terms-info',firstChoice.selectedOptions[0]?.dataset.terms||'');
}
firstChoice.onchange=firstSelect;
function firstOptions(view){
  const last=firstChoice.value;
  firstChoice.replaceChildren();
  for(const pkg of view.previews.filter(x=>firstEligible(x,view))){
    const info=pkg.implementation;
    const option=element('option',info.name+' · '+info.version+' · '+pkg.id.slice(0,12));
    option.value=pkg.id;
    option.dataset.quantity=info.descriptor.query.default;
    option.dataset.terms='Search words · '+info.terms.join(', ')+' · Units per offer · '+option.dataset.quantity;
    firstChoice.append(option);
    if(pkg.id===last)firstChoice.value=last;
  }
  show('first-terms',firstChoice.options.length>0);
  firstSelect();
}
$('first-publish').onclick=async()=>{
  if(domainBusy||$('first-publish').disabled)return;
  const id=firstChoice.value;
  if(!id||id!==firstChoice.dataset.selected||!state.home.domains.previews.some(x=>x.id===id&&firstEligible(x,state.home.domains))){
    put('first-placement','Choose a currently admitted service first.');return;
  }
  const unit=firstUnit.value.trim().normalize('NFC');
  if(!unit||/[\p{Z}\p{C}]/u.test(unit.replaceAll(' ',''))||new TextEncoder().encode(unit).length>32){
    put('first-placement','Enter a short, printable unit including its size (up to 32 UTF-8 bytes).');
    firstUnit.focus();return;
  }
  const price_minor=firstCents();
  if(!price_minor){
    put('first-placement','Enter a whole number of cents from 1 to 100000.');
    firstPrice.focus();return;
  }
  const inputs=[firstChoice,firstUnit,firstPrice,$('mill-all-in'),$('first-publish')];
  for(const input of inputs)input.disabled=true;
  try{
    put('first-placement','Checking the directory…');
    const quantity=Number(firstChoice.selectedOptions[0].dataset.quantity);
    const terms={unit,price_minor,currency:'GAME_EUR',delivery:'local_pickup',quantity};
    if($('mill-all-in').checked)terms.basis='ALL_IN_AT_PICKUP';
    const result=await dsAction('list_here',{id,terms});
    put('first-placement',firstFault[result?.status]||(result?.placement?.state==='PUBLISHED'?
      'Signed listing confirmed.':$('domain-feedback').textContent||'Listing unconfirmed. Check the original listing before continuing.'));
  }finally{
    for(const input of inputs)input.disabled=false;
  }
};
function firstRender(view){
  savedMillResults(view);
  const history=$('first-history'),list=$('first-list');
  history.replaceChildren();list.replaceChildren();
  for(const row of view.discovery.events.filter(e=>e.kind==='READ')){
    const start=view.discovery.events.find(e=>e.id===row.opened);
    if(start?.reading!=='PUBLIC_ONLY')continue;
    homeButton(history,'Open saved answer · '+start.listing.value.owner+' · '+new Date(row.checked*1000).toLocaleString(),async()=>{
      if(domainBusy)return;
      firstReset();
      const saved=await dsAction('history',row.id);
      if(saved)dsShow($('first-detail'),saved.read,saved.opened,true);
      else put('first-status','Could not verify this saved reply.');
    });
  }
  if(!history.children.length)dsLine(history,'No saved public answers in recent history.');
  firstOptions(view);
  for(const item of view.recovery||[]){
    dsLine(list,item.name+' · '+firstStatus[item.status]);
    if(['UNCONFIRMED','DISCONNECTED'].includes(item.status)){
      homeButton(list,'Check original listing and reconnect',async()=>{
        if(domainBusy)return;
        const v=await dsAction('reconnect',{domain:item.domain,revision:item.revision,listing:item.listing});
        put('first-placement',v?.state==='CONNECTED'?'Original listing connected.':'Not connected. No new listing was requested.');
      });
    }
    if(item.status==='STOP_PENDING'||!view.services.some(x=>x.domain===item.domain)){
      homeButton(list,item.status==='STOP_PENDING'?'Check removal':'Withdraw listing',async()=>{
        if(domainBusy)return;
        const v=await domainCommand('stop',item.domain);
        put('first-placement',v&&v.state!=='STOP_PENDING'?'Removal confirmed.':'Removal pending. Your service is stopped.');
      });
    }
  }
  for(const service of view.services.filter(s=>s.document)){
    dsLine(list,service.name+' · '+service.routes.map(r=>r.state).join(' · ')+' · valid until '+dsUntil(service.until));
    homeButton(list,'Withdraw and stop service',async()=>{
      if(domainBusy)return;
      put('first-placement','Checking withdrawal…');
      const result=await domainCommand('stop',service.domain);
      put('first-placement',result&&result.state!=='STOP_PENDING'?'Withdrawal confirmed. Service stopped.':'Withdrawal unconfirmed. Check Local services & receipts.');
    });
  }
}

function dsShow(parent,row,start,historical=false){
  const v=row.verdict,s=row.proof.reply.value.result.document.value;
  const source=start.route==='CONTACT'?'Direct contact':dsSource(start.directory);
  const item=element('article');item.dataset.read=row.id;
  const amount=dsMoney(s.terms.price_minor)+(s.terms.quantity>1?' total for '+s.terms.quantity+' × ':' / ')+s.terms.unit;
  item.append(element('strong',s.owner+' · '+s.product+' · '+amount));
  dsLine(item,source+' · signed terms '+v.document.slice(0,14)+' · available '+s.available+' · until '+dsUntil(s.until));
  if(s.terms.quantity>1&&s.available<s.terms.quantity)dsLine(item,'The signed stock was insufficient for this lot.');
  if(historical)dsLine(item,'Saved answer · historical evidence only. Current availability is unknown.');
  if(start.reading==='PUBLIC_ONLY'){
    dsLine(item,'Signature verified · information only. Supplier eligibility was not assessed.');
  }else{
  dsLine(item,'Signature verified · '+(v.admitted?'Supplier eligible':'Supplier not admitted')+' · '+
    (v.applicable===null?'Fit not evaluated':v.applicable?'Fits the reading rule':'Outside the rule')+' · no action authorized');
  dsLine(item,dsRule(start.policy));
  }
  exactEvidence(item,'Signed terms, request and response',{start,row});
  parent.append(item);
}
function dsRender(view){
  const {events,hosting,active}=view.discovery;
  const source=$('ds-sources'),box=$('ds-result'),history=$('ds-history');
  const rule=events.find(e=>e.kind==='POLICY');
  put('ds-selected',rule?'Current rule · '+dsRule(rule.policy):'No policy selected.');
  show('ds-export',!!hosting);put('ds-host',hosting?'Hosting · '+dsSource(hosting):'');
  source.replaceChildren();box.replaceChildren();history.replaceChildren();
  const live=new Set(active.map(e=>e.id));
  for(const d of events.filter(e=>e.kind==='SOURCE')){
    const entry=element('article');entry.dataset.directory=d.card.signer;
    dsLine(entry,dsSource(d.card)+' · '+d.action+' · '+(live.has(d.id)?'until '+dsUntil(d.until):'closed · confirm again to use'));
    if(live.has(d.id)){
      if(d.action==='SEARCH')homeButton(entry,'Search here',()=>{
        const choice=dsChoice();if(choice)dsAction('find',{scope:d.id,choice});
      });
      homeButton(entry,'End this permission',()=>dsAction('close',d.id));
    }
    source.append(entry);
  }
  dsSay('');
  const latest=events[0];
  if(latest?.kind==='IDENTITY_REQUIRED')dsSay('Address recorded · '+latest.address+'. No verified identity. No connection or search attempted. Ask the host for a directory identity and compare its code.');
  if(latest?.kind==='UNVERIFIED')dsSay('No verified directory reply. Availability and matches are unknown.');
  if(latest?.kind==='UNVERIFIED_READ')dsSay('No verified supplier response. Check current permission and supplier availability.');
  if(latest?.kind==='STALE')dsSay('Listing no longer present in the selected directory. Read stopped.');
  if(latest?.kind==='DECLINED')dsSay('Supplier refused this request · '+latest.reason);
  if(latest?.kind==='SEARCH'){
    const ads=latest.proof.reply.value.result.advertisements;
    dsLine(box,'Recorded reply · '+dsSource(latest.directory)+' · '+latest.words.join(' '));
    if(!ads.length)dsLine(box,'No match in the signed reply for these words.');
    for(const [i,ad] of ads.entries()){
      const row=element('article');
      dsLine(row,ad.value.owner+' · signed listing · revision '+ad.value.revision);
      if(live.has(latest.scope)&&ad.value.descriptor.reserve===null)
        homeButton(row,'Request signed terms',()=>dsAction('read',{search:latest.id,listing:latest.matches[i]}));
      box.append(row);
    }
    exactEvidence(box,'Directory request and proof',latest);
  }
  for(const row of events){
    if(row.kind==='READ'){
      const start=events.find(e=>e.id===row.opened);
      if(!start)continue;
      if(row===latest)dsShow(box,row,start,true);
      homeButton(history,(start.route==='CONTACT'?'Direct':dsSource(start.directory))+' · '+row.verdict.document.slice(0,14)+' · Open saved read',async()=>{
        const saved=await dsAction('history',row.id);
        const detail=$('ds-detail');detail.replaceChildren();
        if(saved){dsShow(detail,saved.read,saved.opened,true);detail.scrollIntoView({block:'center'});}
        else dsSay('Saved proof could not be verified.');
      });
    }
    if(row.kind==='SEARCH')exactEvidence(history,dsSource(row.directory)+' · '+row.matches.length+' recorded matches',row);
  }
  const start=$('ds-start'),places=$('ds-places');start.replaceChildren();places.replaceChildren();
  for(const pkg of view.previews.filter(x=>x.admitted&&x.implementation.runtime==='bounded_relation.v01'&&
            !view.services.some(s=>s.domain===x.implementation.domain))){
    homeButton(start,'Start priced offer · '+pkg.implementation.name,()=>domainCommand('offer_enable',{id:pkg.id,
      terms:{unit:$('ds-unit').value.trim(),price_minor:Number($('ds-price').value),currency:'GAME_EUR',delivery:'local_pickup',quantity:1}}));
  }
  for(const service of view.services.filter(s=>s.document)){
    const panel=element('article');panel.dataset.listing=service.document.value.listing;
    dsLine(panel,service.name+' · '+dsMoney(service.document.value.terms.price_minor)+' · '+(service.credential?'Supplier attribute attached':'No supplier attribute'));
    homeButton(panel,'Save contact',()=>savePublic('Service-contact.green',service.listing));
    const file=element('input');file.type='file';
    const label=element('label','Attach supplier attribute');label.append(file);panel.append(label);
    const base={domain:service.domain,listing:service.document.value.listing};
    dsFile(file,doc=>doc&&dsAction('credential',{...base,credential:doc}));
    const routes=service.routes.slice();
    for(const entry of active.filter(x=>x.action==='PLACE')){
      if(!routes.some(r=>r.card.signer===entry.card.signer))routes.push({card:entry.card,state:'NOT LISTED'});
    }
    for(const r of routes){
      const target=r.card.signer,primary=target===state.home.directory;
      const scope=primary?null:active.find(x=>x.action==='PLACE'&&x.card.signer===target)?.id;
      const row=element('section');row.dataset.place=target;
      dsLine(row,dsSource(r.card)+' · '+(r.state==='UNKNOWN'?'UNKNOWN · check before continuing':r.state));
      const button=(text,operation)=>homeButton(row,text,()=>dsAction('place',{...base,target,scope,operation}));
      if(primary||scope){
        if(!primary&&['NOT LISTED','ABSENT'].includes(r.state))button('Publish here','PUBLISH');
        else{
          button('Check placement','CHECK');
          if(!['UNKNOWN','REMOVED'].includes(r.state)&&routes.some(x=>x!==r&&x.state==='VISIBLE'))button('Withdraw here','WITHDRAW');
        }
      }
      panel.append(row);
    }
    exactEvidence(panel,'Public terms and placement details',service);
    places.append(panel);
  }
}
// Public exports stay canonical text. Parsing a nanosecond proof into JS numbers would lose bytes.
const bagData=new Map();
let bagOpen=null,bagRequest=null,bagBusy=false,bagStamp='';
function bagStatus(text){
  put('bag-status',text);put('bag-prep-status',text);
}
function bagDownload(name,raw){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}));a.download=name+'.green';
  a.click();URL.revokeObjectURL(a.href);
}
const bagErrors={
  public_pickup_conflict:'This transfer already has a different decision. Open the original receipt.',
  public_pickup_authority_required:'No current cook permission. Check authority before inspecting.',
  public_pickup_expired:'This document has expired. No new decision is available.',
  public_pickup_reason:'Enter a reason before confirming refusal.',
  public_pickup_untrusted:'Purchasing identity or policy mismatch. Nothing registered.',
  public_pickup_recipient:'This handoff belongs to a different receiver.',
  public_pickup_text:'Enter a short observation or reason on one line.',
  public_pickup_lot:'Enter the lot as printed, using 2–32 uppercase letters, numbers, hyphens or underscores.'
};
async function bagCall(op,value){
  if(bagBusy)return;
  bagBusy=true;bagStatus('Checking local records…');
  try{
    const reply=await api('home',{action:'domain_pickup_'+op,value});
    state=await api('state');render();bagStatus('');return reply;
  }catch(e){
    bagStatus(bagErrors[e.message]||(op==='decide'?'Confirmation unavailable. Check original receipt before taking any other action.':
      'Cannot complete this step. Verify the documents, scope and validity. '+e.message));
  }finally{bagBusy=false;}
}
const bagCode=card=>codeFor(card.signer);
function bagFiles(){
  const addr=bagData.get('bag-target'),order=bagData.get('bag-order'),file=bagData.get('bag-transfer'),profile=bagData.get('bag-anchor');
  put('bag-target-code',addr?'Check receiver · '+bagCode(JSON.parse(addr).card):'');
  if(order){
    const m=JSON.parse(order).approval.statement.value.material;
    put('bag-supply','Preview · check purchaser '+codeFor(m.buyer)+' · receiver '+codeFor(m.recipient)+' · '+m.lot+
      ' · '+m.product+' · 1 × '+m.unit+' · '+dsMoney(m.terms.price_minor));
  }
  show('bag-release',!!order);
  if(file&&profile){
    const m=JSON.parse(file).handoff.statement.value.material,rule=JSON.parse(profile);
    put('bag-incoming','Preview · verify purchaser '+codeFor(rule.buyer)+' and supplier '+codeFor(rule.seller)+
      ' · '+dsRule(rule.rule)+' · lot '+m.lot+' · '+dsMoney(m.terms.price_minor)+'. Registration adds no stock.');
  }
  show('bag-register',!!file&&!!profile);
}
for(const id of ['bag-order','bag-target','bag-transfer','bag-anchor']){
  $(id).onchange=async()=>{
    const f=$(id).files[0];
    bagData.delete(id);bagFiles();
    if(!f)return;
    try{
      const text=await f.text();
      if(f!==$(id).files[0])return;
      if(f.size>81000)throw Error();
      JSON.parse(text);bagData.set(id,text);bagFiles();
    }catch{bagData.delete(id);bagFiles();bagStatus('Select the original public document.');}
  };
}
$('bag-address').onclick=async()=>{
  const address=await bagCall('address',null);
  if(address){
    put('bag-address-code','Receiver · '+bagCode(JSON.parse(address).card));
    bagDownload('Receiving-address',address);
  }
};
$('bag-register').onclick=async()=>{
  const r=await bagCall('register',{packet:bagData.get('bag-transfer'),trusted:bagData.get('bag-anchor')});
  if(r){bagStatus(r.already_recorded?'Already recorded. Check original receipt.':'Verified. Waiting for the kitchen.');
    $('intake').scrollIntoView({block:'start'});}
};
$('bag-release').onclick=async()=>{
  const r=await bagCall('release',bagData.get('bag-order'));
  if(r){bagDownload('Handoff',r);bagStatus('Signed handoff saved. The kitchen decides locally.');}
};
function bagClose(){
  bagOpen=bagRequest=null;show('bag-work',false);show('bag-choice',false);show('bag-review',false);
  $('bag-note').value='';$('bag-reason').value='';put('bag-proof','');put('bag-seen','');put('bag-warning','');
}
$('bag-close').onclick=()=>{bagClose();bagStatus('Inspection closed. No decision submitted.');};
$('bag-save').onclick=async()=>{
  if(!bagOpen)return;
  const r=await bagCall('observe',{...bagOpen,text:$('bag-note').value.trim()});
  if(r){
    bagRequest=null;show('bag-review',false);show('bag-choice',true);
    put('bag-seen','Recorded observation · '+r.seen.value.text);
    $('bag-choice').dataset.observation=r.observation;
    $('bag-note').readOnly=true;
    show('bag-save',false);
  }
};
function bagReset(){bagRequest=null;show('bag-review',false);}
$('bag-reason').oninput=bagReset;
$('bag-cancel').onclick=bagReset;
function bagChoose(choice){
  bagReset();
  const reason=$('bag-reason').value.trim();
  if(choice==='REFUSE'&&!reason){bagStatus(bagErrors.public_pickup_reason);$('bag-reason').focus();return;}
  bagRequest={...bagOpen,observation:$('bag-choice').dataset.observation,choice,reason};
  bagStatus('');
  put('bag-warning',choice==='ACCEPT'?'Accept this lot and add one bag?':'Refuse this lot and leave stock unchanged?');
  show('bag-review',true);
}
$('bag-accept').onclick=()=>bagChoose('ACCEPT');
$('bag-refuse').onclick=()=>bagChoose('REFUSE');
function bagReceipt(entry){
  const el=$('bag-receipt');el.replaceChildren();
  if(!entry){bagStatus('No decision recorded yet.');return;}
  const m=entry.receipt.statement.value.material;
  el.append(element('strong',m.lot+' · '+(m.choice==='ACCEPT'?'Accepted':'Refused')+' · '+m.before+' → '+m.after+' bags'),
    element('p','Observation · '+entry.observation.text),element('p','Reason · '+(m.reason||'None supplied')),
    element('p','Original signed receipt · '+entry.digest));
  if(entry.window){
    const w=entry.window, stamp=t=>new Date(t*1000).toISOString().replace('T',' ').replace('.000Z',' UTC');
    const label=w.signed?'Recorded in the signed receipt':'Reconstructed from earlier records';
    el.append(element('p',label+' · The offer, handoff and inspection permit were valid together at '+stamp(w.at_s)+'.'),
      element('p','Valid from '+stamp(w.start_s)+' until just before '+stamp(w.until_s)+'. History grants no new permission.'));
  }
  exactEvidence(el,'Receipt and local Root review',entry);
}
$('bag-confirm').onclick=async()=>{
  if(!bagRequest||bagBusy)return;
  const value=bagRequest;bagReset();
  const r=await bagCall('decide',value);
  bagClose();
  if(r)bagReceipt(r.original);
};
function renderPickup(view){
  const stamp=JSON.stringify([view.pickup,view.discovery.events.map(e=>e.id)]);
  if(stamp===bagStamp)return;
  bagStamp=stamp;
  const list=$('bag-list'),reads=$('bag-reads');
  reads.replaceChildren();list.replaceChildren();
  for(const r of view.discovery.events.filter(e=>e.kind==='READ'&&e.verdict.reason==='FITS')){
    const start=view.discovery.events.find(e=>e.id===r.opened);
    if(start?.route!=='DIRECTORY'||!view.discovery.active.some(e=>e.id===start.scope))continue;
    const s=r.proof.reply.value.result.document.value;
    if(s.product!=='Wheat flour'||s.terms.unit!=='1 kg bag')continue;
    const panel=element('article');panel.dataset.quote=r.id;
    dsLine(panel,s.owner+' · '+s.product+' · 1 × '+s.terms.unit+' · '+dsMoney(s.terms.price_minor)+
      ' · local pickup · '+dsRule(start.policy)+' · '+r.verdict.document.slice(0,14));
    homeButton(panel,'Save purchasing identity and rule',async()=>{
      const raw=await bagCall('profile',r.id);
      if(raw){const v=JSON.parse(raw);bagStatus('Purchaser '+codeFor(v.buyer)+' · supplier '+codeFor(v.seller));bagDownload('Purchasing-rule',raw);}
    });
    homeButton(panel,'Approve these terms for this lot',async()=>{
      if(!bagData.has('bag-target')){bagStatus('Open and compare the receiving address first.');return;}
      const value=await bagCall('approve',{receiver:bagData.get('bag-target'),read:r.id,lot:$('bag-lot').value.trim()});
      if(value){bagDownload('Approval',value);bagStatus('Purchase terms approved. No payment or stock change.');}
    });
    reads.append(panel);
  }
  show('intake',!!view.pickup.length);
  if(view.pickup.length)document.title='Green · Receiving kitchen';
  for(const r of view.pickup){
    const el=element('article');el.dataset.pickup=r.id;list.append(el);
    el.append(element('strong',r.product+' · 1 × '+r.terms.unit+' · lot '+r.lot+' · in stock '+r.total));
    dsLine(el,'Supplier verified · purchase approved at '+dsMoney(r.price)+' / '+dsMoney(r.limit)+' limit · signed handoff · '+
      (r.receipt?'Decision recorded':r.permission?'Cook authorized · awaiting inspection':'Awaiting local authority'));
    if(!r.receipt){
      if(!r.permission)homeButton(el,'Authorize cook for this lot',()=>bagCall('permit',{id:r.id,packet:r.transfer}));
      else{
        const cap={id:r.id,permit:r.permission};
        homeButton(el,'Open inspection',async()=>{
          const reply=await bagCall('open',cap);
          if(!reply)return;
          bagClose();bagOpen=cap;$('bag-receipt').replaceChildren();
          $('bag-note').readOnly=false;show('bag-save',true);show('bag-work',true);
          put('bag-caption','Cook · '+r.lot);
          put('bag-scope','Accept or refuse this handoff once · valid until '+new Date(r.until*1000).toLocaleString()+'.');
          put('bag-proof',JSON.stringify(reply,null,2));
        });
        homeButton(el,'Revoke cook permission',async()=>{if(await bagCall('revoke',cap))bagClose();});
      }
    }
    homeButton(el,'Check original receipt',async()=>{
      const result=await bagCall('original',{id:r.id});
      if(result){bagReceipt(result.original);if(result.original)bagClose();}
    });
    exactEvidence(el,'Transfer identity and limits',r);
  }
}

const handoffMessage={
  APPROVED:'Approved here. Send once when ready.',
  PENDING:'Waiting for the seller’s decision.',
  UNKNOWN:'Unconfirmed. Check the same approval. Do not send it again.',
  REJECTED:'The service declined the request. No release confirmed.',
  RELEASED:'The seller signed a release. The kitchen decides separately.',
  REFUSED:'The seller refused this handoff.',
  public_handoff_terms:'Check the exact seller, offer, bag size, availability and price limit.',
  public_handoff_choice:'Enter a reason for refusing.',
  public_handoff_conflict:'A different decision or approval already exists. Open the original.',
  public_handoff_check_first:'Already sent. Check the same approval.',
  public_directory_scope:'Search the same directory again to restore access for a status check.',
  public_pickup_lot_used:'That seller already released this lot.',
  public_handoff_address:'Sign a new address and read the offer in this session.'
};
function handoffStatus(msg){put('handoff-status',msg);}
async function handoffCall(action,value,ok){
  if(domainBusy)return;
  const box=$('handoff-original');
  box.replaceChildren();
  handoffStatus('Checking…');
  const reply=await domainCommand('handoff_'+action,value);
  if(!reply){
    const code=$('domain-feedback').textContent;
    handoffStatus(handoffMessage[code]||bagErrors[code]||code||'Unconfirmed. Check the original before continuing.');
    return;
  }
  handoffStatus(handoffMessage[reply.status]||ok);
  if(reply.receipt){
    const m=reply.receipt.statement.value.material;
    dsLine(box,m.lot+' · '+m.choice+' · '+(m.reason||'No reason supplied'));
    exactEvidence(box,'Original signed decision and review',reply.receipt);
  }
  if(action==='receive')$('intake').scrollIntoView({block:'start'});
}
$('handoff-address').onclick=()=>handoffCall('address',{},'Receiving address signed here.');
function handoffField(parent,text,type='text'){
  const label=element('label',text),input=document.createElement('input');
  input.type=type;input.autocomplete='off';label.append(input);parent.append(label);
  return input;
}
function renderHandoff(view){
  const h=view.handoff;
  if(!h)return;
  const box=$('handoff-quotes'),out=$('handoff-outgoing'),inbox=$('handoff-incoming');
  for(const target of [box,out,inbox])target.replaceChildren();
  const addr=h.address;
  put('handoff-identity',addr?'Buyer and receiving kitchen · '+addr.signer+' · valid until '+dsUntil(addr.until):'No signed address yet.');
  const live=until=>Date.now()<until*1000;
  for(const r of view.discovery.events.filter(x=>x.kind==='READ'&&x.verdict.reason==='PUBLIC_INFORMATION_ONLY')){
    const start=view.discovery.events.find(x=>x.id===r.opened);
    const doc=r.proof.reply.value.result.document.value, t=doc.terms;
    if(doc.schema!=='domain.public_terms.v01'||doc.product!=='Wheat flour'||t.unit!=='1 kg bag'||doc.available<1||!live(doc.until)||
       !view.discovery.active.some(x=>x.id===start?.scope)||h.outgoing.some(x=>x.read===r.id))continue;
    const el=element('article');box.append(el);
    el.append(element('strong',doc.owner+' · 1 × '+t.unit+' · '+dsMoney(t.price_minor)+' · local pickup'));
    dsLine(el,'Seller · '+r.verdict.seller);
    dsLine(el,'Terms · '+r.verdict.document+' · valid until '+dsUntil(doc.until));
    if(!addr||!live(addr.until))continue;
    const lot=handoffField(el,'Lot printed on the bag'),limit=handoffField(el,'Maximum price in GAME EUR cents','number');
    lot.maxLength=32;limit.min=1;limit.max=100000;limit.step=1;
    homeButton(el,'Approve this seller and lot for my kitchen',()=>{
      if(!/^[A-Z0-9][A-Z0-9_-]{1,31}$/.test(lot.value.trim())){handoffStatus(bagErrors.public_pickup_lot);lot.focus();return;}
      if(!/^[0-9]+$/.test(limit.value)||Number(limit.value)<t.price_minor||Number(limit.value)>100000){
        handoffStatus('Enter a limit covering the exact quoted price, up to 100000 cents.');limit.focus();return;
      }
      handoffCall('approve',{address:addr.id,read:r.id,seller:r.verdict.seller,document:r.verdict.document,
        lot:lot.value.trim(),ceiling_minor:Number(limit.value)},'Approval recorded locally. Nothing sent yet.');
    });
  }
  if(!box.children.length)dsLine(box,'No new offers here. Search for wheat and read an available 1 kg bag.');
  for(const [rows,parent,selling] of [[h.outgoing,out,false],[h.incoming,inbox,true]]){
    if(!rows.length)dsLine(parent,'No approvals here.');
    for(const item of rows){
      const {id,status,until}=item,el=element('article');parent.append(el);
      el.append(element('strong',item.lot+' · '+item.product+' · '+item.unit+' · '+dsMoney(item.terms.price_minor)));
      dsLine(el,'Seller · '+item.seller);
      dsLine(el,'Buyer and kitchen · '+item.recipient);
      dsLine(el,'Terms · '+item.document+' · limit '+dsMoney(item.ceiling_minor)+' · until '+dsUntil(until));
      dsLine(el,handoffMessage[status]);
      const button=(label,action)=>homeButton(el,label,()=>handoffCall(action,{id},'Registered for inspection. Stock is unchanged until acceptance.'));
      if(selling){
        if(status!=='PENDING')button('Open original seller decision','original');
        else if(live(until)){
          const reason=handoffField(el,'Reason (required to refuse)');reason.maxLength=360;
          const decide=choice=>{
            if(choice==='REFUSE'&&!reason.value.trim()){handoffStatus(handoffMessage.public_handoff_choice);reason.focus();return;}
            handoffCall('decide',{id,choice,reason:reason.value.trim()},'Decision signed.');
          };
          homeButton(el,'Sign and release this lot',()=>decide('RELEASE'));
          homeButton(el,'Sign refusal',()=>decide('REFUSE'));
        }else dsLine(el,'Expired. No release available.');
      }else if(['RELEASED','REFUSED'].includes(status)){
        button('Open original seller decision','check');
        if(status==='RELEASED'){
          const received=view.pickup.some(r=>r.seller===item.seller&&r.lot===item.lot);
          if(received)dsLine(el,'Registered. Open the receiving kitchen to inspect the lot or check the receipt.');
          else if(live(until))button('Register for kitchen inspection','receive');
          else dsLine(el,'Expired. Registration unavailable.');
        }
      }else if(!live(until))dsLine(el,'Expired. No new action available.');
      else if(status==='APPROVED')button('Send this approval once','present');
      else button('Check seller decision','check');
    }
  }
}

function renderDomains(view){
  if(!view)return;
  renderLocal(view);
  const stamp=JSON.stringify(view);
  if(stamp===domainStamp)return;
  domainStamp=stamp;
  firstRender(view);
  dsRender(view);
  renderPickup(view);
  renderHandoff(view);
  const packages=$('domain-packages');packages.replaceChildren();
  for(const record of view.previews){
    const info=record.implementation;
    const item=element('article');item.dataset.package=record.id;
    item.append(element('strong',info.name+' · '+info.publisher+' · '+info.version),
      element('p','Reads '+info.descriptor.read.result+
        (info.descriptor.reserve?' · reserves stock only for a designated visitor':' · informational only')),
      element('p',record.admitted?'Exact bytes admitted':record.exam?.passed?'Exam passed · awaiting admission':'Awaiting exam'));
    exactEvidence(item,'Package and exam details',{implementation:info,exam:record.exam});
    if(!record.authored&&!record.admitted){
      domainButton(item,'Examine package','exam',record.id);
      if(record.exam?.passed)domainButton(item,'Admit exact package','admit',record.id);
    }
    if(record.authored&&!record.admitted)item.append(element('p','Review and admit this version in the original conversation.'));
    if(record.admitted&&!view.services.some(s=>s.domain===info.domain)){
      const guest=info.descriptor.reserve&&$('domain-reserver').checked?recipient:null;
      item.append(element('p',guest?'Reservation access for '+codeFor(guest.card.signer)+' · up to 1 hour':'Public reading only · up to 1 hour'));
      if(firstEligible(record,view))homeButton(item,'Set public terms',()=>firstOpen(record.id));
      domainButton(item,guest?'Start with visitor access':'Start read only','enable',{id:record.id,recipient:guest,minutes:60});
    }
    packages.append(item);
  }
  const services=$('domain-services');services.replaceChildren();
  for(const s of view.services){
    const item=element('article');item.dataset.domain=s.domain;
    item.append(element('strong',s.name+' · revision '+s.revision),
      element('p',s.serving?(s.document?'Listener running · see listing status below':'Serving through the local directory'):'Not serving'),
      element('p',s.reserve_signer?'Read and designated reservation':'Read only'));
    if(s.available!==null)item.append(element('p','Available '+s.available+' · reserved '+s.reserved));
    domainButton(item,'Stop domain service','stop',s.domain);
    services.append(item);
  }
  for(const pending of view.withdrawal_pending){
    const row=element('article');
    row.append(element('p',pending.domain+' · listing withdrawal pending'));
    domainButton(row,'Retry directory withdrawal','stop',pending.domain);
    services.append(row);
  }
  const catalogue=$('domain-catalogue');catalogue.replaceChildren();
  for(const search of view.catalogue){
    if(!search.matches.length)catalogue.append(element('p','No current service matched this search.'));
    for(const signed of search.matches){
      const ad=signed.value,d=ad.descriptor,node=element('article');
      node.dataset.signer=ad.endpoint.signer;
      const label=element('label',d.label);
      const quantity=element('input');
      quantity.type='number';quantity.min=d.minimum;quantity.max=d.maximum;quantity.value=d.default;
      label.append(quantity);node.append(element('strong',ad.owner+' · revision '+ad.revision),label);
      domainButton(node,'Request signed document','read',()=>({search:search.id,listing:search.offer_ids[ad.endpoint.signer],quantity:Number(quantity.value)}));
      catalogue.append(node);
    }
  }
  const cases=$('domain-cases');cases.replaceChildren();
  for(const c of view.cases){
    const ad=c.listing.value, row=element('article');
    row.dataset.case=c.id;
    row.append(element('strong',ad.owner+' · revision '+ad.revision));
    if(c.offer){
      const doc=c.offer.value.document;
      row.append(element('p',c.offer.value.result_type));
      if(ad.descriptor.reserve)
        row.append(element('p',doc.label+' · '+doc.item+' · available when received '+doc.available));
      else row.append(element('p',doc.title+' · '+doc.text));
      exactEvidence(row,'Signed request and document',c);
      const prior=view.reservations.find(r=>r.case===c.id);
      const pending=view.reservations.some(r=>['UNKNOWN','PENDING'].includes(r.state));
      if(ad.descriptor.reserve&&!pending&&c.intent&&!prior){
        row.append(element('p','Request '+c.request.value.quantity+' unit. Confirmation reduces stock if accepted.'));
        domainButton(row,'Confirm reservation','reserve',{case:c.id,operation:c.intent});
      }
      if(!pending&&prior?.receipt?.value.status==='RESERVED'&&view.catalogue[0]?.id===c.search)
        domainButton(row,'Reserve another · get fresh offer','read',{search:c.search,listing:c.request.value.listing,quantity:c.request.value.quantity});
    }else row.append(element('p','Document outcome pending or unconfirmed.'));
    for(const claim of view.reservations.filter(r=>r.case===c.id)){
      const sub=element('section');sub.dataset.operation=claim.id;
      const result=claim.receipt?.value;
      sub.append(element('p',(result?.status||claim.state)+' · '+claim.id),
                 element('p',domainError[result?.reason||claim.reason]||''));
      if(result){sub.append(element('p','Available after decision · '+result.available));exactEvidence(sub,'Original reservation receipt',claim);}
      if(['PENDING','UNKNOWN'].includes(claim.state))
        domainButton(sub,'Check original reservation','original',{case:c.id,operation:claim.id});
      row.append(sub);
    }
    cases.append(row);
  }
  const owned=$('domain-owned');owned.replaceChildren();
  for(const receipt of view.owned){
    const r=receipt.value;
    exactEvidence(owned,r.status+' · '+r.item+' · available '+r.available+' · '+r.operation,receipt);
  }
}
$('domain-preview').onclick=async()=>{
  try{
    const encode=async(id,max)=>{
      const file=$(id).files[0];
      if(!file||file.size<1||file.size>max)throw Error('Choose the two bounded JSON files.');
      return btoa(String.fromCharCode(...new Uint8Array(await file.arrayBuffer())));
    };
    await domainCommand('preview',{package:await encode('domain-package-file',4096),source:await encode('domain-data-file',8192)});
  }catch(error){domainFeedback(error.message);}
};
let invitation=null,recipient=null,reviewed=null,editVersion=0,submission=crypto.randomUUID();
const codeFor=key=>key.slice(0,16).match(/.{4}/g).join(' ');
const svcFields=['name','item','label','total','terms'];
function editInventory(){
  reviewed=null;editVersion++;$('svc-consent').checked=false;
  show('svc-review-panel',false);put('inventory-problem','');
}
for(const key of ['home-message','home-files',...svcFields.map(k=>'svc-'+k)])
  $(key).addEventListener('input',editInventory);
$('home-files').addEventListener('change',editInventory);
function serviceDraft(){
  return {submission_id:submission,text:$('home-message').value.trim(),
    ...Object.fromEntries(svcFields.map(key=>[key,$('svc-'+key).value.trim()]))};
}
$('svc-save').onclick=async()=>{
  if(threadCurrent||threadBusy)return;
  if(await domainCommand('local_save',serviceDraft()))
    put('inventory-problem','Saved on this installation. No files or sharing permission saved.');
};
$('svc-load').onclick=()=>{
  if(threadCurrent||threadBusy)return;
  const d=state.home.domains.local.draft;
  if(!d)return;
  if($('home-message').value||$('home-files').files.length||svcFields.some(k=>$('svc-'+k).value&&
      !(k==='item'&&$('svc-'+k).value==='ITEM-1')))
    return put('inventory-problem','Save or clear your text, selected files and edited service fields first.');
  editInventory();submission=d.submission_id;
  $('home-message').value=d.text;$('home-files').value='';$('home-files').onchange();
  for(const key of svcFields)$('svc-'+key).value=d[key];
  $('svc-name').focus();
};
$('svc-review').onclick=async()=>{
  if(threadCurrent||threadBusy)return;
  editInventory();
  const version=editVersion,draft=serviceDraft(),files=$('home-files').files;
  const problem=text=>put('inventory-problem',text);
  if(!draft.text)return problem('Write your request in Message first.');
  if(files.length>1||files[0]?.size>8192)return problem('Use one inventory file up to 8 KiB or clear your attachments.');
  if(!files.length&&!(draft.name&&draft.item&&draft.label&&draft.total&&draft.terms))
    return problem('Enter a service name, item label, ID, initial stock and search words. Nothing has been sent.');
  try{
    const file=files.length?btoa(String.fromCharCode(...new Uint8Array(await files[0].arrayBuffer()))):null;
    const result=await domainCommand('local_prepare',{draft,file});
    if(version!==editVersion)return;
    if(!result)throw Error();
    const {info,files:payload,share}=result;
    reviewed={text:draft.text,submission_id:submission,files:payload,share};
    put('svc-summary','Review '+result.version.slice(0,12)+(file?' · file only':' · form')+' · '+draft.text+
      ' · '+info.name+' · '+info.source.label+' ('+info.source.item+') · stock '+info.source.total+
      ' · search words '+info.terms.join(', '));
    show('svc-review-panel',true);
  }catch{problem('Check the one-item format. Use short names, a simple ID, 0–1000 whole units and 1–16 words. Check the file example. Nothing has been sent.');}
};
$('svc-submit').onclick=async()=>{
  if(threadCurrent||!reviewed||!$('svc-consent').checked)return put('inventory-problem','Review this version and confirm sharing first.');
  const original=reviewed;
  if(threadBusy||!canSend())return;
  const scope=threadScope(false);
  const request={...original,scope};
  threadBusy=true;
  if(request.files.length)request.share=await threadDigest([scope,request.submission_id,request.text,request.files]);
  const saved=await homeAction('ask',request).finally(()=>{threadBusy=false;updateSend();});
  if(!saved)return put('inventory-problem','Check the conversation and this draft before continuing. '+commandError);
  if(original===reviewed){
    editInventory();submission=crypto.randomUUID();
    $('home-inventory-help').open=false;
    $('home-message').value='';$('home-files').value='';$('home-files').onchange();
    for(const k of svcFields)$('svc-'+k).value=k==='item'?'ITEM-1':'';
  }
  $('home-conversation').scrollTop=$('home-conversation').scrollHeight;
  $('home-conversation').scrollIntoView({block:'center'});
};
function localPanel(){
  $('home-domains').open=true;$('home-domains').scrollIntoView({block:'start'});
}
$('service-jump').onclick=localPanel;
function directoryChoice(value){
  invitation=value;show('local-trust',!!value);show('local-export',!!value);
  put('local-code',value?'Directory code · '+codeFor(value.card.signer):'');
}
function visitorChoice(value){
  recipient=value;$('domain-reserver').checked=false;show('grant-line',!!value);
  put('local-guest',value?'Visitor code · '+codeFor(value.card.signer)+' · valid until '+
    new Date(value.proof.value.until*1000).toLocaleTimeString():'');
  domainStamp='';
}
$('local-host').onclick=async()=>{
  directoryChoice(null);
  const value=await domainCommand('local_host',null);
  if(value)directoryChoice(value);
  else domainFeedback('Directory unavailable. Check the complete Green folder and whether another host is running.');
};
$('local-export').onclick=()=>{if(invitation)savePublic('Green-directory.green',invitation);};
$('local-trust').onclick=async()=>{
  if(invitation&&await domainCommand('local_trust',invitation))domainFeedback('Directory verified. Share the invitation with the visitor.');
  else domainFeedback('Cannot verify this directory. Check the code, invitation and running host.');
};
for(const [id,op,choose] of [['local-invite','local_inspect',directoryChoice],['local-recipient','local_inspect_visitor',visitorChoice]]){
  $(id).onchange=async()=>{
    choose(null);
    try{
      const file=$(id).files[0];if(!file||file.size>16384)throw Error();
      const value=JSON.parse(await file.text());
      if(!await domainCommand(op,value))throw Error();
      if($(id).files[0]===file)choose(value);
    }catch{domainFeedback('Card not verified. Ask the other Home for a fresh public file for this directory.');}
  };
}
$('domain-card').onclick=async()=>{
  const value=await domainCommand('local_card',null);
  if(value){
    put('domain-fingerprint','My visitor code · '+codeFor(value.card.signer));
    savePublic('Green-visitor.green',value);
  }
};
function renderLocal(view){
  const local=view.local,lookup=state.home.lookup;
  $('svc-load').disabled=!!threadCurrent||threadBusy||!local.draft;
  put('local-status',(local.hosting?'Hosted here · stops when you quit. ':'No directory running here. ')+
      (lookup&&lookup.until*1000>Date.now()?'Lookup trusted until '+new Date(lookup.until*1000).toLocaleTimeString():
       'Trust the directory before searching. After a restart, open the invitation again.'));
  const running=view.services.filter(s=>s.serving);
  put('domain-running',running.length?'Serving · '+running.map(s=>s.name+(s.available===null?'':' · '+s.available+' available')).join(' / '):
    'Local services stopped · start explicitly');
}

$('domain-reserver').onchange=()=>{domainStamp='';renderDomains(state.home.domains);};
$('domain-search').onclick=()=>domainCommand('search',$('domain-terms').value.trim());

function renderDesign(panel,job){
  const offer=job.design_offer, req=offer?.request, use=job.consumed_design;
  const line=text=>panel.append(element('p',text));
  if(!req){
    if(offer?.status==='COVERED')line('Covered by the current built-in rules. No author needed.');
    if(offer?.status==='PARTIAL_COVERAGE')line('Only part is covered. Request a separate specification for the remaining fields.');
    if(offer?.status==='UNCONFIRMED')line('Cannot confirm the local catalogue or specification.');
    if(offer?.status==='SEPARATE_SCOPES')line('These requirements cannot be combined safely.');
    line('Information only. No order, service approval or author request.');
    return;
  }
  const s=req.specification;
  const scope=s.status==='IDENTIFY_MISSING_RULE';
  const stage=element('section');stage.className='design-brief';panel.append(stage);
  const describe=text=>stage.append(element('p',text));
  stage.append(element('strong',use?'Author review · recorded outcome':'Design review · recorded terms'));
  describe('One consumer needs '+Object.values(s.goals).map(g=>g.target.label+' ('+g.target.unit+')').join(' and ')+'.');
  describe(scope?'The documents do not specify a common derivation rule. You can ask the author to identify what is missing.':
    'Signed rule · fill each group up to '+s.joint.capacity+' items, then place any remainder in the last group. Minimize the number of nonempty groups.');
  describe('Author input · '+Object.entries(s.inputs).map(([k,r])=>k.replaceAll('_',' ')+' '+r.values.join(', ')+' '+r.unit+
    (r.origin==='owner'?' (you)':' (service)')).join(' · ')+'. Only these inputs, the scope, targets, constraints and evidence fingerprints are shared. Your file and chat stay out of the author task.');
  if(use){
    const labels={group_count:'number of groups',largest_group_total:'largest group total including overhead',
      smallest_group_total:'smallest group total including overhead',unspecified:'meaning needs a common rule'};
    describe(use.disposition==='CLARIFY'?'Clarification needed · '+use.questions.map(k=>({
      joint_rule:'Which common rule turns the inputs into these outputs?',input_limits:'What limits apply to that rule?',
      result_semantics:'Which measure should each output report?'}[k])).join(' '):
      'Ready for design · '+use.method.replaceAll('_',' ')+'. '+use.obligations.map(k=>k.replaceAll('_',' ')).join(' · ')+'.');
    for(const t of use.targets)describe(s.goals[t.meaning].target.label+' → '+labels[t.measure]+' ('+t.unit+').');
    describe('Parent used return '+use.return_id.slice(0,12)+' · '+use.work.slice(0,12));
  }else if(job.child){
    const history=job.design_journal;
    const unknown=history?.rows.some(r=>['UNKNOWN','PENDING'].includes(r.outcome));
    const idle=['closed','idle'].includes(state.phase);
    describe(unknown?'Delivery unresolved. The original attempt still counts. No resend.':
      (job.state==='DESIGN_CHECK_ORIGINAL'?'No accepted author return · '+job.reason:
      idle?'A task is recorded. Inspect the original attempt before continuing.':'Author review in progress.'));
    if(history)describe(history.rows.map(r=>r.role+' · '+r.outcome).join(' / ')+' · '+(history.closure?.state||'Closure not confirmed'));
    if(idle)homeButton(stage,'Inspect original attempt',()=>homeAction('design_inspect',{turn:job.turn,work:job.child}));
  }else{
    const policy=state.work_policy;
    const until=Math.min(...Object.values(job.contracts.reads).map(r=>job.contracts.search.reply.value.result.advertisements
      .find(a=>a.value.endpoint.signer===r.signer).value.until));
    if(Date.now()>=until*1000)describe('The signed terms have expired. Request current terms in a new message.');
    else if(!policy?.active||(policy.remaining!=null&&policy.remaining<1)||(policy.until!=null&&Date.now()>=policy.until*1000))
      describe('Set a current Home work permission to continue. This does not commission the author.');
    else {
      describe('Your decision · one author task against this recorded revision, charged to the same Home allowance. Availability has not been refreshed.');
      homeButton(stage,scope?'Ask author for missing conditions':'Authorize design review',()=>homeAction('design_start',{
        turn:job.turn,version:job.contracts.version,work:req.work,purpose:s.status}));
    }
  }
  describe('Design only. No code, calculation, order or payment.');
}
function renderIntent(entry,job){
  entry.append(element('p',job.intent==='clarify'?'Do you want information or a claim checked?':'Provide the exact claim to verify.'));
  if(job.intent==='clarify'&&job.share)entry.append(element('p','For service design, choose Look for information only. Green can propose an author task. You still decide whether to authorize it.'));
  if(job.intent==='clarify')homeButton(entry,'Look for information only',()=>homeAction('home_intent',
    {turn:job.turn,choice:'information',statement:null}));
  const input=element('input');input.required=true;
  const label=element('label','Statement to verify ');label.append(input);entry.append(label);
  homeButton(entry,'Verify this statement',()=>{if(input.reportValidity())return homeAction('home_intent',
    {turn:job.turn,choice:'verify',statement:input.value.trim()});});
}

function renderTerms(entry,job){
  const c=job.contracts;
  const panel=element('section');
  panel.className='home-terms';
  const line=text=>panel.append(element('p',text));
  const saved=c.versions.at(-1)?.result;
  panel.append(element('strong',saved?'Service terms · recorded comparison':'Service terms'));
  if(job.state==='READING_TERMS')line('Checking public terms. Only signed replies are included below.');
  if(job.state==='TERMS_PERMISSION_REQUIRED')line('Reading stopped. Current owner and directory permission is required. Review access before asking again.');
  if(job.state==='TERMS_UNCONFIRMED')line(job.reason==='terms_ambiguous_service'?
    'Multiple services match. Please make your request more specific.':
    'Could not verify both sources. No compatibility decision was made.');
  const names=Object.entries(c.reads).map(([side,span])=>{
    const ads=c.search.reply.value.result.advertisements;
    const ad=ads.find(a=>a.value.endpoint.signer===span.signer);
    return ad.value.owner+' · '+side+' · v'+ad.value.revision;
  });
  if(names.length)line(names.join('  /  '));
  const named=f=>f.label+' ('+f.unit+')';
  if(saved){
    line('Known · '+saved.inputs.map(r=>r.field.label+' '+r.values.join(', ')+' '+r.field.unit+
      (r.origin==='owner'?' (your answer)':'')).join(' · '));
    for(const out of saved.outcomes){
      const state={DIRECT:'Matches',AVAILABLE:'Covered by '+out.operation,MISSING_FACT:'Needs an input',
        AMBIGUOUS:'Needs clarification',NEEDS_OPERATION:'Needs a calculation outside this local catalogue'};
      line(named(out.required)+' — '+state[out.status]+(out.values?' · '+out.values.join(', '):'')+
        (out.status==='AMBIGUOUS'?' · '+out.reason:''));
      for(const gap of out.unfilled)line(named(gap.field)+' · '+gap.reason);
    }
    for(const q of saved.questions){
      const f=q.field, label=element('label',q.question+' ('+f.minimum+'–'+f.maximum+' '+f.unit+') ');
      const input=element('input');
      Object.assign(input,{type:'number',step:'1',min:String(f.minimum),max:String(f.maximum),required:true});
      label.append(input);panel.append(label);
      homeButton(panel,'Add to this comparison',()=>{
        if(input.reportValidity())return homeAction('terms_fact',{turn:job.turn,version:c.version,
          meaning:f.meaning,amount:input.valueAsNumber});
      });
    }
  }
  renderDesign(panel,job);
  const detail=element('details');
  detail.append(element('summary','Evidence · signed terms, input fields and revisions'),element('pre',JSON.stringify(job,null,2)));
  panel.append(detail);
  const child=state.home.jobs.find(j=>j.id===job.child);
  if(child){
    const receipt=element('details');
    receipt.append(element('summary','Child Work · owner decision, journal and native return'),element('pre',JSON.stringify(child,null,2)));
    panel.append(receipt);
  }
  entry.append(panel);
}

let comparisonPanel='home', comparisonPaint='';
function renderComparison(home){
  const c=home.comparison, r=c.result;
  document.body.classList.add('compare-seat');
  const phase=c.pending?'pending':!r?comparisonPanel:c.history&&comparisonPanel!=='read'?'history':'report';
  const stamp=JSON.stringify([phase,c,writing,commandError]);
  if(stamp===comparisonPaint)return;
  comparisonPaint=stamp;
  const ref=c.reference, root=$('comparison');
  const short=x=>x.slice(0,12), pair=x=>x.replaceAll('+',' + ');
  const fraction=([a,b])=>b===1?String(a):a+'/'+b;
  const intro='One bag · mean loss · '+fraction(c.adverse)+' risk of refusal for Oak + X';
  root.hidden=false;
  $('cmp-intro').hidden=phase!=='home';
  $('cmp-start').hidden=phase!=='start';
  $('cmp-history').hidden=phase!=='history';
  $('cmp-report').hidden=phase!=='report';
  $('cmp-decision').hidden=!c.available;
  $('cmp-meta').textContent='LOCAL TRAINING    /    Personal Home '+short(home.owner);
  $('cmp-status').textContent=commandError||(writing?'Checking the signed case…':
    c.pending?'The result is unconfirmed. No automatic retry.':'');
  const navigate=next=>{comparisonPanel=next;render();};
  $('cmp-open').onclick=()=>navigate('start');
  $('cmp-back').onclick=()=>navigate('home');
  $('cmp-reopen').onclick=()=>navigate('read');
  const decide=choice=>homeAction('compare_local',{choice,scope:'green.advice.window.1',reference:ref});
  const drafts=$('cmp-drafts');
  if(!drafts.children.length){
    for(const id of ['home-conversation','est-label','home-message','home-save'])drafts.append($(id));
    $('est-label').textContent='Your message · local drafts only, no interpretation';
  }
  $('home-conversation').replaceChildren(...home.turns.filter(t=>t.status==='HOME_DRAFT').map(t=>{
    const msg=document.createElement('p');msg.textContent=t.text;return msg;
  }));
  $('home-save').onclick=async()=>{
    const input=$('home-message');
    if(input.value.trim()&&await decide({draft:input.value.trim(),submission_id:crypto.randomUUID()}))input.value='';
  };
  $('cmp-mean').onclick=()=>decide('COMPARE_MEAN');
  $('cmp-ask').onclick=()=>decide('ASK_ONCE');
  $('cmp-keep').onclick=()=>decide('KEEP_IMMEDIATE');
  for(const b of root.querySelectorAll('button'))b.disabled=writing;
  $('cmp-assumption').textContent=intro+'. One research slot. '+c.questions.map(q=>q.issuer+' costs '+q.cost).join(' · ')+'. Synthetic fees are included in the loss.';
  if(r){
    const latest=r.latest.summary, first=r.forecast.summary;
    const names=new Map(c.questions.map(q=>[q.name,q.issuer]));
    const skip=r.options.skip.map(x=>pair(x.acts.NONE)).join(' or ');
    const selected=Object.values(r.options).flat().find(x=>x.name===r.selected);
    $('cmp-origin').textContent=intro+' · research case '+short(r.case)+'. Read only.';
    $('cmp-context').textContent=intro+'. Expected loss including fees, lower is better.';
    const list=$('cmp-options');
    list.replaceChildren();
    for(const key of ['skip',...names.keys()]){
      const item=r.options[key][0], card=document.createElement('div');
      const label=document.createElement('span'), cost=document.createElement('strong'), tag=document.createElement('small');
      label.textContent=key==='skip'?'Act now':('Ask '+names.get(key));
      cost.textContent=fraction(item.loss);
      tag.textContent=key==='skip'?skip:'Fee '+item.fee+' included';
      card.classList.toggle('leading',r.options[key].some(x=>x.name===r.selected));
      card.append(label,cost,tag);list.append(card);
    }
    const done=r.status==='RESOLVED', kept=c.action==='KEEP_IMMEDIATE';
    const next=latest.recommend.map(pair).join(' or ');
    $('cmp-title').textContent=(c.history?'History · ':'')+(done?latest.signal+' → '+next:
      kept?'Kept '+skip:!selected?'Equal best choices':r.request?'Best plan · ask '+names.get(first.question):'Act now · '+skip);
    const plan=r.request?'If clear, '+pair(selected.acts.CLEAR)+'. If alert, '+pair(selected.acts.ALERT)+'. ':'';
    $('cmp-reason').textContent=plan+(done?names.get(first.question)+' returned '+latest.signal+'. The plan changed from '+skip+' to '+next+'.':
      kept?'You declined the question.':!selected?'No single winner. No question.':
      r.request?(c.history?'This permission is closed.':'No question sent yet.'):'The immediate choice costs less. No question needed.');
    $('cmp-budget').textContent=r.remaining+' of '+c.slots+' slots left · '+r.cost+' research units used · '+r.cap_remaining+
      ' units left · '+r.sends+' sent. Money spent '+r.financial+'. No purchase.';
    if(c.available){
      $('cmp-question').textContent=c.questions.find(q=>q.name===first.question).prompt;
      $('cmp-ask').textContent='Ask '+names.get(first.question)+' once · '+first.fee+' units';
    }
    $('cmp-source').textContent='Research '+short(r.case)+' · receipt '+short(r.latest.receipt)+' · Home '+short(c.latest)+
      (c.history?' · saved only, no active authority':' · terms until '+new Date(r.until*1000).toLocaleTimeString());
  }
  root.dataset.phase=writing?'busy':phase;
  root.dataset.step=c.action||'empty';
  root.dataset.link=c.latest||'';
}
function renderCatalogue(panel) {
  const nodeId='ordinary-catalogue';
  let box=document.getElementById(nodeId);
  if(!panel){if(box)box.remove();return;}
  const tag=JSON.stringify(panel);
  if(box && box.dataset.row===tag)return;
  if(!box){
    box=element('section');
    box.id=nodeId;
    $('home-trust').after(box);
  }
  box.replaceChildren();
  box.dataset.row=tag;
  box.append(element('h3','Album estimate · local training'));
  box.append(element('p',panel.text));
  const act=(step,details)=>homeAction('estimate',{step,details});
  if(panel.state==='READY'){
    homeButton(box,'Read signed terms and prepare a local request',()=>act('read_catalogue_terms',panel.input));
  }else if(panel.state==='STORED'){
    const claim=element('textarea');
    claim.readOnly=true;
    claim.value=JSON.stringify(panel.claim);
    claim.setAttribute('aria-label','Frozen claim for the approved technical reviewer');
    const reply=element('textarea');
    reply.setAttribute('aria-label','Detached technical decision');
    reply.placeholder='Paste the current signed decision from the admitted reviewer';
    const note=element('p','');
    note.setAttribute('role','alert');
    box.append(claim,reply,note);
    homeButton(box,'Verify decision and examine source',()=>{
      let proof;
      try{proof=JSON.parse(reply.value);}
      catch{note.textContent='Invalid decision JSON. Nothing submitted.';return;}
      note.textContent='';
      return act('return_detached_review',{ticket:panel.ticket,proof});
    });
  }else if(panel.state==='EXAMINED'){
    box.append(element('pre',JSON.stringify(panel.admission,null,2)));
    homeButton(box,'Admit this module for this estimate only',()=>act('admit_reviewed_module',panel.admission));
  }
  if(panel.receipt)box.append(element('p','History receipt '+panel.receipt));
  box.append(element('p','No order or payment.'));
}
let threadCurrent=null,threadBusy=false,threadOwner=null;
let threadArchive=[],threadPaging=false,threadAnchor=null,threadGeneration=0;
let threadLatest=null,threadPolicy=null,threadChanged=false,threadConversation=null,threadModel=null;
function threadVisible(row){return (row.thread||null)===threadCurrent;}
function threadMerge(view){
  if(threadOwner!==view.owner||threadConversation!==view.conversation){
    if(threadOwner!==null){
      $('home-message').value='';
      $('home-files').value='';
      $('home-files').onchange();
    }
    threadOwner=view.owner;
    threadConversation=view.conversation;
    threadModel=null;
    threadArchive=[];
    threadLatest=null;
    threadChanged=false;
    threadPolicy=null;
    threadCurrent=null;
    threadAnchor=null;
    threadGeneration++;
  }
  // Keep the leading edge when another tab advances the 120-message window.
  const first=view.turns[0]?.id,last=threadLatest;
  if(last&&last.turns.length&&first!==last.turns[0].id){
    const cut=last.turns.findIndex(row=>row.id===first);
    if(cut>0){
      const turns=last.turns.slice(0,cut),ids=new Set(turns.map(row=>row.id));
      threadArchive.push({turns,jobs:last.jobs.filter(j=>ids.has(j.turn)),
        contexts:last.contexts,history_before:last.history_before});
    }else if(cut<0){
      // A long-suspended tab has a gap. Page from the current cursor again.
      threadArchive=[];
      threadGeneration++;
    }
  }
  threadLatest={turns:view.turns,jobs:view.jobs,contexts:view.contexts,history_before:view.history_before};
  if(!threadArchive.length)return view;
  const turns=new Map(),jobs=new Map(),contexts={};
  for(const page of [...threadArchive,view]){
    for(const row of page.turns)turns.set(row.id,row);
    for(const job of page.jobs)jobs.set(job.id,job);
    Object.assign(contexts,page.contexts);
  }
  return {...view,turns:[...turns.values()],jobs:[...jobs.values()],contexts,
    history_before:threadArchive[0].history_before};
}
async function threadMore(cursor){
  if(!cursor||threadPaging)return;
  threadPaging=true;
  const generation=threadGeneration;
  $('thread-more').disabled=true;
  try{
    const page=await api('home_history?before='+encodeURIComponent(cursor));
    if(generation!==threadGeneration||page.owner!==state.home.owner||
       page.conversation!==state.home.conversation)return;
    threadArchive.unshift(page);
    homeStamp='';
    renderHome(state.home);
  }catch(e){homeError(new Error('History unavailable. Refresh Green and try again.'));}
  finally{threadPaging=false;$('thread-more').disabled=false;}
}
function threadScope(draft=false){
  const view=state.home,policy=state.work_policy;
  const model=state.profile==='open_estimate'?view.model:state.work_status.model;
  return {conversation:view.conversation,model,owner:view.owner,
    permission:(!draft&&policy?.active)?policy.id:null,previous:threadAnchor,thread:threadCurrent,window:homeWindow};
}
async function threadDigest(value){
  // The scope fields and file keys are emitted in the same order as canonical JSON.
  const source=JSON.stringify(value).replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
  const bytes=new TextEncoder().encode(source);
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
}
function threadDownloads(entry,row,answer){
  if(typeof answer!=='string'||!answer.trim())return;
  const save=(extension,text)=>{
    const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
    const a=document.createElement('a');
    a.download='green-'+row.id.slice(0,16)+'.'+extension;
    a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  };
  homeButton(entry,'Download answer (.txt)',()=>save('txt',answer));
  // Export only an unambiguous rectangular table of plain cells. Never run attachments or code.
  const blocks=[...answer.matchAll(/^`{3}csv[ \t]*\r?\n([\s\S]*?)^`{3}[ \t]*\r?$/gmi)];
  if(blocks.length!==1)return;
  const csv=blocks[0][1].replace(/\r?\n$/,''),rows=csv.split(/\r?\n/).map(line=>line.split(','));
  const plain=cell=>/^-?[0-9]+(?:\.[0-9]+)?$/.test(cell)||/^[\p{L}\p{N}_][\p{L}\p{N}_ .-]*$/u.test(cell);
  // Validate the cell value, but export the original CSV. A plain value
  // contains neither a comma nor a quote. Embedded delimiters remain invalid.
  const acceptedCell=(cell,column)=>{
    if(cell.length>=2&&cell.startsWith('"')&&cell.endsWith('"'))
      return plain(cell.slice(1,-1));
    // Only one literal space after a delimiter, for an unquoted field.
    return plain(column>0&&cell.startsWith(' ')?cell.slice(1):cell);
  };
  if(rows.length>1&&rows[0].length>1&&rows.every(r=>r.length===rows[0].length&&r.every(acceptedCell)))
    homeButton(entry,'Download table (.csv)',()=>save('csv',csv+'\n'));
}
function threadList(view){
  const nav=$('thread-panel');
  if(!nav)return;
  if(threadOwner!==view.owner)threadMerge(view);
  nav.hidden=false;
  const select=id=>{
    if(threadBusy||id===threadCurrent)return;
    if($('home-message').value.trim()||$('home-files').files.length||$('home-inventory-help').open){
      put('home-error','Save or clear your draft, remove selected files and close Create a service before switching.');
      return;
    }
    editInventory();
    threadCurrent=id;
    threadChanged=false;
    $('home-share').checked=false;
    put('home-error','');
    homeStamp='';
    renderHome(state.home);
    $('home-message').focus({preventScroll:true});
    const log=$('home-conversation');
    log.scrollTop=log.scrollHeight;
  };
  $('thread-new').onclick=()=>select(crypto.randomUUID());
  const names=new Map(),recent=new Set();
  for(const row of view.turns){
    if(!row.thread)continue;
    if(!names.has(row.thread))names.set(row.thread,row.text.slice(0,60));
    recent.delete(row.thread);recent.add(row.thread);
  }
  if(threadCurrent&&!names.has(threadCurrent)){
    names.set(threadCurrent,'New conversation');recent.add(threadCurrent);
  }
  const list=$('thread-list'),oldScroll=list.scrollTop;
  const counts=new Map();
  for(const caption of names.values())counts.set(caption,(counts.get(caption)||0)+1);
  list.replaceChildren();
  for(const id of [...Array.from(recent).reverse(),null]){
    const b=document.createElement('button');
    const caption=id?names.get(id):'Original Home';
    b.type='button';b.textContent=caption;
    b.setAttribute('aria-current',String(id===threadCurrent));
    b.title=id?caption+' · '+id.slice(0,8):caption;
    if(id&&(counts.get(caption)>1||caption==='Original Home'))b.textContent=id.slice(0,8)+' · '+caption;
    b.onclick=()=>select(id);
    list.appendChild(b);
  }
  list.scrollTop=oldScroll;
  const more=$('thread-more');
  more.hidden=!view.history_before;
  more.onclick=()=>threadMore(view.history_before);
  const prior=view.contexts?.[threadCurrent||'original']||null;
  const permission=state.work_policy?.active?state.work_policy.id:null;
  const changedContext=prior!==threadAnchor||threadModel!==state.work_status.model;
  if(changedContext||permission!==threadPolicy){
    editInventory();
    $('home-share').checked=false;
    showFileScope();
    if(!threadBusy&&($('home-files').files.length||(changedContext&&$('home-message').value.trim())))threadChanged=true;
  }
  threadModel=state.work_status.model;
  threadPolicy=permission;
  const review=$('thread-review');
  review.hidden=!threadChanged;
  review.onclick=()=>{threadChanged=false;review.hidden=true;$('home-share').checked=false;showFileScope();put('home-error','');};
  const executor=$('thread-executor');
  executor.hidden=!state.work_status;
  if(state.work_status){
    const status=state.work_status.code;
    executor.textContent='Executor · '+state.work_status.model+' · '+
      (status==='PROVIDER_LIMIT'?'provider limit reached':status.toLowerCase().replaceAll('_',' '))+' · Review access';
    executor.onclick=()=>{$('home-session').focus();$('home-session').scrollIntoView({block:'center'});};
  }
  threadAnchor=prior;
  const label=threadCurrent?names.get(threadCurrent):'Original Home';
  put('thread-name',label);
  const parent=prior&&view.turns.find(row=>row.id===prior);
  put('thread-context',prior
    ? 'Next question uses one saved answer · '+prior.slice(0,12)+(parent?' · '+parent.text.slice(0,88):' · Load older messages to see the question.')
    : 'No earlier answer will be included.');
  const bar=$('thread-active'),target=state.active_home_case;
  bar.hidden=!target;
  if(target){
    put('thread-running','Running case · '+target.turn.slice(0,12)+
      (view.turns.some(row=>threadVisible(row)&&row.id===target.turn)?' · here':' · another conversation'));
    $('thread-stop').onclick=()=>sessionAction('stop_case',target);
  }
  if($('svc-review')){
    $('svc-review').disabled=!!threadCurrent;
    $('svc-load').disabled=!!threadCurrent||threadBusy||!view.domains?.local?.draft;
    $('svc-save').disabled=!!threadCurrent;
    $('thread-author').hidden=!threadCurrent;
  }
}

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

function renderPrintClub(s){
  show('mr01',!!s);
  if(!s)return;
  const initial=s.phase==='NEW', q=s.quote;
  const title=initial?'Photo book reprint':s.need.shortfall+' more books needed';
  const money=n=>(n/100).toFixed(2);
  const labels={
    LOCAL:'Calculated on this Mac. This example ends here. External ordering is unavailable.',
    WAITING:'Waiting for a verified training route.',
    LOOKUP:'Checking the directory.',
    REQUESTED:'One quote request recorded. Check for a signed quote without repeating the request.',
    QUOTE_UNKNOWN:'No verified answer to the price request. No booking was made.',
    OFFER:'Review the price and expiry before approving.',
    OVER_BUDGET:'The quote exceeds the available amount. No booking was made.',
    RESERVED:'Local hold recorded. No confirmed delivery.',
    NOT_DISPATCHED:'Stopped before dispatch. The unspent local hold was released.',
    DISPATCHING:'One delivery claimed. Do not send again.',
    UNKNOWN:'No verified receipt. Your hold is preserved. '+(s.read_allowed?'Read the original once.':'Quit and restart this test installation before reading the original.'),
    READ_PENDING:'One original read recorded. Check delivery only. Your hold remains in place.',
    READING:'Checking the original receipt. No second booking.',
    CLOSED:'Original receipt verified. The hold is now a commitment.'
  };
  const reasons={
    OPERATOR_REQUIRED:'This build awaits the operator’s approved directory and delivery route. No lookup or quote was sent.',
    ENROLMENT_REQUIRED:'This buyer needs a current signed admission for the same shop and training channel.',
    NO_PINNED_TRAINING_PROFILE:'This build has no approved external training directory. No lookup or quote was sent.',
    NO_EXTERNAL_TRAINING_SCOPE:'This directory is not approved for the external exercise.',
    PROFILE_NOT_ADMITTED:'The installed directory is not current or could not be verified.',
    NO_UNIQUE_OFFER:'A single current listing is required.',
    NO_HOLD_READ_ROUTE:'The route does not support both booking and receipt recovery.',
    READY_NOT_MATCHED:'The public comparison line is absent or does not match the signed record.',
    NO_VERIFIED_ROUTE:'No verified seller route is available.',
    INTERRUPTED:'The previous check was interrupted.'
  };
  put('mr-stage',s.phase.replaceAll('_',' '));put('mr-title',title);
  put('mr-note',initial?'Calculate the difference on this Mac. No model call or order.':
    s.need.target+' required − '+s.need.available+' ready · PB-47 · Pickup · Next print run. '+
    (labels[s.phase]||'')+(s.reason?' '+(reasons[s.reason]||''):''));
  show('mr-form',initial);show('mr-discover',false);
  for(const k of ['mr-balances','mr-money','mr-proof','mr-counts'])show(k,!initial);
  if(!initial){
    $('mr-brief').value='';
    for(const k of ['free','pending','committed'])put('mr-'+k,money(s.amounts[k]));
    put('mr-counts','Booking dispatch claims: '+s.claims+' · Receipt read claims: '+s.read_claims+' · Delivery checks: '+s.gets+' · No model calls for this case');
    put('mr-case','Local case '+s.case+' · '+s.service);
    put('mr-party','Public buyer reference · '+s.buyer+(s.comparison?' · Matched profile '+s.comparison:''));
    $('mr-events').replaceChildren(...s.events.map(e=>element('li',e.event.replaceAll('_',' ')+(e.proof.storage?' / '+e.proof.storage.replaceAll('_',' '):'')+' · '+money(e.amounts.pending)+' held · '+money(e.amounts.committed)+' committed')));
  }
  show('mr-offer',!!q);
  if(q)put('mr-offer',s.seller+' · '+q.units+' copies · '+money(q.total_minor)+' GAME EUR · Valid until '+new Date(q.expires_utc*1000).toISOString()+' · Quote '+s.document+' · Order '+s.command+(s.original?' · Original '+s.original:''));
  show('mr-approve',s.phase==='OFFER'&&!!q&&Date.now()<q.expires_utc*1000);
  show('mr-read',s.read_allowed===true);
  show('mr-collect',['REQUESTED','READ_PENDING'].includes(s.phase));
  put('mr-collect',s.phase==='REQUESTED'?'Check for the signed price':'Check for the original receipt');
  for(const k of ['local','browse','approve','read','collect'])$('mr-'+k).disabled=writing||!['idle','closed'].includes(state.phase)||!!state.active_home_case;
}
async function printAction(verb,argument){
  const shown=state.pb47;
  if(!shown||writing)return;
  put('mr-error','');
  const ok=await command('home_work',{action:'pb47',value:{window:homeWindow,head:shown.head,verb,argument}});
  if(!ok)put('mr-error',verb==='local'?'Check setup and the exact PB-47 brief.':'No new outcome confirmed. Review the journal before continuing.');
}
$('mr-local').onclick=()=>printAction('local',$('mr-brief').value);
$('mr-browse').onclick=()=>printAction('browse',$('mr-line').value.trim());
$('mr-approve').onclick=()=>printAction('approve',{quote:state.pb47.document,command:state.pb47.command});
$('mr-read').onclick=()=>printAction('read',null);
$('mr-collect').onclick=()=>printAction('collect',null);

// State polling only paints saved data. Every directory operation starts with a click.
const renderSharedDirectory=(()=>{
  let stamp='',draft=null,decision=null;
  const modal=$('sd-decision');
  const directory=()=>state.shared_directory;
  const idle=()=>!writing&&['idle','closed'].includes(state.phase)&&!state.active_home_case;
  const input=id=>$(id).value.trim();
  const error=message=>{put('sd-error',message);if(message)$('sd-error').scrollIntoView({block:'nearest'});};
  function line(parent,text,style){
    const node=element('p',text,style);
    node.dir='auto';
    parent.append(node);
  }
  function button(parent,label,action,readOnly=false){
    const node=element('button',label);
    if(readOnly)node.dataset.readOnly='true';
    node.type='button';node.onclick=action;parent.append(node);
  }
  function filled(...ids){
    for(const id of ids){
      const field=$(id);
      if(!field.reportValidity())return false;
      if(!input(id)){field.focus();error('Please fill in the highlighted field.');return false;}
    }
    return true;
  }
  function validCount(n){return Number.isSafeInteger(n)&&n>0;}
  function quotePolicy(required){
    return required?'The buyer must approve a quote before booking.':'The provider can confirm without a quote.';
  }
  function price(cents){
    const digits=String(cents).padStart(3,'0');
    return digits.slice(0,-2)+'.'+digits.slice(-2)+' GAME EUR';
  }
  function clearDraft(){
    draft=null;
    $('sd-text').value='';
    show('sd-compose',false);
  }
  function compose(target){
    if(draft&&draft.key!==target.key&&input('sd-text')){
      error('Review or discard the current draft before changing the recipient.');
      $('sd-text').focus();
      return;
    }
    if(!draft||draft.key!==target.key){
      clearDraft();
      draft={...target,identity:directory().identity};
      put('sd-heading',target.reply?'Reply in this conversation':'New request');
      put('sd-to',target.label);
      show('sd-units',!target.reply);
      if(!target.reply){
        const d=target.descriptor;
        Object.assign($('sd-amount'),{min:d.minimum,max:d.maximum,value:d.default});
      }
    }
    show('sd-compose',true);error('');$('sd-text').focus();
  }
  async function submit(request){
    if(!idle())return;
    error('');
    const ok=await command('home',{action:'shared_directory',value:{window:homeWindow,...request}});
    if(!ok){
      error('No new result verified. Check your listings and messages before trying again.');
      return;
    }
    if(request.action==='shared_send'||request.action==='shared_reply')clearDraft();
    if(request.action==='shared_publish')$('sd-offer').open=false;
    $('sd-notice').scrollIntoView({block:'nearest'});
  }
  function review(request,label,description,lines){
    if(!idle()||!directory()?.available||modal.open)return;
    error('');
    decision={request,stamp};
    put('sd-decision-title','Review your decision');put('sd-disclosure',description);
    $('sd-preview').replaceChildren();
    for(const text of lines)line($('sd-preview'),text,'sd-body');
    put('sd-submit',label);modal.showModal();
  }
  $('sd-back').onclick=()=>modal.close();
  modal.onclose=()=>{decision=null;};
  $('sd-submit').onclick=()=>{
    const pending=decision;
    decision=null;modal.close();
    if(!idle()||!pending||pending.stamp!==stamp||!directory()?.available){
      error('The directory or your session changed. Review the current details again.');return;
    }
    submit(pending.request);
  };
  $('sd-find').onclick=()=>{
    if(filled('sd-words'))submit({action:'shared_search',words:input('sd-words')});
  };
  $('sd-check').onclick=()=>submit({action:'shared_inbox'});
  $('sd-publish').onclick=()=>{
    if(!filled('sd-title','sd-keywords','sd-description','sd-min','sd-default','sd-max'))return;
    const [minimum,quantity,maximum]=['sd-min','sd-default','sd-max'].map(id=>$(id).valueAsNumber);
    if(![minimum,quantity,maximum].every(validCount)||quantity<minimum||quantity>maximum){
      error('Use positive whole numbers. The default quantity must fall between the minimum and maximum.');return;
    }
    const title=input('sd-title'),keywords=input('sd-keywords'),description=input('sd-description');
    const quote_required=$('sd-quote-required').checked;
    review({action:'shared_publish',title,keywords,description,minimum,maximum,quantity,quote_required},
      'Publish listing','These details and your public identity will appear in the directory.',
      [title,description,'Keywords · '+keywords,'Quantity · '+minimum+'–'+maximum+' · Default '+quantity,
        quotePolicy(quote_required)]);
  };
  $('sd-cancel').onclick=clearDraft;
  $('sd-review').onclick=()=>{
    if(!draft||!filled('sd-text'))return;
    if(!draft.current()){
      error('This listing or conversation changed. Review the latest entry before writing again.');return;
    }
    const text=input('sd-text');
    const lines=[draft.label];
    const request=draft.reply?{action:'shared_reply',case:draft.key,text}:{action:'shared_send',listing:draft.key,text};
    if(!draft.reply){
      if(!filled('sd-amount'))return;
      request.quantity=$('sd-amount').valueAsNumber;
      if(!validCount(request.quantity)){error('Choose a whole number in the available range.');return;}
      lines.push('Quantity · '+request.quantity,quotePolicy(draft.descriptor.quote_required));
    }
    lines.push(text);
    review(request,draft.reply?'Send reply':'Send request',
      'Share this message and your public identity with the recipient through the directory. No payment is made.',lines);
  };
  function listings(s,own){
    const rows=own?s.own:s.results;
    const parent=$(own?'sd-own':'sd-results');
    parent.replaceChildren();
    if(rows.length)parent.append(element('h3',own?'My listings':'Search results'));
    for(const row of rows){
      const card=element('article'),d=row.descriptor;
      const label=element('strong',row.title);
      label.dir='auto';
      card.append(label);
      if(d.description)line(card,d.description,'sd-body');
      line(card,'Keywords · '+row.terms.join(' '));
      line(card,'Quantity · '+d.minimum+'–'+d.maximum+' · Default '+d.default);
      line(card,quotePolicy(d.quote_required));
      line(card,'Seller · '+row.owner+' · Listing · '+row.listing,'sd-ref');
      if(own){
        line(card,({LISTED:'Listed',PENDING:'Pending verification',UNKNOWN:'Listing status unknown',REMOVED:'Removed'})[row.state]||row.state);
        if(['UNKNOWN','PENDING'].includes(row.state))button(card,'Check listing status',
          ()=>submit({action:'shared_status',listing:row.listing}),true);
        if(row.state==='LISTED')button(card,'Withdraw listing',()=>review(
          {action:'shared_withdraw',listing:row.listing},'Withdraw listing',
          'Remove this service from the directory. Past conversations stay in your history.',[row.title,row.listing]));
      }else if(row.owner!==s.identity&&s.sent.some(m=>m.listing===row.listing&&m.status==='UNKNOWN'&&m.body.kind==='REQUEST')){
        line(card,'An earlier request is unresolved. Check the original message below.');
      }else if(row.owner!==s.identity){
        button(card,'Write request',()=>compose({
          key:row.listing,reply:false,descriptor:d,label:row.title+' · Seller '+row.owner+' · Listing '+row.listing,
          current:()=>directory().results.some(r=>r.listing===row.listing&&r.owner===row.owner)
        }));
      }else line(card,'Your listing');
      parent.append(card);
    }
  }
  function quoteEntry(card,request,details){
    const label=element('label','Total in GAME EUR for all '+request.body.quantity+' units','sd-quote-entry');
    const field=element('input');
    Object.assign(field,{type:'text',inputMode:'decimal',maxLength:18,placeholder:'97.20',required:true,autocomplete:'off'});
    label.append(field);card.append(label);
    button(card,'Review quote',()=>{
      // Accept either decimal separator. Convert the digits directly to integer cents.
      const match=/^(\d+)(?:[.,](\d{1,2}))?$/.exec(field.value.trim());
      const cents=match&&Number(match[1]+(match[2]||'').padEnd(2,'0'));
      field.setCustomValidity(validCount(cents)?'':'Enter a positive total with up to two decimal places.');
      if(!field.reportValidity())return;
      review({action:'shared_quote',case:request.case,total_minor:cents},'Send quote',
        'Send one total for this request. Wait for the buyer to approve it before confirming the reservation.',
        [...details,'Total · '+price(cents)]);
    });
  }
  function booking(card,s,items,label){
    const requests=items.filter(i=>i.row.body.kind==='REQUEST');
    if(requests.length!==1)return;
    const {row:request,incoming:selling}=requests[0];
    const peer=selling?request.sender:request.recipient;
    const own=s.own.find(r=>r.listing===request.listing&&r.owner===s.identity);
    if(selling&&(!own||peer===s.identity))return;
    const listing=own||s.results.find(r=>r.listing===request.listing);
    const needsQuote=request.quote_required??listing?.descriptor.quote_required;
    const related=items.filter(i=>i.row.listing===request.listing&&
      (i.incoming?i.row.sender:i.row.recipient)===peer);
    const offers=related.filter(i=>i.incoming!==selling&&i.row.body.kind==='MESSAGE'&&i.row.body.quote);
    const quote=offers.length===1?offers[0].row:null;
    const terms=quote?.body.quote;
    const matched=terms&&terms.request===request.id&&terms.quantity===request.body.quantity&&
      terms.currency==='GAME_EUR'&&validCount(terms.total_minor);
    const accepted=matched&&related.find(i=>i.incoming===selling&&i.row.body.kind==='MESSAGE'&&
      i.row.body.accept===quote.id)?.row;
    const confirmation=related.find(i=>i.incoming!==selling&&i.row.body.kind==='CONFIRMED')?.row;
    const details=[label,'Listing · '+request.listing,'Quantity · '+request.body.quantity,request.body.text];
    if(matched){
      const total='Quoted total · '+price(terms.total_minor)+' for '+terms.quantity+' units';
      line(card,total,'sd-price');
      details.push(total,'Quote · '+quote.id);
    }
    if(confirmation){
      if(!selling&&confirmation.body.request===request.id&&confirmation.body.quantity===request.body.quantity
        &&(needsQuote===false||(accepted&&confirmation.body.approval===accepted.id))){
        line(card,'Reservation confirmed · Signed receipt '+confirmation.id,'sd-title');
      }
      return;
    }
    if(needsQuote!==false&&!accepted){
      if(matched&&!selling)button(card,'Approve quote',()=>review(
        {action:'shared_approve',case:request.case,quote:quote.id},'Approve this total',
        'Approve this quote and ask the provider to confirm the reservation. No payment is made.',details));
      else if(matched)line(card,quote.status==='UNKNOWN'?'Quote delivery is uncertain.':'Waiting for the buyer to approve the quote.');
      else if(offers.length||needsQuote!==true)line(card,'Quote details are incomplete. Check for messages.');
      else if(selling)quoteEntry(card,request,details);
      else if(request.status==='DELIVERED')line(card,'Request delivered. Waiting for a quote.');
      return;
    }
    if(selling){
      if(accepted)line(card,'The buyer approved this total.');
      button(card,'Confirm reservation',()=>review({action:'shared_confirm',case:request.case},
        'Confirm and send','Send the buyer a reservation confirmation. This does not collect payment.',details));
    }else if((accepted||request).status==='DELIVERED'){
      line(card,'Waiting for the provider’s signed confirmation.');
    }
  }
  function conversations(s){
    const board=$('sd-threads'),threads=new Map();
    board.replaceChildren();
    for(const [rows,incoming] of [[s.inbox,true],[s.sent,false]]){
      for(const row of rows){
        if(!threads.has(row.case))threads.set(row.case,[]);
        threads.get(row.case).push({row,incoming});
      }
    }
    if(!threads.size)line(board,'No saved messages yet.');
    for(const [key,items] of threads){
      const first=items[0].row,peer=items[0].incoming?first.sender:first.recipient;
      const card=element('article');
      const listing=[...s.own,...s.results].find(v=>v.listing===first.listing);
      if(listing)line(card,listing.title,'sd-title');
      const label='Contact · '+peer+' · Case · '+key;
      line(card,label,'sd-ref');
      line(card,'Listing · '+first.listing,'sd-ref');
      const sentRequest=items.find(i=>!i.incoming&&i.row.body.kind==='REQUEST')?.row;
      const receipt=sentRequest&&items.find(i=>i.incoming&&i.row.body.kind==='CONFIRMED'
        &&i.row.listing===sentRequest?.listing&&i.row.sender===sentRequest.recipient)?.row;
      if(!receipt&&sentRequest?.status==='UNKNOWN')line(card,'Delivery is uncertain. Check for messages before retrying the original request.');
      // The inbox cursor orders received items only. Show the signed booking chain in causal order.
      const rank=({row:{body}})=>body.kind==='REQUEST'?0:body.quote?1:body.accept?2:body.kind==='CONFIRMED'?3:4;
      items.sort((a,b)=>rank(a)-rank(b)
        ||(a.row.sequence??Number.MAX_SAFE_INTEGER)-(b.row.sequence??Number.MAX_SAFE_INTEGER));
      for(const {row,incoming} of items){
        const bubble=element('div','',incoming?'sd-in':'sd-out');
        const body=row.body;
        const prefix=incoming?'Received':'You';
        const kind=body.quote?'Quote':body.accept?'Quote approval':
          ({REQUEST:'Request',REPLY:'Reply',CONFIRMED:'Reservation confirmation'})[body.kind]||'Message';
        bubble.append(element('strong',prefix+' · '+kind+(body.quantity?' · Quantity '+body.quantity:'')));
        if(body.text)line(bubble,body.text,'sd-body');
        if(row.status)bubble.append(element('small',row.status.replaceAll('_',' ')));
        if(!incoming&&row.status==='UNKNOWN'&&!(receipt&&row.id===sentRequest.id)){
          button(bubble,'Retry original message',()=>review({action:'shared_retry',id:row.id},
            'Retry this document','Delivery is uncertain. Submit the same signed document with the same identifier.',
            [label,'Document · '+row.id,kind,body.quantity?'Quantity · '+body.quantity:'',
              body.quote&&validCount(body.quote.total_minor)?price(body.quote.total_minor):'',body.text]));
        }
        card.append(bubble);
      }
      button(card,'Reply',()=>compose({key,reply:true,label,
        current:()=>directory().sent.some(r=>r.case===key&&r.recipient===peer)
          ||directory().inbox.some(r=>r.case===key&&r.sender===peer)}));
      booking(card,s,items,label);
      board.append(card);
    }
  }
  return function(s){
    show('sd-home',!!s);
    if(!s)return;
    const enabled=idle(),needsSetup=state.phase==='unconfigured';
    put('sd-badge',needsSetup?'Set up Home':s.available?'Messaging supported':'Check connection');
    put('sd-identity',s.identity||'Available after setup');
    put('sd-connection',needsSetup?'Set up this Green installation first.':
      !enabled?(writing?'Working…':'Finish the active Home task first.'):
      s.available?'':'Shared messaging is unavailable or unsupported. Search or check for messages to test the connection.');
    if($('sd-notice').textContent!==s.notice)put('sd-notice',s.notice);
    const next=JSON.stringify([s.identity,s.available,s.own,s.results,s.inbox,s.sent]);
    if(stamp!==next){
      if(draft&&draft.identity!==s.identity)clearDraft();
      stamp=next;
      listings(s,false);listings(s,true);conversations(s);
    }
    for(const b of $('sd-home').querySelectorAll('button')){
      if(['sd-cancel','sd-back'].includes(b.id))continue;
      b.disabled=!enabled||(!s.available&&!['sd-find','sd-check'].includes(b.id)&&!b.dataset.readOnly);
    }
  };
})();

function renderHome(view){
  renderSharedDirectory(state.shared_directory);
  renderPrintClub(state.pb47);
  renderMarketEntry(view);
  renderCatalogue(view?.catalogue_window);
  if(view?.comparison){renderComparison(view);return;}
  if(!view)return;
  renderStock(view.supplier,view.stock);
  renderDomains(view.domains);
  put('home-actor','Personal owner · '+view.owner.slice(0,12));
  put('home-trust',view.directory?'Pinned directory · '+view.directory.slice(0,16):'Choose a directory for service discovery.');
  put('home-service-status',view.serving?'Responder running · revision '+view.service.revision+
    ' · listing '+(view.service.list?'on':'off')+' · direct reads '+(view.service.release?'on':'off'):(view.withdrawal_pending?'Responder stopped · directory withdrawal pending.':'Responder stopped or permission expired.'));
  if(view.lab){
    const l=view.lab;
    put('home-lab-status',l.running?(l.role==='station'?'Visitor connected':'Laboratory running'):
      l.waiting?'Waiting for trusted public roster':l.policy?'Stopped · last policy '+l.policy.role+' · listing '+l.policy.list+' · release '+l.policy.release:'Stopped');
    $('home-lab-card').value=l.card?JSON.stringify({card:l.card,until:l.until}):'';
    $('home-lab-ask').disabled=!(l.running&&l.role==='station');
    $('home-lab-enroll').disabled=!l.waiting;
    $('home-lab-stop').disabled=!(l.running||l.waiting||l.role);
    for(const name of ['home-lab-visitor','home-lab-provider'])$(name).disabled=Boolean(l.role);
  }
  $('home-lookup-stop').disabled=!view.lookup;
  const policy=state.work_policy;
  const ws=state.work_status;
  renderSession(ws,policy);
  const authorPermission=Boolean(policy?.active);
  const authorIdle=['idle','closed'].includes(state.phase);
  view=threadMerge(view);
  const stamp=JSON.stringify([view.owner,view.conversation,ws.model,state.active_home_case,view.contexts,view.history_before,ws.code,policy?.id,authorPermission,authorIdle,view.turns,view.carts,view.jobs,view.stock?.managed,view.stock?.deliveries.map(row=>row.receipt_sha256),view.menu_reads,view.domains?.services,view.domains?.recovery,state.shared_world?.role]);
  if(stamp===homeStamp)return;
  homeStamp=stamp;
  const log=$('home-conversation'),choices=$('home-search-choice');
  log.replaceChildren();choices.replaceChildren();
  threadList(view);
  for(const row of view.turns){
    if(!threadVisible(row))continue;
    const entry=element('article');entry.dataset.turn=row.id;entry.append(element('strong',row.text));
    if(row.previous_personal)entry.append(element('small','Uses saved answer · '+row.previous_personal.slice(0,12)));
    if(row.document){
      const source=row.offers[0];entry.append(element('p',source.owner+' · saved signed menu · revision '+row.document.revision+
        ' · received '+new Date(row.observed_ns/1e6).toLocaleString()));
      const list=element('ul');
      for(const item of row.document.items)list.append(element('li',item.item+' · '+(item.unit_price_minor/100).toFixed(2)+' GAME EUR'+(item.available?'':' · unavailable')));
      entry.append(list);
      const quantities=new Map();
      for(const item of row.document.items.filter(i=>i.available)){
        const label=element('label',item.item+' quantity');
        const input=element('input');
        input.type='number';input.min=0;input.max=6;input.value=0;
        input.dataset.homeItem=item.item;label.append(input);entry.append(label);
        quantities.set(item.item,input);
      }
      homeButton(entry,'Review this basket',()=>homeAction('quote',{turn:row.id,
        quantities:Object.fromEntries(Array.from(quantities).map(([k,v])=>[k,Number(v.value)]).filter(([,v])=>v>0))}));
    } else {
      const messages={LAB_DOCUMENT:row.document_text+' · verified document '+row.document_id,LAB_REQUEST:'Signed eligibility document requested.',LAB_UNAVAILABLE:'Document unavailable · '+row.reason,HOME_MESSAGE:'Private Home message',NO_MATCH:'No matching public service was found.',CHOOSE_SERVICE:'Choose a service to read its document.',
        READ_UNAVAILABLE:({'public_responder_unreachable':'The seller is offline.','public_directory_unreachable':'The directory is offline.',
          'public_directory_setup_required':'Directory connection is needed for service discovery.',
          'public_lookup_permission_required':'This read requires current public lookup permission.',
          'public_service_stopped':'The seller stopped serving. Its last menu remains in history.',
          'public_read_not_granted':'The seller has not permitted this read.',
          'public_previous_service_withdrawn':'This seller is no longer listed. Its last menu remains in history.'})[row.reason]||row.reason};
      entry.append(element('p',messages[row.status]||row.status));
    }
    const role=state.shared_world?.role;
    for(const actor of ['personal',...(role&&['bank','customer','pizzeria'].includes(role)?[role]:[])]){
      const job=(view.jobs||[]).find(j=>j.turn===row.id&&j.actor===actor);
      if((actor!=='personal'||row.status!=='HOME_MESSAGE')&&!job)homeButton(entry,actor==='personal'?'Ask my personal Green':'Ask as '+actor,
        ()=>command('home_work',{action:'ask',value:{turn:row.id,actor}}));
      if(job){
        const stopped=job.state==='OWNER_STOPPED';
        caseActions(entry,job,row,view,actor);
        if(stopped){
          entry.append(element('p','Stop recorded. No further sends for this case. Any pending delivery stays on its original attempt.'));
          continue;
        }
        if(job.state==='INTENT_REQUIRED')renderIntent(entry,job);
        else if(job.contracts)renderTerms(entry,job);
        else if(['READING_SUPPLIER_DOCUMENT','SUPPLIER_DOCUMENT_UNAVAILABLE','SUPPLIER_DOCUMENT_VERIFIED'].includes(job.state))
          renderHomeDelivery(entry,view,job);
        else {
          const labels={AUTHOR_PERMISSION_REQUIRED:'Ready for owner permission',AUTHOR_IN_PROGRESS:'Authoring is in progress or interrupted',
            AUTHOR_CHECK_REQUIRED:'Original author outcome needs checking',AUTHOR_CONTINUATION_REQUIRED:'Author stopped · a new author attempt is available',
            AUTHOR_REVISION_REQUIRED:'Exam refused · review the recorded counterexample',
            AUTHOR_CANDIDATE:'Exam passed · waiting for your admission',AUTHOR_ADMITTED:'Exact version admitted'};
          entry.append(element('p',(actor==='personal'?'Personal Green · owner':actor)+' · '+
            (labels[job.state]||job.state)+(job.reason?' · '+job.reason:'')));
        }
        for (const refusal of job.refusals || []) {
          const feedback=refusal.feedback;
          entry.append(element('p','Architect returned incomplete evidence for '+feedback.missing.map(m=>m.field).join(', ')+'.'));
          const details=element('details'); details.append(element('summary','Refusal receipt'),element('pre',JSON.stringify(feedback,null,2))); entry.append(details);
        }
        if(job.reason==='home_correction_budget')entry.append(element('p','The refusal was saved. The remaining permission cannot fund a three-attempt correction.'));
        if(job.reason==='home_correction_incomplete')entry.append(element('p','The corrected proposal was also incomplete. Both refusals are saved.'));
        if(job.state==='WAITING_FOR_RECONCILIATION'){
          entry.append(element('p','An earlier delivery is unresolved. Review its original receipt first.'));

        }
        if(job.state==='CLARIFICATION_REQUIRED'){
          entry.append(element('p','Clarify what you want in this conversation. To create a shop, provide a compatible one-item inventory.'));
          homeButton(entry,'Continue with inventory',()=>{
            const message=$('home-message');
            editInventory();if(!message.value)message.value=row.text;
            $('home-inventory-help').open=true;
            $('home-files').focus();
          });
        }

        if(job.reuse)entry.append(element('p',job.reuse.use));
        if(job.authorship){
          const a=job.authorship;
          const domain=a.schema==='green.home_domain_authoring.v01';
          if(a.reuse)entry.append(element('p',a.reuse.use));
          entry.append(element('p',domain?a.what.behavior:a.what.behavior+' Recipient: '+a.what.recipient+'.'));
          if(domain&&job.state==='AUTHOR_IN_PROGRESS')entry.append(element('p','The author is preparing a candidate.'));
          if(domain&&job.state==='AUTHOR_PERMISSION_REQUIRED')entry.append(element('p','Authorize the child author to prepare a package for this case.'));
          const spec=element('details');spec.append(element('summary','Author Work and source'),element('pre',JSON.stringify({what:a.what,how:a.how,source:a.source},null,2)));entry.append(spec);
          for(const r of a.attempts){
            entry.append(element('p','Revision '+r.request.revision+' · '+(r.exam.passed?'Exam passed':'Exam refused · '+r.exam.reason)));
            if(domain){
              const c=r.exam.counterexample;
              if(c)entry.append(element('p','Exam found a mismatch. Stock lots '+c.quantities.join(', ')+
                ' · requested '+c.requested+' · returned '+c.actual+' · expected '+c.expected+'.'));
              if(r.exam.passed){
                const d=r.implementation.descriptor;
                entry.append(element('p','Candidate '+r.implementation.version+' · '+r.implementation.name+' · '+r.package_sha256.slice(0,12)));
                entry.append(element('p','Visitors can read current stock. A designated visitor can reserve one unit at a time.'));
              }
            }
            const details=element('details');details.append(element('summary','Source return and exam'),element('pre',JSON.stringify(r,null,2)));entry.append(details);
          }
          for(const stop of a.stops||[]){
            const message={UNUSABLE_CANDIDATE:'The author returned a package Green could not examine.',
              BEFORE_SUBMISSION:'The author stopped before submitting the task.',
              CHECK_ORIGINAL_CLOSURE:'Green needs to check how the original task closed.',
              UNRESOLVED_SUBMISSION:'The original submission has an unresolved delivery. Green will not send it again.',
              AUTHOR_TASK_STOPPED:'The author task stopped without an examinable candidate.'};
            entry.append(element('p',message[stop.kind]||stop.kind));
            const details=element('details');
            details.append(element('summary','Original author attempt and receipt'),element('pre',JSON.stringify(stop,null,2)));
            entry.append(details);
          }
          if(domain&&['AUTHOR_IN_PROGRESS','AUTHOR_CHECK_REQUIRED'].includes(job.state)){
            if(job.state==='AUTHOR_IN_PROGRESS')entry.append(element('p','If an earlier session stopped, check its saved attempt after this workspace is idle.'));
            if(job.checked_attempt)entry.append(element('p','Last check: '+(job.checked_attempt.rows.some(r=>['UNKNOWN','PENDING'].includes(r.outcome))?
              'delivery remains unresolved. No new request was sent.':'no new request was sent.')));
            if(authorIdle)homeButton(entry,'Check original author attempt',()=>homeAction('supplier_author_check',{turn:row.id}));
          }
          if(['AUTHOR_PERMISSION_REQUIRED','AUTHOR_REVISION_REQUIRED','AUTHOR_CONTINUATION_REQUIRED'].includes(job.state)){
            if(domain&&!authorPermission){
              entry.append(element('p','Set a current owner work permission with remaining model attempts to continue this case.'));
              homeButton(entry,'Review my work permission',()=>{$('home-work').open=true;$('home-work-limit').focus();});
            }else if(authorIdle)homeButton(entry,job.state==='AUTHOR_CONTINUATION_REQUIRED'?'Continue authoring in this case':
              a.attempts.length?'Authorize one author revision':'Authorize one author Work',
              ()=>homeAction('supplier_author_start',{turn:row.id,work:a.next_work}));
          }
          if(job.state==='AUTHOR_CANDIDATE'){
            const r=a.attempts.at(-1);
            homeButton(entry,domain?'Admit this exact domain package':'Admit this exact supplier version',
              ()=>homeAction('supplier_author_install',{turn:row.id,digest:domain?r.package_sha256:r.implementation.archive_sha256}));
          }
          if(job.state==='AUTHOR_ADMITTED'){
            entry.append(element('p','Admitted by '+a.admission.owning_root+'.'));
            if(domain){
              const pkg=view.domains?.previews?.find(x=>x.id===a.admission.id);
              const live=view.domains?.services?.find(s=>s.id===a.admission.id);
              const listing=pkg&&view.domains.recovery?.find(x=>x.domain===pkg.implementation.domain);
              if(listing){
                entry.append(element('p',listing.name+' · '+firstStatus[listing.status]));
                homeButton(entry,'Manage public listing',()=>firstOpen(null));
              }else if(live){
                entry.append(element('p',live.serving?'Serving · revision '+live.revision:'Service stopped or expired.'));
              }else{
                if(pkg&&firstEligible(pkg,view.domains))
                  homeButton(entry,'Set public terms',()=>firstOpen(pkg.id));
                homeButton(entry,'Set up local service access',localPanel);
              }
            }else entry.append(element('p','Select Activate in Supplier packages, then start the supplier.'));
          }
        }
        if(job.state==='ANSWER_SAVED'){
          entry.append(element('p',job.statement));
          threadDownloads(entry,row,job.statement);
          if(job.uncertainty)entry.append(element('p',job.uncertainty));
        }
      }
    }
    if(['DOCUMENT_RECEIVED','READ_UNAVAILABLE','NO_MATCH','CHOOSE_SERVICE'].includes(row.status)){
      const evidence=element('pre');evidence.hidden=true;
      homeButton(entry,'Read original menu evidence',async()=>{
        const value=await api('home',{action:'menu_evidence',value:row.id});
        evidence.textContent=JSON.stringify(value,null,2);evidence.hidden=false;
      });
      entry.append(evidence);
    }
    if(row.document){
      const offer=row.offers[0];
      const pending=(view.menu_reads||[]).find(r=>r.subject.signer===offer.signer);
      if(pending)entry.append(element('p','Fresh read in progress or unconfirmed · operation '+pending.id+
        '. This case will show its recorded outcome when available.'));
      else homeButton(entry,'Request fresh menu',()=>homeAction('select',{turn:row.id,offer:offer.id,request:crypto.randomUUID()}));
    }
    log.append(entry);
    if(row===view.turns[view.turns.length-1]&&row.status==='CHOOSE_SERVICE')
      for(const offer of row.offers)homeButton(choices,offer.owner+' · '+offer.signer.slice(0,10),()=>homeAction('select',{turn:row.id,offer:offer.id,request:crypto.randomUUID()}));
  }
  const carts=$('home-carts');carts.replaceChildren();
  for(const cart of (threadCurrent?[]:view.carts||[])){
    const node=element('article');
    node.dataset.cart=cart.id;
    const names=Object.entries(cart.quantities).map(([name,q])=>q+' × '+name).join(', ');
    node.append(element('strong',names+' · '+(cart.amount_minor/100).toFixed(2)+' GAME EUR'),
      element('p','Seller '+cart.seller.slice(0,12)+' · revision '+cart.revision+' · '+cart.state));
    if(cart.state==='BUYER_ADMISSION_REQUIRED'||cart.state==='SELLER_SALE_LINK_REQUIRED'){
      node.append(element('p',cart.state==='BUYER_ADMISSION_REQUIRED'?'A buyer admission for this sale and its bank terms is required.':'The merchant must link this listing to an active sale.'));
      homeButton(node,'Check sale admission',()=>homeAction('resume',cart.id));
    }
    const choices={READY_TO_CONFIRM:['Confirm this purchase','confirm'],BANK_DELIVERY_UNKNOWN:['Read original payment','reconcile'],
      STOCK_RESERVATION_UNKNOWN:['Read original stock reservation','reconcile'],PAYMENT_CONFIRMED:['Request kitchen ticket','ticket']};
    if(choices[cart.state]){const [caption,action]=choices[cart.state];homeButton(node,caption,()=>homeAction(action,cart.id));}
    if(['STOCK_RESERVATION_UNKNOWN','STOCK_REFUSED','STOCK_RESERVED_NO_PAYMENT'].includes(cart.state))
      node.append(element('p','Order '+cart.order_id+' · '+({STOCK_RESERVATION_UNKNOWN:'Waiting for the original reservation receipt.',
        STOCK_REFUSED:'Insufficient mushroom portions.',STOCK_RESERVED_NO_PAYMENT:'Reserved. No payment was sent.'})[cart.state]));
    if(cart.result)node.append(element('p',cart.result.order_id+' · '+cart.result.ticket));
    if(cart.reason)node.append(element('p',cart.reason));
    if(cart.revised_turn){
      const text=cart.missing_items.length?'Unavailable: '+cart.missing_items.join(', '):
        'Revised basket total: '+(cart.revised_amount_minor/100).toFixed(2)+' GAME EUR.';
      node.append(element('p',text));
      homeButton(node,'Show revised menu',()=>log.querySelector('[data-turn="'+cart.revised_turn+'"]')?.scrollIntoView());
    }
    carts.append(node);
  }
  log.scrollTop=log.scrollHeight;
}
$('home-lookup-stop').onclick=()=>homeAction('stop_lookup',null);
$('home-directory-save').onclick=()=>{try{homeAction('trust',{card:JSON.parse($('home-directory').value),minutes:Number($('home-lookup-minutes').value)});}catch(e){homeError(e);}};
$('home-service-start').onclick=()=>{
  try{
    const items=$('home-service-menu').value.trim().split(/\n/).map(line=>{
      const pair=line.split('|').map(s=>s.trim());
      if(pair.length!==2||!/^\d+$/.test(pair[1]))throw Error('Use one item | integer minor price per line.');
      return {item:pair[0],unit_price_minor:Number(pair[1]),available:true};
    });
    homeAction('publish',{owner:$('home-service-label').value.trim(),terms:$('home-service-terms').value.trim(),
      items,list:$('home-list').checked,release:$('home-release').checked,duration_minutes:Number($('home-duration').value)});
  }catch(e){homeError(e);}
};
$('stock-package-preview').onclick=async()=>{
  try{
    const file=$('stock-package-file').files[0];
    if(!file||file.size===0||file.size>32768)throw Error('Choose a local supplier archive up to 32 KiB.');
    const bytes=new Uint8Array(await file.arrayBuffer());
    await homeAction('stock_package_preview',btoa(String.fromCharCode(...bytes)));
  }catch(error){homeError(error);}
};
for(const op of ['exam','admit'])$('stock-package-'+op).onclick=()=>{
  const candidate=state.home.supplier.packages.preview;
  if(candidate)homeAction('stock_package_'+op,candidate.archive_sha256);
};
$('stock-package-activate').onclick=()=>homeAction('stock_package_activate',$('stock-package-select').value);
for(const role of ['supplier','kitchen'])$('stock-'+role).onclick=()=>homeAction('stock_'+role,{
  minutes:Number($('stock-minutes').value),list:$('stock-list').checked,release:$('stock-release').checked});
$('stock-enroll').onclick=()=>{try{homeAction('stock_enroll',JSON.parse($('stock-roster').value));}catch(e){homeError(e);}};
for(const op of ['issue','manage','stop','revoke_release'])$('stock-'+op).onclick=()=>homeAction('stock_'+op,null);
$('stock-receive').onclick=async()=>{
  const key=receiveKey(state.home.supplier.receive_provider);
  const id=sessionStorage.getItem(key)||crypto.randomUUID();
  sessionStorage.setItem(key,id);
  if(await homeAction('stock_receive',id)){
    const op=id.replaceAll('-','').toLowerCase();
    const row=state.home.supplier.receive_journal.find(r=>r.id===op);
    if(row&&(['NOT_SENT','REFUSED','VERIFIED'].includes(row.state)||
              (row.delivery&&await homeAction('stock_receive_check',op)))){
      sessionStorage.removeItem(key);
    }
  }
};
$('stock-order-new').onclick=()=>{$('stock-order-id').value=crypto.randomUUID();};
$('stock-order').onclick=()=>{
  const id=$('stock-order-id').value.trim();
  if(!id){homeError(Error('Enter an order ID or generate one.'));return;}
  homeAction('stock_order',id);
};
$('stock-order-receipt').onclick=async()=>{
  const proof=$('stock-order-proof');
  proof.hidden=true;
  try{
    const receipt=await api('home',{action:'stock_order_receipt',value:$('stock-order-id').value.trim()});
    proof.textContent=JSON.stringify(receipt,null,2);proof.hidden=false;
  }catch(e){homeError(e);}
};
for(const role of ['provider','visitor'])$('home-lab-'+role).onclick=()=>homeAction('lab_'+role,
  {minutes:Number($('home-lab-minutes').value),list:$('home-lab-list').checked,release:$('home-lab-release').checked});
$('home-lab-enroll').onclick=()=>{try{homeAction('lab_enroll',JSON.parse($('home-lab-roster').value));}catch(e){homeError(e);}};
$('home-lab-stop').onclick=()=>homeAction('lab_stop',null);
$('home-lab-ask').onclick=async()=>{
  const b=$('home-lab-ask');b.disabled=true;
  const days=Number($('home-lab-days').value),key='green.lab.pending.'+state.home.owner;
  const prior=JSON.parse(sessionStorage.getItem(key)||'null');
  const id=prior?.days===days?prior.id:crypto.randomUUID();
  sessionStorage.setItem(key,JSON.stringify({days,id}));
  if(await homeAction('lab_ask',{days,submission_id:id}))sessionStorage.removeItem(key);
};
$('home-service-stop').onclick=()=>homeAction('stop',null);
function showFileScope(){
  const files=Array.from($('home-files').files);
  const selected=files.map(f=>f.name+' ('+f.size+' bytes)').join(', ');
  const allowed=$('home-share').checked&&state?.work_policy?.active&&state.work_status.code==='READY';
  put('thread-files',!files.length?'No files selected.':
      (allowed?'Send includes these files once · ':'Local selection · ')+selected);
}
function clearDraftReview(){
  if(!$('home-message').value.trim()&&!$('home-files').files.length){
    threadChanged=false;
    $('thread-review').hidden=true;
  }
}
$('home-message').addEventListener('input',()=>{
  $('home-share').checked=false;
  showFileScope();
  clearDraftReview();
});
$('home-share').onchange=showFileScope;
$('home-files').onchange=()=>{
  $('home-share').checked=false;
  show('home-share-note',!!$('home-files').files.length);
  showFileScope();
  clearDraftReview();
};
$('home-ask').onclick=()=>submitHome(false);
$('home-save').onclick=()=>submitHome(true);
function canSend(){
  // The separate estimate desk labels this button "Save local draft".
  // Its local intake never authorizes a model operation.
  if(state.profile==='open_estimate')return !state.home.case&&!state.home.closing&&!state.home.cold;
  return state.work_status?.code==='READY'&&state.work_policy?.active&&!state.active_home_case;
}
function updateSend(){
  $('home-ask').disabled=writing||threadBusy||!canSend();
}
async function submitHome(draft){
  if(threadBusy||writing)return;
  if(!draft&&!canSend())return put('home-error','Review access before sending. You can save a local draft.');
  threadBusy=true;
  const activeThread=threadCurrent,scope=threadScope(draft);
  const message=$('home-message'),picker=$('home-files'),check=$('home-share');
  const controls=[message,picker,check,$('home-ask'),$('home-save')];
  const previous=controls.map(el=>el.disabled);
  try{
    if(!draft&&threadChanged)throw Error('Review the updated context and permission for this draft before sending.');
    if(!draft&&$('home-inventory-help').open)throw Error('Close Create a service to ask a personal question.');
    editInventory();
    const text=message.value.trim();
    if(!text)throw Error('Enter a message.');
    const attached=Array.from(picker.files);
    if(attached.length>3||attached.some(f=>f.size>16384))throw Error('Use up to three text files, 16 KiB each. The fourth task source holds this conversation.');
    if(attached.length&&!draft&&!check.checked)throw Error('Review file sharing or save a local draft.');
    controls.forEach(el=>el.disabled=true);
    const files=await Promise.all(attached.map(async f=>({content:btoa(String.fromCharCode(...new Uint8Array(await f.arrayBuffer()))),name:f.name})));
    const key='green.home.pending.'+scope.owner+'.'+homeWindow+'.'+draft+'.'+(activeThread||'original');
    const digest=await threadDigest([scope,text,files]);
    const prior=JSON.parse(sessionStorage.getItem(key)||'null');
    const submission_id=prior?.digest===digest?prior.id:crypto.randomUUID();
    const share=files.length&&!draft?await threadDigest([scope,submission_id,text,files]):null;
    if(JSON.stringify(scope)!==JSON.stringify(threadScope(draft))||(share&&!check.checked)||(!draft&&!canSend()))
      throw Error('The answer or work permission changed. Review the question again.');
    sessionStorage.setItem(key,JSON.stringify({digest,id:submission_id}));
    if(await homeAction(draft?'draft':'ask',{text,files,submission_id,share,scope,...(activeThread?{thread:activeThread}:{})})){
      sessionStorage.removeItem(key);
      if(activeThread===threadCurrent&&scope.owner===state.home.owner){
        message.value='';picker.value='';picker.onchange();put('home-error','');
        threadChanged=false;$('thread-review').hidden=true;
        $('home-conversation').scrollTop=$('home-conversation').scrollHeight;
      }
    }else{
      check.checked=false;
      put('home-error','Your draft is still here. Check the original in history before sending anything else. No automatic retry.');
    }
  }catch(e){homeError(e);}finally{
    controls.forEach((el,i)=>el.disabled=previous[i]);
    threadBusy=false;
    updateSend();
    showFileScope();
  }
};

$('home-link-sale').onclick=()=>homeAction('link_sale',null);
$('home-publish-sale').onclick=()=>homeAction('publish_sale',{
  owner:$('home-service-label').value.trim(),terms:$('home-service-terms').value.trim(),
  list:$('home-list').checked,release:$('home-release').checked,duration_minutes:Number($('home-duration').value)
});

$('home-local-room').onclick=()=>{localOperatorRoom=true;go('room');render();};

$('home-install').onclick=setupHome;
$('home-check').onclick=()=>sessionAction('check',null);
$('home-connect').onclick=()=>sessionAction('connect',null);
function ownerLimit(id){
  const input=$(id);
  if(input.value==='')return null;
  return input.valueAsNumber;
}
$('home-work-allow').onclick=()=>{
  for(const id of ['home-work-limit','home-work-minutes']){
    const n=ownerLimit(id);
    $(id).setCustomValidity(n!==null&&!Number.isSafeInteger(n)?'Use a whole number or leave blank.':'');
    if(!$(id).reportValidity())return;
  }
  sessionAction('enable',{previous:state.work_policy?.id??null,owner:state.home.owner,
    window:homeWindow,model:state.work_status.model,
    minutes:ownerLimit('home-work-minutes'),attempts:ownerLimit('home-work-limit'),
    purpose:$('home-work-role').checked?'CURRENT_ROLE_AND_PERSONAL_INFORMATION':'PERSONAL_INFORMATION'});
};
$('home-work-stop').onclick=()=>sessionAction('stop',state.work_policy?.id);
for(const id of ['home-work-limit','home-work-minutes','home-work-role'])$(id).oninput=()=>{
  $(id).setCustomValidity('');
  renderSession(state.work_status,state.work_policy);
};
async function sessionAction(action,value){
  const ok=await command('home_work',{action,value});
  if(!ok)put('home-error','The case or permission changed. Check the latest state and select the current action.');
  else put('home-error','');
  return ok;
}

function renderSession(w,d){
  const when=t=>new Date(t*1000).toLocaleString();
  const text={
    SETUP:'Set up this installation to start. Local drafts are available now.',
    CHECK:'Check the provider connection on this Mac. No model request will be sent.',
    CONNECT:'Provider access is unavailable or expiring. Check access or sign in to continue.',
    PROVIDER_ACCESS:'The provider refused access. Check your account. Green will not retry the request.',
    PROVIDER_LIMIT:'Provider limit reached. Check your plan with the provider. Green will not retry this request.',
    CHANGED:'The provider account or model changed. Revoke the previous permission and check access before enabling again.',
    CONNECTING:'Complete sign-in in the provider window, then return here.',
    CHECK_INSTALLATION:'Installation records could not be verified. Check the local installation.',
    EXHAUSTED:'Installation allowance used up. Read history or save a draft. A new owner policy is required.',
    INSTALLATION_EXPIRED:'Installation policy expired. Review the installation policy before new work.',
    UNRESOLVED:w.slot?.dispatch===false?'A local refusal is recorded. Closure remains unverified. Inspect the original.':
      'Delivery or closure is unresolved. New sends are blocked. Review the original without resending.',
    WORKING:'Work in progress · one operation at a time. Stop an individual case below.',
    ALLOW:'Ready for your decision. Enabling the model does not send saved questions.',
    READY:'Session open · Send starts one question. Drafts stay here until you choose to send them.'
  };
  put('home-model',w.model+' · '+(w.exhibition?'Exhibition':'Personal Home'));
  put('home-work-status',text[w.code]||w.code);
  const settings=$('home-work');
  const binding=JSON.stringify([state.home.owner,w.model,d?.id??null,!!d?.active]);
  if(settings.dataset.binding!==binding){
    settings.dataset.binding=binding;
    for(const id of ['home-work-limit','home-work-minutes']){
      $(id).value='';
      $(id).setCustomValidity('');
    }
    $('home-work-role').checked=false;
    settings.open=false;
  }
  const role=d?.active?d.purpose==='CURRENT_ROLE_AND_PERSONAL_INFORMATION':$('home-work-role').checked;
  const scope=role?'Personal questions and information for my admitted role.':'Personal questions only.';
  const limits=[];
  if(w.maximum!=null)limits.push('Installation · '+(w.available??w.maximum)+' of '+w.maximum+' attempts left');
  if(w.until!=null)limits.push('Installation expires '+when(w.until));
  if(d?.active){
    if(d.limit!=null)limits.push('Your limit · '+d.remaining+' of '+d.limit+' attempts left');
    if(d.until!=null)limits.push('Your session ends '+when(d.until));
  }else if(w.code==='ALLOW'){
    const count=ownerLimit('home-work-limit'),duration=ownerLimit('home-work-minutes');
    if(count!==null)limits.push('Your attempt limit · '+count);
    if(duration!==null)limits.push('Your duration · '+duration+' min');
  }
  if(!limits.length&&(d?.active||w.code==='ALLOW'))limits.push('No local session limits · Provider rules apply');
  put('home-work-balance',limits.join(' · '));
  show('home-work-balance',!!limits.length);
  put('home-work-account',w.account?.verified?'Provider · local check '+w.account.connection.slice(0,10)+
      (w.account.until!=null?' · provider access expires '+when(w.account.until):''):
      w.account?'Provider · '+w.account.status:'Provider · access unchecked');
  put('home-scope',scope+' This model permission applies to every window of this profile. Minimizing keeps it open. Quitting Green ends it and preserves history. Sharing files, author work, installation and purchases require separate decisions.');
  show('home-work',!d?.active&&w.code==='ALLOW');
  show('home-install',state.phase==='unconfigured');
  show('home-check',['CHECK','CONNECT','PROVIDER_LIMIT','PROVIDER_ACCESS'].includes(w.code));
  show('home-connect',w.code==='CONNECT');
  show('home-work-allow',w.code==='ALLOW');
  show('home-work-stop',!!d);
  show('home-slot',!!w.slot);
  $('home-slot').onclick=()=>{put('home-slot-record',JSON.stringify(w.slot,null,2));show('home-slot-record',true);};
  if(!w.slot)show('home-slot-record',false);
  for(const b of $('home-session').querySelectorAll('button'))b.disabled=writing;
  updateSend();
  showFileScope();
}

function caseActions(entry,job,row,view,actor){
  const run=(label,fn)=>homeButton(entry,label,fn);
  const active=['WAITING_FOR_PERMISSION','WAITING_FOR_RECONCILIATION','QUEUED','INTENT_REQUIRED','PREPARING','REVIEWING',
    'SUBMITTED','CLOSING','READING_TERMS','TERMS_FACT_REQUIRED','TERMS_REVIEWED','AUTHOR_PERMISSION_REQUIRED',
    'AUTHOR_REVISION_REQUIRED','AUTHOR_CONTINUATION_REQUIRED','AUTHOR_IN_PROGRESS','DESIGN_IN_PROGRESS',
    'READING_PUBLIC_DOCUMENT','READING_SUPPLIER_DOCUMENT'];
  const target={owner:view.owner,conversation:view.conversation,actor,turn:row.id,case:job.id,
    decision:job.decision??null,child:job.child??null,version:job.contracts?.version??null};
  if(row.attachments?.length)entry.append(element('p','Files · '+row.attachments.join(', ')));
  if(active.includes(job.state))run('Stop this case',()=>sessionAction('stop_case',target)).className='stop-case';
  if(active.slice(0,3).includes(job.state)){
    const queued=job.state==='QUEUED'&&job.decision===state.work_policy?.id&&state.work_policy?.active;
    entry.append(element('p',job.draft?'Local draft · never sent':queued?'Queued under the current session':'Saved · waiting for permission and an explicit send'));
    if(!queued&&state.work_status.code==='READY')run(row.share?'Share these files and continue':'Continue this question',
      async()=>{
        if(!threadVisible(row)||threadBusy)return;
        threadBusy=true;
        try{
          const scope={actor,conversation:view.conversation,model:state.work_status.model,owner:view.owner,
            permission:state.work_policy?.active?state.work_policy.id:null,thread:row.thread||null,turn:row.id,window:homeWindow};
          const share=row.share?await threadDigest([scope,row.share]):null;
          await sessionAction('resume',{turn:row.id,actor,scope,share});
        }finally{threadBusy=false;updateSend();}
      });
  }
  if(job.operation||job.child||job.prior_attempt||job.stop){
    const details=element('details'),proof=element('pre');
    details.append(element('summary','Case and attempt records'));
    details.ontoggle=async()=>{
      if(!details.open)return;
      try{
        const receipt=await api('home_work',{action:'journal',value:{turn:row.id,actor,case:job.id}});
        proof.textContent=JSON.stringify({receipt,stop:job.stop},null,2);
      }catch(e){proof.textContent=e.message;}
    };
    details.append(proof);entry.append(details);
  }
}

// Focus the regular personal conversation on the isolated local training installation.
let estimateRefresh=0;
let estimateScreen='';
function pendingStep(stage,phase){
  return stage==='ROLE_ACTIVE'||['installing','connecting'].includes(phase);
}

function renderEstimate(view) {
  clearTimeout(estimateRefresh);
  const badge=document.querySelector('.est-mode');
  if(badge)badge.textContent='Live OpenAI · local training suppliers · quotes only';
  const j=view.case, stage=j?.state, body=$('home-conversation'), bar=$('est-foot');
  const form=$('home-message'), ask=$('home-ask');
  const watching=j?.watch&&!view.cold&&!view.closing&&!view.session_closed&&view.revoke;
  const screen=JSON.stringify([stage,view.phase,view.code,view.attempts,j?.version,view.remaining,
    view.session_closed,view.closing,view.declined,view.draining,commandError,writing]);
  if(screen===estimateScreen&&!writing&&view.code!=='UNRESOLVED'&&(pendingStep(stage,view.phase)||stage==='REVIEW_PENDING'||watching)){
    if(!view.closing&&(!view.session_closed||view.draining))estimateRefresh=window.setTimeout(poll,500);
    return;
  }
  estimateScreen=screen;
  const euro=n=>'EUR '+(n/100).toLocaleString('en-GB',{minimumFractionDigits:2,maximumFractionDigits:2});
  const stamp=t=>new Date((t+3600)*1000).toISOString().replace('T',' ').slice(0,16)+' (UTC+1)';
  const heading=element('h2','');
  const copy=(text,cls)=>body.append(element('p',text,cls||'note'));
  const more=(name,text)=>{
    const details=element('details');
    details.append(element('summary',name),element('pre',text));
    body.append(details);
  };
  const action=(key,label,secondary=false,version=j?.version||null)=>{
    const b=element('button',label,secondary?'back':'est-primary');
    b.type='button';
    b.dataset.choice=key;
    b.disabled=writing;
    b.onclick=()=>homeAction('estimate_choice',{choice:key,version});
    bar.append(b);return b;
  };
  const next=(title,text,key,label)=>{
    heading.textContent=title;copy(text);
    if(key)action(key,label);
  };
  body.replaceChildren();bar.replaceChildren();
  put('home-error',commandError);
  put('est-meta','Personal Green  ·  '+view.model+'  ·  '+(view.maximum-view.attempts)+' of '+view.maximum+
      ' installation attempts left'+(view.revoke?'  ·  '+view.remaining+' in this session until '+stamp(view.session_until):''));
  ask.textContent='Save local draft';ask.disabled=writing;
  show('home-ask',!j&&!view.closing);show('home-message',!j&&!view.closing);
  show('est-label',!j&&!view.closing);
  $('est-stop').disabled=writing||!!view.closing||pendingStep(stage,view.phase)||view.draining;
  $('est-stop').onclick=()=>homeAction('estimate_choice',{choice:'stop',version:null});
  if(view.closing){
    heading.textContent=view.closing==='stop'?'Home closed':'This session has closed';
    body.append(heading);
    copy(view.closing==='stop'?'You can close this tab.':'Continue in the newly opened Green Home tab.');
    return;
  }
  if(j){
    const msg=element('blockquote',view.turns[0].text);
    if(!stage||stage==='WAITING_FOR_PERMISSION')body.append(msg);
    else more('Your original message',view.turns[0].text);
  }
  body.append(heading);
  if(writing){
    const busy={NEEDS_TRANSFORM:'Sending the approved author task',AUTHOR_REVISION_REQUIRED:'Requesting a correction',
      PAPER_APPROVAL_REQUIRED:'Checking the new material and source',OVER_BUDGET:'Checking the new quantity and source',
      SOURCE_AVAILABLE:'Re-examining the saved source',ADMISSION_REQUIRED:'Running the program and requesting a signed price'};
    heading.textContent=busy[stage]||'Checking the current request…';
    copy('Keep this Home tab open.');return;
  }
  if(!j){
    next('What would you like to estimate?', 'Write in English for 1–160 A4 hardcover albums, 120 pages, matte paper of at least 130 gsm. Include your quantity and EUR budget. Ask for approval before payment.');
    copy('Local training · All copies to '+view.assumptions.address+' by '+stamp(view.assumptions.deadline)+'.');
    form.placeholder='Describe your album order…';
    copy('Save a local draft first. Sharing requires another decision. Use synthetic data only.','foot');
    form.focus();return;
  }
  if(['UNSUPPORTED','UNAVAILABLE'].includes(stage)){
    next(view.cold?'Saved stop · history':'Estimate unavailable',stage==='UNAVAILABLE'?
      'Directory or catalogue unavailable. No absence inferred.':'Request outside the supported wording, calendar or bounds.');
    if(!view.cold)action('restart','Restart Home & read history',true);
  }else if(view.setup_error){
    next('Setup could not finish',view.setup_error+' · Your draft is saved. Stop here and keep the case for review. No automatic resend.');
  }else if(view.code==='UNRESOLVED'){
    next('The original attempt is unresolved','It remains counted. Only its original journal can establish what happened. No new send is available.');
    if(view.draining)estimateRefresh=window.setTimeout(poll,500);
  }else if(stage==='OWNER_STOPPED'||(view.session_closed&&!j.result)){
    next(stage==='OWNER_STOPPED'?'Case stopped':'Session revoked','No new model requests. Already sent attempts remain counted. This does not cancel work at the provider.');
    if(view.draining)estimateRefresh=window.setTimeout(poll,500);
  }else if(pendingStep(stage,view.phase)){
    next(view.phase==='connecting'?'Complete sign-in in the OpenAI window':view.phase==='installing'?'Preparing your installation':'Working on your request',
      view.phase==='connecting'?'After sign-in, return to this tab. Your draft will update automatically. No message has been sent.':
        'Keep Home open. No payment or order is possible.');
    estimateRefresh=window.setTimeout(poll,500);
  }else if(stage==='WAITING_FOR_PERMISSION'){
    if(!view.owner_window){
      next('Your message is saved locally','Offline verification only. No session, outbound model request or permission.');
    }else if(view.code==='SETUP'){
      next('Set up your private training Home','Approve this local installation for up to '+view.maximum+' attempts, ending by '+stamp(view.until)+'. Green will check access and open OpenAI sign-in once if needed.',
        'setup_signin','Set up & sign in');
      copy('Sign-in connects your plan. It does not send your message or grant a model session.','foot');
      more('Installation policy','Up to 8 hours. Each operation is limited to 9 attempts. No automatic retries, file writes by the model or purchases.');
    }else if(view.code==='CONNECT'&&view.issue){
      const f=view.issue;
      const detail=f.code==='AUTH_NETWORK_FAILURE'?'The secure connection failed during sign-in. Green has no verified provider session.':
        'The provider connection could not be verified.';
      next('Connection not verified',detail+' Your draft is safe. No model call was made. Keep this tab open and share the error code with support. Do not repeat sign-in.');
      copy([f.code,f.phase,f.http].filter(Boolean).join(' · '),'hash');
    }else if(view.code==='ALLOW'&&view.available>=6&&!view.declined){
      next('Signed in · allow this session?', 'Send the message above to your OpenAI plan for interpretation. Allow up to '+Math.min(90,view.available)+' attempts in this session, ending by '+stamp(view.until)+'. Failed and uncertain attempts count.',
        'allow_share','Allow session, send & read terms');
      const x=view.assumptions;
      copy('Read signed terms, stock notices and missing facts from the local directory, printer and carrier. Allow one price per separately approved revision, initial and one material update only. Use a sample 320 dpi double-sided layout, with no personal files. Receive all copies at '+x.address+' from 15:00 until '+stamp(x.deadline)+'.');
      copy('Creating a program and running each passing version require separate decisions. The source stays in this case for fresh checks. No purchase or payment.','foot');
      more('Limits and local directory','Up to eight hours. Each internal operation has a nine-attempt limit. The local read grant lasts at most one hour. Directory '+view.directory);
    }else{
      next('Session unavailable',view.code+' · Your message remains saved. No automatic resend.');
    }
    if(view.declined)copy('Paused. Your draft is unchanged. No message was sent.');
    else if(view.code==='ALLOW')action('decline','Keep draft without sending',true);
  }else if(!view.revoke && !j.result && ['SOURCE_AVAILABLE','REVIEW_PENDING','ADMISSION_REQUIRED','PAPER_APPROVAL_REQUIRED','NEEDS_DETAILS','NEEDS_TRANSFORM','AUTHOR_REVISION_REQUIRED'].includes(stage)){
    next('Session ended','No further requests or program activation. Your case remains saved.');
  }else if(stage==='NEEDS_DETAILS'){
    const q=j.request,x=j.clarification;
    next('Check your interpreted request',q.copies+' A4 hardcover albums · '+q.inside_pages+
      ' pages each · matte paper of at least '+q.minimum_gsm+' gsm · '+euro(q.budget_minor)+' including delivery.',
      'confirm','Confirm details & read signed terms');
    copy('All copies together to '+x.address+' by '+stamp(x.deadline)+'. Approval required before spending.','decision');
    copy('Synthetic layout only · 320 dpi · double-sided. Receiving from 15:00 (UTC+1). No order or payment.');
  }else if(stage==='REVIEW_PENDING'){
    next('Independent source review',j.claim.purpose==='revalidate'?
      'Checking the original source for the revised facts. No new author call. Admission stays separate.':
      'Home will check the technical decision and exam automatically. Admission stays separate.');
    copy('Revision '+j.claim.revision+' · '+j.request.copies+' copies · no purchase.');
    copy(j.claim.source_sha256,'hash');more('Read the exact proposal',j.claim.source);
    estimateRefresh=window.setTimeout(poll,500);
  }else if(stage==='PAPER_APPROVAL_REQUIRED'){
    const x=j.offer;
    next('Paper withdrawn · no current estimate',
      'The printer signed a withdrawal of '+x.old+' gsm stock. It offers '+x.record.paper_gsm+' gsm matte instead. '+
      j.request.copies+' copies · '+euro(x.record.per_copy_minor)+' each (previously '+euro(x.price)+'). '+
      'Keep the quantity, budget, address and deadline. Recheck layout, availability and the original program. No order or payment.',
      'paper','Accept paper only & recheck');
    copy('Budget '+euro(j.request.budget_minor)+' · '+view.assumptions.address+' · '+stamp(view.assumptions.deadline));
    more('Signed notice identity',x.notice);
  }else if(stage==='SOURCE_AVAILABLE'){
    next('A signed packing source is available','Examine this catalogue source for the current request. The original installation grants no rights here. No author needed.',
      'existing','Review available source');
  }else if(stage==='NEEDS_TRANSFORM'){
    const q=j.request;
    copy(q.copies+' A4 hardcover albums · '+q.inside_pages+' pages · matte ≥ '+q.minimum_gsm+' gsm · '+euro(q.budget_minor)+' limit','decision');
    next('A packing program is missing','The carrier confirmed its missing box weight. The printer supplies material facts and count. The carrier requires individual and combined gross weights. The local source catalogue is empty. Share the bounded contract and units with OpenAI for one program proposal through three roles. No order or payment.',
      'commission','Commission a live author');
    more('Contract and checked inputs',JSON.stringify(j.design,null,2));
  }else if(stage==='AUTHOR_REVISION_REQUIRED'||stage==='ADMISSION_REQUIRED'){
    const e=j.exams.at(-1),bad=stage==='AUTHOR_REVISION_REQUIRED';
    copy('Revision '+j.claim.revision+' · '+j.request.copies+' copies · '+(j.claim.purpose==='revalidate'?(j.claim.revision===1?'Catalogue source · fresh exam':'Retained source · fresh exam'):'Live author'),'decision');
    copy('Source SHA-256 · '+e.source_sha256,'hash');
    next(bad?'The first proposal failed':'The program passed all 8,000 checks',
      bad?'Measured refusal · '+JSON.stringify(e.failure)+'. No installation or price. A correction shares this source and failure with the same roles.':
      'Admit this exact version for one local calculation and request a signed delivery price. No payment, booking or order.',
      bad?'revise':'admit',bad?'Request one correction':'Admit this version & get estimate');
    copy('Wasm SHA-256 · '+e.module,'hash');
    more('Inspect the proposed source',e.source);
    more('Exam history',JSON.stringify(j.exams.map(({source,...rest})=>rest),null,2));
  }else if(j.result){
    const r=j.result;
    if(watching)estimateRefresh=window.setTimeout(poll,500);
    heading.textContent=view.cold?'Saved estimate · history':r.overrun_minor?'Estimate over budget':r.sequence===1?'Your first estimate':'Your revised estimate';
    copy('Observation only. No commercial permission in this exercise. A quote is not a stock reservation.','foot');
    copy('Revision '+r.sequence+' · '+(j.fresh?'Applicable to the signed facts':'Historical only'));
    copy(r.copies+' copies  ·  '+r.paper_gsm+' gsm  ·  '+r.plan.places+' boxes  ·  '+(r.plan.total_gross_dmg/1e7).toFixed(7)+' kg gross');
    const lines=element('dl','', 'est-lines');
    for(const [name,money] of [['Printing',r.print_minor],['Delivery · '+r.service,r.delivery_minor],['Total',r.total_minor],
        ['Buyer budget',j.request.budget_minor],[r.overrun_minor?'Over budget':'Quote margin',Math.abs(r.remaining_minor)]]){
      lines.append(element('dt',name),element('dd',euro(money)));
    }
    body.append(lines);
    copy(r.address+' · Due '+stamp(Date.parse(r.deadline)/1000));
    copy('Delivery '+stamp(r.timing.delivered)+' · '+(j.fresh?'Valid until ':'Expired ')+stamp(r.until),'foot');
    copy(view.cold?'History only. No authority restored. No payment or order.':r.overrun_minor?'Budget exceeded. No payment or order.':'Your approval is still required before payment. No payment or order.','decision');
    more('Receipt and actual program return',JSON.stringify({receipt:j.current,child:j.guest,source:j.source_mode,
        role_attempts:view.attempts,wasm:j.exams.at(-1).module,plan:r.plan,quote:r.signed_quote},null,2));
    if(r.sequence>1){
      const prior=j.archive[r.sequence-2].result;
      const diff=amt=>(amt>0?'+':'')+euro(amt);
      copy('Previous total '+euro(prior.total_minor)+' · change '+diff(r.delta_minor)+'. Printing '+diff(r.print_minor-prior.print_minor)+
        ', delivery '+diff(r.delivery_minor-prior.delivery_minor)+'.','decision');
      copy(prior.paper_gsm!==r.paper_gsm?
        'The new stock changed the packing. '+prior.plan.places+' boxes ('+prior.service+') became '+r.plan.places+' ('+r.service+'). Freight includes weight and any service surcharge.':
        'The quantity changed. The paper, address and deadline stayed the same.');
    }
    if(r.overrun_minor)copy('Paused. Quantity unchanged. No further action is scheduled.','decision');
    if(!view.cold)action('restart','Restart Home & read history',true);

  }else{
    const reason={UNAVAILABLE:'The directory or catalogue is unavailable. No absence inferred.',
      UNSUPPORTED:'This bounded exercise could not interpret the request. Check the number of copies, print specifications, delivery terms and budget.',
      STOPPED:'The local check stopped. No payment was made. Keep this case for review.'};
    next('Estimate unavailable',reason[stage]||'The current step needs review. No automatic retry.',
      null,null);
  }
  if(j?.archive?.length){
    const list=element('section','', 'est-history');
    list.append(element('h3','Saved receipts'));
    for(const row of j.archive){
      const h=row.result;
      const det=element('details','');
      const sum=element('summary','V'+h.sequence+' · '+euro(h.total_minor)+' · '+(row.receipt===j.current&&j.fresh?'Current':'History'));
      sum.id='saved-'+h.sequence;
      det.append(sum,element('p',h.copies+' copies · '+h.paper_gsm+' gsm · '+h.plan.places+' boxes · '+h.plan.total_gross_dmg/1e7+' kg. Print '+
        euro(h.print_minor)+' · delivery '+euro(h.delivery_minor)+' ('+h.service+'). '+h.address+' · due '+stamp(Date.parse(h.deadline)/1000)),
        element('p','Receipt '+row.receipt,'hash'));
      list.append(det);
    }
    body.append(list);
  }
  if(view.owner_window&&!view.closing){
    if(j?.stop_target && !view.session_closed && view.phase!=='connecting' && view.phase!=='installing')action('stop_case','Stop case',true,j.stop_target);
    if(view.revoke)action('revoke','Revoke session',true,view.revoke);
  }
  if(j?.reason)copy('Stopped · '+j.reason);
  if(j)copy('Case '+j.id.slice(0,12)+'  ·  local training suppliers  ·  no real transactions','case-id');
  if(!writing&&!pendingStep(stage,view.phase)&&stage!=='REVIEW_PENDING'){
    heading.tabIndex=-1;heading.focus({preventScroll:true});
    if(j)heading.scrollIntoView({block:'nearest',behavior:'instant'});
  }
}
