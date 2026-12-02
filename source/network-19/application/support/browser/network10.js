'use strict';
const $ = id => document.getElementById(id);
let token = location.hash.slice(1);
if (token) {
  sessionStorage.setItem('menu-view', token);
  history.replaceState(null, '', '/');
} else token = sessionStorage.getItem('menu-view') || '';
let state;
let busy = false;
let drinksOnly = false;
const money = n => (n / 100).toFixed(2) + ' GAME EUR';
function element(tag, text, parent) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function button(text, parent, fn) {
  const item = element('button', text, parent);
  item.onclick = fn;
  return item;
}
function input(parent, label, type, value, min, max) {
  const wrapper = element('label', label + ' ', parent);
  const node = element('input', '', wrapper);
  node.type = type;
  if (type === 'checkbox') node.checked = value;
  else node.value = value;
  if (min !== undefined) { node.min = min; node.max = max; }
  return node;
}
async function call(action, body) {
  if (busy) return;
  busy = true;
  try {
    const request = {headers:{'X-Radik-Session':token}};
    if (action) Object.assign(request,{method:'POST',body:JSON.stringify(body),
      headers:{...request.headers,'Content-Type':'application/json'}});
    const response = await fetch('/api/' + (action || 'state'),request);
    const value = await response.json();
    if (!response.ok) throw new Error(value.error);
    state = value;
    render();
    if (action === 'quit') $('status').textContent = 'Customer view closed.';
  } catch (error) {
    $('status').textContent = error.message + ' No automatic retry.';
  } finally {
    busy = false;
  }
}
function ownerRows(container, actions) {
  const rows = [];
  function edit(row) {
    const div = element('div','',container); div.className = 'row';
    const name = input(div,'Item','text',row.item);
    const category = element('select','',element('label','Category ',div));
    for (const choice of ['pizza','drink']) element('option',choice,category).value = choice;
    category.value = row.category;
    const price = input(div,'Price in cents','number',row.unit_price_minor,1,100000);
    const available = input(div,'Available','checkbox',row.available);
    rows.push(() => ({item:name.value.trim().toLowerCase(),category:category.value,
      unit_price_minor:Number(price.value),available:available.checked}));
  }
  state.items.forEach(edit);
  button('Add an item',actions,() => {if (rows.length < 8) edit({item:'',category:'pizza',unit_price_minor:100,available:true});}).disabled = state.revision >= 3;
  button('Publish signed revision',actions,() => call('publish',{previous_revision:state.revision,items:rows.map(read => read())})).disabled = state.revision >= 3;
}
function proposalOwner(container, actions) {
  for (const row of state.items) {
    element('p', row.item + ' · ' + money(row.unit_price_minor) + (row.available ? '' : ' · Unavailable'), container);
  }
  const panel = $('proposal-panel');
  panel.hidden = false;
  const instruction = $('proposal-instruction');
  if (!instruction.value) instruction.value = state.owner_instruction;
  $('proposal-prepare').onclick = () => call('prepare_proposal', {instruction:instruction.value});
  const capture = $('proposal-capture');
  capture.replaceChildren();
  if (state.merchant_case) {
    const value = state.merchant_case;
    element('p','Attach this exact case file to a single Green Explain task.',capture);
    element('code',value.source_sha256,capture);
    element('p',value.criterion,capture);
    button('Download exact case input',capture,() => {
      const link = document.createElement('a');
      const object = URL.createObjectURL(new Blob([value.document],{type:'text/plain'}));
      link.href = object; link.download = 'merchant-menu-case.txt'; link.click();
      setTimeout(() => URL.revokeObjectURL(object), 0);
    });
  }
  $('proposal-import').onchange = async event => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 16384) throw new Error('The proposal file exceeds 16 KiB.');
      await call('preview_proposal', JSON.parse(await file.text()));
    } catch (error) {
      $('status').textContent = error.message;
    } finally {
      event.target.value = '';
    }
  };
  const outcome = $('proposal-result');
  outcome.replaceChildren();
  if (state.proposal_outcome) {
    const value = state.proposal_outcome;
    const labels = {CLARIFICATION_REQUIRED:'Clarification required', REJECTED:'Rejected · menu unchanged', PUBLISHED:'Signed revision published'};
    element('p',labels[value.status] || value.status,outcome);
    if (value.question) element('p',value.question,outcome);
    if (value.pointer) element('code',value.pointer,outcome);
  }
  if (!state.proposal_preview) return;
  const preview = state.proposal_preview;
  element('h3','Review changes to signed revision '+preview.predecessor_revision,outcome);
  for (const change of preview.changes) {
    const after = change.after;
    const before = change.before ? (change.before.available ? 'Available' : 'Unavailable') : 'Not on current menu';
    element('p',after.item + ' · ' + before + ' → ' + (after.available ? 'Available' : 'Unavailable') + ' · ' + money(after.unit_price_minor),outcome);
  }
  element('p','Origin: '+preview.packet.body.mode+' · '+preview.packet.body.result_id,outcome);
  const proof = {proposal_id:preview.proposal_id,preview_sha256:preview.preview_sha256};
  button('Reject proposal',outcome,() => call('reject_proposal',proof));
  button('Confirm and publish exact changes',outcome,() => call('confirm_proposal',proof));
}
function customerRows(container, actions) {
  const quantities = [];
  const visible = state.items.filter(row => !drinksOnly || row.category === 'drink');
  if (state.revision && !visible.length) element('p','No drinks are offered in this revision.',container);
  for (const row of visible) {
    const div = element('div','',container); div.className = 'row';
    element('span',row.item + ' · ' + money(row.unit_price_minor) + (row.available ? '' : ' · Unavailable'),div);
    if (row.available && state.revision > 1) quantities.push([row.item,input(div,'Quantity for '+row.item,'number',0,0,10)]);
  }
  button('Discover current offer',actions,() => {drinksOnly=false; call('discover',{});});
  if ((state.stock_enabled || state.quote_cart) && !state.stock)
    button('Read kitchen availability',actions,()=>call('read_quote_stock',{}));
  if (state.wallet_scene) element('p',state.method_alias || state.wallet_status.replaceAll('_',' '),actions);
  button(drinksOnly ? 'Show all items' : 'Inspect drinks',actions,() => {drinksOnly=!drinksOnly;render();}).disabled = !state.revision;
  if (state.confirmation) {
    const intent = state.confirmation;
    const label=state.quote_cart ? 'Confirm exact cart' : 'Confirm '+intent.item;
    button(label+' · '+money(intent.amount_minor),actions,
      () => call(state.wallet_scene ? 'wallet_pay' : 'confirm',{intent}));
  }
  if (state.bank_exercise && state.payment_order) {
    const payment = state.payment_order;
    element('p',payment.order_alias+' · '+money(payment.amount_minor),actions);
    if (state.reconciliation_available)
      button('Reconcile original payment',actions,() => call('reconcile_payment',{order_id:payment.order_id}));
    if (state.first_ticket_available)
      button('Request first kitchen ticket',actions,() => call('submit_first_ticket',{order_id:payment.order_id}));
  }
  if (quantities.length && !state.quote_cart) button(state.quote_only ? 'Calculate quote' : 'Save unconfirmed draft',actions,() => call('save_draft',{revision:state.revision,
    quantities:Object.fromEntries(quantities.map(([name,node]) => [name,Number(node.value)]).filter(([,n]) => n !== 0))}));
}
function stageName(stage) {
  return stage === 'ACCEPTED' ? 'ACCEPTED · ticket issued' : stage + ' · simulated preparation';
}
function kitchenBoard() {
  $('title').textContent = 'Kitchen operator';
  $('status').textContent = 'Active kitchen · simulated preparation';
  $('kitchen-board').hidden = false;
  const picker=$('kitchen-ticket');
  const previous=picker.value;
  picker.replaceChildren();
  for (const item of state.tickets) {
    element('option',item.subject.order_id,picker).value=item.subject.ticket_id;
  }
  if (state.tickets.some(row=>row.subject.ticket_id===previous)) picker.value=previous;
  function selected() {
    $('kitchen-state').replaceChildren();
    $('kitchen-actions').replaceChildren();
    const row=state.tickets.find(item=>item.subject.ticket_id===picker.value);
    if (!row) {
      element('p','No accepted ticket yet.',$('kitchen-state'));
      button('Refresh accepted tickets',$('kitchen-actions'),()=>call());
      return;
    }
    element('p',stageName(row.stage),$('kitchen-state'));
    element('code',row.subject.ticket_id,$('kitchen-state'));
    if (row.event_recorded_at !== null) element('p','Recorded '+new Date(row.event_recorded_at*1000).toISOString(),$('kitchen-state'));
    const next={ACCEPTED:['Start simulated preparation','PREPARING'],PREPARING:['Mark simulated ready','READY']}[row.stage];
    if (next) button(next[0],$('kitchen-actions'),()=>call('advance_progress',{order_id:row.subject.order_id,
      ticket_id:row.subject.ticket_id,stage:next[1],previous_ref:row.event_id}));
    button('Refresh accepted tickets',$('kitchen-actions'),()=>call());
  }
  picker.onchange=selected;
  selected();
}
function progressCard(container,purchase,which) {
  container.replaceChildren();
  if (!purchase || !purchase.ticket_id) return;
  const row=(state.kitchen_progress || {})[purchase.order_id];
  element('p','Last verified kitchen status: '+stageName(row ? row.stage : 'ACCEPTED'),container);
  if (row) {
    element('p','Received '+new Date(row.received_at*1000).toISOString()+' · current status requires a fresh read.',container);
  } else {
    element('p','Based on the received ticket. Later preparation requires a status read.',container);
  }
  if (state.progress_reads_enabled) button('Refresh '+which+' kitchen status',container,()=>call('refresh_progress',
    {order_id:purchase.order_id,ticket_id:purchase.ticket_id}));
}
function render() {
  if (state.role === 'kitchen') { kitchenBoard(); return; }
  const owner = state.role === 'pizzeria', historyView = state.role === 'customer-history';
  $('title').textContent = owner ? 'Pizzeria owner' : historyView ? 'Customer history' : 'Pizzeria customer';
  $('status').textContent = owner ? 'Owner menu · signed revision '+state.revision : state.checkout_status.replaceAll('_',' ');
  $('menu').hidden = historyView;
  $('menu-title').textContent = state.revision ? 'Menu revision '+state.revision : 'Discover the pizzeria';
  const items = $('items'), actions = $('menu-actions'); items.replaceChildren();actions.replaceChildren();
  $('proposal-panel').hidden = !state.proposal_scene;
  if (owner && state.proposal_scene && !state.ordinary_edit_available) {
    proposalOwner(items,actions);
  } else if (owner && state.proposal_scene) {
    $('proposal-panel').hidden = true;
    ownerRows(items,actions);
  } else if (owner && (state.bank_exercise || state.quote_only)) {
    for (const item of state.items) element('p',item.item+' · '+money(item.unit_price_minor),items);
  } else if (!historyView) (owner ? ownerRows : customerRows)(items,actions);
  $('purchase').hidden = !state.purchase;
  if (state.purchase) {
    const p = state.purchase;
    $('ticket').textContent = p.quantity + ' × ' + p.item + ' · ' + money(p.amount_minor) + ' · revision ' + p.source_revision;
    $('ticket-id').textContent = p.ticket_id;
  }
  $('second-purchase').hidden = !state.second_purchase;
  $('second-lines').replaceChildren();
  $('second-actions').replaceChildren();
  if (state.second_purchase) {
    const p = state.second_purchase;
    for (const line of p.lines) element('div',line.quantity+' × '+line.item+' at '+money(line.unit_price_minor)+' = '+money(line.amount_minor),$('second-lines'));
    $('second-total').textContent = money(p.amount_minor)+' total · revision '+p.source_revision+' · Kitchen '+p.kitchen.replaceAll('_',' ');
    $('second-ticket-id').textContent = p.ticket_id || 'No kitchen ticket received.';
    if (!historyView && p.kitchen === 'UNKNOWN') {
      if (state.reconcile_order_id) {
        button('Reconcile original ticket',$('second-actions'),() => call('reconcile_cart',{order_id:p.order_id}));
      } else {
        element('p','Wait for the kitchen connection to be ready.',$('second-actions'));
        button('Check recovery readiness',$('second-actions'),() => call());
      }
    }
  }
  progressCard($('first-progress'),state.purchase,'first');
  progressCard($('second-progress'),state.second_purchase,'second');
  $('cart-actions').replaceChildren();
  if (!historyView && state.cart_confirmation) {
    const intent=state.cart_confirmation;
    if (intent.amount_minor > state.cart_limit_minor) {
      element('p','This draft exceeds the '+money(state.cart_limit_minor)+' per-order limit. Choose a smaller cart.',$('cart-actions'));
    } else {
      button('Confirm this cart · '+money(intent.amount_minor),$('cart-actions'),() => call('confirm_cart',{intent}));
    }
  }
  const declined = (state.drafts || []).filter(d => d.disposition === 'DECLINED_NO_EFFECT');
  $('declined-history').hidden = !declined.length;
  $('declined-list').replaceChildren();
  for (const draft of declined) {
    const entry=element('div',money(draft.total_minor)+' · revision '+draft.source_revision+' · declined',$('declined-list'));
    for (const line of draft.lines) element('div',line.quantity+' × '+line.item+' at '+money(line.unit_price_minor),entry);
  }
  $('draft').hidden = !state.draft;
  if (state.draft) {
    const d=state.draft;
    $('lines').replaceChildren();
    for (const line of d.lines) element('div',line.quantity+' × '+line.item+' at '+money(line.unit_price_minor)+' = '+money(line.amount_minor),$('lines'));
    $('total').textContent = money(d.total_minor)+' total · revision '+d.source_revision+' · '+d.disposition.replaceAll('_',' ');
    $('decline').hidden = historyView || d.disposition !== 'UNCONFIRMED';
    $('decline').onclick = () => call('decline_draft',{draft_id:d.draft_id});
  }
  $('quit-area').hidden = owner;
  $('observed').textContent = state.quote_only ? 'Quote only · no orders, payments, tickets or menu changes.' : historyView ? 'Recorded evidence · read only' :
    'Customer received '+state.customer_received_payments+' payment confirmation(s) and '+state.customer_received_tickets+' kitchen ticket(s).';
  $('quit').onclick = () => call('quit',{});
}
call();
