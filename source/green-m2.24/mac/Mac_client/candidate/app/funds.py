"""One training payer, multiple Home cases. Only the buyer knows about unobserved sends."""
import json
from . import print_journal as j
from .public_documents import digest, raw, require
from .revision_book import transaction

READ = 'read training account only'
SCHEMA = 'green.training.balance.2'


def check(view):
    charges, flows = view['print_debits'], view['freight']
    credits = view.get('credits', {})
    amounts = [*charges.values(), *(x['amount'] for x in flows.values())]
    require(all(type(x) is int and x > 0 for x in amounts)
            and all(type(view[n]) is int and view[n] >= 0 for n in ('opening','posted','holds','available'))
            and not charges.keys() & flows.keys(), 'account_amounts')
    require(all(x['state'] in ('POSTED','HELD','CLOSED_UNUSED') for x in flows.values()), 'account_movement')
    posted = {k:x['amount'] for k,x in flows.items() if x['state']=='POSTED'}
    require(len({x['debit'] for x in credits.values()})==len(credits) and
            all(type(x['amount']) is int and posted.get(x['debit'])==x['amount']
                for x in credits.values()), 'unmatched_credit')
    require(view['posted']==view['opening']-sum(charges.values())-sum(posted.values())
            +sum(x['amount'] for x in credits.values())
            and view['holds']==sum(x['amount'] for x in flows.values() if x['state']=='HELD')
            and view['available']==view['posted']-view['holds'], 'account_conservation')


