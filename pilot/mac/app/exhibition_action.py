"""Native action corridor serving only the local simulation's finite training receiver."""
from contextvars import ContextVar
import json
import time
from hedgehog import action_commit_packet_v02 as packet, work_execution_host_v01 as hosts
from hedgehog.kernel import effect_firewall_v01 as firewall
from . import native_authority as auth, pilot_station_queue as queue, station_shift_grant as grants
from .contracts import digest, require
from .native_document import CurrentDocumentSource
from .exhibition_service import read_state,store,event,reconcile

CURRENT=ContextVar('station_training_job',default=None)
OP='radik.station.training_action.v01'
SHAPE=(('case_ref','REFERENCE'),('intent','TEXT'),('result_ref','REFERENCE'),('window_hash','TEXT'))


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS training_attempts (id TEXT PRIMARY KEY, intent TEXT, state TEXT, receipt TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS training_receiver (id TEXT PRIMARY KEY, intent TEXT, delivered REAL, body TEXT)')


def authorized(job):
    grant,_=grants.current(job['db'],job['project'],job['binding'],identity=job['case'],task=job['task'])
    require(job['intent'] in (grant['effects'] or []) and grant['version'] in grants.EXHIBITION_VERSIONS,
            'training_effect_consent_absent')
    state=read_state(job['db'])
    require(state['shift']==grant['shift'] and state['previous'] is not None,'training_receiver_shift')
    case=queue.get(job['db'], job['case'])
    require(case['details']['observation_sha256']==job['window'] and case['raw'] and digest(case['raw'])==job['window'],
            'training_receiver_frozen_source')
    require(job['check']()==job['result'],'training_receiver_result_changed')
    if job['intent']=='pause_transfer':
        def qualifies(row):
            v={x['channel']:x for x in row['observations']}
            current=lambda k:v[k]['quality']=='current' and v[k]['sequence']==row['tick']
            return current('driveState') and v['driveState']['value']==1 and (
                (current('siteAlarm') and v['siteAlarm']['value']==1) or
                (all(current(k) for k in ('bearingTemp','power','vibA')) and v['bearingTemp']['value']>41
                 and v['power']['value']>3.1 and v['vibA']['value']>2.6))
        require(qualifies(json.loads(case['raw'])['rows'][-1]) and qualifies(state['previous'])
                and state['controller']=='RUNNING','training_pause_preconditions')
    return grant,state


def inputs(definition,values):
    errors=firewall.validate_capability_values_v01(definition.input_fields,values)
    if not errors:
        try:
            job=CURRENT.get()
            require(job is not None and auth.values(values)==job['inputs'],'training_input_binding')
            authorized(job)
        except (ValueError,KeyError,TypeError) as error:
            errors=(str(error),)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=values,
        invocation_id=None,valid=not errors,reason_codes=errors)


def execute(invocation):
    job=CURRENT.get()
    require(job is not None and job['packet']==invocation.packet_id and invocation.owning_root_id==job['root']
            and auth.values(invocation.inputs)==job['inputs'],'training_executor_binding')
    grant,state=authorized(job)
    db=job['db']
    require(db.in_transaction and time.time()<min(job['expires'],grant['expires']),'training_executor_expired')
    body=dict(identity=job['id'],intent=job['intent'],case=job['case'],source=job['window'],result=job['result'],
              packet=job['packet'],decision=job['decision'],grant_digest=job['binding']['sha256'],
              before=state['controller'],precondition_window=state['tick'])
    if job['intent']=='pause_transfer':
        state['controller']='WAITING_OPERATOR'
        state['pause_receipt']=job['id']
        state['pause_case']=job['case']
        store(db,state)
    if job['intent']=='obtain_measurement':
        from .exhibition_followup import enroll
        enroll(db,job,state,body)
    hide_ack=job['intent']=='inspection_ticket' and state.pop('lose_ticket_ack',False)
    if hide_ack:
        store(db,state)
    body.update(after=state['controller'],equipment_actions=0,visible_from_window=state['tick']+int(hide_ack))
    job['lost_ack']=hide_ack
    db.execute('INSERT INTO training_receiver VALUES(?,?,?,?)',(job['id'],job['intent'],time.time(),json.dumps(body,sort_keys=True)))
    received=json.loads(db.execute('SELECT body FROM training_receiver WHERE id=?',(job['id'],)).fetchone()[0])
    require(received==body and read_state(db)['controller']==body['after'],'training_receiver_readback')
    job['readback']=body
    return auth.records(dict(sha256=('TEXT',digest(received))))


def outputs(definition,invocation,value):
    errors=firewall.validate_capability_values_v01(definition.output_fields,value)
    job=CURRENT.get()
    if not errors and (job is None or not job.get('readback') or auth.values(value)['sha256']!=digest(job['readback'])):
        errors=('training_receiver_readback_missing',)
    return firewall.build_capability_validation_evidence_v01(definition=definition,values=value,
        invocation_id=invocation.invocation_id,valid=not errors,reason_codes=errors)


