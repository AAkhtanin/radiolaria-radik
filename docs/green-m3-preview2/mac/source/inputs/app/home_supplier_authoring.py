"""Consume an ordinary informational child task as an exact supplier source submission."""
import base64
import json
import time
import uuid

from . import home_routing, public_documents as p, supplier_package as package, supplier_package_store as store, supplier_author_product
from .supplier_peer_contract import PACKAGE as BUILTIN
from . import home_domain_package as domain_package


PROFILE = 'green.home_supplier_authoring.v01'
TYPED_CASE = supplier_author_product.GENERAL_TRANSPORT_PROFILE
DOMAIN_CASE = supplier_author_product.DOMAIN_PROFILE
NAMES = ('description.json', 'stock.json', 'handler.sql')


def check_build(app, *, domain=False):
    review=json.loads(app.approved_build.review_bytes)
    if domain:
        p.require(review.get('home_domain_authoring')==DOMAIN_CASE,'domain_author_profile_required')
    else:
        p.require(review.get('home_supplier_authoring')==PROFILE,'supplier_author_profile_required')


def reuse(home):
    with home.db() as db:
        current = store.active(db)
        rows = db.execute('SELECT archive_sha256 FROM supplier_packages ORDER BY archive_sha256').fetchall()
        versions = [store.read_approved(db, row[0], home.supplier.installation())[1]['implementation'] for row in rows]
    return dict(builtin=BUILTIN, selected=current, installed=versions,
                use='The installed supplier can issue a signed two-portion delivery from its own stock to an enrolled kitchen. A different stock file requires a separately examined implementation.')


def open_case(app, job, *, domain=False):
    check_build(app,domain=domain)
    turn = app.home.turn(job['turn'])
    p.require(job['actor'] == 'personal' and len(turn['files']) == 1, 'supplier_author_one_inventory')
    inventory = turn['files'][0]
    raw = base64.b64decode(inventory['content'], validate=True)
    case=dict(installation=app.home.supplier.installation(), owner=turn['owner'],
              turn=job['turn'], parent_task=job['task'], parent_receipt=job['receipt_sha256'],
              source=dict(name=inventory['name'],sha256=package.sha(raw),size_bytes=len(raw)),attempts=[])
    if domain:
        data=domain_package.owner_inventory(raw)
        input_type,result,reserve=domain_package.TYPES[domain_package.RELATION]
        return dict(**case,schema=DOMAIN_CASE,
            what=dict(behavior=turn['text'],document=result,owner_source=case['source'],item=data['source']['item']),
            how=dict(contract=domain_package.RELATION,format=domain_package.FORMAT,
                declaration=dict(format=domain_package.FORMAT,publisher='public label',version='public version',
                    domain='lowercase identifier, letters/digits/underscores',runtime=domain_package.RELATION,
                    descriptor=dict(query=dict(label='human input label',minimum=1,maximum=1,default=1),read=dict(input=input_type,result=result,right=domain_package.READ),
                                      reserve=dict(result=reserve,right=domain_package.RESERVE)),
                    implementation=dict(sql='one read-only SQLite SELECT over lots(position,portions), with :requested; return the requested quantity if total stock suffices, else zero')),
                output=dict(field='supplier_return',package_json='exact JSON declaration text',source_sha256=case['source']['sha256']),
                exam='Independent one-unit, insufficient, split, empty, surplus and owner inventory controls. No signing, network, activation or effect rights.'))
    return dict(**case,schema=TYPED_CASE,
                what=dict(behavior='Offer exactly two mushroom portions if the total stock suffices.',
                          document=package.VERSION, recipient='An independently enrolled kitchen'),
                how=dict(contract=package.CONTRACT, format=package.FORMAT, inputs='Use the exact attached JSON stock bytes.',
                         output=dict(field='supplier_return', files=list(NAMES),
                                     description=dict(publisher='public label', version='public version label',
                                                      collection='inventory array key', portions='integer quantity key of an inventory row'),
                                     stock_sha256=package.sha(raw),
                                     handler=dict(dialect='SQLite', input='lots(position,portions)',
                                                  parameter=':requested', result='requested quantity if available, otherwise zero')),
                         exam='Host checks single, split, insufficient, empty, surplus and actual stock. No signing, network, installation or effect rights.'),
                reuse=reuse(app.home))


