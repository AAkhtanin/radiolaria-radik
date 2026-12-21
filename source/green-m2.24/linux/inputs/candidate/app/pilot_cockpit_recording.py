"""Read owned recordings as historical data, with finite typed joins."""
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile

from .pilot_cockpit_view import Record, Workspace
from .pilot_terminal_view import SCHEMA, canonical, digest, inert, require, trace_material

STUDIO_RECORDING = 'babcfd134370aa4e70cb08bd0e9f46931b319b428f5215f0b3cb80ff6bac0c0a'
OWNER_RECORDING = '98c62631510cda273fe21f1fc61a280ea5d7fb679da3981a37c09d438b3cb2a6'


class Recording:
    def __init__(self, path):
        path = path.absolute()
        require(path.resolve(strict=True) == path, 'cockpit_recording_origin')
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as source:
            before = os.fstat(source.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                    and before.st_nlink == 1 and before.st_size <= 16*1024*1024, 'cockpit_recording_owned_file')
            raw = source.read(16*1024*1024+1)
            after = os.fstat(source.fileno())
        def stamp(s):
            return s.st_dev, s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size
        require(stamp(before) == stamp(after) == stamp(path.lstat()) and len(raw) == before.st_size
                and digest(raw) in (OWNER_RECORDING, STUDIO_RECORDING), 'cockpit_recording_digest')
        self.archive = tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz')
        members = self.archive.getmembers()
        require(len(members) == len({m.name for m in members})
                and all(m.isfile() for m in members), 'cockpit_recording_regular_members')
        self.files = json.loads(self.archive.extractfile('MANIFEST.json').read())['files']
        require({m.name for m in members} == {'MANIFEST.json','CAPTURE.json'} |
                {'files/'+name for name in self.files}, 'cockpit_recording_manifest_closure')
        self.verified = {}
        self.studio = digest(raw)==STUDIO_RECORDING
        self.sessions = ()
        if self.studio:
            capture = json.load(self.archive.extractfile('CAPTURE.json'))
            require(capture['schema']=='radik.cockpit.studio_recording.v01'
                    and len(capture['sessions'])==3, 'cockpit_studio_recording_profile')
            self.sessions = capture['sessions']

    def raw(self, name):
        if name not in self.verified:
            row = self.files[name]
            raw = self.archive.extractfile('files/'+name).read()
            require(len(raw) == row['size_bytes'] and digest(raw) == row['sha256'], 'cockpit_recorded_body_hash')
            self.verified[name] = raw
        return self.verified[name]

    def body(self, ref):
        require(self.files.get(ref['path']) == {k:ref[k] for k in ('sha256','size_bytes')},
                'cockpit_recorded_reference')
        return json.loads(self.raw(ref['path']))

    def witness(self, ref):
        wrapper = self.body(ref)
        require(set(wrapper) == {'body','type','classification'} and wrapper['type']=='builtins.dict'
                and wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY', 'cockpit_recorded_witness')
        return wrapper['body']

    def find(self, stem, prefix):
        names = [name for name in self.files if name.startswith(prefix)
                 and re.fullmatch(re.escape(stem)+r'_[0-9a-f]{64}\.json', name.rsplit('/',1)[-1])]
        require(len(names)==1, 'cockpit_recorded_unique_witness')
        name = names[0]
        require(self.files[name]['sha256'] == name.rsplit('_',1)[-1][:-5], 'cockpit_recorded_witness_name')
        return dict(path=name, **self.files[name])


def show_json(body):
    return json.dumps(body, indent=2, ensure_ascii=False, sort_keys=True)


def utc(seconds):
    return datetime.fromtimestamp(seconds,timezone.utc).isoformat(timespec='seconds')


def root_lines(title, root, event=None):
    result, source = root['result'], root['input']
    packet, bundle = source['root_review_packet'], source['post_vv_bundle']
    return '\n'.join([
        title + (f' · child #{event}' if event is not None else ''),
        result['decision'] + ' — ' + result['reason_code'],
        'Selected candidate recorded.' if result['selected_candidate_id'] else 'No candidate selected.',
        'Required validators: ' + (', '.join(packet['required_validator_ids']) or 'none declared'),
        f"Post-validation passed: {bundle['post_vv_passed']} · validated candidates: {len(bundle['validated_candidate_ids'])}"
        f" · rejected: {len(bundle['rejected_candidate_ids'])}",
        f"Missing required evidence: {len(result['missing_evidence_refs'])} · material conflicts: {len(result['conflict_set_ids'])}",
        'Policy ' + source['policy_state']['policy_id'] + ': ' +
        ', '.join(k for k,v in source['policy_state'].items() if v is True),
        'Temporal validity at review: ' + str(source['temporal_state']['temporal_valid']),
        'Exact decision and witness reference available with x.'])


def claims(business):
    if business['profile']=='compare':
        return [claim for branch in business['sources'] for claim in branch['selected']]
    fields = ('obligations','conditions','exceptions','unknowns') if business['profile']=='explain' else (
        'supporting_evidence','contradicting_evidence','qualifications')
    return [claim for field in fields for claim in business[field]]


def workspace(recording, selected=None):
    data = recording
    receipt_paths = [name for name in data.files if re.fullmatch(r'review/pilot_sessions/[0-9a-f]{32}/receipt\.json',name)]
    if selected is None:
        require(len(receipt_paths)==1, 'cockpit_recorded_receipt')
        path = receipt_paths[0]
    else:
        path = selected['receipt']['path']
        require(path in receipt_paths and data.files[path] ==
                {k:selected['receipt'][k] for k in ('sha256','size_bytes')}, 'cockpit_studio_receipt')
    receipt = data.body(dict(path=path,**data.files[path]))
    operation = receipt['owner_operation_id']
    op = data.body(receipt['operation_ref'])
    events = receipt['events']
    require(operation==op['owner_operation_id'], 'cockpit_recorded_operation')
    child = path.rsplit('/',1)[0]+'/child_evidence/'
    submission = data.witness(data.find('preview_submission',child))
    if selected is not None:
        closed = data.body(receipt['normal_close_ref'])
        require(closed['operation_ref']==receipt['operation_ref'] and
                closed['disposition']==receipt['normal_disposition'] and
                submission['task_id']==selected['task_id'] and
                submission['owner_operation_id']==operation, 'cockpit_studio_closure_join')
        if 'failure' in selected:
            return failed_workspace(data,selected,receipt,submission)
    final = data.witness(events[-1]['readback_ref'])
    require(final['operation_id']==operation, 'cockpit_recorded_final_operation')
    returned = data.witness(data.find('preview_session_return',child))
    exported = data.witness(returned['results'][-1])
    result, task = exported['accepted_result'], exported['task_id']
    require(exported['submission']==submission and submission['owner_operation_id']==operation
            and submission['task_id']==result['task_id']==task
            and digest(result['task'])==submission['spec_sha256'], 'cockpit_recorded_task_join')
    stored_path = 'workspace/owner_documents/output/'+task.split(':')[1]+'-'+digest(result)+'.json'
    require(json.loads(data.raw(stored_path))==result, 'cockpit_recorded_result_join')
    ev_prefix = 'workspace/owner_documents/review/task_evidence/'
    result_ref = selected['accepted_witness'] if selected else data.find('accepted_dynamic_result',ev_prefix)
    require(data.witness(result_ref)==result, 'cockpit_recorded_accepted_witness_join')
    witnesses = {}
    for ref in result['evidence_refs']:
        parts = ref['path'].split('/'+ev_prefix)
        require(len(parts)==2 and ref['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY',
                'cockpit_recorded_scoped_reference')
        name = ev_prefix+parts[1]
        bound = dict(path=name, sha256=ref['sha256'], size_bytes=ref['bytes'])
        require(data.files[name]=={k:bound[k] for k in ('sha256','size_bytes')}, 'cockpit_recorded_join')
        witnesses[name.rsplit('/',1)[-1].rsplit('_',1)[0]] = bound
    def evidence(stem):
        ref = witnesses[stem]
        return ref, data.witness(ref)

    business = result['business']
    view = Workspace('Recorded', goal=result['goal'],
        status='Task accepted  /  Session '+str(receipt['normal_disposition']))
    timing = receipt['interactive_measurement']['commands']
    submit = next(row for row in timing if row['action']=='submit')
    seconds = round(submit['command']['wall_ns']/1e9)
    view.duration = f'Submit to finish {seconds//60}m{seconds%60:02d}s'
    view.budget = f"Session role attempts {final['budget_after']['counted']-op['counted']}/{op['max_model_attempts']}"
    view.outcome = dict(statement=business['statement'],uncertainty=business['uncertainty'],
        criterion=result['criterion'],sources=[Path(x['path']).name for x in submission['sources']])
    view.add(Record('Outcome', business['statement']+'\n\nUnknown\n'+business['uncertainty']+
        '\n\nSources: '+', '.join(Path(source['path']).name for source in submission['sources'])+
        '\n\nCriterion: '+result['criterion'], lambda: show_json(business)))
    for source in submission['sources']:
        name = Path(source['path']).name
        sid = source['source_ref']
        def source_text(source=source, sid=sid):
            name = 'workspace/owner_documents/input/'+sid.rsplit(':',1)[1]+'.txt'
            raw = data.raw(name)
            require(digest(raw)==source['sha256'], 'cockpit_recorded_source_binding')
            return raw
        def source_summary(sid=sid, read=source_text):
            raw = read()
            selected = [c for c in claims(business) if c['source_ref']==sid]
            require(all(raw[c['start']:c['end']]==c['quote'].encode('utf-8')
                        for c in selected), 'cockpit_recorded_source_span')
            return ('Verified quote spans (UTF-8 byte offsets)\n'+'\n'.join(
                f"[{c['start']}:{c['end']}] "+c['quote'] for c in selected)
                if selected else 'Verified quote span: not observed')
        view.add(Record('Evidence · '+name, source_summary, lambda read=source_text: read().decode('utf-8'),
            group='Evidence & boundaries'))
    def seq(stage):
        return next((e['sequence'] for e in events if e.get('stage')==stage),None)
    def intake():
        _, body = evidence('dynamic_intake_root')
        return root_lines('Task intake',body,seq('DYNAMIC_INTAKE_ROOT_ACCEPTED'))
    view.add(Record('Local Root · intake', intake, lambda:show_json(dict(zip(('witness','decision'),evidence('dynamic_intake_root'),strict=True)))))
    for event in events:
        stage = event.get('stage')
        if stage == 'DYNAMIC_ROLE_CONSUMED' and event.get('task_id')==task:
            role = event['role']
            descriptors = [json.loads(e['text']) for e in events if e.get('message_type')=='DETAILS'
                           and e.get('role')==role and e.get('task_id')==task and e.get('text','').startswith('{')]
            if selected:
                suffix = '/result_'+event['reservation_id'].split(':')[1]+'.json'
                carrier, = (ref for ref in selected['roles'] if ref['path'].endswith(suffix))
                transport = data.body(carrier)
                observation = transport['proposal_observation']
                consumer = {key:event[key] for key in
                    ('stage','role','task_id','reservation_id','product_sha256')}
                descriptor = dict(schema=SCHEMA,task_id=task,role=role,
                    reservation_id=event['reservation_id'],product_sha256=event['product_sha256'],
                    context_sha256=transport['context_sha256'],observation_sha256=digest(observation),
                    transport_ref=carrier,public_output_ref=transport['public_output_ref'],consumer=consumer)
            else:
                descriptor = next(d for d in descriptors if d['schema']==SCHEMA and
                    all(d[k]==event[k] for k in ('reservation_id','product_sha256','role','task_id')))
            view.add(role_record(role,descriptor,data.body,event['sequence']))
        if stage == 'PRE_ARCHITECT_BSEP':
            def route():
                _, family = evidence('dynamic_source_family')
                avf = family['producer_evidence']['avf']
                options = []
                for item in avf['decision_reports']:
                    score = item['score_explanation']
                    mask = item['hard_mask']
                    disposition = ('excluded: '+', '.join(mask['hard_mask_reasons']) if mask['hard_mask_applied']
                        else 'eligible, rank '+str(score['rank']))
                    options.append(f"{item['candidate_id']}: {disposition} · base {score['base_viability_score']:g}, final {score['final_avf_score']:g}")
                bsep = family['bsep_binding']
                return root_lines('Route review',family['route_review'],seq('PRE_ARCHITECT_BSEP'))+'\n\n'+(
                    f"AVF route options evaluated: {avf['candidates_evaluated_count']}\n"+'\n'.join(options)+
                    '\n\nBSEP: '+bsep['source_role']+' → '+bsep['target_role']+' · '+bsep['binding_state']+
                    '\nValidation accepted: '+str(family['producer_evidence']['relational_bsep_validation']['accepted'])+
                    '\nPermission created: '+str(bsep['permission_created']))
            view.add(Record('AVF · Route and BSEP',route,lambda:show_json(dict(zip(('witness','family'),evidence('dynamic_source_family'),strict=True)))))
        if stage == 'DYNAMIC_NATIVE_WORK_RETURN':
            view.add(Record('Native Work',lambda:(
                f"Started at child #{seq('DYNAMIC_NATIVE_WORK_START')} and returned at #{seq('DYNAMIC_NATIVE_WORK_RETURN')}.\n"+
                'Observed operations: '+', '.join(x['work_id']+' · '+x['status']
                    for x in evidence('dynamic_native_work')[1]['results'])+
                '\nWork provider calls: '+str(result['work']['provider_calls'])+
                ' · effects: '+str(result['work']['effects'])),
                lambda:show_json(evidence('dynamic_native_work')[1]['artifact']['time_envelope'])))
    view.add(Record('Local Root · result',lambda:root_lines('Final answer decision', result['root'],
                    seq('DYNAMIC_RESULT_ACCEPTED')),lambda:show_json(dict(decision=result['root'],witness=result_ref))))
    def memory():
        event = next(e for e in events if e.get('message_type')=='MEMORY' and e.get('task_id')==task
            and e['text'].startswith('Recorded memory events from the current controller:\n'))
        rows = json.JSONDecoder().raw_decode(event['text'].split('\n',1)[1])[0]
        write = next(x for x in rows if x['operation']=='WRITEBACK')
        require(write['actual_result_id']==result['result_id']
            and write['original_root_decision_id']==result['root']['result']['decision_id'], 'cockpit_memory_result_join')
        return event, rows, write
    def memory_summary():
        event, rows, write = memory()
        return (f"Writeback confirmed at child #{seq('DYNAMIC_MEMORY_WRITEBACK')}; details from #{event['sequence']}.\n"+
            '\n'.join(f"Search {i}: {len(x['candidate_ids'])} candidates" for i,x in enumerate(
                (x for x in rows if x['operation']=='SEARCH'),1))+
            '\n\nThe writeback is joined to the accepted Root decision. '+
            '\nCreates permission: '+str(write['creates_permission'])+'\nRecord: '+write['record_id'][:29]+'…')
    def studio_memory():
        references = selected['memory']
        record,payload = (data.body(references[k]) for k in ('record','payload'))
        pointer, = record['content']['record']['artifact_pointers']
        require(pointer['content_sha256']==references['payload']['sha256'] and
                pointer['byte_length']==references['payload']['size_bytes'] and
                payload['task_id']==task and payload['outcome']==result and
                seq('DYNAMIC_MEMORY_WRITEBACK') is not None,'cockpit_studio_memory_join')
        return record
    if selected:
        def local_memory():
            record=studio_memory()
            return (f"Local writeback recorded at child #{seq('DYNAMIC_MEMORY_WRITEBACK')}. "
                "The saved payload is bound to this task and accepted result.\n"+
                'Record '+record['record_id'][:29]+'… (x for identity)\n'+
                'Prior memory consumption: not observed.\nExternal DRS · not configured')
        view.add(Record('Memory',local_memory,lambda:show_json(studio_memory()),group='Evidence & boundaries'))
    else:
        view.add(Record('Memory',memory_summary,lambda:show_json(memory()[1]),group='Evidence & boundaries'))
    def timing_text():
        _, work = evidence('dynamic_native_work'); _, family = evidence('dynamic_source_family')
        envelope = work['artifact']['time_envelope']
        return ('Native Work proposal · '+work['artifact']['artifact_type']+
            '\nPT creation: '+envelope['pt_created_at']+'\nKT knowledge as-of: '+envelope['kt_asof']+
            '\nET domain event: '+(envelope['et_observed_at'] or 'unknown')+'\nCT task anchor: '+envelope['ct_session_anchor']+
            '\nTTL freshness lifetime: '+str(envelope['ttl_seconds'])+' s'+
            '\nWork validity: '+envelope['valid_from']+' → '+envelope['valid_to']+
            '\nAccepted result validity: '+utc(result['accepted_at'])+' → '+utc(result['valid_to'])+
            ('\nThis window belongs to the accepted result. Booking availability is not established.'
             if selected else '\nThis window belongs to the accepted result. Fare validity: not established here.')+
            '\nQuery required axes: '+', '.join(family['scope']['temporal_query']['required_time_axes'])+
            '\nAt next use, check current sources, policy, time and local Root eligibility again.'+
            (f"\nObserved order: intake #{seq('DYNAMIC_INTAKE_ROOT_ACCEPTED')}, "
             f"Work returned #{seq('DYNAMIC_NATIVE_WORK_RETURN')}, result accepted #{seq('DYNAMIC_RESULT_ACCEPTED')}. "
             "Prior reuse was not observed." if selected else
             '\nEarlier expiry and changed source both preceded submission. Their separate effects were not measured.'))
    view.add(Record('Time in the Loop',timing_text,lambda:show_json(evidence('dynamic_source_family')[1]['scope']['temporal_query']),group='Evidence & boundaries'))
    def effects():
        scope = data.body(submission['input_scope_ref'])
        root = result['root']['result']
        return (f"Informational scope: E allowed {scope['E_allowed']}, SAVE allowed {scope['SAVE_allowed']}.\n"+
            f"Effect requested: {root['effect_requested']}. Permission created: {root['permission_created']}.\n"+
            f"Session counters: E {returned['E_calls']}; SAVE {returned['SAVE_calls']}. Native Work effects: {result['work']['effects']}.\n"+
            'Firewall execution verdict: not observed for this task.\n'+
            'Sources: submission scope, final Root, session return, and native Work result.')
    view.add(Record('Effect Firewall',effects,lambda:show_json(dict(scope=submission['input_scope_ref'],
                    decision=result['root']['result'],session_return=returned)),group='Evidence & boundaries'))
    view.open(0)
    return view


def failed_workspace(data,selected,receipt,submission):
    failure = data.body(selected['failure'])
    context = json.loads(failure['request_body']['input'][0]['content'][0]['text'])
    require(failure['role']==context['role']=='orchestrator' and
            context['task_id']==submission['task_id'] and
            digest(failure['request_body']['input'][0]['content'][0]['text'].encode())==failure['context_sha256'] and
            failure['http_response']['status']==503 and failure['outcome']=='FAILED' and
            failure['error_code']==receipt['first_failure']['code']=='plan_http_status_503' and
            not receipt['automatic_retry'] and not any(e.get('milestone')=='preview_task_result'
                for e in receipt['events']), 'cockpit_studio_503_custody')
    view = Workspace('Recorded',goal=context.get('goal') or context['task']['goal'],
        status='Task failed  /  Session '+receipt['normal_disposition'])
    view.add(Record('Outcome','Orchestrator · provider unavailable on this attempt (HTTP 503).\n\n'
        'No answer was returned for this task. No automatic retry.\n\n'
        'Session '+receipt['status']+'. Reopening this recording is read-only.'))
    view.add(Record('Orchestrator','The provider returned HTTP 503 before a role output was available.',
        lambda:show_json(dict(request=failure['request_body'],response=failure['http_response']))))
    view.add(Record('Evidence','The recorded transport attempt matches the submitted task and the session failure.',
        lambda:show_json(dict(transport=selected['failure'],receipt=selected['receipt'])),group='Evidence & boundaries'))
    view.add(Record('Memory','Local memory result: not observed for this task.\nExternal DRS · not configured',
        group='Evidence & boundaries'))
    view.open(0)
    return view


def role_record(role, descriptor, reader, observed):
    held = {}
    def material():
        if not held:
            held['value'] = trace_material(descriptor, reader)
        return held['value']
    def use(consumer):
        return ('app.dynamic_roles.DynamicRoleRun.consume · child #'+str(observed)
                if consumer is not None and observed is not None else 'not observed')
    def summary():
        body, public, consumer = material()
        from .openai_plan_transport import station_evidence_context
        encoded_context = body['input'][0]['content'][0]['text']
        context = json.loads(encoded_context)
        if station_evidence_context(encoded_context):
            # Raw public text can be a note, a mixed proposal or an abstention.
            value, readable = {}, public
        else:
            value = json.loads(public)
            readable = ('Verdict: '+str(value['verdict']) if 'verdict' in value
                else value.get('statement') or 'Proposed route: '+str(value.get('route','not recorded')))
            if context.get('topic')=='green.customer.cart_selection.v01' and role=='critic':
                readable += '\nModel-reported checks: '+', '.join(k+'='+str(v) for k,v in value['checks'].items())
            elif 'checks' in value:
                readable += '\nModel-reported checks: '+', '.join(x['name']+'='+str(x['passed']) for x in value['checks'])
        task = context.get('task') or {}
        received = str(context.get('goal') or task.get('goal') or 'Task context')
        if task.get('criterion'):
            received += '\nCriterion: '+task['criterion']
        if context.get('sources'):
            received += f"\nBound sources: {len(context['sources'])}"
        if role=='critic' and type(context.get('work')) is dict:
            received += f"\nWork in the Critic request: {len(context['work'].get('actual_results',[]))} result(s)."
        if 'evidence_requests' in value:
            readable += f"\nRequested evidence spans: {len(value['evidence_requests'])}"
        if value.get('uncertainty'):
            readable += '\nUncertainty: '+value['uncertainty']
        return ('Received input\n'+received+'\n\nPublic output\n'+readable+
                '\n\nUsed by: '+use(consumer)+'\nExact payload available with x.')
    def exact():
        body, public, consumer = material()
        return ('Model input · complete bound request JSON (readable serialization)\n'+show_json(body)+
            '\n\nPublic output · exact public text\n'+public+'\n\nUsed by: '+use(consumer))
    return Record(role.capitalize(),summary,exact)


def open_recording(path, *, plain=False):
    recording=Recording(path)
    views=[workspace(recording,session) for session in recording.sessions] if recording.studio else [workspace(recording)]
    view = views[-1]
    if plain or not sys.stdin.isatty() or not sys.stdout.isatty() or os.environ.get('TERM')=='dumb':
        print(inert(f"{view.mode} · {view.status}\n{view.goal}\n{view.duration} · {view.budget}"))
        for record in view.records:
            print('\n'+inert(record.title)+'\n'+inert(record.read()))
        return 0
    from .pilot_cockpit_terminal import recorded_terminal
    return recorded_terminal(view, alternatives=views if recording.studio else ())
