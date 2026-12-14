"""Explicit dependencies of read-only discovery and owner-directed placement."""
import json
import re
import secrets
import sys
import time

from . import public_documents as p, home_public_terms as terms, home_domain_wire as wire
from . import home_domain_package as pkg


def address(card):
    p.endpoint(card)
    return '127.0.0.1:'+str(card['port'])


def parse_address(value):
    p.require(type(value) is str and re.fullmatch(r'127\.0\.0\.1:[1-9][0-9]{3,4}',value)
              and 1024<=int(value.split(':')[1])<=65535,'public_directory_address')
    return value


def key():
    return secrets.token_hex(16)


class Discovery:
    def __init__(self,domains):
        self.d=domains
        self.live={}
        with domains.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS discovery(id TEXT PRIMARY KEY, body BLOB NOT NULL)')

    def record(self,kind,**fields):
        event=dict(id=key(),kind=kind,owner=self.d.owner(),at_ns=time.time_ns(),**fields)
        with self.d.db() as db:
            db.execute('INSERT INTO discovery VALUES(?,?)',(event['id'],p.raw(event)))
        return event

    def get(self,event_id,kind):
        with self.d.db() as db:
            row=db.execute('SELECT body FROM discovery WHERE id=?',(wire.identifier(event_id),)).fetchone()
        p.require(row,'public_directory_event')
        value=json.loads(row[0])
        p.require(value['kind']==kind and value['id']==event_id and value['owner']==self.d.owner(),
                  'public_directory_event')
        return value

    def source(self,event_id,action):
        grant=self.get(event_id,'SOURCE')
        p.require(grant['action']==action and self.live.get((grant['card']['signer'],action))==(event_id,p.digest(grant)) and
                  grant['at_ns']/1e9<=time.time()<min(self.d.lease(),grant['until']),'public_directory_scope')
        return grant

    def trust(self,value):
        p.shape(value,'address card action')
        loc=parse_address(value['address'])
        card=value['card']
        action=value['action']
        p.require(action in ('SEARCH','PLACE') and loc==address(card),'public_directory_identity')
        with self.d.db() as db:
            prior=[json.loads(x) for x, in db.execute("SELECT body FROM discovery WHERE json_extract(body,'$.kind')='SOURCE'")]
        for row in prior:
            if row['address']==loc or row['card']['signer']==card['signer']:
                p.require(row['card']==card,'public_directory_key_changed')
        primary=self.d.home.setting('directory')
        if primary and (address(primary)==loc or primary['signer']==card['signer']):
            p.require(primary==card,'public_directory_key_changed')
        # The shipping resolver uses an unmatched token for the empty challenge.
        # No INDEX term list, seller or item is needed to identify the directory.
        _,span=p.request(card,'DOMAIN_SEARCH',dict(terms=[]))
        p.require(not terms.search(card,[],span),'public_directory_identity')
        until=min(int(time.time())+3600,self.d.lease())
        p.require(time.time()<until,'public_directory_scope')
        grant=self.record('SOURCE',address=loc,card=card,action=action,until=until,proof=span)
        self.live[(card['signer'],action)]=(grant['id'],p.digest(grant))
        return grant

    def select(self,choice):
        p.shape(choice,'policy words')
        rule=self.get(choice['policy'],'POLICY')
        words=sorted(set(p.words(pkg.label(choice['words'],180))))
        p.require(0<len(words)<=24 and all(len(t.encode())<=64 for t in words),'public_lookup_terms')
        return dict(words=words,policy=rule['policy'],policy_id=rule['id'],policy_sha256=p.digest(rule['policy']))

    def find(self,value):
        p.shape(value,'scope choice')
        grant=self.source(value['scope'],'SEARCH')
        spec=self.select(value['choice'])
        try:
            _,span=p.request(grant['card'],'DOMAIN_SEARCH',dict(terms=spec['words']))
            rows=terms.search(grant['card'],spec['words'],span)
            self.source(grant['id'],'SEARCH')
        except (OSError,EOFError,ValueError,KeyError,TypeError):
            return self.record('UNVERIFIED',scope=grant['id'],directory=grant['card'],**spec)
        return self.record('SEARCH',scope=grant['id'],directory=grant['card'],proof=span,
                           matches=[p.digest(row) for row in rows],**spec)

    def read(self,value):
        if 'contact' in value:
            p.shape(value,'contact choice')
            listing=value['contact']
            spec=self.select(value['choice'])
            via=dict(route='CONTACT',contact=listing)
        else:
            p.shape(value,'search listing')
            event=self.get(value['search'],'SEARCH')
            grant=self.source(event['scope'],'SEARCH')
            p.require(event['directory']==grant['card'],'public_directory_identity')
            rows=terms.search(grant['card'],event['words'],event['proof'],live=False)
            listing=next((r for r in rows if p.digest(r)==value['listing']),None)
            p.require(listing and value['listing'] in event['matches'],'public_domain_select_listing')
            # A still-unexpired listing may have been withdrawn since the selected search.
            try:
                _,fresh=p.request(grant['card'],'DOMAIN_SEARCH',dict(terms=event['words']))
                now=terms.search(grant['card'],event['words'],fresh)
                self.source(grant['id'],'SEARCH')
            except (OSError,EOFError,ValueError,KeyError,TypeError):
                return self.record('UNVERIFIED',scope=grant['id'],directory=grant['card'],search=event['id'])
            if listing not in now:
                return self.record('STALE',search=event['id'],listing=value['listing'],proof=fresh)
            spec={k:event[k] for k in ('words','policy','policy_id','policy_sha256')}
            via=dict(route='DIRECTORY',confirmed=fresh,search=event['id'],scope=grant['id'],directory=grant['card'])
        service=p.advertisement(listing)
        p.require(service['capability']==p.DOMAIN_CAPABILITY and service['descriptor']['reserve'] is None
                  and set(spec['words']).intersection(service['terms']),'public_terms_read_only')
        endpoint=service['endpoint']
        visitor=self.d.card()
        case=key()
        ask=p.sign(self.d.home.folder/'domain-visitor',wire.ASK,
                   dict(case=case,target=endpoint['signer'],listing=p.digest(listing),
                        quantity=spec['policy']['quantity'],until=service['until']))
        wire.question(visitor,ask,listing)
        data=dict(card=visitor,request=ask)
        opened=self.record('OPEN',case=case,listing=listing,authorization='READ_ONCE',
                           data=data,**via,**spec)
        try:
            result,span=p.request(endpoint,'DOMAIN_QUOTE',data,signed_refusals=True)
            if via['route']=='DIRECTORY':
                self.source(via['scope'],'SEARCH')
            if 'error' in result:
                return self.record('DECLINED',opened=opened['id'],proof=span,reason=result['error'])
            at=span['ended_ns']//10**9
            p.require(at<self.d.lease(),'public_directory_scope')
            verdict=terms.check_response(listing,visitor,ask,result,spec['policy'],at)
            return self.record('READ',opened=opened['id'],checked=at,proof=span,verdict=verdict)
        except (OSError,EOFError,ValueError,KeyError,TypeError):
            return self.record('UNVERIFIED_READ',opened=opened['id'])

    def history(self,entry):
        event=self.get(entry,'READ')
        start=self.get(event['opened'],'OPEN')
        listing=start['listing']
        ad=p.advertisement(listing,current=False)
        policy=self.get(start['policy_id'],'POLICY')['policy']
        p.require(policy==start['policy'] and p.digest(policy)==start['policy_sha256'] and start['authorization']=='READ_ONCE','public_terms_policy')
        if start['route']=='DIRECTORY':
            query=self.get(start['search'],'SEARCH')
            source=self.get(start['scope'],'SOURCE')
            p.require(source['action']=='SEARCH' and query['scope']==source['id']
                      and source['card']==query['directory']==start['directory']
                      and query['policy_id']==start['policy_id'] and start['words']==query['words']
                      and listing in terms.search(source['card'],query['words'],query['proof'],live=False)
                      and listing in terms.search(source['card'],query['words'],start['confirmed'],live=False),
                      'public_document_origin')
        else:
            p.require(start['route']=='CONTACT' and start['contact']==listing,'public_document_origin')
        data=start['data']
        p.require(data['request']['value']['case']==start['case'] and event['checked']==event['proof']['ended_ns']//10**9,
                  'public_document_origin')
        reply=terms.reply(ad['endpoint'],'DOMAIN_QUOTE',data,event['proof'])
        verdict=terms.check_response(listing,data['card'],data['request'],reply,policy,event['checked'],live=False)
        p.require(verdict==event['verdict'],'public_document_origin')
        return dict(opened=start,read=event,historical=True)

    def snapshot(self,db):
        events=[json.loads(b) for b, in db.execute('SELECT body FROM discovery ORDER BY rowid DESC LIMIT 60')]
        # Only signed records checked against their original query may carry
        # a verification label. This is local readback, never a live regrant.
        for entry in events:
            if entry['kind']=='READ':
                p.require(self.history(entry['id'])['read']==entry,'public_document_origin')
            elif entry['kind']=='SEARCH':
                source=self.get(entry['scope'],'SOURCE')
                p.require(entry['directory']==source['card'] and source['action']=='SEARCH'
                          and entry['policy']==self.get(entry['policy_id'],'POLICY')['policy']
                          and entry['policy_sha256']==p.digest(entry['policy'])
                          and entry['matches']==[p.digest(ad) for ad in
                                terms.search(entry['directory'],entry['words'],entry['proof'],live=False)],
                          'public_document_origin')
            elif entry['kind']=='SOURCE':
                p.require(not terms.search(entry['card'],[],entry['proof'],live=False)
                          and address(entry['card'])==entry['address'],'public_directory_identity')
        current=[json.loads(b) for b, in db.execute("SELECT body FROM discovery WHERE json_extract(body,'$.kind')='SOURCE'")]
        active=[r for r in current if self.live.get((r['card']['signer'],r['action']))==(r['id'],p.digest(r))
                and r['until']>time.time()]
        return dict(events=events,active=active,hosting=self.d.local.hosted if self.d.local.status()['hosting'] else None)

    def command(self,action,value):
        if action=='inspect':
            return dict(address=address(value),key=value['signer'])
        if action=='contact':
            ad=p.advertisement(value)
            return dict(owner=ad['owner'],key=ad['endpoint']['signer'])
        if action=='trust':
            return self.trust(value)
        if action=='close':
            row=self.get(value,'SOURCE')
            identity=(row['card']['signer'],row['action'])
            p.require(self.live.get(identity)==(value,p.digest(row)),'public_directory_scope')
            self.live.pop(identity)
            return self.record('CLOSED',scope=value)
        if action=='policy':
            return self.record('POLICY',policy=terms.rule(value))
        if action=='address':
            p.shape(value,'address choice')
            return self.record('IDENTITY_REQUIRED',address=parse_address(value['address']),
                               reachability='NOT_TESTED',**self.select(value['choice']))
        if action=='find':
            return self.find(value)
        if action=='read':
            return self.read(value)
        if action=='history':
            return self.history(value)
        if action=='credential':
            p.shape(value,'domain listing credential')
            with self.d.lock,self.d.db() as db:
                active=self.d.active.get(pkg.domain_name(value['domain']))
                self.d.current(db,active)
                p.require(active.get('document') and value['listing']==p.digest(active['listing']),'public_terms_binding')
                terms.attribute(value['credential'],active['server'].card['signer'],time.time())
                active['credential']=value['credential']
                return dict(attached=True)
        if action=='place':
            p.shape(value,'domain listing target operation scope')
            return self.place(value)
        raise ValueError('public_directory_operation')

    def begin(self,active,contract,source,data_hash,available):
        card=self.d.home.setting('directory')
        ad=active['listing']
        body=terms.subject(ad,contract,source,data_hash,available)
        active['document']=p.sign(active['server'].store,terms.PURPOSE,body)
        active['credential']=None
        return dict(policy=active['policy'],listing=ad,document=active['document'],
                    routes={card['signer']:dict(card=card,state='NEW',log=[])})

    def save(self,domain,row):
        with self.d.db() as db:
            rev=row['listing']['value']['revision']
            update=db.execute('UPDATE domain_listing SET body=? WHERE domain=? AND revision=?',
                              (p.raw(row),domain,rev))
            p.require(update.rowcount==1,'public_directory_placement')

    def route(self,domain,row,card,operation,consent):
        listing=row['listing']
        ad=p.advertisement(listing,current=operation!='WITHDRAW' and consent!='stop')
        p.require(domain==row['policy']['material']['domain'] and row['policy']['card']==ad['endpoint']
                  and p.digest(row['policy'])==ad['policy'] and
                  p.certificate_for(self.d.home.folder/'domain-services'/domain)==ad['endpoint']['certificate'],
                  'public_directory_placement')
        digest=p.digest(listing)
        location=row['routes'].setdefault(card['signer'],dict(card=card,state='NEW',log=[]))
        p.require(location['card']==card and operation in ('PUBLISH','CHECK','WITHDRAW'),
                  'public_directory_placement')
        prior=location['state']
        if (operation=='WITHDRAW' and prior=='REMOVED') or (operation=='PUBLISH' and prior in ('PUBLISHED','VISIBLE')):
            return dict(state=prior,repeated=True)
        if operation=='PUBLISH':
            p.require(prior in ('NEW','ABSENT'),'public_directory_check_first')
            payload=dict(ad=listing)
        elif operation=='WITHDRAW':
            p.require(prior in ('PUBLISHED','VISIBLE','ABSENT'),'public_directory_check_first')
            signed=p.sign(self.d.home.folder/'domain-services'/domain,'owner.withdraw_listing',
                          dict(signer=ad['endpoint']['signer'],advertisement=digest))
            payload=dict(card=ad['endpoint'],request=signed)
        else:
            payload=dict(terms=ad['terms'])
        if operation=='PUBLISH' and consent.get('scope'):
            self.source(consent['scope'],'PLACE')
        event=dict(operation=operation,prior=prior,listing=digest,owner=self.d.owner(),source=card['signer'],
                   consent=consent,started_ns=time.time_ns(),state='UNKNOWN')
        location['log'].append(event)
        if operation!='CHECK':
            location['state']='UNKNOWN'
        self.save(domain,row)
        try:
            result,span=p.request(card,'DOMAIN_SEARCH' if operation=='CHECK' else operation,payload)
            sys.audit('radik.home.placement_response',operation,card['signer'],digest)
            if operation=='CHECK':
                matches=terms.search(card,payload['terms'],span)
                present=listing in matches
                last=next((e['operation'] for e in reversed(location['log']) if e['operation']!='CHECK'),None)
                # Expiry also hides an entry. At cleanup require a positive signed
                # withdrawal if absence can no longer confirm the outcome.
                valid=ad['issued']*10**9<=span['started_ns']<=span['ended_ns']<ad['until']*10**9
                state='VISIBLE' if present else ('REMOVED' if last=='WITHDRAW' and valid else 'ABSENT')
            elif operation=='PUBLISH':
                p.require(result['advertisement']==digest and result['decision'],'public_domain_listing_ack')
                state='PUBLISHED'
            else:
                p.require(result['withdrawn']==digest,'public_domain_withdrawal_binding')
                state='REMOVED'
            event.update(proof=span,state=state)
            location['state']=state
        except (ValueError,KeyError,OSError,EOFError,TypeError):
            if operation=='CHECK' and prior!='REMOVED':
                location['state']='UNKNOWN'
        event['ended_ns']=time.time_ns()
        self.save(domain,row)
        return dict(state=event['state'])

    def place(self,value):
        domain=pkg.domain_name(value['domain'])
        op=value['operation']
        with self.d.lock,self.d.db() as db:
            active=self.d.active.get(domain)
            grant=self.d.current(db,active)[0]
            p.require(active.get('document') and value['listing']==p.digest(active['listing']),
                      'public_directory_placement')
            row=json.loads(db.execute('SELECT body FROM domain_listing WHERE domain=? AND revision=?',
                                      (domain,grant['revision'])).fetchone()[0])
            p.require(row['listing']==active['listing'] and active['document']==row['document'],
                      'public_directory_placement')
            primary=self.d.home.setting('directory')
            target=value['target']
            if primary['signer']==target:
                p.require(value['scope'] is None and op in ('CHECK','WITHDRAW'),'public_directory_scope')
                card=primary
            else:
                source=self.source(value['scope'],'PLACE')
                card=source['card']
                p.require(card['signer']==target,'public_directory_scope')
            if op!='PUBLISH':
                p.require(target in row['routes'],'public_directory_placement')
            if op=='WITHDRAW' and row['routes'][target]['state']!='REMOVED':
                p.require(any(k!=target and r['state']=='VISIBLE' for k,r in row['routes'].items()),
                          'public_directory_verify_target')
            consent=dict(scope=value['scope'],until=grant['until'],request=value)
            return self.route(domain,row,card,op,consent)

    def cleanup(self,domain,row):
        # Stop only withdraws this exact generation. Reconcile unresolved writes first.
        for target in row['routes'].values():
            if target['state']=='REMOVED':
                continue
            if target['state']=='UNKNOWN':
                self.route(domain,row,target['card'],'CHECK','stop')
            if target['state']=='NEW':
                target['state']='REMOVED'
            if target['state'] not in ('REMOVED','UNKNOWN'):
                self.route(domain,row,target['card'],'WITHDRAW','stop')
        p.require(all(x['state']=='REMOVED' for x in row['routes'].values()),'public_directory_check_first')
        row['withdrawal']=dict(ended_ns=time.time_ns(),sources=sorted(row['routes']))
        self.save(domain,row)
