"""Explicit dependencies of read-only discovery and owner-directed placement."""
import json
import re
import secrets
import sys
import time

from . import public_documents as p, home_public_terms as terms, home_domain_wire as wire
from . import home_domain_package as pkg, field_profile as field, anchored, outbound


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
        self.route_for(grant)
        return grant

    def origin(self,grant,endpoint=None):
        if not field.origin(grant,endpoint):
            return False
        info=grant['profile']
        if info['profile']==anchored.VERSION:
            p.require(info['release']==self.settings(), 'public_directory_identity')
            p.require(not terms.search(grant['card'],[],grant['proof'],live=False),'public_directory_identity')
        return True

    def route_for(self,grant):
        if self.origin(grant):
            if grant['profile']['profile']==anchored.VERSION:
                return field.validate(grant['profile'])
            info=self.settings()
            p.require(info==grant['profile'],'public_directory_identity')
            return info

    def trust(self,value,*,profile=None,challenge=None):
        p.shape(value,'address card action')
        loc=parse_address(value['address']) if profile is None else 'profile:'+p.digest(profile)
        card=value['card']
        action=value['action']
        if profile is not None and profile['profile']==anchored.VERSION:
            anchored.validate(profile,live=True)
            p.require(action in ('SEARCH','PLACE') and profile['card']==card and profile['release']==self.settings()
                      and challenge and challenge['tls_certificate']==profile['tls_certificate'],'public_directory_identity')
        else:
            p.require(challenge is None and action in ('SEARCH','PLACE') and
                      (loc==address(card) if profile is None else profile['card']==card and profile==self.settings()),'public_directory_identity')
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
        if challenge is None:
            _,span=p.request(card,'DOMAIN_SEARCH',dict(terms=[]),profile=profile)
        else:
            span=challenge
        p.require(not terms.search(card,[],span),'public_directory_identity')
        until=min(int(time.time())+3600,self.d.lease())
        if profile is not None:until=min(until,field.validate(profile)['expires'])
        p.require(time.time()<until,'public_directory_scope')
        grant=self.record('SOURCE',address=loc,card=card,action=action,until=until,proof=span,
                          **({'profile':profile} if profile else {}))
        self.live[(card['signer'],action)]=(grant['id'],p.digest(grant))
        return grant

    def profile(self):
        info=self.settings()
        p.require('card' in info,'public_directory_scope')
        return info['card']

    def settings(self):
        from config import pilot_genesis as g
        build=self.d.build
        name=('support/research_directory.json' if self.d.profile in ('bag','research','planning')
              else 'support/training_directory.json')
        raw=g.read(build.code_root,name,16384)
        p.require(pkg.sha(raw)==json.loads(build.manifest_bytes)['pins'][name],'public_directory_identity')
        info=json.loads(raw)
        if info.get('version')==anchored.reader.PROFILE:
            return anchored.settings(info)
        if info.get('profile')==field.VERSION:return field.validate(info)
        p.shape(info,'profile title card')
        p.require(info['profile']=='green.directory.training.v01' and
                  info['title']=='Green Training Directory','public_directory_identity')
        p.endpoint(info['card'])
        return info

    @staticmethod
    def reading(words,quantity=None):
        p.require(type(words) is list and 1<=len(words)<=8 and
                  p.words(' '.join(words))==words and
                  all(0<len(t.encode())<=64 for t in words),'public_lookup_terms')
        spec=dict(words=words,reading='PUBLIC_ONLY',policy=None,policy_id=None,policy_sha256=None)
        if quantity is not None:spec['quantity']=pkg.integer(quantity,1,1440)
        return spec

    @staticmethod
    def search_data(spec):
        if 'quantity' in spec:
            from . import lot_reader
            p.require(spec.get('reading')=='PUBLIC_ONLY','public_terms_read_only')
            return lot_reader.query(spec['words'],spec['quantity'])
        return dict(terms=spec['words'])

    @staticmethod
    def candidates(card,spec,span,*,live=True):
        rows=terms.search(card,spec['words'],span,live=live,quantity=spec.get('quantity'))
        if spec.get('reading')=='PUBLIC_ONLY' and 'quantity' not in spec:
            p.require(all(ad['value']['endpoint']['port']!=outbound.ROUTE
                          or ad['value']['descriptor']['default']==1 for ad in rows),'public_fixed_offer')
        return rows

    def first(self,action,value):
        if action=='browse':
            p.shape(value,'words quantity' if 'quantity' in value else 'words')
            spec=self.reading(value['words'],pkg.integer(value['quantity'],1,1440) if 'quantity' in value else None)
            mode='SEARCH'
        else:
            p.shape(value,'id terms')
            terms.terms(value['terms'],quantity=value['terms']['quantity'])
            mode='PLACE'
        try:
            info=self.settings()
            challenge=None
            if info.get('version')==anchored.reader.PROFILE:
                p.require(mode in ('SEARCH','PLACE') and anchored.supported(info),'public_directory_scope')
                info,challenge=anchored.open_search(info)
            card=info['card']
            grant=self.trust(dict(card=card,address=address(card),action=mode),
                             profile=info if info['profile'] in (field.VERSION,anchored.VERSION) else None, challenge=challenge)
        except (OSError,EOFError,ValueError,KeyError,TypeError) as exc:
            return self.problem(exc,action=mode)
        if mode=='SEARCH':
            return self.query(grant,spec)
        return self.d.enable(dict(id=value['id'],recipient=None,minutes=60),value['terms'],placement=grant['id'])

    def problem(self,exc,**context):
        import ssl
        if isinstance(exc,(ConnectionError,TimeoutError,EOFError)) or (
                isinstance(exc,OSError) and not isinstance(exc,(ssl.SSLError,FileNotFoundError))):
            status='DIRECTORY_UNAVAILABLE'
        elif str(exc)=='public_directory_scope':
            status='PERMISSION_ENDED'
        else:
            status='DIRECTORY_IDENTITY_UNCONFIRMED'
        return self.record('UNVERIFIED',status=status,**context)

    def spec(self,event):
        if event.get('reading')=='PUBLIC_ONLY':
            spec=self.reading(event['words'],pkg.integer(event['quantity'],1,1440) if 'quantity' in event else None)
            p.require(all(event[k]==v for k,v in spec.items()),'public_terms_read_only')
            return spec
        p.require('quantity' not in event,'public_terms_policy')
        policy=self.get(event['policy_id'],'POLICY')['policy']
        p.require(event['policy']==policy and event['policy_sha256']==p.digest(policy),'public_terms_policy')
        return {k:event[k] for k in ('words','policy','policy_id','policy_sha256')}

    @staticmethod
    def checked(spec,listing,visitor,ask,bundle,at,*,live=True):
        if spec.get('reading')=='PUBLIC_ONLY':
            p.require(pkg.integer(ask['value']['quantity'],1,1440)==spec.get('quantity',1),'public_fixed_offer')
            return terms.first_read(listing,visitor,ask,bundle,at,live=live)
        return terms.check_response(listing,visitor,ask,bundle,spec['policy'],at,live=live)

    def select(self,choice):
        p.shape(choice,'policy words')
        rule=self.get(choice['policy'],'POLICY')
        words=sorted(set(p.words(pkg.label(choice['words'],180))))
        p.require(0<len(words)<=24 and all(len(t.encode())<=64 for t in words),'public_lookup_terms')
        return dict(words=words,policy=rule['policy'],policy_id=rule['id'],policy_sha256=p.digest(rule['policy']))

    def find(self,value):
        p.shape(value,'scope choice')
        grant=self.source(value['scope'],'SEARCH')
        return self.query(grant,self.select(value['choice']))

    def query(self,grant,spec):
        from . import home_choices
        kitchen={} if 'quantity' in spec else home_choices.binding(self,spec)
        try:
            _,span=outbound.search(grant['card'],'DOMAIN_SEARCH',self.search_data(spec),profile=self.route_for(grant))
            rows=self.candidates(grant['card'],spec,span)
            self.source(grant['id'],'SEARCH')
        except (OSError,EOFError,ValueError,KeyError,TypeError) as exc:
            return self.problem(exc,scope=grant['id'],directory=grant['card'],**spec)
        return self.record('SEARCH',scope=grant['id'],directory=grant['card'],proof=span,
                           matches=[p.digest(row) for row in rows],**spec,**kitchen)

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
            spec=self.spec(event)
            rows=self.candidates(grant['card'],spec,event['proof'],live=False)
            p.require(event['matches']==[p.digest(row) for row in rows],'public_document_origin')
            listing=next((r for r in rows if p.digest(r)==value['listing']),None)
            p.require(listing and value['listing'] in event['matches'],'public_domain_select_listing')
            # A still-unexpired listing may have been withdrawn since the selected search.
            try:
                _,fresh=outbound.search(grant['card'],'DOMAIN_SEARCH',self.search_data(spec),profile=self.route_for(grant))
                now=self.candidates(grant['card'],spec,fresh)
                self.source(grant['id'],'SEARCH')
            except (OSError,EOFError,ValueError,KeyError,TypeError) as exc:
                return self.problem(exc,scope=grant['id'],directory=grant['card'],search=event['id'])
            if listing not in now:
                return self.record('STALE',search=event['id'],listing=value['listing'],proof=fresh)
            via=dict(route='DIRECTORY',confirmed=fresh,search=event['id'],scope=grant['id'],directory=grant['card'])
        service=p.advertisement(listing)
        p.require(service['capability']==p.DOMAIN_CAPABILITY and service['descriptor']['reserve'] is None
                  and set(spec['words']).intersection(service['terms']),'public_terms_read_only')
        endpoint=service['endpoint']
        profile=None
        if spec.get('reading')=='PUBLIC_ONLY':
            # The release pins a finite set of service slots. The host is
            # never derived from search text, an owner file or a redirect.
            p.require(via['route']=='DIRECTORY','public_directory_identity')
            profile=self.route_for(grant)
            if 'quantity' in spec:
                p.require(profile and profile['profile']==anchored.VERSION and endpoint['port']==outbound.ROUTE
                          and terms.fixed_quantity(service['descriptor'])==spec['quantity'],'public_fixed_offer')
            expected=profile['card'] if profile else self.profile()
            p.require(via['directory']==expected,'public_directory_identity')
            p.require(endpoint['port'] in (field.SLOTS if profile else p.TRAINING_SLOTS),
                      'public_training_route')
        visitor=self.d.card()
        case=key()
        ask=p.sign(self.d.home.folder/'domain-visitor',wire.ASK,
                   dict(case=case,target=endpoint['signer'],listing=p.digest(listing),
                        quantity=spec.get('quantity',1) if spec.get('reading')=='PUBLIC_ONLY' else spec['policy']['quantity'],until=service['until']))
        wire.question(visitor,ask,listing)
        data=dict(card=visitor,request=ask)
        opened=self.record('OPEN',case=case,listing=listing,authorization='READ_ONCE',
                           data=data,**via,**spec)
        try:
            if profile and profile['profile']==anchored.VERSION and endpoint['port']==outbound.ROUTE:
                result,span=outbound.quote(profile,endpoint,data,listing=listing)
            else:
                result,span=p.request(endpoint,'DOMAIN_QUOTE',data,signed_refusals=True,profile=profile)
            if via['route']=='DIRECTORY':
                self.source(via['scope'],'SEARCH')
            if 'error' in result:
                return self.record('DECLINED',opened=opened['id'],proof=span,reason=result['error'])
            at=span['ended_ns']//10**9
            p.require(at<self.d.lease(),'public_directory_scope')
            verdict=self.checked(spec,listing,visitor,ask,result,at)
            return self.record('READ',opened=opened['id'],checked=at,proof=span,verdict=verdict)
        except (OSError,EOFError,ValueError,KeyError,TypeError) as exc:
            status='SERVICE_UNAVAILABLE' if isinstance(exc,(ConnectionError,TimeoutError,EOFError)) else 'SERVICE_UNVERIFIED'
            return self.record('UNVERIFIED_READ',opened=opened['id'],status=status)

    def history(self,entry):
        event=self.get(entry,'READ')
        start=self.get(event['opened'],'OPEN')
        listing=start['listing']
        ad=p.advertisement(listing,current=False)
        spec=self.spec(start)
        p.require(start['authorization']=='READ_ONCE','public_terms_policy')
        if start['route']=='DIRECTORY':
            query=self.get(start['search'],'SEARCH')
            source=self.get(start['scope'],'SOURCE')
            self.origin(source,ad['endpoint'])
            selected=self.candidates(source['card'],spec,query['proof'],live=False)
            p.require(query['matches']==[p.digest(item) for item in selected],'public_document_origin')
            if 'quantity' in spec:
                p.require(source.get('profile',{}).get('profile')==anchored.VERSION,'public_fixed_offer')
            p.require(source['action']=='SEARCH' and query['scope']==source['id']
                      and source['card']==query['directory']==start['directory']
                      and self.spec(query)==spec and p.digest(listing) in query['matches']
                      and listing in selected
                      and listing in self.candidates(source['card'],spec,start['confirmed'],live=False),
                      'public_document_origin')
        else:
            p.require(start['route']=='CONTACT' and start['contact']==listing and spec['policy'] is not None,'public_document_origin')
        data=start['data']
        p.require(data['request']['value']['case']==start['case'] and event['checked']==event['proof']['ended_ns']//10**9,
                  'public_document_origin')
        reply=terms.reply(ad['endpoint'],'DOMAIN_QUOTE',data,event['proof'])
        verdict=self.checked(spec,listing,data['card'],data['request'],reply,event['checked'],live=False)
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
                spec=self.spec(entry)
                p.require(entry['directory']==source['card'] and source['action']=='SEARCH'
                          and entry['matches']==[p.digest(ad) for ad in
                                self.candidates(entry['directory'],spec,entry['proof'],live=False)],
                          'public_document_origin')
            elif entry['kind']=='SOURCE':
                p.require(not terms.search(entry['card'],[],entry['proof'],live=False)
                          and (self.origin(entry) or address(entry['card'])==entry['address']),'public_directory_identity')
        current=[json.loads(b) for b, in db.execute("SELECT body FROM discovery WHERE json_extract(body,'$.kind')='SOURCE'")]
        active=[r for r in current if self.live.get((r['card']['signer'],r['action']))==(r['id'],p.digest(r))
                and r['until']>time.time()]
        return dict(events=events,active=active,hosting=self.d.local.hosted if self.d.local.status()['hosting'] else None)

    def command(self,action,value):
        if action=='comparison':
            from . import home_choices
            return home_choices.reopen(self,value)
        if action in ('kitchen','compare'):
            from . import home_choices
            if action=='kitchen':
                return self.record('KITCHEN',policy=home_choices.policy(value))
            return home_choices.compare(self,value)
        if action in ('browse','list_here'):
            return self.first(action,value)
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

    def begin(self,active,contract,source,data_hash,available,card):
        ad=active['listing']
        body=terms.subject(ad,contract,source,data_hash,available)
        active['document']=p.sign(active['server'].store,body['schema'],body)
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
        if 'continuity' in row:
            p.require(operation=='PUBLISH' and not row['continuity']['stop'] and
                      len(row['routes'])==1 and card['signer'] in row['routes'] and
                      not row['routes'][card['signer']]['log'],'public_directory_check_first')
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
            if ad['endpoint']['port']==outbound.ROUTE and ad['descriptor']['default']>1:
                payload=dict(terms=ad['terms'][:8],quantity=terms.fixed_quantity(ad['descriptor']))
        if operation=='PUBLISH' and consent.get('scope'):
            p.require(self.source(consent['scope'],'PLACE')['card']==card,'public_directory_scope')
        event=dict(operation=operation,prior=prior,listing=digest,owner=self.d.owner(),source=card['signer'],
                   consent=consent,started_ns=time.time_ns(),state='UNKNOWN')
        location['log'].append(event)
        if operation!='CHECK':
            location['state']='UNKNOWN'
        self.save(domain,row)
        try:
            if ad['endpoint']['port']==outbound.ROUTE and card['port']==38561 and self.settings().get('version')==anchored.reader.PROFILE:
                result,span=outbound.placement(self,domain,listing,card,operation,payload,consent)
            else:
                settings=self.settings() if card['port']==38561 and sys.platform=='linux' else None
                result,span=p.request(card,'DOMAIN_SEARCH' if operation=='CHECK' else operation,payload,
                                      profile=settings if settings and settings.get('profile')==field.VERSION else None)
            sys.audit('radik.home.placement_response',operation,card['signer'],digest)
            if operation=='CHECK':
                matches=terms.search(card,payload['terms'],span,quantity=payload.get('quantity'))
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
            if primary and primary['signer']==target:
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
        if 'continuity' in row:
            from . import resumption
            return resumption.finish_stop(self.d,domain,row)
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
