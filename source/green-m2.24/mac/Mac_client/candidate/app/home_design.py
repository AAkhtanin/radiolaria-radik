"""Home author review of a recorded contract gap. No code or trade operations."""
import base64
from contextlib import closing, contextmanager
import json
import os
import re
import sqlite3
import time
from config import pilot_genesis as g
from . import home_design_spec as spec, home_owner_work as authority, home_routing
from . import home_supplier_authoring as author, home_terms as terms, home_terms_wire as wire
from . import public_documents as p

ACTOR='design_author'
RUNNING='DESIGN_IN_PROGRESS'


def offer(job,c,result,build):
    doc=c['reads']['requires']['reply']['value']['result']['offer']['value']['document']
    plan=spec.plan(result,doc)
    if plan['status'] not in ('ASSESS_DESIGN','IDENTIFY_MISSING_RULE'):
        return plan
    binding=dict(profile=spec.PROFILE,build=build,subject=job['subject'],parent=job['id'],
                 task=job['task'],receipt=job['receipt_sha256'],version=c['version'],case=c['case'],
                 sources=c['sources'],links=result['links'],answers=p.digest(result['answers']),
                 use='recorded terms only while within signed listing lifetimes')
    request=dict(schema=spec.PROFILE,turn=job['turn'],binding=p.digest(binding),specification=plan)
    return dict(status=plan['status'],binding=binding,request=dict(request,work=p.digest(request)))


def history(job,text):
    c=job['contracts']
    versions=c['versions']
    p.require(versions and 1<=len(versions)<=9 and c['version']==p.digest(versions),'design_revision')
    last=None
    for i,row in enumerate(versions):
        p.shape(row,'previous observed_ns result')
        p.require(row['previous']==p.digest(versions[:i]) and type(row['observed_ns']) is int and
                  (i==0 or row['observed_ns']>=versions[i-1]['observed_ns']),'design_previous')
        answers=row['result']['answers']
        if last is None:
            p.require(answers=={},'design_initial_answers')
        else:
            prev=last['answers']
            new=set(answers)-set(prev)
            p.require(len(new)==1 and new<={q['field']['meaning'] for q in last['questions']} and
                      all(answers.get(k)==v for k,v in prev.items()),'design_answer_transition')
        last=terms.compare(job,c,text,answers)
        p.require(p.raw(row['result'])==p.raw(last),'design_derived_evidence')
    ads=wire.select(terms.document(c['search'],c['directory'],'DOMAIN_SEARCH'),text,current=False)
    until=min(a['value']['until'] for a in ads.values())
    return last,until


def accepted(project,job):
    store=json.loads(g.read(project,'workspace/owner_documents/state/dynamic_tasks.json'))
    task=store['tasks'][job['task']]
    pin=p.digest_format(job['receipt_sha256'])
    name=job['task'].removeprefix('radik-task:')+'-'+pin+'.json'
    p.require(re.fullmatch('[a-f0-9]{32}-[a-f0-9]{64}.json',name) and
              any(r['filename']==name and r['sha256']==pin for r in task['results']),'design_task_result')
    raw=g.read(project,'workspace/owner_documents/output/'+name)
    p.require(g.digest(raw)==pin,'design_result_changed')
    result=json.loads(raw)
    p.require(result['task_id']==job['task'] and result['root']['result']['decision']=='ACCEPT',
              'design_original_root')
    return result


def derive(home,job):
    c=job['contracts']
    turn=terms.current(home,job)
    result,until=history(job,turn['text'])
    project=home.domains.project
    original=accepted(project,job)
    provenance=original['semantic_pipeline']['provenance']['orchestrator']
    route=job['source_decision']
    proof=json.loads(g.read(project,authority.name(job['decision'],'review-'+p.digest_format(job['review'])+'.json')))
    p.require(original['goal']==proof['goal']==turn['text'] and proof['turn']==job['turn'] and
              proof['operation']==job['operation'] and proof['decision']['id']==job['decision'] and
              proof['decision']['installation']==job['subject']['installation'] and
              proof['sources']==c['sources'] and sorted(c['sources'])==sorted(r['sha256'] for r in original['sources'])
              and provenance['binding']['observation']['value']['home_source']==route['choice'] and
              (provenance['reservation_id'],provenance['product_sha256'],provenance['observation_sha256'])==
              (route['reservation'],route['product'],route['observation']) and
              c['visitor']==home.domains.card()['signer'] and
              c['directory']==home.setting('directory'),'design_original_review')
    expected=offer(job,c,result,home.domains.owner()['build'])
    p.require(p.raw(expected)==p.raw(job['design_offer']) and 'request' in expected,'design_offer_changed')
    p.require(time.time()<until,'design_signed_terms_expired')
    return expected['request'],until


