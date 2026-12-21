"""Read-only Green Home feasibility case. No pickup, booking or stock grant."""
import json
import time

from config import pilot_genesis as genesis, pilot_layout
from . import native_authority, plan_contract as contract, plan_work, public_documents as p
from .plan_contract import MILL, KITCHEN, INTENT, RETURN, RECEIPT, same
from .public_documents import digest, raw, require

BASE='owner installation build issued until profile signer role '


def now():
    return int(time.time())


def answer_of(proof):
    output,=proof['rows']['joint']['result']['output']
    require(output['parameter_name']=='answer' and output['value_type']=='TEXT','planning_output_field')
    return json.loads(output['value'])


def original(home, case, turn, roster):
    """Historical read only. Neither an active lease nor a signing process is constructed."""
    start=home.turn(case)
    end=home.turn(turn)
    require(start['status']=='PLANNING_REQUESTED' and end['status']=='PLANNING_RECORDED'
            and end['case']==case and end['conversation']==start['conversation']
            and start['owner']==end['owner']==roster[KITCHEN]['actor']['owner'],'planning_original_case')
    receipt=contract.material(end['finding'],RECEIPT,roster,KITCHEN)
    req,docs=end['request'],end['documents']
    value=contract.intent(req,roster,receipt['issued'])
    require(value['case']==receipt['case']==case and same(value['need'],start['need'])
            and receipt['request']==digest(req) and start['participants']==digest(roster)
            and receipt['documents']==sorted(map(digest,docs)) and receipt['proof']==end['proof']
            and receipt['result']==end['result'] and not receipt['booking']
            and same(receipt['answer'],end['answer']),'planning_history_relation')
    contract.independently_check(req,docs,roster,receipt['issued'],receipt['answer'])
    return dict(case=case,turn=turn,finding=end['finding'],historical=True,action=False)