class CandidateDeclarationRefusal(ValueError):
    pass


class UnusableCandidate(ValueError):
    def __init__(self, error, roles, route, work, submission):
        super().__init__(str(error))
        self.roles = roles
        self.route = route
        self.work = work
        self.submission = submission


def obligation(case):
    history = case['attempts']
    prior = history[-1] if history else None
    p.require(not prior or prior['exam']['passed'] is False, 'supplier_author_closed')
    stops = case.get('stops', [])
    stop = stops[-1] if stops else None
    request = {k:case[k] for k in ('schema','owner','installation','turn','parent_task','parent_receipt','source','what','how')}
    request.update(revision=len(history)+len(stops)+1, previous_return=prior['return_id'] if prior else None,
                   feedback=prior['exam'] if prior else None)
    if stop and (not prior or stop['request']['revision'] > prior['request']['revision']):
        identity=stop['record_id']
        p.require(identity==p.digest({k:v for k,v in stop.items() if k!='record_id'}),
                  'domain_author_stop_changed')
        request['previous_stop'] = identity
        request['feedback'] = dict(kind=stop['kind'], reason=stop['reason'])
        resolution=case.get('resolutions',{}).get(identity)
        if resolution:
            p.require(resolution['stop']==identity and resolution['record_id']==
                      p.digest({k:v for k,v in resolution.items() if k!='record_id'}),
                      'domain_author_resolution_changed')
            request['feedback']['resolution'] = resolution
    return dict(request, work=p.digest(request))


def journal(project, child):
    from config import pilot_genesis as g
    ledger = json.loads(g.read(project, g.LEDGER))
    operation = child.get('operation')
    rows = [dict(attempt=r['attempt_id'], role=r['role'], outcome=r['outcome'],
                 context_sha256=r['context_sha256']) for r in ledger['attempts']
            if operation and r['owner_operation_id'] == operation]
    closure = None
    if operation:
        p.require(str(uuid.UUID(operation)) == operation, 'domain_author_operation_binding')
        path = 'review/pilot_sessions/' + operation.replace('-', '') + '/receipt.json'
        try:
            raw = g.read(project, path)
        except FileNotFoundError:
            pass
        else:
            receipt = json.loads(raw)
            if (receipt.get('owner_operation_id') == operation and
                    all(receipt.get(k) is True for k in ('normal_close_verified','children_reaped',
                        'process_group_closed','own_lock_descriptor_closed','lock_released')) and
                    receipt.get('operation_pointer_present') is False and receipt.get('automatic_retry') is False):
                op_ref=receipt['operation_ref']
                closed_ref=receipt['normal_close_ref']
                p.require(closed_ref['path']==op_ref['path']+'.closed','domain_author_close_path')
                op=g.checked_json(project,op_ref)
                closed=g.checked_json(project,closed_ref)
                p.require(op['owner_operation_id']==operation and closed['operation_ref']==op_ref and
                          closed['schema']=='radik.normal_operation_close.v02' and
                          closed['disposition']==receipt['normal_disposition'] in ('EXITED','FAILED_OR_UNKNOWN') and
                          closed['automatic_retry'] is False,'domain_author_close_join')
                closure = dict(sha256=g.digest(raw), state=closed['disposition'], close_sha256=closed_ref['sha256'])
    return dict(rows=rows, closure=closure, active=ledger['active_attempt_id'])


def stop_kind(child, snapshot, invalid):
    if any(r['outcome'] in ('PENDING', 'UNKNOWN') for r in snapshot['rows']):
        return 'UNRESOLVED_SUBMISSION'
    if not snapshot['closure']:
        return 'CHECK_ORIGINAL_CLOSURE'
    if not snapshot['rows'] and child['state'] in ('PREPARING', 'REVIEWING', 'SUBMITTED'):
        return 'BEFORE_SUBMISSION'
    if invalid and snapshot['closure']['state'] == 'EXITED':
        return 'UNUSABLE_CANDIDATE'
    return 'AUTHOR_TASK_STOPPED'