def draft(req):
    envelope=dict(schema=home_routing.VERSION,text=spec.GOAL,turn_id=req['turn'],
                  current_attachment_count=0,author_work=req)
    body=p.raw(envelope)
    p.require(len(body)<=16384,'design_projection_too_large')
    return dict(goal=spec.GOAL,profile='explain',criterion=home_routing.CRITERION+' Source '+g.digest(body),
                candidate=None,files=[dict(name='design-brief.json',content=base64.b64encode(body).decode())])


def intact(db,job):
    p.require(db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()==(p.raw(job),),
              'design_case_superseded')


def save(db,job):
    db.execute('UPDATE jobs SET body=? WHERE id=?',(p.raw(job),job['id']))


def start(conversation,value):
    p.shape(value,'turn version work purpose')
    app=conversation.cockpit
    home=app.home
    p.require(conversation.job is None and app.phase in ('idle','closed') and conversation.ready(),
              'home_permission_or_account_required')
    job=home.prior_job(value['turn'],'personal')
    p.require(job and job['state']=='TERMS_REVIEWED' and 'child' not in job,'design_already_claimed_or_incomplete')
    p.require(not conversation.job and app.phase in ('idle','closed') and not app.shift_grant,'public_finish_current_work')
    p.require(json.loads(app.approved_build.review_bytes).get('home_design')==spec.PROFILE,'design_build')
    req,until=derive(home,job)
    p.require(value==dict(turn=req['turn'],version=job['contracts']['version'],work=req['work'],
                          purpose=req['specification']['status']),'design_wrong_consent')
    task=draft(req)
    owner=conversation.owner
    p.require(owner.held,'design_owner_permission_required')
    d=owner.held[0]
    with authority.locked(app.project,d['id']), home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        intact(db,job)
        authority.check(app.project,dict(decision=d),reserved=False)
        p.require(d['installation']==job['subject']['installation'] and d['build']==app.approved_build.identity
                  and time.time()<until,'design_scope_or_expiry')
        p.require(json.loads(g.read(app.project,g.LEDGER))['active_attempt_id'] is None,'design_prior_attempt_unresolved')
        consent=dict(value,decision=d['id'],owner=job['subject']['owner'],parent=job['id'],
                     parent_sha256=p.digest(job),until=until,at_ns=time.time_ns())
        child=dict(id=req['work'],actor=ACTOR,turn=req['turn'],parent=job['id'],request=req,
                   decision=d['id'],consent=consent,state='PREPARING')
        job.update(state=RUNNING,child=child['id'],design_consent=consent)
        save(db,job)
        db.execute('INSERT INTO jobs VALUES(?,?)',(child['id'],p.raw(child)))
    conversation.launch(child,task)


def join(job,child):
    p.require(job['state']==RUNNING and job['child']==child['id']==child['request']['work']
              and child['request']['schema']==spec.PROFILE and child['actor']==ACTOR
              and child['turn']==job['turn'] and job['id']==child['parent'],'design_foreign_work')
    consent=job['design_consent']
    before=dict(job,state='TERMS_REVIEWED')
    del before['design_consent'],before['child']
    p.require(p.digest(before)==consent['parent_sha256'] and consent==child['consent']
              and consent['work']==child['id'] and consent['purpose']==child['request']['specification']['status']
              and consent['decision']==child['decision'] and consent['version']==job['contracts']['version']
              and consent['owner']==job['subject']['owner'] and consent['parent']==job['id']
              and consent['turn']==job['turn'],'design_parent_changed')


def guard(home,child,review):
    parent=home.prior_job(child['turn'],'personal')
    join(parent,child)
    expected,until=derive(home,parent)
    p.require(child['request']==expected and until==child['consent']['until'],'design_revision_changed')
    with home.db() as db:
        intact(db,parent)
        intact(db,child)
    series=dict(child,state='SUBMITTED',operation=review['operation'],review=review['review_id'])
    path=home.path
    p.require(path.resolve(strict=True)==path and path.stat().st_uid==os.getuid() and path.stat().st_nlink==1,
              'design_owned_database')
    return dict(parent=parent['id'],parent_sha256=p.digest(parent),work=child['id'],submitted=p.digest(series),
                directory=p.digest(home.setting('directory')),owner=parent['subject']['owner'],
                conversation=parent['subject']['conversation'],until=until,location=path.parents[1].name)