class Planner:
    def __init__(self,handoff,role,roster,approval):
        self.handoff=handoff
        self.d=handoff.d
        self.role=role
        contract.peers(roster)
        self.anchors=raw(roster)
        self.authority=dict(role=role,participants=digest(roster),purpose=contract.PURPOSE,
                            own_subject=contract.SUBJECTS[role],owner=self.d.owner())
        require(approval==digest(self.authority),'planning_local_scope')
        self.approval=approval
        self.open={}
        self.pending={}
        self.answered=set()
        self.active=True
        genesis.recheck_build(self.d.build)
        self.check()

    def roster(self):
        return json.loads(self.anchors)

    def check(self):
        actor=self.roster()[self.role]
        layout=pilot_layout.current(self.d.project)
        require(self.active and self.approval==digest(self.authority) and self.role==self.authority['role']
                and digest(self.roster())==self.authority['participants']
                and layout.installation_id==actor['actor']['installation'] and layout.build==self.d.build
                and self.d.owner()==actor['actor']==self.authority['owner']
                and self.d.card()==actor['card'] and now()<self.d.lease(),'planning_owner_inactive')

    def stop(self):
        self.active=False
        self.pending.clear()

    def issue(self,kind,fields,until):
        self.check()
        require((kind==RETURN or (self.role==KITCHEN and kind in (INTENT,RECEIPT))),'planning_scope')
        me=self.d.owner()
        m=dict(**me,issued=now(),until=min(until,self.d.lease()),profile=contract.VERSION,
               signer=self.d.card()['signer'],role=self.role,**fields)
        require(m['issued']<m['until'],'planning_expired')
        subject,checks=contract.CHECKS[kind]
        ref=digest(m)
        review=native_authority.root_plain(native_authority.root_review(
            'candidate:'+ref,m,dict.fromkeys(checks.split(),True),m['issued'],transaction_id='transaction:'+ref,
            subject=subject,predicate=subject,owning_root_id='root:green:installation:'+me['installation']))
        require(review['result']['decision']=='ACCEPT' and not review['result']['permission_created'],
                'planning_root_refused')
        self.check()
        require(now()<m['until'],'planning_expired')
        signed=p.sign(self.handoff.store,kind,dict(material=m,decision=review['result']['decision_id'],
                                                   root_sha256=digest(review)))
        record=dict(statement=signed,review=review)
        contract.material(record,kind,self.roster(),self.role)
        return record

    def start(self,need):
        self.check()
        require(self.role==KITCHEN,'planning_kitchen_only')
        contract.validate_need(need)
        participants=digest(self.roster())
        case=self.d.home.append(contract.GOAL,'PLANNING_REQUESTED',need=need,participants=participants)
        req=self.issue(INTENT,dict(case=case,need=need,participants=participants),self.d.lease())
        self.open[case]=raw(req)
        return req

    def availability(self,request,schedule):
        self.check()
        base=contract.intent(request,self.roster(),now())
        contract.validate_schedule(schedule)
        ref=digest(request)
        require(ref not in self.answered,'planning_already_answered')
        self.answered.add(ref)
        doc=self.issue(RETURN,dict(case=base['case'],request=ref,subject=self.authority['own_subject'],
                                  scale=contract.SCALE,schedule=schedule),base['until'])
        self.d.home.append('Own availability only','PLANNING_SOURCE',case=base['case'],document=doc)
        return doc

    def held(self,case):
        self.check()
        require(self.role==KITCHEN and case in self.open,'planning_no_open_case')
        request=json.loads(self.open[case])
        value=contract.intent(request,self.roster(),now())
        start=self.d.home.turn(case)
        require(start['status']=='PLANNING_REQUESTED' and start['owner']==self.d.owner()['owner']
                and start['participants']==value['participants'] and value['case']==case
                and same(start['need'],value['need']),'planning_home_binding')
        return request

    def prepare(self,case,documents):
        request=self.held(case)
        require(case not in self.pending,'planning_already_computed')
        try:
            contract.resolve(request,documents,self.roster(),now())
        except (ValueError,KeyError,TypeError,IndexError,AttributeError) as error:
            reason=str(error) if isinstance(error,ValueError) else 'planning_malformed'
            status={'planning_missing':'INCOMPLETE','planning_inactive_basis':'INACTIVE',
                    'planning_partial_lot':'PARTIAL'}.get(reason,'BINDING_REFUSED')
            turn=self.d.home.append('No supported joint conclusion',status,case=case,reason=reason,
                                    inputs=list(map(digest,documents)) if type(documents) is list else [])
            return dict(status=status,turn=turn,reason=reason,computed=False)
        proof=plan_work.run(self.d.build,self.check,request,documents,self.roster())
        self.pending[case]=raw([documents,proof])
        return dict(computed=True,proof=proof,proposed=answer_of(proof))

    def accept(self,case,proposed):
        req=self.held(case)
        require(case in self.pending,'planning_no_return')
        docs,proof=json.loads(self.pending[case])
        roster=self.roster()
        # This is also the admission path for the normal, unedited native return.
        contract.independently_check(req,docs,roster,now(),proposed)
        joint=proof['rows']['joint']
        require(proof['case']==case and proof['binding']['intent']==digest(req)
                and same(proposed,answer_of(proof)),'planning_not_native_result')
        until=min(d['statement']['value']['material']['until'] for d in docs)
        fields=dict(case=case,request=digest(req),documents=sorted(map(digest,docs)),proof=digest(proof),
                    result=joint['result']['result_id'],answer=proposed,booking=False)
        receipt=self.issue(RECEIPT,fields,until)
        signed=contract.material(receipt,RECEIPT,roster,KITCHEN)
        contract.independently_check(req,docs,roster,signed['issued'],signed['answer'])
        self.check()
        require(now()<until and (proposed['status']=='NO_WINDOW' or now()<=proposed['start']),'planning_stale')
        # Consume the actual Work result in the existing immutable Home conversation.
        self.pending.pop(case)
        self.open.pop(case)
        turn=self.d.home.append('Pickup feasibility only','PLANNING_RECORDED',case=case,request=req,
            documents=docs,finding=receipt,proof=digest(proof),answer=answer_of(proof),result=fields['result'])
        return original(self.d.home,case,turn,roster)
