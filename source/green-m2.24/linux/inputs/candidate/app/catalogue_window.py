"""Read-only local training catalogue. Detached source examination, never checkout."""
import json
import os
import stat
import uuid

from config import pilot_genesis as g
from . import estimate_review as verifier, home_open as op, resolution_home as orders
from . import public_documents as p, catalogue_table, teaching_review as teaching
from .home_services import owned_folder
from .public_documents import digest, require, shape

WINDOW='green.ordinary.detached.1'


def eligible(build):
    pins,r=g.build_facts(build)
    return (r.get('catalogue_window') in (WINDOW,teaching.MODE) and r.get('r10_profile')=='ordinary'
            and r.get('execution_scope')=='R10_PRIVATE_LOOPBACK_ORDINARY'
            and r.get('catalogue_review')=='green.ordinary.catalogue.1'
            and r.get('h11_advisory')=='green.h11.readiness.1' and bool(r.get('h11_resolution'))
            and r['source_inputs']==pins['pins'] and not r['model_or_effect_execution_allowed']
            and r['author']!=r['reviewer'] and bool(r['review_decision_sha256']))


def preflight(config,build):
    """No expiry countdown, supplier operation or case until an admitted route exists."""
    require(config is not None,'issuer_not_connected')
    shape(config,'issuer build purpose key reference module entry settings input until pipes')
    require(config['issuer']==verifier.REVIEWER and config['purpose']==verifier.PURPOSE
            and config['key']==verifier.KEY and config['build']==build.identity,'issuer_policy')
    require(type(config['until']) is int and op.est.now()<config['until'],'route_expired')
    require(config['reference']==op.c.REFERENCE,'reference_changed')
    entry=config['entry']
    require(config['module']==entry['grant']['value']['module'],'different_translation')
    op.eligible(entry,config['settings']['trust'],op.est.now())
    for name,role in op.DIRECTIONS.items():
        ad=config['settings']['ads'][name]
        require(op.wire.listing(ad,name)['endpoint']==config['settings']['cards'][role],'wrong_owner')
    shape(config['input'],'message fields')
    require(config['input']['fields']['date']==config['settings']['requested_date'],'wrong_date')
    shape(config['pipes'],'printer carrier')
    fds=[]
    for pair in config['pipes'].values():
        require(type(pair) is list and len(pair)==2,'terms_ports')
        for fd in pair:
            require(type(fd) is int and fd>2 and stat.S_ISFIFO(os.fstat(fd).st_mode),'private_terms_pipe')
            fds.append(fd)
    require(len(set(fds))==4,'separate_terms_channels')


def verified_material(claim,proof,build,module):
    """No caller-supplied oracle, source translation or substitute verifier."""
    require(type(proof) is dict and type(proof.get('decision')) is dict
            and type(proof.get('signature')) is str,'decision_format')
    require(claim['retained_module']==module,'different_translation')
    try:
        verifier.authorize(claim,proof,build.identity,mode='open-home')
    except p.InvalidSignature as exc:
        raise ValueError('invalid_issuer_signature') from exc
    oracle=catalogue_table.reference()
    require(digest(oracle)==op.c.REFERENCE==claim['profile']['oracle'],'reference_changed')
    return dict(proof=proof,reference=op.c.REFERENCE,oracle=oracle,module=module)


def provider_reply(provider,packet):
    """The admitted local role owns its own Terms instance and signed session."""
    shape(packet,'op request')
    require(packet['op']=='ESTIMATE_READ' or
            (provider.role=='carrier' and packet['op'] in ('COMPLETE_TERMS','PRICE')),'terms_only')
    return provider.respond(packet['op'],packet['request'])


def serve_one(provider,reader,writer):
    packet=reader.readline(262145)
    require(packet.endswith(b'\n') and len(packet)<=262144,'terms_frame')
    reply=provider_reply(provider,json.loads(packet))
    writer.write(p.raw(reply)+b'\n')
    writer.flush()


