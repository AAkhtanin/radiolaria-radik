"""Read only local Home teaching records. No app imports, decisions or connections."""
from pathlib import Path
import base64,contextlib,hashlib,json,os,sqlite3,subprocess,tempfile,sys,fcntl
def need(v,why):
    if not v:raise SystemExit('Cannot verify: '+why)
def H(b):return hashlib.sha256(b).hexdigest()
def D(x):return H(raw(x))
def raw(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def run(args,data):
    r=subprocess.run(['/usr/bin/openssl',*args],input=data,capture_output=True,env=dict(PATH='/usr/bin:/bin',OPENSSL_CONF='/dev/null'))
    need(r.returncode==0,'public signature')
    return r.stdout
def verify(card,kind,envelope):
    need(envelope['version']=='green.public_service_document.v01' and envelope['purpose']==kind,'purpose')
    cert=card['certificate'].encode('ascii')
    need(H(run(['x509','-outform','DER'],cert))==card['signer'],'identity')
    with tempfile.TemporaryDirectory() as d:
        pub=Path(d)/'public'
        sig=Path(d)/'signature'
        pub.write_bytes(run(['x509','-pubkey','-noout'],cert))
        sig.write_bytes(bytes.fromhex(envelope['signature']))
        run(['dgst','-sha256','-verify',str(pub),'-signature',str(sig)],raw({k:envelope[k] for k in ('version','purpose','value')}))
    return envelope['value']
def examine(c,identity):
    total=0
    for key,package,source,exam,receipt in c.execute('SELECT p.id,p.package,p.source,p.exam,a.receipt FROM domain_preview p JOIN domain_admissions a ON p.id=a.id ORDER BY p.rowid'):
        decision=json.loads(receipt)
        check=json.loads(exam)
        info=check['implementation']
        root=decision['root_review']['result']
        need(key==D(dict(package=H(package),source=H(source)))==decision['id'],'package reference')
        need(check['passed'] is True and D(check)==decision['exam_sha256'] and decision['implementation']==info
             and info['package_sha256']==H(package) and info['owner_data_sha256']==H(source),'exam binding')
        need(identity==decision['installation'] and root['target_root_id']=='root:green:installation:'+identity and
             root['decision']=='ACCEPT' and root['permission_created'] is False,'local review')
        if info['runtime']=='bounded_relation.v01':
            n=json.loads(package)['descriptor']['query']['default']
            supply=json.loads(source)['source']['total']
            expected=[dict(lots=v,requested=n,result=n if sum(v)>=n else 0)
                      for v in ([],[n-1],[n],[n,1],[0,n],[supply])]
            need(check['controls']==expected,'quantity controls')
            print('Local decision',key,'receipt',D(decision),'lots',supply,'eligible',expected[-1]['result'],'of',n)
            total+=1
    count=held=0
    for op,code,item,n,message,body in c.execute('select operation,domain,item,held,request,receipt from domain_reservations order by rowid'):
        carrier=json.loads(message)
        guest=carrier['card']
        order=verify(guest,'domain.reserve',carrier['operation'])
        row=c.execute('select body from domain_offers where case_id=?',(order['case'],)).fetchone()
        need(row,'offer')
        offer=json.loads(row[0])
        listing=offer['listing']
        peer=listing['value']['endpoint']
        ad=verify(peer,'owner.public_listing',listing)
        stored=c.execute('select body from domain_listing where domain=? and revision=?',(code,ad['revision'])).fetchone()
        need(stored and json.loads(stored[0])['listing']==listing,'published revision')
        ask=verify(guest,'domain.ask',offer['request'])
        response=verify(peer,'domain.offer',offer['offer'])
        receipt=json.loads(body)
        result=verify(peer,'domain.reservation_receipt',receipt)
        need(ask['case']==response['case']==order['case']==result['case'] and ask['listing']==response['listing']==D(listing)
             and response['request_sha256']==D(offer['request']) and order['offer_sha256']==result['offer_sha256']==D(offer['offer'])
             and result['request_sha256']==D(carrier['operation']) and result['operation']==order['operation']==op,'cross-reference')
        need(guest['signer']==response['visitor']==result['visitor'] and peer['signer']==response['issuer']==result['issuer']==order['target']==ask['target']
             and item==result['item']==response['document']['item'] and ask['quantity']==order['quantity']==result['quantity'],'participants')
        need(result['status'] in ('RESERVED','REFUSED') and n==(result['quantity'] if result['status']=='RESERVED' else 0),'stock held')
        witness=json.loads(c.execute('select body from domain_claims where id=?',('server:'+op,)).fetchone()[0])
        need(witness['receipt']==receipt and witness['carrier']==carrier and
             (witness['root_review']['result']['decision_id'] if witness.get('root_review') else None)==result['root_decision'],'Root receipt')
        print('Signed reservation record',H(body),result['status'],'held',n)
        count+=1
        held+=n
    need(total or count,'no local item or reservation available')
    print('Verified local item decisions',total,'signed records',count,'held units',held)
def main():
    os.umask(0o077)
    base=Path(sys.argv[1]).absolute()
    lock=base/'Green Station data.service.lock'
    database=base/'Online Pizzeria data/Personal Green/home.sqlite'
    genesis=base/'Green Station data/state/pilot_genesis.json'
    for p in (lock,database,genesis):
        need(p.resolve()==p and p.is_file() and p.stat().st_uid==os.getuid(),'local owner')
    with lock.open('rb') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(not any(database.parent.glob('home.sqlite-*')),'close Green before checking')
        with contextlib.closing(sqlite3.connect(database.as_uri()+'?immutable=1',uri=True)) as c:
            c.execute('PRAGMA trusted_schema=OFF')
            need(c.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'database integrity')
            examine(c,json.loads(genesis.read_bytes())['installation_id'])
if __name__=='__main__':main()