def owner(db, opening, posted):
    """Call on the owner's transaction, including for plain print receivers."""
    require(db.in_transaction, 'account_transaction')
    tables = {x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    flows, credits = {}, {}
    if 'freight_objectives' in tables:
        for op,state,n,h in db.execute('SELECT operation,state,amount,held FROM freight_objectives'):
            require(h==(n if state=='HELD' else 0), 'hold_amount')
            flows[op] = dict(state=state,amount=n)
    if 'freight_credits' in tables:
        credits = {k:dict(debit=d,amount=n) for k,d,n in db.execute('SELECT operation,debit,amount FROM freight_credits')}
    holds = sum(x['amount'] for x in flows.values() if x['state']=='HELD')
    view = dict(opening=opening,posted=posted,holds=holds,available=posted-holds,
                print_debits=dict(db.execute('SELECT id,amount FROM print_debits')),freight=flows,credits=credits)
    check(view)
    return view


def statement(receiver, query):
    a = receiver.actor
    q = a.read('buyer','account_query',query)
    require(receiver.role=='bank' and not receiver.trial and q['scope']==READ
            and q['receiver']==a.cards['bank']['signer'] and a.now()<q['until'], 'account_read_only')
    with receiver.db() as db:
        db.execute('BEGIN')
        cfg,posted = receiver.state(db)
        policy = a.read('bank','receiver_policy',cfg['policy'])
        require(policy['buyer']==q['issuer'] and policy['owner']=='bank' and not policy['trial']
                and not policy['real_actions'] and policy['opening']==cfg['opening']
                and policy['action_pin']==a.action_pin, 'account_policy')
        view = owner(db,cfg['opening'],posted)
        bodies = {k:digest(json.loads(b)) for k,b in db.execute('SELECT id,body FROM print_originals')}
        if view['freight']:
            for op,body in db.execute('SELECT operation,wire FROM freight_events'):
                require(bodies.setdefault(op,digest(json.loads(body)))==digest(json.loads(body)), 'different_body')
        require(bodies.keys()==view['print_debits'].keys() | view['freight'].keys(), 'account_body')
        return a.sign('account_view',query=digest(query),account=policy['account'],payer=q['issuer'],
                      until=min(policy['until'],q['until']),balance=view,bodies=bodies)


def journal(a):
    require(a.role=='buyer', 'buyer_only')
    path = a.store/'training-capacity.sqlite'
    require(not path.is_symlink(), 'buyer_store')
    return transaction(path)


STOP='green.training.finance_stop.1'


def verify_stop(a, document):
    """A local veto contains no authority to spend or resume."""
    require(a.role in ('buyer','bank'),'stop_owner')
    v=a.read(a.role,'finance_stop',document)
    j.p.shape(v,'issuer wall at role scope choice executor actor id')
    require(v['role']==a.role and v['scope']==STOP and v['choice']=='STOP_NEW_DEBITS'
            and v['executor']==a.action_pin and v['actor']=='simulated_owner'
            and type(v['id']) is str and len(v['id'])==32,'wrong_stop')
    return v


def stopped(db,a):
    require(db.in_transaction,'stop_transaction')
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='training_finance_stop'").fetchone():
        return None
    row=db.execute('SELECT body FROM training_finance_stop WHERE id=1').fetchone()
    require(row,'damaged_stop')
    doc=json.loads(row[0])
    require(raw(doc)==row[0],'damaged_stop')
    verify_stop(a,doc)
    return doc


def freeze(db,a,document):
    """Serialize the immutable decision with allocations or receiver operations in this store."""
    v=verify_stop(a,document)
    existing=stopped(db,a)
    if existing is not None:
        require(j.same(existing,document),'already_stopped')
        return existing
    require(v['at']<=a.now()<v['at']+60,'stale_stop_intent')
    db.execute('CREATE TABLE training_finance_stop(id INTEGER PRIMARY KEY CHECK(id=1),body BLOB NOT NULL)')
    db.execute('INSERT INTO training_finance_stop VALUES(1,?)',(raw(document),))
    for operation in ('UPDATE','INSERT','DELETE'):
        db.execute(f"""CREATE TRIGGER training_stop_no_{operation} BEFORE {operation} ON training_finance_stop
                       BEGIN SELECT RAISE(ABORT,'immutable stop'); END""")
    return stopped(db,a)


def stop_buyer(a,document):
    with journal(a) as db:
        return freeze(db,a,document)


def require_open(db,a):
    require(stopped(db,a) is None,'finance_stopped')


def begin(a, wire):
    """Private nonce per read. The bank does not see the proposed business command."""
    v = a.read('buyer','command',wire)
    grant = a.read('buyer','decision',v['decision'])
    require(v['kind'] in (j.DEBIT,j.PAY) and v['receiver']==a.cards['bank']['signer'], 'account_line')
    j.valid(grant,a.now())
    q = a.sign('account_query',id=j.fresh(),scope=READ,receiver=v['receiver'],until=grant['expires'])
    with journal(a) as db:
        db.execute('CREATE TABLE IF NOT EXISTS challenges(id TEXT PRIMARY KEY, body TEXT, query BLOB, used INTEGER)')
        db.execute('CREATE TABLE IF NOT EXISTS allocations(op TEXT PRIMARY KEY, account TEXT, wire BLOB, audit BLOB)')
        db.execute('INSERT INTO challenges VALUES(?,?,?,0)',(digest(q),digest(wire),raw(q)))
    return q


def allocate(a, wire, reply):
    from . import freight
    v = a.read('buyer','command',wire)
    grant = a.read('buyer','decision',v['decision'])
    s = grant['scope']
    if v['kind']==j.PAY:
        freight.signed_basis(a,wire)
    else:
        require(v['kind']==j.DEBIT and s['permission']==j.PRINT and s['amount']==s['print_minor']
                and s['beneficiary']==a.cards['printer']['signer']==s['printer'], 'print_scope')
    op = v['operation']
    require(v['receiver']==a.cards['bank']['signer']==s['bank'] and v['issuer']==s['buyer']
            and op==s['refs'][v['kind']]==j.reference(s['case'],s['intent'],s['estimate'],v['kind'])
            and grant['actor']=='simulated_owner' and grant['approved'] is True and grant['at']<=v['at']
            and s['currency']=='EUR' and type(s['amount']) is int and s['amount']>0, 'economic_scope')
    j.valid(grant,v['at'])
    with journal(a) as db:
        # Permanent original records. A failed outer Home save may strand capacity, never free it.
        require(not db.execute('SELECT 1 FROM allocations WHERE op=?',(op,)).fetchone(), 'original_status_only')
        require_open(db,a)
        require(reply is not None, 'account_read_required')
        r = a.read('bank','account_view',reply)
        hit = db.execute('SELECT query FROM challenges WHERE id=? AND body=? AND used=0',
                         (r['query'],digest(wire))).fetchone()
        require(hit, 'account_challenge')
        query = json.loads(hit[0])
        q = a.read('buyer','account_query',query)
        require(digest(query)==r['query'] and r['payer']==v['issuer'] and q['receiver']==v['receiver']
                and q['at']<=r['at']<=a.now()<r['until']<=q['until'] and q['scope']==READ, 'account_validity')
        view = r['balance']
        check(view)
        bodies = r['bodies']
        require(bodies.keys()==view['print_debits'].keys() | view['freight'].keys() and op not in bodies,
                'original_status_only')
        pending = {}
        for prior,account,b in db.execute('SELECT op,account,wire FROM allocations'):
            old = json.loads(b)
            before = j.identity(old)
            require(account==r['account'] and before['receiver']==v['receiver'], 'account_changed')
            if prior in bodies:
                require(bodies[prior]==digest(old), 'unrelated_account_entry')
                if prior in view['freight'] and view['freight'][prior]['state']=='CLOSED_UNUSED':
                    continue
            else:
                pending[prior] = before['amount']
            require((before['case'],before['kind'])!=(s['case'],v['kind']), 'active_objective')
        free = view['available']-sum(pending.values())
        require(free>=s['amount'], 'insufficient_free')
        j.valid(grant,a.now())
        require(a.now()<r['until'], 'account_expired')
        audit = dict(query=query,reply=reply,pending=pending,free=free,remaining=free-s['amount'],
                     body=digest(wire),operation=op,at=a.now(),state='UNKNOWN')
        db.execute('UPDATE challenges SET used=1 WHERE id=?',(r['query'],))
        db.execute('INSERT INTO allocations VALUES(?,?,?,?)',(op,r['account'],raw(wire),raw(audit)))
    return audit


def reconcile(a, reply, wire):
    """Return the account and uncovered local exposure without changing any decision."""
    v = a.read('bank','account_view',reply)
    with journal(a) as db:
        query = db.execute('SELECT query FROM challenges WHERE body=? AND id=?',
                           (digest(wire),v['query'])).fetchone()
        require(query and a.now()<v['until'] and v['payer']==a.cards['buyer']['signer'], 'not_current_account')
        check(v['balance'])
        pending = {}
        for op,account,b in db.execute('SELECT op,account,wire FROM allocations'):
            require(account==v['account'], 'other_account')
            if op not in v['bodies']:
                pending[op] = j.identity(json.loads(b))['amount']
            else:
                require(v['bodies'][op]==digest(json.loads(b)), 'other_operation')
        return dict(account=v['balance'],pending=pending,safe=v['balance']['available']-sum(pending.values()))
