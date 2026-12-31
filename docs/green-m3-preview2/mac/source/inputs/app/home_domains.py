"""Local Home packages, bounded discovery and one-effect reservation receipts."""
import base64
from contextlib import contextmanager
import json
import secrets
import sys
import threading
import time
from types import SimpleNamespace

from config import pilot_genesis as g
from . import home_domain_package as pkg, home_domain_wire as wire, public_documents as p
from .home_domain_worker import Worker
from . import anchored, outbound, resumption
from .home_services import owned_folder


class Domains:
    def __init__(self,home,project,build):
        self.home,self.project,self.build=home,project,build
        self.worker=Worker(build,project)
        self.lock=threading.RLock()
        self.commands=threading.RLock()
        self.active={}
        self.cleanup_failures=[]
        from .home_local_directory import LocalDirectory
        self.local=LocalDirectory(self)
        from .home_discovery import Discovery
        self.discovery=Discovery(self)
        from .home_pickup import Pickup
        self.pickup=Pickup(self)
        from .home_handoff import Handoff
        self.handoff=Handoff(self)
        self.port=None
        from .home_mill import Procurement
        self.procurement=Procurement(self)
        from .common_home import profile
        self.profile=profile(build)
        if self.profile in ('bag','research','questions','planning'):
            from .home_m6 import Desk
            from .mill_agreement import Agreement
            self.planning=Desk(self)
            self.deal=Agreement(self)
            if self.profile=='bag':
                from .home_bag import Packaging
                self.research=Packaging(self)
            elif self.profile in ('research','questions'):
                if self.profile=='research' and g.build_facts(build)[1].get('execution_scope')=='R10_OFFLINE_RESEARCH':
                    from .local_research import Inquiry as Research
                else:
                    from .home_risk import Research
                self.research=Research(self)
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS domain_preview(id TEXT PRIMARY KEY, package BLOB, source BLOB, exam BLOB);
                CREATE TABLE IF NOT EXISTS domain_admissions(id TEXT PRIMARY KEY, receipt BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS domain_listing(domain TEXT, revision INTEGER, body BLOB, PRIMARY KEY(domain,revision));
                CREATE TABLE IF NOT EXISTS domain_offers(case_id TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS domain_reservations(operation TEXT PRIMARY KEY, domain TEXT NOT NULL, item TEXT NOT NULL,
                     held INTEGER NOT NULL, request BLOB NOT NULL, receipt BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS domain_searches(id TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS domain_cases(id TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS domain_claims(id TEXT PRIMARY KEY, body BLOB NOT NULL);
            """)

    @contextmanager
    def db(self):
        with self.home.db() as db:
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA synchronous=FULL')
            yield db

    def owner(self):
        genesis=g.read(self.project,g.GENESIS)
        commit=json.loads(g.read(self.project,g.COMMIT))
        p.require(g.reference(g.GENESIS,genesis) in commit['initial_refs'],'public_domain_installation_binding')
        return dict(owner=self.home.setting('owner'),installation=json.loads(genesis)['installation_id'],
                    build=self.build.identity)

    @staticmethod
    def key(raw,data):
        return p.digest(dict(package=pkg.sha(raw),source=pkg.sha(data)))

    def item_preview(self, value):
        """Prepare a local fixed-quantity entry. No network or service grant."""
        p.shape(value,'name words item label total'+(' quantity' if 'quantity' in value else ''))
        quantity=pkg.integer(value.get('quantity',1),1,1440)
        p.require(type(value['words']) is str and 0<len(value['words'])<=256,
                  'public_domain_terms')
        source={k:value[k] for k in ('item','label','total')}
        pkg.inventory_fields(source)
        owner=dict(name=value['name'],terms=sorted(set(p.words(value['words']))),source=source)
        pkg.owner_fields(owner)
        inp,out,effect=pkg.TYPES[pkg.RELATION]
        descriptor=dict(query=dict(label='Units',minimum=quantity,maximum=quantity,default=quantity),
            read=dict(input=inp,result=out,right=pkg.READ),reserve=dict(result=effect,right=pkg.RESERVE))
        implementation=dict(sql='SELECT CASE WHEN COALESCE(SUM(portions),0)>=:requested '
                                'THEN :requested ELSE 0 END FROM lots')
        package=dict(format=pkg.FORMAT,runtime=pkg.RELATION,publisher='Green Home',
                     version='1',domain='item_'+p.digest(value['item'])[:24],
                     descriptor=descriptor,implementation=implementation)
        with self.db() as db:
            return self.stage(db,p.raw(package),p.raw(owner))

    def preview(self, value):
        p.shape(value,'package source')
        raw, data = (base64.b64decode(value[n],validate=True) for n in ('package','source'))
        with self.db() as db:
            return self.stage(db,raw,data)

    def stage(self,db,raw,data,exam=None):
        info=pkg.inspect(raw,data)
        key=self.key(raw,data)
        db.execute('INSERT OR IGNORE INTO domain_preview VALUES(?,?,?,NULL)',(key,raw,data))
        _,_,existing,observed,_=self.package(db,key,admitted=False)
        p.require(existing==info,'public_domain_preview_changed')
        if exam is not None:
            p.require(exam['passed'] is True and exam['implementation']==info and (observed is None or observed==exam),
                      'public_domain_exam_changed')
            db.execute('UPDATE domain_preview SET exam=? WHERE id=?',(p.raw(exam),key))
        return dict(id=key,implementation=info)

    @staticmethod
    def examine_relation(raw,data):
        info=pkg.inspect(raw,data)
        package,value=pkg.load(raw,data)
        p.require(info['runtime']==pkg.RELATION,'public_domain_relation_required')
        controls=pkg.exam_relation(package,value['source'])
        return dict(implementation=info,passed=True,controls=controls)

    def package(self,db,key,*,admitted=True):
        p.digest_format(key)
        row=db.execute('SELECT package,source,exam FROM domain_preview WHERE id=?',(key,)).fetchone()
        p.require(row is not None,'public_domain_preview_required')
        raw,data,exam_raw=row
        info=pkg.inspect(raw,data)
        p.require(key==self.key(raw,data),'public_domain_package_changed')
        exam=json.loads(exam_raw) if exam_raw else None
        receipt=None
        if admitted:
            accepted=db.execute('SELECT receipt FROM domain_admissions WHERE id=?',(key,)).fetchone()
            p.require(accepted and exam and exam['passed'] and exam['implementation']==info,
                      'public_domain_exact_admission_required')
            receipt=json.loads(accepted[0])
            root=receipt['root_review']['result']
            owner=self.owner()
            p.require(all(receipt[k]==v for k,v in owner.items()) and receipt['id']==key
                      and receipt['exam_sha256']==p.digest(exam) and receipt['implementation']==info
                      and root['target_root_id']=='root:green:installation:'+owner['installation']
                      and root['decision']=='ACCEPT' and not root['permission_created'],
                      'public_domain_admission_changed')
        return raw,data,info,exam,receipt

    def lease(self):
        from config import pilot_installation
        genesis=json.loads(g.read(self.project,g.GENESIS))
        effective=pilot_installation.current(self.project,genesis)
        policy=g.checked_json(self.project,effective['policy_ref'])
        # Independent domain grants always need their own finite deadline.
        # Home permission never enables or renews one.
        if g.personal_policy(policy):
            return int(time.time()) + 14 * 86400
        return policy['expires_at']

    def examine(self,key):
        with self.db() as db:
            raw,data,info,exam,_=self.package(db,key,admitted=False)
        package,value=pkg.load(raw,data)
        source=value['source']
        if info['runtime']==pkg.RELATION:
            controls=self.examine_relation(raw,data)['controls']
        else:
            owner=self.owner()
            root='root:green:installation:'+owner['installation']
            form=info['descriptor']['query']
            controls=[]
            for n in sorted({form['default'],form['maximum']}):
                result=self.worker.document(package,p.raw(source),dict(id=secrets.token_hex(16),quantity=n,until=self.lease()),root)
                # Compare the sealed worker to a separate predicate over actual owner input.
                today=pkg.parse_date(source['reference_date'])
                matches=sorted(((pkg.parse_date(i['calibration_expires_on'])-today).days,i['inventory_id'])
                              for i in source['instruments'])
                eligible=next((number for days,number in matches if days>=n),None)
                expected='Eligible instrument: '+eligible+'.' if eligible else 'No eligible instrument.'
                p.require(result['document']['text']==expected,'public_domain_exam_result')
                controls.append(dict(quantity=n,document_sha256=p.digest(result['document']),expected=expected))
        record=dict(implementation=info,passed=True,controls=controls)
        with self.db() as db:
            db.execute('UPDATE domain_preview SET exam=? WHERE id=? AND package=? AND source=?',
                       (p.raw(record),key,raw,data))
        return record

    def admit(self,key):
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            _,_,info,exam,_=self.package(db,key,admitted=False)
            p.require(exam and exam['implementation']==info and exam['passed'],'public_domain_exam_required')
            if db.execute('SELECT 1 FROM domain_admissions WHERE id=?',(key,)).fetchone():
                return self.package(db,key)[-1]
            material=dict(**self.owner(),id=key,implementation=info,exam_sha256=p.digest(exam),until=self.lease())
            decision=self.worker.decision('admit_home_package',material,dict(current_owner=True,exact_exam=True))
            p.require(time.time()<material['until'] and self.owner()['owner']==material['owner'],'public_domain_admission_stale')
            receipt=dict(**material,root_review=decision)
            db.execute('INSERT INTO domain_admissions VALUES(?,?)',(key,p.raw(receipt)))
            return receipt

    def card(self):
        with self.lock:
            store=self.home.folder/'domain-visitor'
            self.owner()
            if not store.exists():
                p.ident.initialize(store,'customer','portable:'+secrets.token_hex(16),'127.0.0.1',0,
                                   SimpleNamespace(code_root=self.build.code_root,identity=p.VERSION))
            identity=p.ident.load_setup(store,p.VERSION)
            return dict(port=self.port,signer=identity['tls_sha256'],certificate=p.certificate_for(store))

    @staticmethod
    def authored(db,key):
        return any(attempt.get('package_id')==key
                   for body, in db.execute('SELECT body FROM jobs')
                   for attempt in (json.loads(body).get('authorship') or {}).get('attempts',[]))

    def enable(self,value,contract=None,*,placement=None):
        p.shape(value,'id recipient minutes')
        key=value['id']
        recipient=value['recipient']
        grant=self.local.recipient(recipient) if recipient is not None else None
        minutes=pkg.integer(value['minutes'],1,120)
        with self.lock,self.db() as db:
            _,_,info,_,receipt=self.package(db,key)
            if self.authored(db,key):
                p.require(any(job['state']=='AUTHOR_ADMITTED' and
                              (job.get('authorship') or {}).get('admission',{}).get('id')==key
                              for job in (json.loads(r) for r, in db.execute('SELECT body FROM jobs'))),
                          'public_author_admission_required')
            domain=info['domain']
            p.require(domain not in self.active and (not grant or info['descriptor']['reserve'] is not None),
                      'public_domain_enable_scope')
            directory=self.home.setting('directory')
            if placement is not None:
                p.require(contract is not None and recipient is None,'public_terms_read_only')
                directory=self.discovery.source(placement,'PLACE')['card']
                source=self.discovery.source(placement,'PLACE')
                if source.get('profile',{}).get('profile')==anchored.VERSION:
                    p.require(source['profile']['release']==self.discovery.settings() and
                              directory==source['profile']['card'],'public_directory_identity')
                else:
                    p.require(directory==self.discovery.profile(),'public_directory_identity')
            p.require(directory,'public_directory_setup_required')
            p.require(not self.unsettled(db,domain),'public_domain_withdrawal_pending')
            revision=db.execute('SELECT coalesce(max(revision),0)+1 FROM domain_listing WHERE domain=?',(domain,)).fetchone()[0]
            now=int(time.time())
            material=dict(**self.owner(),id=key,admission=p.digest(receipt),revision=revision,domain=domain,
                          read=pkg.READ,reserve=grant,issued=now,until=min(now+60*minutes,self.lease()))
            if contract is not None:
                from . import home_public_terms
                if placement is None:
                    self.lookup()
                else:
                    material['until']=min(material['until'],self.discovery.source(placement,'PLACE')['until'])
                quantity=home_public_terms.fixed_quantity(info['descriptor']['query'])
                p.require(recipient is None and info['runtime']==pkg.RELATION and
                          (quantity==1 or (self.profile=='ordinary' and placement is not None and
                           source.get('profile',{}).get('profile')==anchored.VERSION)),'public_terms_read_only')
                material.update(terms=home_public_terms.terms(contract,quantity=quantity),directory=p.digest(directory))
            if grant:
                material['until']=min(material['until'],recipient['proof']['value']['until'])
            decision=self.worker.decision('enable_home_package',material,dict(admitted=True,current_owner=True))
            service=owned_folder(self.home.folder/'domain-services')
            handler=lambda op,body:self.serve(domain,op,body)
            outbound_only=placement is not None and source.get('profile',{}).get('profile')==anchored.VERSION
            if outbound_only:
                server=outbound.Owner(service/domain,self.build.code_root,handler)
            else:
                server=p.Listener(service/domain,'pizzeria',handler,self.build.code_root,public_training=placement is not None)
            try:
                policy=dict(material=material,root_review=decision,card=server.card)
                profile=None
                if placement is not None:
                    from . import field_profile
                    profile=self.discovery.route_for(self.discovery.source(placement,'PLACE'))
                    p.require(server.card['port'] in (field_profile.SLOTS if profile else p.TRAINING_SLOTS),
                              'public_training_route')
                desc=info['descriptor']; form=desc['query']
                listing=p.sign(server.store,'owner.public_listing',dict(owner=info['name'],terms=info['terms'],
                    capability=p.DOMAIN_CAPABILITY,policy=p.digest(policy),endpoint=server.card,revision=revision,
                    descriptor=dict(**form,package_sha256=info['package_sha256'],input=desc['read']['input'],
                                    result=desc['read']['result'],reserve=desc['reserve']['result'] if desc['reserve'] and contract is None else None),
                    issued=now,until=material['until']))
                p.advertisement(listing)
                # Keep this generation withdrawable even when the publication reply is lost.
                active=dict(server=server,listing=listing,policy=policy,publication=None)
                if profile:active['field_profile']=p.digest(profile)
                if outbound_only:active['publisher_profile']=profile
                rec=dict(policy=policy,listing=listing)
                if contract is not None:
                    raw,data=self.package(db,key)[:2]
                    source=pkg.load(raw,data)[1]['source']
                    available=self.count(db,domain,source['item'],source['total'])
                    rec=self.discovery.begin(active,contract,source,pkg.sha(data),available,directory)
                if outbound_only:resumption.record(active,rec)
                db.execute('INSERT INTO domain_listing VALUES(?,?,?)',(domain,revision,p.raw(rec)))
                db.commit()
                self.active[domain]=active
            except BaseException:
                server.close()
                raise
        # Do not hold the service mutex while the listener or directory is blocked.
        try:
            server.start()
            if contract is not None:
                with self.lock:
                    p.require(time.time()<material['until'],'public_domain_enable_expired')
                    active['publication']=dict(listener=True)
                    consent=dict(decision=decision['result']['decision_id'],until=material['until'])
                    if placement is not None:
                        consent.update(scope=placement)
                    state=self.discovery.route(domain,rec,directory,'PUBLISH',consent)
                    return dict(domain=domain,listing=listing,placement=state)
            result,span=self.home.directory('PUBLISH',dict(ad=listing))
            p.require(result['advertisement']==p.digest(listing),'public_domain_listing_ack')
            with self.lock,self.db() as db:
                current=self.active[domain]
                p.require(time.time()<material['until'] and current['policy']==policy,'public_domain_enable_expired')
                record=dict(policy=policy,listing=listing,publication=span)
                db.execute('UPDATE domain_listing SET body=? WHERE domain=? AND revision=?',(p.raw(record),domain,revision))
                current['publication']=span
            return dict(domain=domain,listing=listing)
        except BaseException as primary:
            try:
                self.stop(domain)
            except Exception as cleanup:
                primary.add_note('Domain cleanup also failed: '+type(cleanup).__name__)
            raise

    @staticmethod
    def unsettled(db,domain=None):
        rows=db.execute('SELECT domain,revision,body FROM domain_listing WHERE revision=(SELECT max(revision) '
                        'FROM domain_listing AS versions WHERE versions.domain=domain_listing.domain)')
        return [(name,generation,record) for name,generation,body in rows
                if (domain is None or domain==name) and not (record:=json.loads(body)).get('withdrawal')]

    def stop(self,domain=None):
        with self.commands,self.lock:
            resumption.mark_stopped(self,domain)
            names=list(self.active) if domain is None else [domain]
            active=[(name,self.active.pop(name)) for name in names if name in self.active]
        failures=[]
        for name,val in active:
            try:
                val['server'].close()
            except Exception as error:
                failures.append((name,'listener',error))
        try:
            with self.db() as db:
                pending=self.unsettled(db,domain)
        except Exception as error:
            pending=[]
            failures.append((domain,'journal',error))
        for name,generation,record in pending:
            try:
                pkg.domain_name(name)
                if 'routes' in record:
                    self.discovery.cleanup(name,record)
                    continue
                listing=record['listing']
                card=p.advertisement(listing,current=False)['endpoint']
                store=self.home.folder/'domain-services'/name
                signer=card['signer']
                request=p.sign(store,'owner.withdraw_listing',dict(signer=signer,advertisement=p.digest(listing)))
                result,observed=self.home.directory('WITHDRAW',dict(card=card, request=request))
                p.require(result['withdrawn']==p.digest(listing),'public_domain_withdrawal_binding')
                with self.db() as db:
                    record['withdrawal']=observed
                    db.execute('UPDATE domain_listing SET body=? WHERE domain=? AND revision=?',
                               (p.raw(record),name,generation))
            except Exception as error:
                failures.append((name,'directory',error))
        with self.lock:
            self.cleanup_failures=[dict(domain=name,phase=phase,error=type(error).__name__) for name,phase,error in failures]
        if failures:
            first=failures[0][2]
            for name,phase,error in failures[1:]:
                first.add_note(f'Other domain cleanup failure in {name}, {phase}: {type(error).__name__}')
            raise first

    def current(self,db,active):
        p.require(active and active['publication'],'public_domain_service_stopped')
        policy=active['policy']
        grant=policy['material']
        p.require(grant['issued']<=time.time()<grant['until'] and
                  time.time()<self.lease() and
                  all(grant[k]==v for k,v in self.owner().items()),'public_domain_policy_expired')
        if 'field_profile' in active:
            from . import field_profile
            if 'publisher_profile' in active:
                profile=field_profile.validate(active['publisher_profile'])
                p.require(profile['release']==self.discovery.settings(),'public_directory_identity')
            else:
                profile=field_profile.validate(self.discovery.settings())
            p.require(active['field_profile']==p.digest(profile) and grant['directory']==p.digest(profile['card']) and grant['until']<=profile['expires'],
                      'public_directory_identity')
        raw,data,info,exam,receipt=self.package(db,grant['id'])
        p.require(p.digest(receipt)==grant['admission'],'public_domain_admission_changed')
        return grant,raw,data,info

    def reservation_record(self,db,row):
        operation,domain,item,held,raw,body=row
        pkg.domain_name(domain)
        carrier=json.loads(raw)
        req=p.verify(carrier['card'],wire.ORDER,carrier['operation'])
        saved=db.execute('SELECT body FROM domain_offers WHERE case_id=?',(wire.identifier(req['case']),)).fetchone()
        p.require(saved,'public_domain_original_offer_missing')
        offer=json.loads(saved[0])
        signed=json.loads(body)
        listing=offer['listing']
        recorded=db.execute('SELECT body FROM domain_listing WHERE domain=? AND revision=?',
                            (domain,listing['value']['revision'])).fetchone()
        p.require(recorded,'public_domain_original_listing_missing')
        publication=json.loads(recorded[0])
        contract=publication['policy']['material']
        local=self.owner()
        cert=p.certificate_for(self.home.folder/'domain-services'/domain)
        p.require(p.raw(carrier)==raw and p.raw(signed)==body and
                  carrier['card']==offer['card'] and req['operation']==operation
                  and publication['listing']==listing and p.digest(publication['policy'])==listing['value']['policy']
                  and all(contract[k]==local[k] for k in ('owner','installation'))
                  and contract['domain']==domain and listing['value']['endpoint']==publication['policy']['card']
                  and publication['policy']['card']['certificate']==cert,
                  'public_domain_original_scope')
        answer=wire.receipt(carrier['card'],carrier['operation'],listing,offer['request'],offer['offer'],signed)
        p.require(item==answer['item'] and held==(answer['quantity'] if answer['status']=='RESERVED' else 0),
                  'public_domain_stock_receipt_mismatch')
        root=db.execute('SELECT body FROM domain_claims WHERE id=?',('server:'+operation,)).fetchone()
        witness=json.loads(root[0]) if root else {}
        proof=witness.get('root_review')
        p.require(witness.get('receipt')==signed and witness.get('carrier')==carrier
                  and (proof['result']['decision_id'] if proof else None)==answer['root_decision'],
                  'public_domain_original_root_binding')
        return held,signed

    def count(self,db,domain,item,total):
        rows=db.execute('SELECT operation,domain,item,held,request,receipt FROM domain_reservations').fetchall()
        verified=[(row[1],row[2],self.reservation_record(db,row)[0]) for row in rows]
        used=sum(held for record_domain,record_item,held in verified if (record_domain,record_item)==(domain,item))
        if hasattr(self,'deal'):
            used+=self.deal.held(db,domain,item)
        p.require(0<=used<=total,'public_domain_stock_binding')
        return total-used

    def serve(self,domain,op,value):
        p.require(self.profile in ('ordinary','planning') or
                  (self.profile in ('bag','research') and op not in ('DOMAIN_HANDOFF','DOMAIN_RESERVE')),
                  'research_only')
        if op=='DOMAIN_HANDOFF':
            p.require(not self.procurement.managed(),'paid_pickup_required')
            return self.handoff.serve(domain,value)
        if op=='DOMAIN_QUOTE':
            with self.lock:
                active=self.active.get(domain)
                p.require(active and active.get('document'),'public_terms_unavailable')
                from . import home_public_terms
                qty=home_public_terms.fixed_quantity(active['listing']['value']['descriptor'])
                p.require(value['request']['value']['quantity']==qty and
                          active['document']['value']['terms']['quantity']==qty,'public_fixed_offer')
                reply=self.publish_offer(domain,value)
                return dict(reply,document=active['document'],credential=active['credential'])
        if op=='DOMAIN_READ':
            return self.publish_offer(domain,value)
        p.require(op in ('DOMAIN_RESERVE','DOMAIN_ORIGINAL'),'public_domain_operation')
        p.require(self.profile in ('ordinary','planning') or op=='DOMAIN_ORIGINAL','research_no_reservation')
        p.shape(value,'card operation')
        card=value['card']
        req=p.verify(card,wire.ORDER,value['operation'])
        wire.identifier(req['operation'])
        with self.lock,self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT operation,domain,item,held,request,receipt FROM domain_reservations WHERE operation=?',
                           (req['operation'],)).fetchone()
            if row:
                p.require(row[1]==domain and row[4]==p.raw(value),'public_domain_reuse_conflict')
                return dict(receipt=self.reservation_record(db,row)[1])
            p.require(op=='DOMAIN_RESERVE','public_domain_original_not_found')
            active=self.active.get(domain)
            grant,raw,data,info=self.current(db,active)
            p.require(grant['reserve']==card['signer'] and info['descriptor']['reserve'],'public_domain_reserve_right')
            saved=db.execute('SELECT body FROM domain_offers WHERE case_id=?',(wire.identifier(req['case']),)).fetchone()
            p.require(saved,'public_domain_offer_missing')
            actual=json.loads(saved[0])
            p.require(actual['card']==card and actual['listing']==active['listing'],'public_domain_current_offer_required')
            ask,signed_offer=actual['request'],actual['offer']
            req=wire.order(card,value['operation'],actual['listing'],ask,signed_offer)
            p.require(req['operation']==wire.intent(card,actual['listing'],ask,signed_offer),
                      'public_domain_intent_changed')
            p.require(not db.execute("SELECT 1 FROM domain_reservations WHERE "
                      "json_extract(request,'$.operation.value.case')=?",(req['case'],)).fetchone(),
                      'public_domain_reuse_conflict')
            package,source=pkg.load(raw,data)
            source=source['source'];item=source['item']
            origin=signed_offer['value']
            p.require(origin['owner_data_sha256']==pkg.sha(data) and origin['package_sha256']==info['package_sha256'] and
                      origin['document']['item']==item,'public_domain_stock_binding')
            available=self.count(db,domain,item,source['total'])
            p.require(origin['document']['available']==available,'public_domain_offer_stale')
            qty=req['quantity']
            effect=pkg.relation_answer(package,source,available,qty)['eligible']
            review=None
            if effect:
                material=dict(**grant,actor=card['signer'],case=req['case'],operation=req['operation'],
                         signed_offer=p.digest(signed_offer),owner_request=p.digest(value['operation']),
                         data_sha256=pkg.sha(data),available=available,quantity=effect)
                review=self.worker.decision('reserve_home_offer',material,
                    dict(exact_offer=True,current_reserver=True,within_available_stock=True),
                    permission='owner:home-domain:'+p.digest(active['policy']))
            p.require(self.current(db,active)==(grant,raw,data,info) and grant['reserve']==card['signer'],
                      'public_domain_reserve_right')
            body=dict(operation=req['operation'],case=req['case'],request_sha256=p.digest(value['operation']),
                      offer_sha256=p.digest(signed_offer),visitor=card['signer'],issuer=origin['issuer'],
                      item=item,quantity=qty,available=available-effect,status='RESERVED' if effect else 'REFUSED',
                      reason=None if effect else 'INSUFFICIENT_STOCK',root_decision=review['result']['decision_id'] if review else None)
            signed=p.sign(active['server'].store,wire.RECEIPT,body)
            wire.receipt(card,value['operation'],actual['listing'],ask,signed_offer,signed)
            exact=dict(carrier=value,receipt=signed,root_review=review)
            p.require(time.time()<grant['until'],'public_domain_policy_expired')
            db.execute('INSERT INTO domain_reservations VALUES(?,?,?,?,?,?)',
                       (req['operation'],domain,item,effect,p.raw(value),p.raw(signed)))
            db.execute('INSERT INTO domain_claims VALUES(?,?)',('server:'+req['operation'],p.raw(exact)))
        sys.audit('radik.home_domain.reservation_committed',req['operation'],p.digest(signed),bool(effect))
        return dict(receipt=signed)

    def publish_offer(self,domain,value):
        p.shape(value,'card request')
        card,ask=value['card'],value['request']
        with self.lock,self.db() as db:
            active=self.active.get(domain)
            grant,raw,data,info=self.current(db,active)
            listing=active['listing']
            q=wire.question(card,ask,listing)
            old=db.execute('SELECT body FROM domain_offers WHERE case_id=?',(q['case'],)).fetchone()
            if old:
                saved=json.loads(old[0])
                p.require(saved['card']==card and saved['request']==ask and saved['listing']==listing,
                          'public_domain_offer_conflict')
                return dict(offer=saved['offer'])
            package,value=pkg.load(raw,data)
            source=value['source']
            evidence=None
            if info['runtime']==pkg.RELATION:
                available=self.count(db,domain,source['item'],source['total'])
                document=pkg.relation_answer(package,source,available,q['quantity'])
            else:
                root='root:green:installation:'+grant['installation']
                answer=self.worker.document(package,p.raw(source),dict(id=q['case'],quantity=q['quantity'],until=q['until']),root)
                document,evidence=answer['document'],answer['evidence']
            p.require(self.current(db,active)==(grant,raw,data,info),'public_domain_prepare_changed')
            issuer=listing['value']['endpoint']['signer']
            body=dict(case=q['case'],request_sha256=p.digest(ask),visitor=card['signer'],issuer=issuer,
                      listing=p.digest(listing),package_sha256=info['package_sha256'],owner_data_sha256=pkg.sha(data),
                      result_type=info['descriptor']['read']['result'],issued=int(time.time()),
                      until=q['until'],document=document)
            signed=p.sign(active['server'].store,wire.OFFER,body)
            wire.offer(card,ask,listing,signed)
            saved=dict(card=card,listing=listing,request=ask,offer=signed,native=evidence)
            db.execute('INSERT INTO domain_offers VALUES(?,?)',(q['case'],p.raw(saved)))
            sys.audit('green.domain.created',dict(case=q['case'],listing=p.digest(listing),
                      request=p.digest(ask),offer=p.digest(signed),build=self.build.identity))
        return dict(offer=signed)

    def lookup(self):
        scope=self.home.lookup_policy
        p.require(scope and scope['directory']==(self.home.setting('directory') or {}).get('signer')
                  and time.time()<scope['until'],'public_lookup_permission_required')
        return scope

    def discover(self,text):
        terms=sorted(set(p.words(pkg.label(text,180))))[:24]
        with self.home.lookup_lock:
            scope=self.lookup()
            result,span=self.home.directory('DOMAIN_SEARCH',dict(terms=terms))
            matches=result['advertisements']
            p.require(type(matches) is list and len(matches)<=32,'public_domain_matches')
            for listing in matches:
                ad=p.advertisement(listing)
                p.require(ad['capability']==p.DOMAIN_CAPABILITY and bool(set(terms)&set(ad['terms'])),
                          'public_domain_catalogue_binding')
            # Informational terms use their own bound read, never a domain action.
            from .home_terms_wire import INPUT
            matches=[a for a in matches if a['value']['descriptor']['input']!=INPUT]
            key=secrets.token_hex(16)
            record=dict(id=key,matches=matches,span=span,directory=self.home.setting('directory'),lookup=scope,
                        offer_ids={ad['value']['endpoint']['signer']:p.digest(ad) for ad in matches})
            with self.db() as db:
                db.execute('INSERT INTO domain_searches VALUES(?,?)',(key,p.raw(record)))
        return record

    def read_case(self,value):
        p.shape(value,'search listing quantity')
        with self.home.lookup_lock:
            scope=self.lookup()
            with self.db() as db:
                row=db.execute('SELECT body FROM domain_searches WHERE id=?',(wire.identifier(value['search']),)).fetchone()
            p.require(row,'public_domain_search_required')
            search=json.loads(row[0])
            p.require(search['lookup']==scope,'public_lookup_permission_required')
            listing=next((a for a in search['matches'] if p.digest(a)==value['listing']),None)
            p.require(listing,'public_domain_select_listing')
            subject=p.advertisement(listing)
            cid=secrets.token_hex(16)
            card=self.card()
            question=dict(case=cid,target=subject['endpoint']['signer'],listing=p.digest(listing),
                          quantity=value['quantity'],until=subject['until'])
            ask=p.sign(self.home.folder/'domain-visitor',wire.ASK,question)
            wire.question(card,ask,listing)
            with self.db() as db:
                saved=dict(id=cid,card=card,listing=listing,request=ask,search=search['id'],state='READ_PENDING')
                db.execute('INSERT INTO domain_cases VALUES(?,?)',(cid,p.raw(saved)))
            result,transport=p.request(subject['endpoint'],'DOMAIN_READ',dict(card=card,request=ask))
            signed=result['offer']
            wire.offer(card,ask,listing,signed)
            p.require(self.lookup()==scope,'public_lookup_permission_required')
            saved.update(state='OFFER_RECEIVED',offer=signed,read_transport=transport)
            if subject['descriptor']['reserve']:
                saved['intent']=wire.intent(card,listing,ask,signed)
            with self.db() as db:
                db.execute('UPDATE domain_cases SET body=? WHERE id=?',(p.raw(saved),cid))
            return saved

    def reserve(self,value,*,reconcile=False):
        p.shape(value,'case operation')
        cid,key=map(wire.identifier,(value['case'],value['operation']))
        with self.home.lookup_lock,self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT body FROM domain_cases WHERE id=?',(cid,)).fetchone()
            p.require(row,'public_domain_case_required')
            case=json.loads(row[0])
            p.require(case['id']==cid and case['card']['certificate']==p.certificate_for(self.home.folder/'domain-visitor'),
                      'public_domain_local_visitor')
            old=db.execute('SELECT body FROM domain_claims WHERE id=?',(key,)).fetchone()
            if old:
                claim=json.loads(old[0])
                p.require(claim['case']==cid and claim['id']==key==claim['operation']['value']['operation'],
                          'public_domain_reuse_conflict')
                wire.order(case['card'],claim['operation'],case['listing'],case['request'],case['offer'],current=False)
                if claim['state']=='COMPLETE':
                    wire.receipt(case['card'],claim['operation'],case['listing'],case['request'],case['offer'],claim['receipt'])
                db.commit()
                if claim['state'] in ('COMPLETE','DENIED') or not reconcile:
                    return claim
            else:
                p.require(not reconcile,'public_domain_original_not_found')
                chosen=wire.offer(case['card'],case['request'],case['listing'],case['offer'])
                scope=self.lookup()
                p.require(case.get('intent')==key==wire.intent(case['card'],case['listing'],case['request'],case['offer']),
                          'public_domain_intent_changed')
                pending=db.execute("SELECT 1 FROM domain_claims WHERE id NOT LIKE 'server:%' "
                                   "AND (json_extract(body,'$.case')=? OR json_extract(body,'$.state') IN ('PENDING','UNKNOWN'))",
                                   (cid,)).fetchone()
                p.require(not pending,'public_domain_original_required')
                fields=dict(operation=key,case=cid,target=chosen['issuer'],offer_sha256=p.digest(case['offer']),
                            quantity=case['request']['value']['quantity'])
                operation=p.sign(self.home.folder/'domain-visitor',wire.ORDER,fields)
                wire.order(case['card'],operation,case['listing'],case['request'],case['offer'])
                claim=dict(id=key,case=cid,operation=operation,lookup=scope,state='PENDING')
                db.execute('INSERT INTO domain_claims VALUES(?,?)',(key,p.raw(claim)))
                db.commit()
            try:
                result,span=p.request(case['listing']['value']['endpoint'],
                    'DOMAIN_ORIGINAL' if reconcile else 'DOMAIN_RESERVE',
                    dict(card=case['card'],operation=claim['operation']),signed_refusals=True)
                if 'error' in result:
                    claim.update(state='UNKNOWN' if reconcile else 'DENIED',reason=result['error'],transport=span)
                else:
                    signed=result['receipt']
                    wire.receipt(case['card'],claim['operation'],case['listing'],case['request'],case['offer'],signed)
                    claim.update(state='COMPLETE',receipt=signed,transport=span)
                    claim.pop('reason',None)
            except (OSError,EOFError,ValueError):
                claim.update(state='UNKNOWN',reason='ORIGINAL_RECEIPT_REQUIRED')
            db.execute('UPDATE domain_claims SET body=? WHERE id=?',(p.raw(claim),key))
        return claim

    def snapshot(self):
        with self.lock,self.db() as db:
            previews=[]
            for key,raw,data,exam in db.execute('SELECT id,package,source,exam FROM domain_preview ORDER BY rowid DESC LIMIT 12'):
                known=bool(db.execute('SELECT 1 FROM domain_admissions WHERE id=?',(key,)).fetchone())
                previews.append(dict(id=key,authored=self.authored(db,key),implementation=pkg.inspect(raw,data),exam=json.loads(exam) if exam else None,admitted=known))
            def rows(query):
                return [json.loads(body) for body, in db.execute(query)]
            services=[]
            for domain,val in self.active.items():
                grant=val['policy']['material']
                raw,data,info,_,_=self.package(db,grant['id'])
                source=pkg.load(raw,data)[1]['source']
                available=self.count(db,domain,source['item'],source['total']) if info['runtime']==pkg.RELATION else None
                services.append(dict(domain=domain,id=grant['id'],name=info['name'],revision=grant['revision'],until=grant['until'],
                                     signer=val['server'].card['signer'],reserve_signer=grant['reserve'],
                                     serving=bool(val['publication']) and time.time()<grant['until'],available=available,
                                     reserved=source['total']-available if available is not None else None))
                if 'document' in val:
                    stored=json.loads(db.execute('SELECT body FROM domain_listing WHERE domain=? AND revision=?',
                                                 (domain,grant['revision'])).fetchone()[0])
                    if 'continuity' in stored:
                        services[-1]['serving']=resumption.state(self,domain,stored)['status']=='CONNECTED'
                    services[-1].update(listing=val['listing'],document=val['document'],credential=val['credential'],
                        routes=[dict(card=r['card'],state=r['state'],count=len(r['log']),
                                     last=r['log'][-1]['operation'] if r['log'] else None)
                                for r in stored['routes'].values()])
            owned=[self.reservation_record(db,row)[1] for row in db.execute(
                'SELECT operation,domain,item,held,request,receipt FROM domain_reservations ORDER BY rowid DESC LIMIT 12')]
            cases=rows('SELECT body FROM domain_cases ORDER BY rowid DESC LIMIT 12')
            reservations=rows("SELECT body FROM domain_claims WHERE id NOT LIKE 'server:%' ORDER BY rowid DESC LIMIT 12")
            by_id={c['id']:c for c in cases}
            for r in reservations:
                if r['case'] not in by_id:
                    stored=db.execute('SELECT body FROM domain_cases WHERE id=?',(r['case'],)).fetchone()
                    p.require(stored,'public_domain_case_required')
                    by_id[r['case']]=json.loads(stored[0])
                    cases.append(by_id[r['case']])
            for c in cases:
                if c['state']=='OFFER_RECEIVED':
                    wire.offer(c['card'],c['request'],c['listing'],c['offer'],current=False)
            for r in reservations:
                if r['state']=='COMPLETE' and r['case'] in by_id:
                    c=by_id[r['case']]
                    wire.receipt(c['card'],r['operation'],c['listing'],c['request'],c['offer'],r['receipt'])
            pending=self.unsettled(db)
            recovery=[resumption.state(self,name,row) for name,generation,row in pending if 'continuity' in row]
            stopping=[dict(domain=name,revision=generation) for name,generation,row in pending
                      if name not in self.active and ('continuity' not in row or row['continuity']['stop'])]
            extra={}
            if hasattr(self,'deal'):
                extra.update(agreement=self.deal.view(),planning=self.planning.history())
            if hasattr(self,'research'):
                extra.update(research=self.research.history())
            return dict(**extra,procurement=self.procurement.view(),local=self.local.status(),pickup=self.pickup.snapshot(),handoff=self.handoff.snapshot(db),discovery=self.discovery.snapshot(db),previews=previews,services=services,withdrawal_pending=stopping,recovery=recovery,
                        cleanup_failures=self.cleanup_failures,catalogue=rows('SELECT body FROM domain_searches ORDER BY rowid DESC LIMIT 1'),
                        cases=cases,reservations=reservations,
                        owned=owned)

    def command(self,action,value):
        if self.profile=='bag':
            return self._bag(action,value)
        if self.profile=='planning':
            return self._plan(action,value)
        if self.profile=='research':
            return self._risk(action,value)
        p.require(self.profile=='ordinary','separate_home_profile')
        return self._ordinary(action,value)

    def _ordinary(self,action,value):
        if action=='domain_card':return self.card()
        if action=='domain_search':return self.discover(value)
        if action=='domain_read':return self.read_case(value)
        if action in ('domain_reserve','domain_original'):
            return self.reserve(value,reconcile=action=='domain_original')
        with self.commands:
            if action=='domain_discovery_reconnect':return resumption.restore(self,value)
            if action=='domain_offer_enable':
                p.shape(value,'id terms')
                p.require(type(value['terms']) is dict,'public_terms_contract')
                return self.enable(dict(id=value['id'],recipient=None,minutes=60),value['terms'])
            if action.startswith('domain_handoff_'):
                return self.handoff.command(action.removeprefix('domain_handoff_'),value)
            if action.startswith('domain_mill_'):
                return self.procurement.command(action.removeprefix('domain_mill_'),value)
            if action.startswith('domain_pickup_'):
                return self.pickup.command(action.removeprefix('domain_pickup_'),value)
            if action.startswith('domain_discovery_'):
                return self.discovery.command(action.removeprefix('domain_discovery_'),value)
            if action=='domain_item_preview':return self.item_preview(value)
            if action=='domain_preview':return self.preview(value)
            if action.startswith('domain_local_'):
                return self.local.command(action[13:],value)
            if action in ('domain_admit','domain_exam'):
                with self.db() as db:
                    p.require(not self.authored(db,value),'public_author_admission_required')
                return self.admit(value) if action=='domain_admit' else self.examine(value)
            if action=='domain_enable':return self.enable(value)
            if action=='domain_stop':
                self.stop(value)
                with self.db() as db:
                    if any('continuity' in r for _,_,r in self.unsettled(db,value)):
                        return dict(state='STOP_PENDING')
                return {}
        raise ValueError('public_domain_operation')

    def _bag(self,action,value):
        if action=='domain_card':return self.card()
        if action=='domain_search':return self.discover(value)
        if action=='domain_read':return self.read_case(value)
        if action in ('domain_reserve','domain_original'):
            raise ValueError('research_only')
        with self.commands:
            if action=='domain_discovery_reconnect':return resumption.restore(self,value)
            if action=='domain_offer_enable':
                p.shape(value,'id terms')
                p.require(type(value['terms']) is dict,'public_terms_contract')
                return self.enable(dict(id=value['id'],recipient=None,minutes=60),value['terms'])
            if action.startswith('domain_bag_'):
                return self.research.command(action.removeprefix('domain_bag_'),value)
            if action.startswith('domain_pickup_'):
                op=action.removeprefix('domain_pickup_')
                p.require(op in ('address','approve','release','register','permit','observe','decide','original')
                          and not self.procurement.managed(),'isolated_handoff_only')
                self.research.unstarted()
                return self.pickup.command(op,value)
            if action.startswith(('domain_deal_','domain_mill_','domain_handoff_','domain_risk_','domain_plan_')):
                raise ValueError('research_only')
            if action.startswith('domain_discovery_'):
                return self.discovery.command(action.removeprefix('domain_discovery_'),value)
            if action=='domain_preview':return self.preview(value)
            if action.startswith('domain_local_'):
                return self.local.command(action[13:],value)
            if action in ('domain_admit','domain_exam'):
                with self.db() as db:
                    p.require(not self.authored(db,value),'public_author_admission_required')
                return self.admit(value) if action=='domain_admit' else self.examine(value)
            if action=='domain_enable':return self.enable(value)
            if action=='domain_stop':
                self.stop(value)
                with self.db() as db:
                    if any('continuity' in r for _,_,r in self.unsettled(db,value)):
                        return dict(state='STOP_PENDING')
                return {}
        raise ValueError('public_domain_operation')

    def _risk(self,action,value):
        if g.build_facts(self.build)[1].get('execution_scope')=='R10_OFFLINE_RESEARCH':
            p.require(action.startswith('domain_risk_'),'isolated_advisory_only')
            with self.commands:
                return self.research.command(action.removeprefix('domain_risk_'),value)
        if action=='domain_card':return self.card()
        if action=='domain_search':return self.discover(value)
        if action=='domain_read':return self.read_case(value)
        if action in ('domain_reserve','domain_original'):
            raise ValueError('research_only')
        with self.commands:
            if action=='domain_discovery_reconnect':return resumption.restore(self,value)
            if action=='domain_offer_enable':
                p.shape(value,'id terms')
                p.require(type(value['terms']) is dict,'public_terms_contract')
                return self.enable(dict(id=value['id'],recipient=None,minutes=60),value['terms'])
            if action.startswith('domain_risk_'):
                return self.research.command(action.removeprefix('domain_risk_'),value)
            if action.startswith(('domain_deal_','domain_mill_','domain_pickup_','domain_handoff_')):
                raise ValueError('research_only')
            if action in ('domain_plan_stage','domain_plan_access','domain_plan_post'):
                self.research.unstarted()
            if action in ('domain_plan_stage','domain_plan_access'):
                self.deal.replaceable()
            if action=='domain_plan_post':
                self.deal.repost()
            if action.startswith('domain_plan_'):
                return self.planning.command(action.removeprefix('domain_plan_'),value)
            if action.startswith('domain_discovery_'):
                return self.discovery.command(action.removeprefix('domain_discovery_'),value)
            if action=='domain_preview':return self.preview(value)
            if action.startswith('domain_local_'):
                return self.local.command(action[13:],value)
            if action in ('domain_admit','domain_exam'):
                with self.db() as db:
                    p.require(not self.authored(db,value),'public_author_admission_required')
                return self.admit(value) if action=='domain_admit' else self.examine(value)
            if action=='domain_enable':return self.enable(value)
            if action=='domain_stop':
                self.stop(value)
                with self.db() as db:
                    if any('continuity' in r for _,_,r in self.unsettled(db,value)):
                        return dict(state='STOP_PENDING')
                return {}
        raise ValueError('public_domain_operation')

    def _plan(self,action,value):
        if action=='domain_card':return self.card()
        if action=='domain_search':return self.discover(value)
        if action=='domain_read':return self.read_case(value)
        if action in ('domain_reserve','domain_original'):
            return self.reserve(value,reconcile=action=='domain_original')
        with self.commands:
            if action=='domain_discovery_reconnect':return resumption.restore(self,value)
            if action=='domain_offer_enable':
                p.shape(value,'id terms')
                p.require(type(value['terms']) is dict,'public_terms_contract')
                return self.enable(dict(id=value['id'],recipient=None,minutes=60),value['terms'])
            if action.startswith('domain_handoff_'):
                return self.handoff.command(action.removeprefix('domain_handoff_'),value)
            if action.startswith('domain_deal_'):
                return self.deal.command(action.removeprefix('domain_deal_'),value)
            if action in ('domain_plan_stage','domain_plan_access'):
                self.deal.replaceable()
            if action=='domain_plan_post':
                self.deal.repost()
            if action.startswith('domain_plan_'):
                return self.planning.command(action.removeprefix('domain_plan_'),value)
            if action.startswith('domain_mill_'):
                self.deal.exclusive()
                return self.procurement.command(action.removeprefix('domain_mill_'),value)
            if action.startswith('domain_pickup_'):
                return self.pickup.command(action.removeprefix('domain_pickup_'),value)
            if action.startswith('domain_discovery_'):
                return self.discovery.command(action.removeprefix('domain_discovery_'),value)
            if action=='domain_preview':return self.preview(value)
            if action.startswith('domain_local_'):
                return self.local.command(action[13:],value)
            if action in ('domain_admit','domain_exam'):
                with self.db() as db:
                    p.require(not self.authored(db,value),'public_author_admission_required')
                return self.admit(value) if action=='domain_admit' else self.examine(value)
            if action=='domain_enable':return self.enable(value)
            if action=='domain_stop':
                self.stop(value)
                with self.db() as db:
                    if any('continuity' in r for _,_,r in self.unsettled(db,value)):
                        return dict(state='STOP_PENDING')
                return {}
        raise ValueError('public_domain_operation')