def stop(conversation, child, reason, invalid=None):
    app = conversation.cockpit
    home = app.home
    job = home.prior_job(child['turn'], 'personal')
    p.require(job and job['id'] == child['parent'] and job['state'] == 'AUTHOR_IN_PROGRESS',
              'domain_author_parent_changed')
    case = job['authorship']
    domain_input(home, job, case)
    p.require(child['request'] == obligation(case), 'domain_author_wrong_obligation')
    snapshot = journal(app.project, child)
    kind = stop_kind(child, snapshot, invalid)
    record = dict(request=child['request'], consent=child['consent'], operation=child.get('operation'),
                  review=child.get('review'), task=child.get('task'), receipt=child.get('receipt_sha256'),
                  reason=reason, kind=kind, before=child['state'], journal=snapshot)
    if invalid:
        record.update(roles=invalid.roles,orchestrator=invalid.route,native_work=invalid.work,
                      submission=invalid.submission,package_sha256=package.sha(invalid.submission['package_json'].encode()))
    record['record_id'] = p.digest(record)
    original = p.raw(job)
    case.setdefault('stops', []).append(record)
    case.pop('next_work', None)
    if kind in ('UNRESOLVED_SUBMISSION', 'CHECK_ORIGINAL_CLOSURE'):
        job.update(state='AUTHOR_CHECK_REQUIRED', reason=reason)
    else:
        job.update(state='AUTHOR_CONTINUATION_REQUIRED', reason=reason)
        case['next_work'] = obligation(case)['work']
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        p.require(db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()==(original,),
                  'domain_author_parent_changed')
        p.require(db.execute('SELECT body FROM jobs WHERE id=?',(child['id'],)).fetchone()==(p.raw(child),),
                  'domain_author_child_changed')
        ended=dict(child,state='STOPPED_CHECK_ORIGINAL',reason=reason,stop_record=record['record_id'])
        db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(ended),child['id']))
        db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(job),job['id']))


def check_original(conversation, value):
    p.shape(value,'turn')
    app=conversation.cockpit
    home=app.home
    job=home.prior_job(value['turn'],'personal')
    p.require(job and job['state'] in ('AUTHOR_IN_PROGRESS','AUTHOR_CHECK_REQUIRED') and
              conversation.job is None and app.phase in ('idle','closed'),'domain_author_check_not_ready')
    case=job['authorship']
    p.require(case['schema']==DOMAIN_CASE,'domain_author_profile_required')
    domain_input(home,job,case)
    with home.db() as db:
        row=db.execute('SELECT body FROM jobs WHERE id=?',(job['child'],)).fetchone()
    p.require(row is not None, 'domain_author_original_child_missing')
    child=json.loads(row[0])
    p.require(child['parent']==job['id'] and child['id']==job['child']
              and child['request']['owner']==case['owner'] and child['request']['source']==case['source'],
              'domain_author_original_child_binding')
    if job['state']=='AUTHOR_IN_PROGRESS':
        stop(conversation,child,'author_session_interrupted')
        return
    last=case['stops'][-1]
    p.require(child['request']==last['request'] and child['stop_record']==last['record_id'],
              'domain_author_original_stop_binding')
    checked=journal(app.project,child)
    job['checked_attempt']=checked
    # UNKNOWN is still unknown even if another path released its slot.
    # A successor is possible only after verifiable closure and terminal records.
    kind=stop_kind(dict(child,state=last['before']),checked,None)
    if kind not in ('UNRESOLVED_SUBMISSION','CHECK_ORIGINAL_CLOSURE') and checked['active'] is None:
        result=dict(stop=last['record_id'],kind=kind,journal=checked)
        case.setdefault('resolutions',{})[last['record_id']]=dict(result,record_id=p.digest(result))
        job['state']='AUTHOR_CONTINUATION_REQUIRED'
        case['next_work']=obligation(case)['work']
    home.save_job(job)

