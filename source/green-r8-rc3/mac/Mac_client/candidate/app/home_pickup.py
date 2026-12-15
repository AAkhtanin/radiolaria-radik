"""Home pickup. Seller release, buyer agreement and local kitchen disposition are separate acts."""
import json
import secrets
import sys
import time

from . import home_pickup_wire as wire, home_public_terms as terms, public_documents as p
from .kitchen_stock import BAG, BAG_SHA, LIMIT, RECIPE_SHA, trace_span

from . import home_handoff_window as window

require=p.require


def now():
    return int(time.time())


def decode(raw):
    require(type(raw) is str and 0<len(raw)<=81000,'public_pickup_file')
    item=json.loads(raw)
    require(p.raw(item)==raw.encode(),'public_pickup_noncanonical')
    return item


def encode(value):
    data=p.raw(value).decode()
    require(len(data)<=81000,'public_pickup_file')
    return data


def anchor(q):
    _,_,seller,buyer=wire.quote(q)
    return dict(buyer=buyer['signer'],seller=seller['signer'],rule=q['rule'])


def join_anchor(packet,t):
    return p.digest(dict(buyer=t['buyer'],seller=t['seller'],rule=packet['order']['quote']['rule']))


def local(material,owner):
    require(all(material[k]==v for k,v in owner.items()),'public_pickup_installation')


