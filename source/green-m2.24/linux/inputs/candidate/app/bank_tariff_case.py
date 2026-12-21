"""Ordinary bank role consumption and passive verification of its native fee preview."""
import json
import re
import time
from pathlib import Path
from config import pilot_genesis as genesis, pilot_layout
from .contracts import canonical, digest, require

TOPIC='bank_merchant_fee_preview_v02'
MODE='BANK_MERCHANT_FEE_PREVIEW_V02'
RESULT='radik.bank.native_fee_result.v02'
GOAL=('Prepare a merchant-paid fee of 2% of gross, rounded half up in integer minor units. '
      'Charge at least 10 and at most 50 minor units, capped at gross. Show the fee and merchant proceeds on 67.00 and 16.75 GAME_EUR.')
CRITERION='Examine the submitted transform on every admitted gross and show the native fee and merchant proceeds.'
ANSWER='67.00 GAME_EUR: fee 0.50, merchant proceeds 66.50. 16.75 GAME_EUR: fee 0.34, merchant proceeds 16.41. Informational preview.'


def admitted(project):
    layout=pilot_layout.current(project)
    return (layout is not None and Path(project).name=='bank' and
            json.loads(layout.build.review_bytes).get('bank_only_tariff')==MODE)


def public_material(project):
    layout=pilot_layout.current(project)
    require(admitted(project),'bank_preview_installation')
    docs={}
    for key in ('how','what'):
        name='examples/bank_tariff_'+key+'_v01.txt'
        body=genesis.read(layout.build.code_root,name)
        require(digest(body)==json.loads(layout.build.manifest_bytes)['pins'][name],'bank_preview_document_pin')
        docs[key]=body.decode('ascii')
    return canonical(dict(schema='radik.bank.public_author_input.v02',**docs))


def check_draft(project,goal,profile,criterion,source_bytes):
    require(admitted(project) and (goal,profile,criterion)==(GOAL,'explain',CRITERION)
            and source_bytes==[public_material(project)],'bank_preview_exact_public_input')


def wire(value, role):
    require(type(value) is dict and set(value)=={'need','terms','prior'} and
            re.fullmatch(r'pure_need:[a-f0-9]{64}',value['need']) and
            re.fullmatch('[a-f0-9]{64}',value['terms']),'bank_preview_wire_identity')
    prior=value['prior']
    if role=='orchestrator':
        require(prior is None,'bank_first_author_has_predecessor')
    else:
        require(role=='architect' and type(prior) is dict and set(prior)=={'ref','cause','first_mismatch'}
                and re.fullmatch('[a-f0-9]{64}',prior['ref'])
                and prior['cause'] in ('arithmetic_mismatch','invalid_closed_module')
                and (prior['first_mismatch'] is None or type(prior['first_mismatch']) is list
                     and len(prior['first_mismatch'])==3 and all(type(x) is int for x in prior['first_mismatch'])),
                'bank_correction_requires_definite_refusal')
    return value