@contextmanager
def dispatch_guard(project,mat):
    """Authenticated by the ordinary single-use Home review. Hold the DB read
    transaction through the send, with the existing owner generation lock."""
    scope=mat.get('design')
    if scope is None:
        yield
        return
    p.require(scope['location'] in ('Green Station data','Online Pizzeria data'),'design_storage')
    path=project.parent/scope['location']/'Personal Green/home.sqlite'
    p.require(path.resolve(strict=True)==path and path.stat().st_uid==os.getuid() and path.stat().st_nlink==1,
              'design_owned_database')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        p.require(db.execute('PRAGMA journal_mode').fetchone()==('delete',),'design_lock_mode')
        db.execute('BEGIN')
        utterance=scope.get('utterance')
        if utterance:
            from . import preference_roles
            p.require(scope['directory']==p.digest(None) and not db.execute(
                "SELECT 1 FROM config WHERE name='directory'").fetchone(),'unexpected_directory')
            for identifier,stamp in [(mat['turn'],utterance['root_text']),(utterance['input'],utterance['text'])]:
                body,=db.execute('SELECT body FROM turns WHERE id=?',(identifier,)).fetchone()
                message=json.loads(body)
                p.require(g.digest(body)==identifier and g.digest(message['text'].encode())==stamp and
                          message['owner']==scope['owner'] and message['conversation']==scope['conversation']
                          and not message['files'],'language_turn_changed')
            submitted=json.loads(db.execute('SELECT body FROM jobs WHERE id=?',(scope['work'],)).fetchone()[0])
            p.require(submitted['actor']=='preference_role' and submitted['request']['schema'] in preference_roles.PROFILES
                      and p.digest(submitted['request'])==utterance['request'] and message['text']==mat['goal']
                      and submitted['request']['specification']==preference_roles.question(mat['goal'],utterance['menu']),
                      'other_interpretation')
        for name in (('owner','conversation') if utterance else ('owner','conversation','directory')):
            raw,=db.execute('SELECT body FROM config WHERE name=?',(name,)).fetchone()
            p.require((g.digest(raw) if name=='directory' else json.loads(raw))==scope[name],'design_configuration_changed')
        for key,digest in [('parent','parent_sha256'),('work','submitted')]:
            row=db.execute('SELECT body FROM jobs WHERE id=?',(scope[key],)).fetchone()
            p.require(row and g.digest(row[0])==scope[digest],'design_dispatch_superseded')
        turn=db.execute('SELECT body FROM turns WHERE id=?',(mat['turn'],)).fetchone()
        p.require(turn and g.digest(turn[0])==mat['turn'],'design_dispatch_turn')
        spec.catalogue()
        p.require(time.time()<scope['until'],'design_signed_terms_expired')
        yield


def checked_product(child,req,wire,ctx,work,product):
    from . import contracts
    candidate=ctx['candidate']
    p.require(req==child['request'] and child['id']==req['work'] and
              work['task_id']==ctx['task_id']==candidate['task_id']==child['task'],'design_other_task')
    p.require(ctx['work']==work and work['provider_calls']==work['effects']==0 and work['actual_results']
              and contracts.digest(work)==ctx['subject']['work_sha256'] and
              contracts.digest(candidate)==ctx['subject']['candidate_sha256']==work['candidate_sha256']==product
              and wire['design_return']==candidate['design_return'],'design_unbound_product')
    return spec.check_reply(req,wire['design_return'])