class Pickup:
    def __init__(self,domains):
        self.d=domains
        self.store=domains.home.folder/'domain-visitor'
        self.active={}
        with domains.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS pickup_documents(kind TEXT,id TEXT,body BLOB,PRIMARY KEY(kind,id))')

    @property
    def stock(self):
        return self.d.home.stock

    def reviewed(self,kind,fields,until,checks,*,store=None,permission=None):
        name={wire.ADDRESS:'address_pickup',wire.APPROVAL:'approve_pickup',wire.TRANSFER:'release_pickup',
              wire.PERMIT:'authorize_inspection',wire.RECEIPT:'decide_pickup'}[kind]
        m=dict(**self.d.owner(),**fields,issued=now(),until=min(until,self.d.lease()))
        require(m['issued']<m['until'],'public_pickup_expired')
        decision=self.d.worker.decision(name,m,checks,permission=permission)
        statement=p.sign(store or self.store,kind,dict(material=m,decision=decision['result']['decision_id'],
                                                        root_sha256=p.digest(decision)))
        local(m,self.d.owner())
        require(m['issued']<=time.time()<min(self.d.lease(),m['until']),'public_pickup_expired')
        return dict(statement=statement,review=decision)

    def keep(self,kind,key,build):
        with self.d.db() as db:
            db.execute('BEGIN IMMEDIATE')
            old=db.execute('SELECT body FROM pickup_documents WHERE kind=? AND id=?',(kind,key)).fetchone()
            if old:return json.loads(old[0])
            body=build(db)
            db.execute('INSERT INTO pickup_documents VALUES(?,?,?)',(kind,key,p.raw(body)))
            return body

    def address(self):
        card=self.d.card()
        def issue(db):
            claim=self.reviewed(wire.ADDRESS,dict(signer=card['signer'],profile=BAG['version']),
                                now()+3600,dict(current_owner=True,receipt_only=True))
            value=dict(card=card,address=claim)
            wire.receiver(value)
            return value
        return self.keep('address',secrets.token_hex(16),issue)

    def quote(self,read):
        history=self.d.discovery.history(p.digest_format(read) if len(read)==64 else read)
        start=history['opened']
        end=history['read']
        require(start['route']=='DIRECTORY' and end['verdict']['reason']=='FITS'
                and end['verdict']['action'] is False,'public_pickup_terms')
        grant=self.d.discovery.source(start['scope'],'SEARCH')
        require(start['directory']==grant['card'] and start['data']['card']==self.d.card(),'public_pickup_buyer')
        q=dict(listing=start['listing'],data=start['data'],response=end['proof'],rule=start['policy'],
               read=p.digest(history))
        c,doc,_,_=wire.quote(q)
        require(terms.check_response(q['listing'],q['data']['card'],q['data']['request'],c,q['rule'],now())==end['verdict'],
                'public_pickup_terms')
        return q

    def approve(self,v):
        p.shape(v,'receiver read lot')
        addr=decode(v['receiver'])
        info=wire.receiver(addr)
        q=self.quote(v['read'])
        order=dict(receiver=addr,quote=q)
        fields=wire.fields(order,v['lot'])
        def issue(db):
            c,doc,_,_=wire.quote(q)
            until=min(info['until'],doc['until'],c['credential']['value']['until'])
            order['approval']=self.reviewed(wire.APPROVAL,fields,until,
                    dict(current_purchaser=True,exact_quote=True,eligible_supplier=True,recipient_selected=True))
            wire.pack(order)
            require(wire.same(q,self.quote(v['read'])),'public_pickup_changed')
            return order
        return self.keep('approval',p.digest(fields),issue)

    def release(self,order,*,transaction=None):
        approval,details=wire.pack(order)
        q=order['quote']
        fields=wire.handoff_fields(order,details)
        with self.d.lock:
            def issue(db):
                active=next((x for x in self.d.active.values() if x['listing']==q['listing']),None)
                grant=self.d.current(db,active)[0]
                c,doc,_,_=wire.quote(q)
                require(active.get('document')==c['document'] and active['credential']==c['credential']
                        and doc['available']>0,'public_pickup_seller')
                proof=db.execute('SELECT body FROM domain_offers WHERE case_id=?',(c['offer']['value']['case'],)).fetchone()
                require(proof and wire.same(json.loads(proof[0]),dict(**q['data'],offer=c['offer'],
                        listing=q['listing'],native=None)),'public_pickup_original')
                require(approval['issued']<=time.time()<approval['until'],'public_pickup_expired')
                transfer=self.reviewed(wire.TRANSFER,fields,now()+7200,
                     dict(current_service=True,verified_purchaser=True,local_handoff=True),store=active['server'].store)
                packet=dict(order=order,handoff=transfer)
                t=wire.inspect(packet)
                require(self.d.current(db,active)[0]==grant and time.time()<approval['until'],'public_pickup_expired')
                return packet
            if transaction is not None:
                require(transaction.in_transaction,'mill_transaction')
                key=p.digest([details['seller'],details['lot']])
                result=issue(transaction)
                transaction.execute('INSERT INTO pickup_documents VALUES(?,?,?)',('handoff',key,p.raw(result)))
                return result
            require(not self.d.procurement.managed(),'paid_pickup_required')
            result=self.keep('handoff',p.digest([details['seller'],details['lot']]),issue)
            require(wire.same(result['order'],order),'public_pickup_lot_used')
            return result

    def check_receiver(self,packet):
        from . import home_handoff_wire
        if packet['handoff']['statement']['purpose']==home_handoff_wire.RECEIPT:
            return self.d.handoff.verify_received(packet)
        t=wire.inspect(packet)
        addr=packet['order']['receiver']
        local(wire.receiver(addr),self.d.owner())
        require(p.certificate_for(self.store)==addr['card']['certificate'],'public_pickup_recipient')
        with self.d.db() as db:
            require(db.execute("SELECT 1 FROM pickup_documents WHERE kind='address' AND body=?",
                              (p.raw(addr),)).fetchone(),'public_pickup_recipient')
        return t

    def register(self,v):
        p.shape(v,'packet trusted')
        packet=decode(v['packet'])
        t=self.check_receiver(packet)
        require(wire.same(decode(v['trusted']),anchor(packet['order']['quote'])),'public_pickup_untrusted')
        return self.register_verified(packet,t)

    def register_verified(self,packet,t):
        key=wire.decision_id(t)
        self.stock.enable_bags(self.d.owner())
        with self.stock.db() as db:
            db.execute('BEGIN IMMEDIATE')
            old=db.execute('SELECT body FROM pickup_transfers WHERE id=?',(key,)).fetchone()
            if old:
                require(old[0]==p.raw(packet),'public_pickup_changed')
            else:
                self.current(t)
                lot=p.digest([t['seller'],t['lot']])
                require(not db.execute('SELECT 1 FROM pickup_transfers WHERE lot=?',(lot,)).fetchone(),
                        'public_pickup_lot_used')
                db.execute('INSERT INTO pickup_transfers VALUES(?,?,?)',(key,lot,p.raw(packet)))
                self.step(db,key,'REGISTER',p.sign(self.store,'pickup.join.v01',
                     dict(id=key,anchor=join_anchor(packet,t),packet=p.digest(packet),at=now())))
            db.commit()
        return dict(id=key,already_recorded=bool(old))

    def current(self,t):
        require(t['issued']<=time.time()<min(t['until'],self.d.lease()),'public_pickup_expired')

    def step(self,db,key,kind,body):
        db.execute('INSERT INTO pickup_steps(id,kind,body,digest) VALUES(?,?,?,?)',
                   (key,kind,p.raw(body),p.digest(body)))

    def read(self,db,key):
        row=db.execute('SELECT body FROM pickup_transfers WHERE id=?',(p.digest_format(key),)).fetchone()
        require(row,'public_pickup_not_received')
        packet=json.loads(row[0])
        t=self.check_receiver(packet)
        card=packet['order']['receiver']['card']
        require(wire.decision_id(t)==key,'public_pickup_transfer')
        join=self.step_value(db,key,'REGISTER',None)
        value=p.verify(card,'pickup.join.v01',join)
        require(value['id']==key and value['packet']==p.digest(packet) and
                value['anchor']==join_anchor(packet,t) and
                t['issued']<=value['at']<t['until'],'public_pickup_join')
        return packet,t,card

    def step_value(self,db,key,kind,digest):
        row=db.execute('SELECT body,digest FROM pickup_steps WHERE id=? AND kind=? AND (? IS NULL OR digest=?) ORDER BY seq DESC LIMIT 1',
                       (key,kind,digest,digest)).fetchone()
        require(row and row[1]==p.digest(json.loads(row[0])),'public_pickup_step')
        return json.loads(row[0])

    def scope(self,db,key,token,packet,card):
        require(self.active.get(key)==token and token,'public_pickup_authority_required')
        grant=self.step_value(db,key,'PERMIT',token)
        m=wire.reviewed(card,wire.PERMIT,grant)
        local(m,self.d.owner())
        require(m['id']==key and m['packet']==p.digest(packet) and m['allow']==wire.ACTIONS
                and m['cook']==card['signer'] and m['issued']<=time.time()<min(m['until'],self.d.lease()),
                'public_pickup_authority_required')
        return m

    def history(self,db):
        received=0
        results={}
        local_owner=self.d.owner()
        require(db.execute('SELECT installation,recipe FROM management WHERE id=1').fetchone()
                in ((local_owner['installation'],BAG_SHA),(local_owner['installation'],RECIPE_SHA)),
                'public_pickup_installation')
        for seq,key,raw,encoded,digest,delta,total,trace in db.execute('SELECT * FROM pickup_entries ORDER BY seq'):
            packet,t,card=self.read(db,key)
            receipt=json.loads(encoded)
            m=wire.reviewed(card,wire.RECEIPT,receipt)
            local(m,local_owner)
            request=json.loads(raw)
            scope=wire.reviewed(card,wire.PERMIT,self.step_value(db,key,'PERMIT',request['permit']))
            observation=p.verify(card,wire.OBSERVE,self.step_value(db,key,'OBSERVE',request['observation']))
            local(scope,local_owner)
            require(scope['id']==key==request['id']==observation['id']==m['id'] and scope['allow']==wire.ACTIONS
                    and scope['cook']==t['recipient']==m['cook'] and scope['packet']==p.digest(packet)==m['packet']
                    and request['permit']==observation['permit'] and scope['issued']<=observation['at']<=m['issued']<m['until']<=scope['until']<=t['until']
                    and m['input']==p.digest(request) and m['lot']==t['lot'] and m['transfer']==t['transfer']
                    and m['profile']==BAG_SHA and m['choice']==request['choice'] in wire.ACTIONS
                    and m['reason']==request['reason'] and m['observation']==request['observation'],
                    'public_pickup_receipt')
            change=int(m['choice']=='ACCEPT')
            require(seq==len(results)+1==m['sequence'] and p.digest(receipt)==digest and m['before']==received
                    and change==delta==m['delta'] and received+delta==total==m['after']<=LIMIT,
                    'public_pickup_balance')
            received=total
            results[key]=dict(id=key,receipt=receipt,digest=digest,input=request,observation=observation)
            if window.limited(packet):
                results[key]['window']=window.verify(local_owner,packet,
                    self.step_value(db,key,'REGISTER',None),
                    self.step_value(db,key,'PERMIT',request['permit']),
                    self.step_value(db,key,'OBSERVE',request['observation']),request,receipt)
        return received,results

    def snapshot(self):
        if not hasattr(self.d.home,'stock') or not self.stock.path.exists():return []
        with self.stock.db() as db:
            db.execute('BEGIN')
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='pickup_entries'").fetchone():return []
            total,done=self.history(db)
            rows=[]
            for key, in db.execute('SELECT id FROM pickup_transfers ORDER BY rowid'):
                packet,t,card=self.read(db,key)
                active=self.active.get(key)
                if active and key not in done:
                    m=wire.reviewed(card,wire.PERMIT,self.step_value(db,key,'PERMIT',active))
                    if time.time()>=min(m['until'],self.d.lease()):active=None
                rows.append(dict(id=key,lot=t['lot'],transfer=t['transfer'],until=t['until'],terms=t['terms'],
                     price=t['terms']['price_minor'],seller=t['seller'],buyer=t['buyer'],product=t['product'],
                     receiver=t['recipient'],total=total,document=t['document'],limit=t['ceiling_minor'],
                     permission=active if key not in done else None,receipt=done.get(key,{}).get('digest')))
                if 'window' in done.get(key,{}):
                    rows[-1]['window']=done[key]['window']
            return rows

    def command(self,op,v):
        if op=='address':return encode(self.address())
        if op=='profile':return encode(anchor(self.quote(v)))
        if op=='approve':return encode(self.approve(v))
        if op=='release':return encode(self.release(decode(v)))
        if op=='register':return self.register(v)
        require(op in ('permit','open','revoke','observe','decide','original'),'public_pickup_operation')
        key=p.digest_format(v['id'])
        with self.stock.db() as db:
            db.execute('BEGIN IMMEDIATE')
            packet,t,card=self.read(db,key)
            total,done=self.history(db)
            if op=='original':
                p.shape(v,'id')
                return dict(original=done.get(key))
            if op=='decide':
                p.shape(v,'id permit observation choice reason')
                if key in done:
                    require(wire.same(done[key]['input'],v),'public_pickup_conflict')
                    return dict(original=done[key],duplicate=True)
            require(key not in done,'public_pickup_conflict')
            self.current(t)
            if op=='permit':
                p.shape(v,'id packet')
                require(v['packet']==t['transfer'] and key not in self.active,'public_pickup_permit')
                grant=self.reviewed(wire.PERMIT,dict(id=key,packet=p.digest(packet),allow=wire.ACTIONS,
                     session=secrets.token_hex(16),cook=card['signer']),t['until'],
                     dict(local_owner=True,verified_transfer=True,both_choices=True))
                self.step(db,key,'PERMIT',grant)
                db.commit()
                self.active[key]=p.digest(grant)
                return dict(permit=self.active[key])
            token=p.digest_format(v['permit'])
            m=self.scope(db,key,token,packet,card)
            if op=='open':
                p.shape(v,'id permit')
                return dict(grant=m,packet=packet)
            if op=='revoke':
                p.shape(v,'id permit')
                self.step(db,key,'REVOKE',p.sign(self.store,wire.REVOKE,dict(id=key,permit=token,at=now())))
                db.commit()
                del self.active[key]
                return dict(revoked=True)
            if op=='observe':
                p.shape(v,'id permit text')
                seen=p.sign(self.store,wire.OBSERVE,dict(id=key,permit=token,at=now(),text=wire.text(v['text'],480),
                                                       nonce=secrets.token_hex(16)))
                self.step(db,key,'OBSERVE',seen)
                db.commit()
                return dict(observation=p.digest(seen),seen=seen)
            sight=self.step_value(db,key,'OBSERVE',v['observation'])
            obs=p.verify(card,wire.OBSERVE,sight)
            require(obs['id']==key and obs['permit']==token and m['issued']<=obs['at']<=time.time(),
                    'public_pickup_observation')
            require(v['choice'] in wire.ACTIONS,'public_pickup_choice')
            require(type(v['reason']) is str and (v['reason'] or v['choice']=='ACCEPT'),'public_pickup_reason')
            if v['reason']:wire.text(v['reason'],360)
            start=time.time_ns()
            delta=int(v['choice']=='ACCEPT')
            require(total+delta<=LIMIT,'public_pickup_overflow')
            body=dict(id=key,transfer=t['transfer'],packet=p.digest(packet),profile=BAG_SHA,lot=t['lot'],
                      cook=card['signer'],input=p.digest(v),observation=v['observation'],choice=v['choice'],
                      reason=v['reason'],before=total,delta=delta,after=total+delta,sequence=len(done)+1)
            if window.limited(packet):
                body['window']=window.propose(packet,self.step_value(db,key,'REGISTER',None),
                                              self.step_value(db,key,'PERMIT',token),sight)
            receipt=self.reviewed(wire.RECEIPT,body,m['until'],
                dict(verified_handoff=True,current_cook=True,recorded_observation=True,explicit_choice=True),
                permission='owner:pickup:'+token)
            digest=p.digest(receipt)
            wire.reviewed(card,wire.RECEIPT,receipt)
            span=trace_span('PICKUP',len(done)+1,digest,start,time.time_ns())
            db.execute('INSERT INTO pickup_entries VALUES(?,?,?,?,?,?,?,?)',
                       (len(done)+1,key,p.raw(v),p.raw(receipt),digest,delta,total+delta,p.raw(span)))
            sys.audit('radik.pickup.before_commit',key,digest)
            self.current(t)
            self.scope(db,key,token,packet,card)
            balance,checked=self.history(db)
            require(balance==total+delta,'public_pickup_balance')
            if window.limited(packet):
                verified=checked[key]['window']
                require(verified['signed'] and checked[key]['digest']==digest,window.ERROR)
                require(verified['at_s']<=time.time()<verified['until_s'],window.ERROR)
            require(time.time()<m['until'],'public_pickup_expired')
            db.commit()
            self.active.pop(key,None)
            sys.audit('radik.pickup.committed',key,digest)
            return dict(original=self.history(db)[1][key],duplicate=False)
