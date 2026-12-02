"""Read-only owner view of the durable ticket; never a live grant or initializer."""
import hashlib,json,os,sqlite3,stat,sys
from pathlib import Path
from config import menu_cli

def read(build,root):
    root=Path(root).absolute();path=root/'private/kitchen/kitchen_ledger.sqlite'
    if root.resolve()!=root or path.resolve()!=path:raise ValueError('network08_kitchen_view_owned_path')
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1:raise ValueError('network08_kitchen_view_owned_file')
    # Bind the SQL derivation to the actual held bytes, not a later pathname
    # reopen. This is a historical snapshot, never a claim of current authority.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(64*1024*1024+1);last=os.fstat(stream.fileno())
    stamp=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mode,v.st_nlink,v.st_mtime_ns,v.st_ctime_ns)
    if not stat.S_ISREG(first.st_mode) or first.st_nlink!=1 or first.st_uid!=os.getuid() or stamp(first)!=stamp(last) or len(raw)!=first.st_size or len(raw)>64*1024*1024:raise ValueError('network08_kitchen_view_snapshot')
    before=hashlib.sha256(raw).hexdigest()
    menu_cli.fence(root,{0,1,2});menu_cli.install_native(build)
    def passive(event,args):
        if event=='sqlite3.connect' and args[0]!=':memory:':raise PermissionError('network08_kitchen_view_exact_sqlite')
        if event=='open':
            mode,flags=args[1:3]
            if type(mode) is str and any(x in mode for x in 'wax+') or type(flags) is int and flags&(os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):raise PermissionError('network08_kitchen_view_no_write')
        if event.startswith('socket.') or event in ('subprocess.Popen','os.system','os.mkdir','os.remove','os.rename','os.symlink','os.link'):raise PermissionError('network08_kitchen_view_no_effect')
    sys.addaudithook(passive)
    from . import network08_kitchen_protocol as k,network08_menu as m,kitchen_action as a,network08_identity as identity
    c=k.c;config=json.loads((root/'initial_roster.json').read_bytes())
    own=json.loads(identity.read(root/'public_export.json'));setup=json.loads(identity.read(root/'owner_setup.json'))
    c.shape(setup,('version','installation_id','role','run_id','source_build','bind','tls_sha256'))
    c.require(setup['version']=='green.network08_owner_setup.v01','network08_kitchen_view_setup_version')
    identity.public(own,config['source_build'])
    c.require(own==config['peers']['kitchen'] and own['role']==setup['role']=='kitchen'
        and own['run_id']==setup['run_id']==config['run_id'] and config['source_build']==setup['source_build']
        and all(own[n]==setup[n] for n in ('installation_id','tls_sha256','source_build')),'network08_kitchen_view_initial_custody')
    db=sqlite3.connect(':memory:');db.deserialize(raw)
    db.execute('PRAGMA query_only=ON')
    if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('network08_kitchen_view_sql_integrity')
    try:
        genesis=db.execute('SELECT body FROM genesis WHERE id=1').fetchall()
        c.require(len(genesis)==1,'network08_kitchen_view_genesis_count')
        recorded_policy=json.loads(genesis[0][0])['policy']
        c.require(recorded_policy in (k.POLICY,k.CART_POLICY),'network08_kitchen_view_policy')
        c.require(json.loads(genesis[0][0])==dict(version='green.checkout_kitchen_ledger.v01',run_id=config['run_id'],policy=recorded_policy,initial_kitchen_keys=own['public_keys']),'network08_kitchen_view_genesis')
        rows=db.execute('SELECT body,bank_receipt,state,receipt,native_proof FROM orders ORDER BY rowid').fetchall()
        tickets=db.execute('SELECT id,order_id,body FROM tickets').fetchall();events=db.execute('SELECT kind FROM events ORDER BY sequence').fetchall()
        verified=[]
        for order,bank,state,receipt,proof in rows:
            order,bank=json.loads(order),json.loads(bank)
            c.require(order['run_id']==config['run_id'],'network08_kitchen_view_order_run')
            c.require(state=='TICKET_ISSUED' and receipt is not None and proof is not None,'network08_kitchen_view_unconfirmed')
            receipt,proof=json.loads(receipt),json.loads(proof)
            k.paid_order(order,bank,(config['peers']['bank']['public_keys'],))
            body=k.verify_receipt(receipt,order,bank,(config['peers']['kitchen']['public_keys'],))
            c.require(proof['executor_starts']==1 and proof['provider_calls']==0 and c.sha(proof)==body['native_proof_sha256']
                and c.sha(proof['effect_core'])==body['effect_core_sha256'] and proof['packet_id']==body['packet_ref']
                and proof['receipt']['artifact_id']==body['native_receipt_ref'],'network08_kitchen_view_native_join')
            c.require((body['ticket_id'],order['order_id'],c.canonical(proof['effect_core']).decode()) in tickets,'network08_kitchen_view_sql_join')
            verified.append(dict(order_id=order['order_id'],ticket_id=body['ticket_id'],receipt_id=body['receipt_id'],
                original_issuer_key_id=receipt['signature']['key_id'],receipt_sha256=c.sha(receipt),native_proof_sha256=c.sha(proof)))
    finally:db.close()
    c.require(before==hashlib.sha256(path.read_bytes()).hexdigest() and a._OWNER is None and m._OWNER_SCOPE is None,'network08_kitchen_view_no_authority_or_write')
    return dict(status='PASS_READ_ONLY_KITCHEN_OWNER_VIEW',orders=len(rows),tickets=len(tickets),
        reservations=sum(kind=='RESERVED' for(kind,) in events),executor_ticket_events=sum(kind=='PROVISIONAL_TICKET' for(kind,) in events),
        durable_receipt_events=sum(kind=='DURABLE_TICKET_RECEIPT' for(kind,) in events),verified=verified,
        new_tickets=0,new_Work=0,provider_calls=0,authority_restored=False,bytes_unchanged=True,sql_derived_from_exact_held_bytes=True,recorded_source_build=config['source_build'],reader_source_build=build.identity)