def admit(root):
    callbacks=(inputs,outputs,execute)
    code=tuple(hosts.observe_local_capability_code_v01(f) for f in callbacks)
    semantics=firewall.build_capability_business_semantics_v01(operation_key=OP,selected_action_class='mock_action:station_training',
        logical_effect_class='STATION_TRAINING',logical_effect_namespace=OP,business_object_class='DOMAIN_OBJECT',
        business_object_namespace='radik.station',input_bindings=tuple(firewall.build_capability_business_input_binding_v01(
            input_name=k,source_kind='RECORD',source_name=k,value_type=t) for k,t in SHAPE))
    definition=firewall.build_capability_definition_v01(operation_id=OP,version='v01',effect_kind='MOCK_CONSEQUENTIAL',
        business_semantics=semantics,input_fields=tuple(firewall.build_capability_field_v01(name=k,value_type=t,required=True,
            consequential=True) for k,t in SHAPE),output_fields=(firewall.build_capability_field_v01(name='sha256',
            value_type='TEXT',required=True,consequential=False),),resource_refs=('radik:local_station',),
        input_validator_ref=code[0].public_symbol,output_validator_ref=code[1].public_symbol,executor_ref=code[2].public_symbol,
        code_sha256s=tuple((r.public_symbol,r.source_sha256) for r in code))
    return hosts.admit_local_capability_v01(definition=definition,input_validator=inputs,output_validator=outputs,
        executor=execute,catalogue_revision=0,host_instance_ref='host:'+root)


class Source(CurrentDocumentSource):
    def current(self):
        job=CURRENT.get()
        grant,state=authorized(job)
        now=int(time.time())
        require(now>=self.snapshot.evaluation_time,'training_clock_rollback')
        return dict(sources=[job['window'],job['result'],job['binding']['sha256']],
            policy=dict(consent_ref='permission:station_training:'+job['binding']['sha256'],valid_to=grant['expires']),now=now)


def dispatch(job):
    db=job['db'];project=job['project']
    with queue.transaction(db):
        grant,state=authorized(job)
        cap=admit(job['root'])
        source=Source(job['task'],None,None,lambda:int(time.time()))
        clock=source.sample()
        host=hosts.build_root_work_execution_host_v01(owning_root_id=job['root'],registry=packet.build_empty_action_commit_packet_registry_v02(),
            catalogue=(cap,),packet_bindings=(),current_dependency_observations=clock.observations,logical_time_bridge=clock.logical_time_bridge,
            trusted_source=source)
        values=auth.records({k:(t,job['inputs'][k]) for k,t in SHAPE})
        checked=source.current()
        prepared,decision,_,expires=auth.prepare_save(cap,values,source,dict(
            exact_critic_result=job['check']()==job['result'],current_local_consent=job['intent'] in grant['effects'],
            bound_window=job['window'] in checked['sources']),root_id=job['root'],task_id=job['task'],
            transaction_id=job['task'],consent_ref=checked['policy']['consent_ref'])
        clock=source.sample()
        pid,_=hosts.install_current_action_v01(host,**prepared,expected_revision=host.revision,evaluation_time=clock.evaluation_time,
            evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
        job.update(packet=pid,expires=expires,decision=decision[2].decision_id)
        event(db,'TRAINING_ROOT_ADMITTED',state['tick'],dict(case=job['case'],id=job['id'],packet=pid,decision=job['decision']))
        clock=source.sample()
        registry,_=hosts.dispatch_current_action_v01(host,packet_id=pid,task_id=job['task'],expected_revision=host.revision,
            evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
        attempts=registry.action_packet_fulfillment_attempt_contexts
        require(len(attempts)==1 and attempts[0].receipt is not None and job.get('readback'),'training_dispatch_unconfirmed')
        receipt=dict(native=auth.plain(attempts[0].receipt),readback=job['readback'],root=auth.root_plain(decision))
        if job['intent']=='obtain_measurement':
            event(db,'TRAINING_MEASUREMENT_PROOF',state['tick'],dict(case=job['case'],id=job['id'],
                receipt_sha256=digest(receipt),packet=pid,decision=job['decision'],
                native_receipt=receipt['native']['artifact_id']))
        db.execute('UPDATE training_attempts SET state=?,receipt=? WHERE id=?',('UNKNOWN_ACK' if job['lost_ack'] else 'EXECUTED_READ_BACK',json.dumps(receipt),job['id']))
        event(db,'TRAINING_ACK_UNKNOWN' if job['lost_ack'] else 'TRAINING_RECEIVER_READBACK',state['tick'],
              dict(case=job['case'],id=job['id']) if job['lost_ack'] else job['readback'])


def propose(project,*,intent,case,task,root,result,window,binding,check):
    require(intent in grants.MOCK_ACTIONS,'training_intent_unknown')
    action_id=digest([case,task,window,result,intent])
    with queue.opened(project) as db:
        tables(db)
        with queue.transaction(db):
            if db.execute('SELECT 1 FROM training_attempts WHERE id=?',(action_id,)).fetchone():
                return action_id
            db.execute('INSERT INTO training_attempts VALUES(?,?,?,NULL)',(action_id,intent,'PROPOSED'))
            event(db,'TRAINING_PROPOSED',read_state(db)['tick'],dict(case=case,id=action_id,intent=intent))
        job=dict(id=action_id,db=db,project=project,binding=binding,case=case,task=task,root=root,result=result,
                 window=window,intent=intent,check=check,inputs=dict(case_ref=case,intent=intent,result_ref=result,window_hash=window))
        token=CURRENT.set(job)
        try:
            dispatch(job)
        except (ValueError,OSError,RuntimeError) as error:
            with queue.transaction(db):
                status='UNKNOWN' if job.get('packet') else 'REFUSED'
                db.execute('UPDATE training_attempts SET state=? WHERE id=?',(status,action_id))
                event(db,'TRAINING_'+status,read_state(db)['tick'],dict(case=case,id=action_id,reason=str(error)[:160]))
        finally:
            CURRENT.reset(token)
    return action_id