def consume(home,child,live,reviewed):
    from .pilot_terminal_view import trace_material
    job=home.prior_job(child['turn'],'personal')
    join(job,child)
    req,until=derive(home,job)
    p.require(req==child['request'] and reviewed==draft(req) and child['state']=='CLOSING','design_child_changed')
    closure=author.journal(home.domains.project,child)
    p.require(closure['closure'] and closure['closure']['state']=='EXITED' and not closure['active']
              and live.outcome['root_decision']=='ACCEPT','design_unconfirmed_close')
    result=accepted(home.domains.project,child)
    route=home_routing.consumed_choice(live,child['task'],reviewed,child['turn'])
    p.require(route['choice']=='personal' and result['work']==live.outcome['work'],'design_work_mismatch')
    roles={}
    products={}
    for key,row in live.role_traces.items():
        role=row['role']
        if row['task_id']!=child['task'] or role not in ('architect','critic'):
            continue
        if (row['reservation_id'],row['product_sha256'])!=tuple(live.outcome['accepted_roles'][role][k]
                                                               for k in ('reservation_id','product_sha256')):
            continue
        body,literal,event=trace_material(row,live.reader)
        ctx=json.loads(body['input'][0]['content'][0]['text'])
        source,=ctx['sources']
        p.require(source['text'].encode()==base64.b64decode(reviewed['files'][0]['content']) and
                  ctx['task_id']==child['task'] and (event or key in live.consumer_events)
                  and role not in roles,'design_role_provenance')
        products[role]=(json.loads(literal),ctx)
        roles[role]=dict(reservation=row['reservation_id'],product=row['product_sha256'],response=row['public_output_ref'])
    p.require(set(roles)=={'architect','critic'} and products['critic'][0]['verdict']=='ACCEPT' and
              products['architect'][0]['statement']==child['statement'],'design_role_acceptance')
    for role,selection in dict(roles,orchestrator=route).items():
        prov=result['semantic_pipeline']['provenance'][role]
        p.require(prov['reservation_id']==selection['reservation'] and prov['product_sha256']==selection['product']
                  and any(r['attempt']==selection['reservation'] and r['role']==role and r['outcome']=='COMPLETED'
                          for r in closure['rows']),'design_foreign_reservation')
    wire=products['architect'][0]
    # dynamic_native stores business separately from the durable Work
    # projection. The critic was bound to the entire pre-split object.
    complete=dict(result['work'],business=result['business'])
    use=checked_product(child,req,wire,products['critic'][1],complete,roles['architect']['product'])
    record=dict(work=req['work'],parent=job['id'],task=child['task'],receipt=child['receipt_sha256'],
                operation=child['operation'],review=child['review'],journal=closure,roles=roles,orchestrator=route,
                root=result['root']['result'],native=result['work'],submission=wire['design_return'])
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        intact(db,child)
        intact(db,job)
        p.require(time.time()<until,'design_late_result')
        child.update(state='DESIGN_RETURN_CONSUMED',record=record)
        job.update(state='DESIGN_'+use['disposition'],consumed_design=dict(use,return_id=p.digest(record),
                   source_task=record['task'],work=record['work'],receipt=record['receipt']))
        save(db,child)
        save(db,job)


def stop(home,child,reason):
    """No retry or budget release. Preserve a late return only on its own job."""
    with home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT body FROM jobs WHERE id=?',(child['id'],)).fetchone()
        if not row or row[0]!=p.raw(child):
            return
        child.update(state='DESIGN_STOPPED',reason=reason)
        save(db,child)
        row=db.execute('SELECT body FROM jobs WHERE id=?',(child['parent'],)).fetchone()
        if row:
            parent=json.loads(row[0])
            try:
                join(parent,child)
            except (ValueError,KeyError,TypeError):
                return
            parent.update(state='DESIGN_CHECK_ORIGINAL',reason=reason)
            save(db,parent)


def inspect(conversation,value):
    p.shape(value,'turn work')
    app=conversation.cockpit
    parent=app.home.prior_job(value['turn'],'personal')
    p.require(parent['state'] in (RUNNING,'DESIGN_CHECK_ORIGINAL') and parent['child']==value['work']
              and not conversation.job and app.phase in ('idle','closed'),'design_finish_or_reopen')
    with app.home.db() as db:
        db.execute('BEGIN IMMEDIATE')
        intact(db,parent)
        child=json.loads(db.execute('SELECT body FROM jobs WHERE id=?',(parent['child'],)).fetchone()[0])
        join(dict(parent,state=RUNNING,**{}) if 'reason' not in parent else
             {**{k:v for k,v in parent.items() if k not in ('reason','design_journal')},'state':RUNNING},child)
        snapshot=author.journal(app.project,child)
        parent.update(state='DESIGN_CHECK_ORIGINAL',design_journal=snapshot,
                      reason=parent.get('reason','design_interrupted'))
        save(db,parent)