def start(conversation, value):
    p.shape(value,'turn work')
    app = conversation.cockpit
    home = app.home
    p.require(conversation.job is None and app.phase in ('idle','closed') and conversation.ready(),
              'home_permission_or_account_required')
    job = home.prior_job(value['turn'], 'personal')
    p.require(job and job['state'] in ('AUTHOR_PERMISSION_REQUIRED','AUTHOR_REVISION_REQUIRED','AUTHOR_CONTINUATION_REQUIRED') and
              conversation.job is None and app.phase in ('idle','closed') and app.shift_grant is None,
              'supplier_author_not_pending')
    case = job['authorship']
    domain=case['schema']==DOMAIN_CASE
    check_build(app,domain=domain)
    req = obligation(case)
    p.require(value['work'] == req['work'] and req['installation'] == home.supplier.installation()
              and req['owner'] == home.setting('owner'), 'supplier_author_wrong_case')
    if domain:
        domain_input(home,job,case)
    decision = conversation.owner.public()
    p.require(decision and (decision['remaining'] is None or decision['remaining'] >= (1 if domain else 3))
              and (decision['until'] is None or decision['until'] > time.time()),
              'supplier_author_role_permission_required')
    from config import pilot_genesis as g
    ledger = json.loads(g.read(app.project, g.LEDGER))
    p.require(ledger['active_attempt_id'] is None, 'supplier_author_prior_attempt_unresolved')
    turn = home.turn(value['turn'])
    attached, = turn['files']
    raw = base64.b64decode(attached['content'],validate=True)
    p.require(package.sha(raw) == req['source']['sha256'], 'supplier_author_source_changed')
    goal = turn['text'] if domain else 'Produce source files for the reviewed supply contract using the attached stock and the Work specification.'
    evidence = dict(schema=home_routing.VERSION, text=goal, turn_id=value['turn'], current_attachment_count=1,
                    author_work=req)
    # Preserve the owner's exact informational clarification in the reviewed
    # child envelope. The parent source, author obligation and Work stay distinct.
    context=supplier_author_product.domain_context(goal) if domain else {}
    if context:
        p.require(turn['status']==context['status'],'domain_author_original_binding')
        if 'intent_resolution' in context:
            p.require(job.get('resolution')==dict(turn=job['turn'],choice=context['intent_resolution'],statement=None),
                      'domain_author_clarification_required')
        evidence.update(context)
    body = p.raw(evidence)
    draft = dict(goal=goal, profile='explain', criterion=home_routing.CRITERION+' Source '+package.sha(body),
                 candidate=None, files=[dict(name='author-work.json',content=base64.b64encode(body).decode()),attached])
    child = dict(id=req['work'], turn=job['turn'], actor='domain_author' if domain else 'supplier_author', parent=job['id'], state='PREPARING',
                 decision=decision['id'], consent=dict(owner=req['owner'], work=req['work'], at_ns=time.time_ns()),
                 request=req)
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        previous = db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()
        p.require(previous and previous[0] == p.raw(job),'supplier_author_parent_changed')
        job.update(state='AUTHOR_IN_PROGRESS',child=child['id'])
        job.pop('reason',None)
        job.pop('checked_attempt',None)
        db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(job),job['id']))
        db.execute('INSERT INTO jobs VALUES(?,?)',(child['id'],p.raw(child)))
    conversation.launch(child,draft)


def build_files(files, source_sha):
    p.require(type(files) is dict and set(files)==set(NAMES) and
              all(type(v) is str for v in files.values()), 'supplier_author_file_set')
    raw = {k:v.encode('utf-8') for k,v in files.items()}
    p.require(package.sha(raw['stock.json'])==source_sha, 'supplier_author_source_changed')
    meta=package.json_body(raw.pop('description.json'))
    p.require(type(meta) is dict and set(meta)=={'publisher','version','collection','portions'},
              'supplier_author_description')
    manifest=dict(**meta,format=package.FORMAT,contract=package.CONTRACT,contract_version=package.VERSION,
                  files={k:package.sha(v) for k,v in raw.items()})
    raw['manifest.json']=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    archive=package.archive_bytes(raw)
    return archive,package.inspect_package(archive)


def build_submission(request, submission):
    p.shape(submission,'work files')
    p.require(submission['work']==request['work'],'supplier_author_foreign_return')
    archive,info=build_files(submission['files'],request['source']['sha256'])
    return submission,archive,info


def returned(request, text):
    return build_submission(request, package.json_body(text.encode()))