def run(preview,role_run,sources,binding,reader):
    from . import bank_native_preview as native, pilot_growth_worker
    from .station_shift_case import take_role
    layout=pilot_layout.current(preview.project)
    spec=role_run.spec
    check_draft(preview.project,spec.goal,spec.profile,spec.criterion,[r['text'].encode() for r in sources])
    authority=binding['normal_round_scope']
    operation=authority['owner_operation_id']
    task=spec.task_id
    origin=dict(task=task,operation=operation,round=binding['round_id'],build=layout.build.identity,
                world='portable:'+digest([layout.build.identity,operation,task])[:32],
                source_sha256=sources[0]['sha256'])
    original=tuple((r['source_ref'],r['revision'],r['sha256'],r['text']) for r in sources)
    def current():
        require(original==tuple((r['source_ref'],r['revision'],r['sha256'],r['text']) for r in reader()),
                'bank_current_sources_changed')
    def batch(name,count):
        folder=preview.workspace/name
        folder.mkdir(mode=0o700)
        return pilot_growth_worker.worker_route(preview.project,folder,task,operation,preview.emit,bank_workers=count)
    preview.emit(dict(stage='BANK_TARIFF_CALLBACKS'))
    host=native.Preview(task,origin,current,role_run.policy['valid_to'])
    need_ref=preview.emit('preview_bank_cold',dict(binding=origin,need=native.plain(host.need),
        catalogue=host.before,rows=native.plain(host.initial.results),origins=native.native_origins(layout.build)))
    role_run.controller.bank_world=origin['world']
    roles=[];exams=[];previous=None
    for ordinal,role in enumerate(('orchestrator','architect'),1):
        host.reserve_author()
        def evidence():
            native.work.validate_current_pure_need_v01(host.host,need=host.need)
            return wire(dict(need=host.need.need_id,terms=host.terms,prior=previous),role)
        role_run.controller.bank_author=evidence
        output=take_role(role_run,role)
        public=role_run.station_role_evidence(role)
        roles.append(public)
        raw=output['wat'].encode('utf-8')
        received=preview.emit('preview_bank_submission',dict(task=task,need_ref=need_ref,ordinal=ordinal,
            source=output['wat'],source_sha256=digest(raw),role=public))
        exam=host.examine(raw,batch('bank_exam_'+str(ordinal),1))
        receipt=preview.emit('preview_bank_exam',dict(received=received,exam=exam))
        exams.append(dict(received=received,exam_ref=receipt,exam=exam))
        if host.package is not None:
            break
        if not exam['reaped'] or exam['reason'] not in ('pure_oracle_mismatch',) and not (
            exam.get('worker_terminal_refusal') is True):
            raise ValueError('bank_exam_infrastructure_unconfirmed')
        previous=dict(ref=receipt['sha256'],cause='arithmetic_mismatch' if exam['reason']=='pure_oracle_mismatch'
                      else 'invalid_closed_module',first_mismatch=exam['first_mismatch'])
    if host.package is None:
        require(len(exams)==2 and host.catalogue()==host.before,'bank_refusal_catalogue_changed')
        ref=preview.emit('preview_bank_decision',dict(task=task,status='WAITING_FOR_OWNER_AFTER_TWO_REFUSALS',
            origin=origin,need_ref=need_ref,exams=exams,attempts=[r['host_binding']['observation']['reservation_id'] for r in roles],
            catalogue=host.before,resources=native.plain(native.hosts.inspect_pure_need_resources_v01(host.host,task_id=task))))
        return dict(status='WAITING_FOR_OWNER_AFTER_TWO_REFUSALS',ref=ref)
    resolution=host.install()
    preview.emit('preview_bank_install',dict(origin=origin,resolution=resolution,exam_ref=exams[-1]['exam_ref'],
                                              before=host.before,after=host.catalogue()))
    final=host.dispatch(batch('bank_use',2))
    ref=preview.emit('preview_bank_native',dict(origin=origin,need_ref=need_ref,roles=roles,exams=exams,native=final))
    return dict(version=RESULT,task_id=task,goal=spec.goal,criterion=spec.criterion,
        result_id='bank-result:'+digest(ref),accepted_at=int(time.time()),valid_to=host.until,
        content=ANSWER,proof_ref=ref)


