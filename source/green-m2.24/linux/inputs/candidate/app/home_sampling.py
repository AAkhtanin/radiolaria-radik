"""Home research profile. Current local approvals and one-way, historical evidence."""
import json
import secrets
import time
from . import public_documents as p, sampling, sampling_work as work, sampling_action as action
from . import research_index as index
from .research_index import TAG, now, signed, verify_span
from .public_documents import digest, raw, require, shape


def distinct(rows):
    return list({r['method']:r for r in rows}.values())


def study_id(c):
    return digest(dict(domain=index.DOMAIN,contract=c))


def check_proof(proof,meta,contract,t):
    rec=signed(meta['issuer'],'proof',proof)
    require(digest(proof)==meta['proof'] and meta['study']==study_id(contract)
            and rec['issuer']==meta['issuer']['signer'] and rec['observed_at']<=meta['issued']<=t<rec['valid_to']
            and rec['scope']=='exact tuple only' and rec['schema']==TAG
            and rec['use']=='historical evidence, no delegation','historical_binding')
    return sampling.prove(rec,contract)


class Desk:
    def __init__(self,d,store,card,emit,cold=False):
        self.d,self.home,self.store,self.card,self.log=d,d.home,store,card,emit
        self.owner=d.owner()
        self.root='root:green:installation:'+self.owner['installation']
        self.pins=work.registration(d.build)['sources']
        self.until=d.lease()
        self.active={}
        self.used=set()
        self.case=None
        self.closed=cold
        self.listed=None
        self.access=None
        self.served=False
        self.directory=self.home.setting('directory')
        self.trusted=None
        self.directory_server=None
        self.found=None
        self.retrieval=None
        self.exclusions=[]
        self.home.sampling=self

    def sign(self,kind,value):
        require(not self.closed,'retired')
        return p.sign(self.store,TAG+'.'+kind,value)

    def dispatch(self,*args):
        kind,*other=args
        return action.dispatch(kind,self.root,*other,self.pins['sampling_action'])

    def permit(self,kind,scope):
        require(kind not in self.active and kind not in self.used and not self.closed,'spent_decision')
        at=now()
        require(at<self.until and self.owner==self.d.owner(),'installation_scope')
        doc=self.sign('permission',dict(origin='synthetic owner',kind=kind,scope=scope,issued=at,
            until=min(at+(1800 if kind in ('release','fetch','request_right') else 3600),self.until),case=self.case,owner=self.owner,principal=self.card['signer'],
            nonce=secrets.token_hex(16)))
        self.active[kind]=doc
        self.log('permission',doc)
        return doc

    def check(self,kind,scope):
        require(not self.closed and kind in self.active,'no_active_permission')
        v=signed(self.card,'permission',self.active[kind])
        require(v['kind']==kind and raw(v['scope'])==raw(scope) and v['case']==self.case
                and v['principal']==self.card['signer'] and v['owner']==self.owner==self.d.owner()
                and v['issued']<=now()<v['until']<=self.until,'scope_changed')
        return v['until']

    def retire(self,kind):
        doc=self.active.pop(kind)
        self.used.add(kind)
        self.log('retired',self.sign('retired',dict(permission=digest(doc),at=now())))

    def begin(self,v):
        shape(v,'contract text phases mode budget priority submission directory')
        require(not self.case and self.directory is None,'fresh_case')
        c=sampling.checked(v['contract'])
        phases=v['phases']
        require(1<=len(phases)<=2 and len(set(digest(sampling.method(c,s)) for s in phases))==len(phases),
                'domain')
        self.goal=dict(contract=c,phases=phases,mode=v['mode'],priority=v['priority'])
        require(v['mode'] in ('explore','replicate') and v['priority']=='first_eligible_untested','goal')
        self.home.configure(v['directory'])
        self.directory=self.home.setting('directory')
        key,new=self.home.submit(dict(text=v['text'],files=[],submission_id=v['submission']))
        self.turn=self.home.turn(key)
        self.case=digest(dict(turn=key,actor='personal'))
        require(new and self.turn['text']==v['text'] and not self.turn['predecessor'],'fresh_submission')
        self.budget=v['budget']
        require(raw(self.budget) in (raw(dict(search=x,fetch=x,trials=1,samples=c['n'])) for x in (0,1)),
                'trial_budget')
        plan=dict(goal=self.goal,budget=self.budget,turn=key,case=self.case,owner=self.owner,
            directory=digest(self.directory),profile=TAG,sources=digest(self.pins))
        self.plan=self.sign('plan',plan)
        self.home.save_job(dict(turn=key,actor='personal',id=self.case,plan=self.plan,state='FROZEN'),new=True)
        self.log('frozen',dict(plan=self.plan,turn=self.turn,directory=self.directory))
        return digest(self.plan)

    def review(self,scope):
        require(scope==digest(self.plan),'wrong_plan')
        self.permit('trial',scope)
        if self.budget['search']:
            self.permit('lookup',dict(plan=scope,query=self.turn['text'],directory=digest(self.directory)))
            self.permit('request_right',dict(plan=scope,study=study_id(self.goal['contract']),maximum=1))
        return scope

    def message(self,op,target,body,permit):
        v=signed(self.card,'permission',permit)
        return self.sign(op,dict(case=self.case,caller=self.card,nonce=secrets.token_hex(16),
            issued=now(),until=v['until'],target=digest(target),body=body,permission=digest(permit)))

    def find(self):
        scope=dict(plan=digest(self.plan),query=self.turn['text'],directory=digest(self.directory))
        self.check('lookup',scope)
        require(not self.found,'lookup_already_started')
        msg=self.message('LAB_FIND',self.directory,dict(query=scope['query']),self.active['lookup'])
        self.found={'pending':digest(msg)}
        result,span=self.home.directory('LAB_FIND',msg)
        require(result==verify_span(self.directory,span,'LAB_FIND',msg) and result['query']==digest(msg)
                and result['directory']==digest(self.directory) and result['reader']==self.card['signer']
                and now()<result['until'] and len(result['hits'])<=1,'lookup_binding')
        hits=result['hits']
        if hits:
            index.ticket(self.directory,span['reply'],hits[0],self.card['signer'],now())
        self.check('lookup',scope)
        self.found=span
        self.log('lookup',span)
        self.retire('lookup')
        return dict(lookup=span,reference=digest(hits[0]) if hits else None)

    def offer(self,title):
        p.label(title,96)
        proof=self.history()['job']['negative']
        require(proof and not self.listed and index.vocabulary(title),'negative_required')
        v=signed(self.card,'proof',proof)
        sampling.prove(v,self.goal['contract'])
        at=now()
        ad=self.sign('descriptor',dict(title=title,issuer=self.card,study=study_id(self.goal['contract']),
            proof=digest(proof),issued=at,until=min(self.until,at+3600),directory=digest(self.directory),
            policy='one addressed historical proof'))
        self.proposed=ad
        return digest(ad)

    def publish(self,key):
        ad=self.proposed
        require(key==digest(ad) and self.listed is None,'wrong_reference')
        scope=dict(descriptor=key,directory=digest(self.directory))
        permit=self.permit('announce',scope)
        self.access=dict(reference=key,proof=ad['value']['proof'],audience='current signed local directory hit',maximum=1)
        self.permit('release',self.access)
        msg=self.message('LAB_ADD',self.directory,ad,permit)
        def check():
            return min(self.check('announce',scope),index.pointer(ad,self.directory,now())['until'])
        result=self.dispatch('notice',msg,permit,scope,check,
            lambda _:self.home.directory('LAB_ADD',msg)[1])
        span=result['result']
        reply=verify_span(self.directory,span,'LAB_ADD',msg)
        require(reply['record']==key and reply['current'] is True,'listing_unconfirmed')
        self.listed=ad
        self.log('published',result)
        self.retire('announce')
        return key

    def serve(self,op,msg):
        if self.directory_server:
            return self.directory_server.handle(op,msg)
        require(op=='LAB_PROOF' and self.listed and not self.served and not self.closed,'not_releasing')
        v=signed(msg['value']['caller'],op,msg)
        shape(v,'caller target case issued until nonce permission body')
        body=v['body']
        shape(body,'hit reference')
        require(v['target']==digest(self.card) and body['reference']==digest(self.listed),'wrong_endpoint')
        original=self.history()['job']['negative']
        def authorize():
            meta=index.ticket(self.directory,body['hit'],self.listed,v['caller']['signer'],now())
            require(digest(original)==meta['proof'] and v['issued']<=now()<v['until']
                    and self.access['reference']==digest(self.listed),'proof_authority')
            return min(self.check('release',self.access),v['until'],meta['until'],body['hit']['value']['result']['until'])
        expiry=authorize()
        material=dict(request=digest(msg),audience=v['caller']['signer'],reference=digest(self.listed),
            proof=digest(original),status='CURRENT',expires=expiry)
        def disclose(data):
            require(not self.served and digest(original)==data['proof'],'spent_access')
            self.served=True
            binding=self.sign('addressed',data)
            p.ident.save(self.home.folder/'disclosure.json',binding)
            return dict(binding=binding,proof=original)
        result=self.dispatch('disclose',msg,self.active['release'],material,authorize,disclose)
        self.log('released',dict(request=msg,action=result))
        self.retire('release')
        return dict(result['result'],receipt=digest(result['receipt']))

    def withdraw(self,key):
        ad=self.listed
        require(ad and digest(ad)==key,'current_listing')
        if 'release' in self.active:
            self.retire('release')
        scope=dict(reference=key,directory=digest(self.directory))
        permit=self.permit('withdraw',scope)
        msg=self.message('LAB_DROP',self.directory,ad,permit)
        result=self.dispatch('recall',msg,permit,scope,lambda:self.check('withdraw',scope),
                             lambda _:self.home.directory('LAB_DROP',msg)[1])
        reply=verify_span(self.directory,result['result'],'LAB_DROP',msg)
        require(reply['record']==key and reply['current'] is False,'withdrawal_unconfirmed')
        self.listed=None
        self.log('withdrawn',result)
        self.retire('withdraw')
        return reply

    def fetch(self,key):
        plan=digest(self.plan)
        self.check('request_right',dict(plan=plan,study=study_id(self.goal['contract']),maximum=1))
        require(self.retrieval is None,'already_requested')
        span=self.found
        ad,=span['reply']['value']['result']['hits']
        meta=index.ticket(self.directory,span['reply'],ad,self.card['signer'],now())
        require(key==digest(ad) and meta['study']==study_id(self.goal['contract']),'inapplicable_reference')
        scope=dict(plan=plan,lookup=digest(span),reference=key,issuer=meta['issuer']['signer'])
        permit=self.permit('fetch',scope)
        self.check('fetch',scope)
        msg=self.message('LAB_PROOF',meta['issuer'],dict(hit=span['reply'],reference=key),permit)
        self.retrieval={'pending':digest(msg)}
        result,receipt=p.request(meta['issuer'],'LAB_PROOF',msg)
        require(result==verify_span(meta['issuer'],receipt,'LAB_PROOF',msg),'proof_reply')
        self.retrieval=receipt
        self.log('retrieved',receipt)
        self.check('fetch',scope)
        self.retire('fetch')
        self.retire('request_right')
        verified=self.inspect()
        self.exclusions=[dict(method=verified['method'],evidence=digest(verified),
                              decision=work.gate(self.owner,verified,exact_tuple=True,verified_argument=True,
                                                 current_only=True))]
        self.log('verified',dict(check=verified,exclusions=self.exclusions))
        return digest(verified)

    def inspect(self):
        found=self.found
        ad,=found['reply']['value']['result']['hits']
        meta=index.ticket(self.directory,found['reply'],ad,self.card['signer'],now())
        receipt=self.retrieval
        msg=receipt['request']['data']
        v=signed(self.card,'LAB_PROOF',msg)
        require(v['body']==dict(hit=found['reply'],reference=digest(ad)) and v['case']==self.case
                and v['target']==digest(meta['issuer']) and v['caller']==self.card,'current_request')
        result=verify_span(meta['issuer'],receipt,'LAB_PROOF',msg)
        binding=signed(meta['issuer'],'addressed',result['binding'])
        require(binding['request']==digest(msg) and binding['audience']==self.card['signer']
                and binding['reference']==digest(ad) and binding['proof']==meta['proof']
                and binding['status']=='CURRENT' and now()<binding['expires'],'addressed_scope')
        method=check_proof(result['proof'],meta,self.goal['contract'],now())
        observed=result['proof']['value']
        require(observed['build']==self.owner['build'] and observed['execution']==self.pins['sampling_work']
                and observed['case']!=self.case and observed['consumer'] and observed['decision']
                and observed['work'] and observed['assumptions']=='exact periodic function with equal weights, no noise or rounding',
                'source_profile')
        return dict(case=self.case,plan=digest(self.plan),method=method,proof=meta['proof'],source=digest(ad),
            lookup=digest(found),retrieval=digest(receipt),until=binding['expires'],
            use='omit exact method in exploration only')

    def explore(self,key):
        plan=digest(self.plan)
        require(key==plan and self.check('trial',key),'plan_identity')
        until=self.check('trial',key)
        if self.budget['search']:
            require('lookup' in self.used and self.found,'lookup_not_complete')
            hits=self.found['reply']['value']['result']['hits']
            if hits:
                v=self.inspect()
                require(len(self.exclusions)==1 and self.exclusions[0]['evidence']==digest(v)
                        and self.exclusions[0]['method']==v['method'],'evidence_mismatch')
                until=min(until,v['until'])
            else:
                require(not self.exclusions,'no_hit')
                self.retire('request_right')
        permit=self.active['trial']
        jobs={name:dict(id=digest([self.case,name]),case=self.case) for name in work.CHAIN}
        for child,parent in zip(work.CHAIN,work.CHAIN[1:]):
            jobs[child]['parent']=jobs[parent]['id']
            jobs[parent]['child']=jobs[child]['id']
        reserved=self.home.prior_job(self.plan['value']['turn'],'personal')
        require(reserved['state']=='FROZEN' and reserved['plan']==self.plan,'already_spent')
        stamped=dict(reserved,state='TRIAL_RESERVED',slots=1,permission=digest(permit))
        with self.home.db() as db:
            require(db.execute('UPDATE jobs SET body=? WHERE id=? AND body=?',
                (raw(stamped),self.case,raw(reserved))).rowcount==1,'trial_conflict')
        packet=dict(owner=self.owner,case=self.case,goal=self.goal,revision=1,intent=plan,
            jobs=jobs,exclusions=distinct(self.exclusions),until=until,permission=digest(permit))
        self.log('reserved',dict(job=stamped,source=digest(packet)))
        def current():
            require(self.check('trial',key)>=until>now() and self.home.prior_job(stamped['turn'],'personal')==stamped
                    and self.home.turn(stamped['turn'])==self.turn and signed(self.card,'plan',self.plan)['goal']==self.goal,
                    'not_current')
            if packet['exclusions']:
                entry,=packet['exclusions']
                require(entry['evidence']==digest(v) and entry['method']==v['method']
                        and v['retrieval']==digest(self.retrieval) and v['lookup']==digest(self.found)
                        and entry['decision']['result']['decision']=='ACCEPT','scope_changed')
        result=work.run(self.d.build,current,packet)
        summary=result['summary']
        result_ref=result['rows']['present']['result']['result_id']
        link=None
        if packet['exclusions']:
            proof=self.retrieval['reply']['value']['result']['proof']['value']
            old=proof['method']
            new=summary['selection']['method']
            require(old['contract']==new['contract'] and digest(old)==v['method'],'continuation_binding')
            link=dict(source=v['source'],proof=v['proof'],before=old['phase'],after=new['phase'],
                same_contract=digest(old['contract']),prior_consumer=proof['consumer'])
        material=dict(case=self.case,work=digest(result),consumer=result_ref,summary=summary,continuation=link)
        root=work.gate(self.owner,material,one_slot=True,native_return=True,observed=True)
        current()
        record=self.sign('outcome',dict(material,decision=root['result']['decision_id']))
        self.log('work',dict(trace=result,root=root,record=record))
        negative=None
        if not summary['score']['within']:
            m=summary['selection']['method']
            observed=now()
            item=dict(schema=TAG,issuer=self.card['signer'],case=self.case,work=digest(result),
                build=self.owner['build'],execution=self.pins['sampling_work'],consumer=result_ref,
                decision=root['result']['decision_id'],observed_at=observed,valid_to=observed+86400,
                hypothesis='absolute error at most tolerance',method=m,observed=summary['observed'],
                score=summary['score'],scope='exact tuple only',use='historical evidence, no delegation',
                assumptions='exact periodic function with equal weights, no noise or rounding',
                reason='MATHEMATICAL_COUNTEREXAMPLE',argument=sampling.obstruction(m),withdrawn=False,
                correction=None,supersedes=None,status='FINAL')
            sampling.prove(item,m['contract'])
            negative=self.sign('proof',item)
            review=work.gate(self.owner,dict(historical=digest(negative),outcome=digest(record)),
                             actual_trial=True,no_answer=True)
            blocked=index.archive(self.owner,self.home.folder,negative,review)
            self.log('negative',dict(proof=negative,review=review,local=blocked))
        complete=dict(stamped,state='ANSWER_SAVED',outcome=record,negative=negative)
        seal=self.sign('checkpoint',dict(case=self.case,job=digest(complete)))
        current()
        self.home.save_job(dict(complete,seal=seal))
        self.retire('trial')
        saved=self.history()
        self.log('saved',saved)
        return digest(saved)

    def history(self):
        with self.home.db() as db:
            key,=(db.execute('SELECT id FROM turns').fetchall()[0])
            require(db.execute('SELECT count(*) FROM turns').fetchone()==(1,),'one_turn')
            require(all(not db.execute('SELECT 1 FROM '+table).fetchone()
                for table in ('carts','listed','policy','menu_reads')),'no_commerce')
        job=self.home.prior_job(key,'personal')
        seal=job.pop('seal')
        require(job['state']=='ANSWER_SAVED' and signed(self.card,'checkpoint',seal)==dict(case=job['id'],job=digest(job))
                and signed(self.card,'plan',job['plan'])['owner']==self.owner
                and signed(self.card,'outcome',job['outcome'])['case']==job['id'],'checkpoint')
        if job['negative']:
            signed(self.card,'proof',job['negative'])
        return dict(turn=self.home.turn(key),job=job,seal=seal)

    def command(self,value):
        shape(value,'op data')
        op,x=value['op'],value['data']
        if op=='history':
            require(x is None,'history_only')
            return self.history()
        require(not self.closed and self.directory_server is None,'history_only')
        if op=='start':
            return self.begin(x)
        require(self.case,'missing_case')
        if op=='approve':
            return self.review(x)
        if op=='find' and x is None:
            return self.find()
        if op=='proof':
            return self.fetch(x)
        if op=='run':
            return self.explore(x)
        if op=='preview':
            return self.offer(x)
        if op=='share':
            return self.publish(x)
        if op=='withdraw':
            return self.withdraw(x)
        raise ValueError('research_only')