def typed_return(request, wire, critic_context, work, architect_sha, *, data=None):
    from . import contracts, supplier_author_product
    candidate = critic_context['candidate']
    field = 'supplier_return'
    p.require(field in candidate and field in wire and candidate[field] == wire[field],
              'supplier_author_typed_return_mismatch')
    p.require(contracts.digest(candidate) == critic_context['subject']['candidate_sha256']
              == critic_context['work']['candidate_sha256'] == work['candidate_sha256'] == architect_sha,
              'supplier_author_candidate_binding')
    if request['schema']==DOMAIN_CASE:
        return domain_submission(request,wire[field],data)
    return build_submission(request, supplier_author_product.submission(wire[field]))


def domain_submission(request, value, data):
    p.shape(value,'work source_sha256 package_json')
    p.require(value['work']==request['work'],'domain_author_foreign_return')
    p.require(type(data) is bytes and type(value['package_json']) is str
              and len(data)==request['source']['size_bytes']
              and package.sha(data)==value['source_sha256']==request['source']['sha256'],
              'domain_author_source_changed')
    raw=value['package_json'].encode('utf-8')
    try:
        info=domain_package.inspect(raw,data)
        p.require(info['runtime']==domain_package.RELATION,'domain_author_package_scope')
        q=info['descriptor']['query']
        p.require((q['minimum'],q['maximum'],q['default'])==(1,1,1),'domain_author_one_unit_contract')
    except ValueError as error:
        raise CandidateDeclarationRefusal(str(error)) from error
    return value,raw,info


def domain_input(home,job,case):
    turn=home.turn(job['turn'])
    p.require(turn['owner']==case['owner']==home.setting('owner') and
              case['installation']==home.supplier.installation() and case['turn']==job['turn']
              and case['parent_task']==job['task'] and case['parent_receipt']==job['receipt_sha256'],
              'domain_author_original_binding')
    attached,=turn['files']
    data=base64.b64decode(attached['content'],validate=True)
    p.require(attached['name']==case['source']['name'] and len(data)==case['source']['size_bytes']
              and package.sha(data)==case['source']['sha256'],'domain_author_source_changed')
    return data


def consume(home,child,live,draft):
    from .pilot_terminal_view import trace_material
    job=home.prior_job(child['turn'],'personal')
    case=job['authorship']
    req=obligation(case)
    domain=req['schema']==DOMAIN_CASE
    data=domain_input(home,job,case) if domain else None
    original_parent=p.raw(job)
    original_child=p.raw(child)
    p.require(job['id']==child['parent'] and job['state']=='AUTHOR_IN_PROGRESS' and
              req==child['request'] and req['work']==child['id']==child['consent']['work'],
              'supplier_author_wrong_case')
    route=home_routing.consumed_choice(live,child['task'],draft,child['turn'])
    p.require(route['choice']=='personal' and live.outcome['root_decision']=='ACCEPT'
              and live.outcome['work'], 'supplier_author_work_unconfirmed')
    roles={}
    products={}
    for key,row in live.role_traces.items():
        if row['task_id']!=child['task'] or row['role'] not in ('architect','critic'):
            continue
        role=row['role']
        if (row['reservation_id'],row['product_sha256'])!=tuple(live.outcome['accepted_roles'][role][k]
                                                                for k in ('reservation_id','product_sha256')):
            continue
        body,literal,event=trace_material(row,live.reader)
        ctx=json.loads(body['input'][0]['content'][0]['text'])
        evidence=next((s for s in ctx['sources'] if s['sha256']==package.sha(base64.b64decode(draft['files'][0]['content']))),None)
        p.require(evidence and json.loads(evidence['text'])['author_work']==req and (event or key in live.consumer_events)
                  and role not in roles,'supplier_author_provenance')
        wire=json.loads(literal)
        if role=='architect':
            p.require(wire['statement']==child['statement'],'supplier_author_statement_changed')
        else:
            p.require(wire['verdict']=='ACCEPT' and ctx['work'],'supplier_author_work_unconfirmed')
        roles[role]=dict(reservation=row['reservation_id'],product=row['product_sha256'],response=row['public_output_ref'])
        products[role] = (wire, ctx)
    p.require(set(roles)=={'architect','critic'},'supplier_author_missing_role')
    if req['schema'] in supplier_author_product.TYPED_PROFILES:
        try:
            submission,archive,info=typed_return(req, products['architect'][0], products['critic'][1],
                                                 live.outcome['work'], roles['architect']['product'],data=data)
        except CandidateDeclarationRefusal as error:
            raise UnusableCandidate(error,roles,route,live.outcome['work'],products['architect'][0]['supplier_return']) from error
    else:
        p.require(req['schema'] == PROFILE, 'supplier_author_unknown_case')
        submission,archive,info=returned(req,child['statement'])
    try:
        exam=home.domains.examine_relation(archive,data) if domain else package.exam_package(archive)
    except ValueError as error:
        exam=dict(passed=False, reason=str(error), counterexample=getattr(error,'counterexample',None))
    record=dict(request=req,consent=child['consent'],task=child['task'],operation=child['operation'],review=child['review'],
                receipt=child['receipt_sha256'],root=live.outcome['root_decision'],native_work=live.outcome['work'],
                roles=roles,orchestrator=route,submission=submission,implementation=info,exam=exam)
    if domain:
        record['package_sha256']=package.sha(archive)
        record['package_id']=home.domains.key(archive,data) if exam['passed'] else None
    record['return_id']=p.digest(record)
    case['attempts'].append(record)
    job['state']='AUTHOR_CANDIDATE' if exam['passed'] else 'AUTHOR_REVISION_REQUIRED'
    job.pop('reason',None)
    if not exam['passed']:case['next_work']=obligation(case)['work']
    else:case.pop('next_work',None)
    child['state']='AUTHOR_RETURN_CONSUMED'
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        if domain:
            for ident,wanted in ((job['id'],original_parent),(child['id'],original_child)):
                current=db.execute('SELECT body FROM jobs WHERE id=?',(ident,)).fetchone()
                p.require(current==(wanted,),'domain_author_parent_or_child_changed')
            if exam['passed']:
                staged=home.domains.stage(db,archive,data,exam)
                p.require(staged==dict(id=record['package_id'],implementation=info),'domain_author_staging_binding')
        db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(child),child['id']))
        db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(job),job['id']))


