"""Green file proposals, native Work, verified history and one explicit selective revision."""
from dataclasses import dataclass
import json
import re
from config import pilot_layout
from .contracts import canonical, digest, require
from .task_spec import TaskSpec

TOPIC = 'green_file_investigation_v01'
MODE = 'GREEN_FILE_WORK_V01'
RESULT = 'radik.green.file_result.v01'
ROLES = ('orchestrator','architect','critic')
_SEAL = object()


def approved(project):
    layout=pilot_layout.current(project)
    return layout is not None and json.loads(layout.build.review_bytes).get('green_file_mode')==MODE


def matches_input(project, rows):
    from .green_file_material import supported
    if not approved(project):return False
    return supported([dict(source_ref=r['path'],sha256=r['sha256'],revision=1,text=r['raw'].decode('utf-8')) for r in rows])


def match_revision(preview,rows,goal,profile,criterion,result_id):
    from .local_interactive_preview import input_require
    matches=[(task,row) for task,row in preview.store.state['tasks'].items()
             if row['results'] and row['results'][-1]['result_id']==result_id]
    input_require(profile=='compare' and matches_input(preview.project,rows) and len(matches)==1,'green_file_revision_unavailable')
    task,row=matches[0]
    spec=row['spec']
    input_require(row['status']=='COMPLETED' and spec['topic']==TOPIC and spec['predecessor_task_id'] is None and
                  (spec['goal'],spec['criterion'])==(goal,criterion),'green_file_revision_scope')
    return task


def root_id(task):
    s=digest(task)[:24]
    return 'root:radik:dynamic:'+':'.join(s[n:n+8] for n in range(0,24,8))


def projection(tree):
    return dict(version='radik.green.file_measurements.v01',task=tree['task'],root_return=tree['return_id'],
                value=tree['value'],unit='piece',counts=tree['counts'],
                cells=[dict(path=n['path'],cell=cell,returned=n['return_id'],consumed=n['children'],mode=n['mode'])
                       for cell,n in sorted(tree['nodes'].items())])


@dataclass(frozen=True)
class FileProjection:
    run: object
    family: object
    candidate: bytes
    tree: bytes
    seal: object

    def plain(self):
        return projection(json.loads(self.tree))

    def validate(self,spec,candidate,family):
        require(self.seal is _SEAL and self.run.controller.file_projection is self and self.run.controller.role_run is self.run and
                self.run.spec is spec and self.run.family is family is self.family and
                canonical(candidate)==self.candidate, 'green_file_critic_live_origin')
        self.run.controller.current()


def final_review(spec,material,root,bsep,now):
    from . import native_authority
    review=native_authority.root_review('green-summary:'+digest(material),material,
        dict(source_scope_checked=True,consumer_reconciled=True,critic_accepted=True),now,
        transaction_id=spec.task_id,task_id=spec.task_id,owning_root_id=root,bsep_ref=bsep,
        predicate='accept_file_quantity_result',subject=TOPIC)
    require(review[2].decision=='ACCEPT' and not review[2].permission_created,'green_file_final_root')
    return native_authority.root_plain(review)


def content(tree):
    counts=tree['counts']
    return (f"Verified total: {tree['value']} pieces. Executed cells: {counts['executed_cells']}; "
            f"retained contributions: {counts['retained_cells']}; native Work invocations: {counts['work_invocations']}.")


def _material(spec,roles,tree,source_scope,earlier):
    return dict(task=spec.task_id,goal=spec.goal,criterion=spec.criterion,sources=source_scope,
        role_products=[r['host_binding']['product_sha256'] for r in roles],family=tree['basis']['family_ref'],
        bsep=tree['basis']['bsep'],root_return=tree['return_id'],tree_sha256=digest(tree),value=tree['value'],
        predecessor_result=earlier)


def _answer(spec,tree,final,ref,when):
    return dict(version=RESULT,task_id=spec.task_id,goal=spec.goal,criterion=spec.criterion,proof_ref=ref,
        accepted_at=when,valid_to=tree['basis']['valid_to'],result_id='green-file-result:'+digest([ref,final['result']['decision_id']]),
        content=content(tree))


def _prior(spec,prior_id,tasks,ledger,read):
    if prior_id is None:
        require(spec.predecessor_task_id is None,'green_file_missing_predecessor')
        return None
    old=tasks[spec.predecessor_task_id]
    oldspec=old['spec']
    require(oldspec['task_id']==spec.predecessor_task_id and oldspec['task_id']!=spec.task_id and
            oldspec['predecessor_task_id'] is None and oldspec['topic']==TOPIC and old['status']=='COMPLETED' and
            (oldspec['goal'],oldspec['criterion'])==(spec.goal,spec.criterion) and len(old['results'])==1,'green_file_prior_task')
    saved,=old['results']
    require(saved['result_id']==prior_id and re.fullmatch(r'[A-Za-z0-9_-]+\.json',saved['filename']),'green_file_prior_result')
    raw=read('workspace/owner_documents/output/'+saved['filename'])
    require(digest(raw)==saved['sha256'],'green_file_prior_output_bytes')
    value=json.loads(raw)
    started,=[e for e in old['history'] if e['kind']=='ROUND_STARTED']
    require(value['result_id']==prior_id and value['task_id']==spec.predecessor_task_id,'green_file_prior_output_identity')
    previous=validate_result(value,read=read,tasks=tasks,binding=started['operation_round'],ledger=ledger)
    return dict(tree=previous['tree'],proof_ref=value['proof_ref'])