def validate_result(value,*,read,tasks,binding,ledger):
    from .station_shift_case import checked_terminal_role
    from .pilot_station_evidence import read_witness
    from .bank_tariff_exam import oracle
    task=binding['task_id']
    spec=tasks[task]['spec']
    auth=binding['normal_round_scope']
    prefix='review/pilot_sessions/'+auth['owner_operation_id'].replace('-','')+'/child_evidence/'
    def opened(ref,label):
        require(ref['path']==prefix+'preview_bank_'+label+'_'+ref['sha256']+'.json','bank_evidence_locator')
        return read_witness(ref,read)
    require(value['version']==RESULT and value['task_id']==task and value['goal']==spec['goal']==GOAL
            and value['criterion']==spec['criterion']==CRITERION and value['accepted_at']<value['valid_to']
            and value['content']==ANSWER and value['result_id']=='bank-result:'+digest(value['proof_ref'])
            and auth['mode']==MODE and spec['topic']==TOPIC,'bank_result_scope')
    w=opened(value['proof_ref'],'native')
    cold=opened(w['need_ref'],'cold')
    origin=w['origin']
    n=w['native']
    require(cold['binding']==origin==n['binding'] and origin['operation']==auth['owner_operation_id']
            and origin['task']==task and origin['round']==binding['round_id'] and cold['need']==n['need']
            and cold['rows']==n['initial_results'] and cold['catalogue']==n['catalogue_before'],
            'bank_result_cold_join')
    attempts=[r for r in ledger['attempts'] if r['round_binding']==binding]
    previous=None
    require(1<=len(attempts)==len(w['roles'])==len(w['exams'])<=2,'bank_result_attempt_count')
    for i,(role,receipt,attempt) in enumerate(zip(w['roles'],w['exams'],attempts,strict=True)):
        name=('orchestrator','architect')[i]
        product,ctx,_=checked_terminal_role(role,name,spec,read,attempt)
        require(ctx['bank_author']==dict(need=n['need']['need_id'],terms=n['need']['permission']['terms_sha256'],
            prior=previous) and ctx['sources'][0]['sha256']==origin['source_sha256'],'bank_result_wire_join')
        raw=product['wat'].encode('utf-8')
        require(opened(receipt['received'],'submission')==dict(task=task,need_ref=w['need_ref'],ordinal=i+1,
                source=product['wat'],source_sha256=digest(raw),role=role)
                and opened(receipt['exam_ref'],'exam')==dict(received=receipt['received'],exam=receipt['exam']),
                'bank_result_exam_reference')
        exam=receipt['exam']
        require(exam['source_sha256']==digest(raw) and exam['ordinal']==i+1 and exam['reaped']
                and exam['module_sha256']==digest(bytes.fromhex(exam['module_hex'])),'bank_result_source_module')
        if i < len(attempts)-1:
            require(exam['status']=='REFUSED','bank_unnecessary_correction')
            previous=dict(ref=receipt['exam_ref']['sha256'],cause='arithmetic_mismatch' if exam['reason']=='pure_oracle_mismatch'
                          else 'invalid_closed_module',first_mismatch=exam['first_mismatch'])
    require(exam['status']=='ACCEPTED' and exam['trials']==8000 and exam['mismatch_count']==0
            and n['module_sha256']==exam['module_sha256'] and n['resolution']['need']==n['need']
            and n['resolution']['admission_id']==n['warm_admission']
            and n['catalogue_before']==n['catalogue_after'][:-1] and n['catalogue_after'][-1]['admission']==n['warm_admission']
            and n['previous']==n['need']['revision_id']!=n['revision']
            and n['resources']['admission_attempts']==len(attempts) and n['resources']['guest_calls']==2,
            'bank_result_installation')
    rows={r['work_id']:r for r in n['results']}
    parent=rows['bank-parent']
    for key,gross in (('fee-first',6700),('fee-second',1675)):
        row=rows[key]
        require(row['invocation']['admission_id']==n['warm_admission'] and row['result']['output'][0]['value']==oracle(gross)
                and row['result']['result_id'] in n['guest_results']
                and row['result']['result_id'] in {x['source_artifact_id'] for x in parent['consumed_fields']},
                'bank_result_parent_join')
    require({r['parameter_name']:r['value'] for r in parent['result']['output']}==dict(net_first=6650,net_second=1641)
            and n['financial_effects']==0,'bank_result_net')
    return w


def verify_dispatch(project, request, body, settings):
    from . import network16_context
    context=json.loads(request.context)
    task=context['task']
    check_draft(project,task['goal'],task['profile'],task['criterion'],[r['text'].encode() for r in context['sources']])
    material=public_material(project)
    local=request._run.controller.bank_author()
    require(context['topic']==TOPIC and context['bank_author']==wire(local,request.role) and
            task['predecessor_task_id'] is None and context['work'] is None and context['candidate'] is None,
            'bank_current_author_envelope')
    world=request._run.controller.bank_world
    selected=dict(schema=network16_context.SCHEMA,participant='bank',world=world,goal=GOAL,
                  criterion=CRITERION,source=material.decode(),source_sha256=digest(material))
    return network16_context.verify(body,request,selected,settings,canonical,json.loads,owned_participant='bank')