def install_candidate(app,value):
    p.shape(value,'turn digest')
    home=app.home
    job=home.prior_job(value['turn'],'personal')
    p.require(job and job['state']=='AUTHOR_CANDIDATE','supplier_author_candidate_required')
    case=job['authorship']
    record=case['attempts'][-1]
    domain=case['schema']==DOMAIN_CASE
    check_build(app,domain=domain)
    p.require(case['owner']==home.setting('owner') and case['installation']==home.supplier.installation() and
              record['return_id']==p.digest({k:v for k,v in record.items() if k!='return_id'}) and
              record['request']==obligation(dict(case,attempts=case['attempts'][:-1])),
              'supplier_author_candidate_changed')
    if domain:
        data=domain_input(home,job,case)
        _,raw,info=domain_submission(record['request'],record['submission'],data)
        p.require(record['package_sha256']==package.sha(raw)==value['digest']
                  and home.domains.key(raw,data)==record['package_id']
                  and info==record['implementation']
                  and home.domains.examine_relation(raw,data)==record['exam'],'domain_author_candidate_changed')
        with home.domains.commands:
            with home.db() as db:
                stored=home.domains.package(db,record['package_id'],admitted=False)
                p.require(stored[:4]==(raw,data,info,record['exam']),'domain_author_staging_binding')
            receipt=home.domains.admit(record['package_id'])
        decision=receipt['root_review']['result']
        case['admission']=dict(id=receipt['id'],decision_id=decision['decision_id'],owning_root=decision['target_root_id'],
                               installation=receipt['installation'],implementation=receipt['implementation'],
                               exam_sha256=receipt['exam_sha256'],receipt_sha256=p.digest(receipt))
        job['state']='AUTHOR_ADMITTED'
        home.save_job(job)
        return
    archive,info=build_files(record['submission']['files'],case['source']['sha256'])
    p.require(record['submission']['work']==record['request']['work'] and
              info==record['implementation'] and value['digest']==info['archive_sha256'] and
              package.exam_package(archive)==record['exam'],'supplier_author_candidate_changed')
    peer=home.supplier
    with peer.lock:
        store.preview(home,base64.b64encode(archive).decode())
        store.examine(home,value['digest'])
        receipt=store.admit(peer,value['digest'])
    case['admission']={k:receipt[k] for k in ('decision_id','owning_root','home_owner','installation','implementation')}
    job['state']='AUTHOR_ADMITTED'
    home.save_job(job)