def validate_result(value,*,read,tasks,binding,ledger):
    """Replay exact public roles, native returns and the decision for this persisted result."""
    from .dynamic_roles import source_scope
    from .green_file_work import verify_tree
    from .pilot_station_evidence import read_witness
    from .station_shift_case import checked_terminal_role
    task_id=binding['task_id'];row=tasks[task_id];spec=TaskSpec.from_plain(row['spec'])
    authority=binding['normal_round_scope']
    require(type(value) is dict and value['version']==RESULT and spec.task_id==task_id==value['task_id']
            and spec.topic==TOPIC and authority['mode']==MODE,'green_file_record_scope')
    ref=value['proof_ref'];operation=authority['owner_operation_id']
    expected='review/pilot_sessions/'+operation.replace('-','')+'/child_evidence/preview_file_witness_'+ref['sha256']+'.json'
    require(ref['path']==expected,'green_file_witness_locator')
    w=read_witness(ref,read)
    attempts=[a for a in ledger['attempts'] if a['round_binding']==binding]
    require(w['schema']==RESULT and w['operation']==operation and w['task']==task_id and w['round']==binding['round_id']
            and len(attempts)==binding['max_attempts']==3 and all(r['owner_operation_id']==operation for r in attempts),
            'green_file_operation_receipts')
    products=[];contexts=[]
    for name,role,attempt in zip(ROLES,w['roles'],attempts,strict=True):
        product,ctx,_=checked_terminal_role(role,name,spec.plain(),read,attempt)
        products.append(product);contexts.append(ctx)
    o,a,c=products
    oc,ac,cc=contexts;ss=source_scope(oc['sources'])
    require(oc['sources']==ac['sources']==cc['sources'] and ss==row['origin_dependencies']['sources'] and
            oc['intake']==ac['intake']==cc['intake'] and ac['predecessor']==cc['predecessor'] and
            ac['predecessor']['orchestrator']==o and cc['candidate']==a and c['verdict']=='ACCEPT' and
            all(check['passed'] for check in c['checks']), 'green_file_role_chain')
    tree=w['tree'];prev=w['predecessor_result']
    prior=_prior(spec,prev,tasks,ledger,read)
    verify_tree(tree,oc['sources'],o,a,spec,root_id(task_id),read=read,prior=prior)
    family=ac['predecessor']
    require(family['family_ref']==tree['basis']['family_ref'] and
            family['projection']['bsep_binding']['source_packet_id']==tree['basis']['bsep'] and
            cc['work']==projection(tree) and tree['basis']['valid_from']<=value['accepted_at']<tree['basis']['valid_to'],
            'green_file_actual_work_join')
    material=_material(spec,w['roles'],tree,ss,prev)
    final=final_review(spec,material,root_id(task_id),tree['basis']['bsep'],value['accepted_at'])
    require(w['final']==final and value==_answer(spec,tree,final,ref,value['accepted_at']),'green_file_record_result')
    return w


def run_case(preview,role_run,sources,binding,store):
    from .green_file_work import execute_work, verify_tree, FileWorkRefusal
    from .dynamic_roles import source_scope
    from .station_shift_case import take_role,CompletedRoleRefusal
    ctrl=role_run.controller;spec=role_run.spec;roles=[];tree=None
    read=lambda name:pilot_layout.read(preview.project,name)
    previous=preview.file_predecessors.get(spec.task_id)
    def refusal(reason,terminal=None,partial=None):
        role_run.current()
        evidence=dict(status='GREEN_FILE_PROPOSAL_REFUSED',task_id=spec.task_id,operation=preview.operation['owner_operation_id'],
                      round=binding['round_id'],reason=reason,roles=roles,tree=tree,terminal=terminal,partial=partial)
        return dict(evidence,proof_ref=preview.emit('preview_file_refusal',evidence))
    def call(name):
        result=take_role(role_run,name)
        roles.append(role_run.station_role_evidence(name))
        return result
    try:
        o=call('orchestrator')
        if o['file_operation']=='defer':return refusal('green_file_orchestrator_deferred')
        a=call('architect')
        if a['file_check']=='defer':return refusal('green_file_architect_deferred')
        ctrl.family,ctrl.candidate=role_run.family,a
        prior=_prior(spec,previous,store.state['tasks'],role_run.sender.budget.snapshot(),read)
        tree=execute_work(ctrl,sources,o,a,prior=prior)
        verify_tree(tree,sources,o,a,spec,ctrl.root_id,read=read,prior=prior)
        product=FileProjection(role_run,role_run.family,canonical(a),canonical(tree),_SEAL)
        ctrl.file_projection=product
        role_run.bind_native_work(product)
        c=call('critic')
        role_run.accept_critic_assessment(role_run.critic,product)
        if c['verdict']=='REVISE':return refusal('green_file_critic_requested_revision')
    except CompletedRoleRefusal as error:
        return refusal(str(error),terminal=error.evidence)
    except FileWorkRefusal as error:
        return refusal(error.reason,partial=error.evidence)
    role_run.current()
    material=_material(spec,roles,tree,source_scope(sources),previous)
    when=ctrl.now()
    final=final_review(spec,material,ctrl.root_id,tree['basis']['bsep'],when)
    witness=dict(schema=RESULT,task=spec.task_id,operation=preview.operation['owner_operation_id'],
                 round=binding['round_id'],roles=roles,tree=tree,final=final,predecessor_result=previous)
    ref=preview.emit('preview_file_witness',witness)
    return _answer(spec,tree,final,ref,when)


def display(accepted,read):
    from .pilot_station_evidence import read_witness
    w=read_witness(accepted['proof_ref'],read)
    return dict(result_id=accepted['result_id'],task_id=w['task'],tree=w['tree'],roles=w['roles'],
                operation=w['operation'],root=w['final'],proof_ref=accepted['proof_ref'],
                uncertainty=w['roles'][-1]['host_binding']['observation']['value']['uncertainty'])