class Desk(orders.Inquiry):
    def endpoint(self):
        return self.window

    def current_request(self,j):
        self.window.current()
        super().current_request(j)

    def ask(self,role,operation,query):
        if operation=='PRICE':
            self.current_request(self.engine.job)
        answer=super().ask(role,operation,query)
        if self.window.training and operation in ('ESTIMATE_READ','COMPLETE_TERMS') and (
                role=='printer' or operation=='COMPLETE_TERMS'):
            ad=self.ads['provides' if role=='printer' else 'requires']
            require(digest(answer['value']['record'])==ad['value']['descriptor']['package_sha256'],
                    'training_terms_revision')
        return answer


class Window:
    def __init__(self,home,project,build):
        self.home,self.project,self.build=home,project,build
        self.desk=self.frozen=self.reply=self.admission=None
        self.used=False
        self.training=teaching.policy(build) is teaching.Training
        self.challenge=self.session_proof=None
        self.config=None if self.training else g.build_facts(build)[1].get('detached_catalogue')
        self.released=set()

    def startup(self,config,attest):
        """Only the admitted launcher holds the inherited private channels."""
        with self.home.commands:
            request=teaching.challenge(self,config)
            return teaching.bind(self,config,attest(request))

    def current(self):
        if self.training:
            teaching.validate(self,self.config,self.session_proof)
            require(self.challenge['decision']=='READY','readiness_only')
            return
        preflight(self.config,self.build)
        require(self.config==g.build_facts(self.build)[1].get('detached_catalogue'),'changed_route')

    def exchange(self,kind,data):
        self.current()
        config=self.config
        if kind=='catalogue':
            require(data==op.profile(),'source_profile')
            return [config['entry']]
        if kind=='freeze':
            require(self.frozen is None and data['build']==self.build.identity,'already_frozen')
            self.frozen=verifier.fingerprint(data)
            return None
        if kind=='review':
            require(verifier.fingerprint(data)==self.frozen,'changed_claim')
            if self.reply is None:
                return None
            proof,self.reply=self.reply,None
            if self.training:
                teaching.verifier(self.desk).authorize(data,proof,self.build.identity,mode='open-home')
                return dict(proof=proof,reference=op.c.REFERENCE,oracle=catalogue_table.reference(),
                            module=teaching.POLICY['module'])
            return verified_material(data,proof,self.build,config['module'])
        require(kind=='terms','no_other_exchange')
        key=(data['role'],data['op'])
        require(key in (('printer','ESTIMATE_READ'),('carrier','ESTIMATE_READ'),
                        ('carrier','COMPLETE_TERMS'),('carrier','PRICE')) and key not in self.released,
                'one_terms_request')
        self.released.add(key)
        rx,tx=config['pipes'][data['role']]
        packet=dict(op=data['op'],request=data['request'])
        with os.fdopen(os.dup(tx),'wb') as send, os.fdopen(os.dup(rx),'rb',buffering=0) as recv:
            send.write(p.raw(packet)+b'\n')
            send.flush()
            line=recv.readline(262145)
        require(line.endswith(b'\n') and len(line)<=262144,'unresolved_terms')
        self.current()
        result=json.loads(line)
        shape(result,'document')
        return result

    def start(self):
        require(not self.used and not self.desk and not self.home.snapshot()['turns'],'fresh_only')
        self.current()
        g.recheck_build(self.build)
        self.current()
        cfg=self.config
        require(op.est.now()<op.schedule(cfg['settings']['requested_date'])['deadline']-39600,'unavailable')
        self.used=True
        root=owned_folder(self.home.folder/'catalogue-trace')
        del self.home.training_estimate
        try:
            desk=Desk(self.home,self.build,self.project,root,cfg['settings'],self.exchange)
            desk.window=self
            self.desk=desk
        finally:
            self.home.training_estimate=self
        request=cfg['input']
        msg=dict(text=request['message'],submission_id=str(uuid.uuid4()),files=[])
        return desk.command(dict(step='catalogue_request',details=dict(scope=op.READ,slot=desk.slot,
                            message=msg,fields=request['fields'])))

    def command(self,value):
        with self.home.commands:
            if self.desk and self.desk.internal:
                return self.desk.engine.command(value)
            shape(value,'step details')
            step,data=value['step'],value['details']
            if step=='read_catalogue_terms':
                self.current()
                require(data==digest(self.config['input']),'input_changed')
                self.start()
                return None
            require(step in ('return_detached_review','admit_reviewed_module'),'estimate_read_only')
            require(self.desk and self.desk.engine and not self.desk.session_closed,'no_live_inquiry')
            j=self.desk.engine.job
            self.desk.current_request(j)
            g.recheck_build(self.build)
            self.desk.current_request(j)
            if step=='return_detached_review':
                shape(data,'ticket proof')
                require(self.reply is None and data['ticket']==self.desk.pending_history(self.home,j['turn'])
                        and self.frozen==data['ticket']['fingerprint'],'claim_choice')
                require(type(data['proof']) is dict,'decision_format')
                self.reply=data['proof']
                try:
                    result=self.desk.command(dict(step='catalogue_review',details=data['ticket']))
                    self.desk.current_request(j)
                    self.admission=result['admission']
                finally:
                    self.reply=None
            else:
                require(self.admission and data==self.admission,'exact_exam_only')
                self.admission=None
                self.desk.command(dict(step='catalogue_admit',details=data))
            return None

    def view(self,jobs):
        job=next((j for j in jobs if j.get('review_request')),None)
        if job is None:
            if self.used:
                return dict(state='INTERRUPTED',text='Review the recorded facts. No automatic retry.')
            try:
                self.current()
            except (ValueError,OSError) as exc:
                return dict(state='UNAVAILABLE',text='No current issuer route. No request sent. '+str(exc))
            x=self.config['input']
            return dict(state='READY',text=x['message'],input=digest(x))
        if job['state'] in ('ANSWER_SAVED','OVER_BUDGET'):
            if self.training:
                teaching.history(self.home,job)
            require(len(job['history'])==1 and not job.get('checkout'),'history_only')
            past=op.Desk.past(job,job['history'][0],0)
            require(past['receipt']==job['current'] and not past['result']['payment_authorized']
                    and not past['result']['effects'],'history_changed')
            return dict(state='HISTORY',text=job['history'][0]['statement'],receipt=past['receipt'])
        if job['state']=='REVIEW_PENDING':
            ticket=Desk.pending_history(self.home,job['turn'])
            if not self.desk:
                return dict(state='HISTORY',text='Stored request only. No permission restored.',ticket=ticket)
            try:
                self.desk.current_request(job)
            except (OSError,ValueError) as exc:
                return dict(state='INELIGIBLE',text='Current check refused. '+str(exc))
            return dict(state='STORED',ticket=ticket,claim=job['claim'],
                        text='Request stored locally. Submission and issuer receipt are unconfirmed.')
        if self.admission and job['state']=='ADMISSION_REQUIRED':
            return dict(state='EXAMINED',text='Source verified. One local estimate only.',
                        admission=self.admission)
        return dict(state='STOPPED',text='No automatic retry or authority to continue.')


def activate(home,project,build):
    if eligible(build):
        require(home.domains.build is build and home.domains.profile=='ordinary'
                and not hasattr(home,'training_estimate') and not hasattr(home,'estimate_desk'),'catalogue_isolated')
        home.catalogue_window=home.training_estimate=Window(home,project,build)


def display(home,world):
    view=home.snapshot(world)
    if hasattr(home,'catalogue_window'):
        view['catalogue_window']=home.catalogue_window.view(view['jobs'])
    return view
