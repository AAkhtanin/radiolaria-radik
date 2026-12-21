"""Inert English terminal projection of existing admitted pilot evidence.

This module reads only explicitly bound public transport references. It creates
no permission, model call, event archive, background refresh or live controller.
The parent selects a wide snapshot from its actual terminal; pipes stay plain.
"""
import hashlib
import json
import os
import re
import sys
import unicodedata

SCHEMA = 'radik.pilot.role_trace.v01'
ROLES = ('orchestrator', 'architect', 'critic')
TRANSPORT = 'review/direct_plan_passage/transport_observations/'


def require(value, code):
    if not value:raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(value if type(value) is bytes else canonical(value)).hexdigest()


def inert(value):
    """Display controls and bidi marks literally; never interpret terminal input."""
    return ''.join(('\\u%04x' % ord(char)) if unicodedata.category(char) in ('Cc', 'Cf')
        and char != '\n' else char for char in str(value))


def width(text):
    return sum(0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1
        for char in text)


def wrap(text, columns):
    for row in inert(text).split('\n'):
        line='';used=0
        for char in row:
            size=width(char)
            if used+size>columns and line:
                yield line;line='';used=0
            line+=char;used+=size
        yield line


def result_text(value):
    """English labels over accepted structured fields, never rewritten evidence."""
    business=value.get('business')
    if type(business) is not dict:return 'Stored result (original text):\n'+value['content']
    lines=[business['statement'], '', 'Evidence and limits:']
    profile=business['profile']
    if profile=='compare':claims=[claim for branch in business['sources'] for claim in branch['selected']]
    elif profile=='explain':claims=[claim for key in ('obligations','conditions','exceptions','unknowns')for claim in business[key]]
    else:
        lines.append('Statement checked: '+business['supplied_candidate'])
        claims=[claim for key in ('supporting_evidence','contradicting_evidence','qualifications')for claim in business[key]]
    for claim in claims:lines.append(claim['source_ref']+' ['+str(claim['start'])+':'+str(claim['end'])+'] '+claim['quote'])
    if 'revision_focus'in business:lines.append('Focus: '+business['revision_focus']['kind'])
    lines.extend(('', 'Uncertainty: '+business['uncertainty'],
        'Exact quote bytes and source bindings were checked; external truth and semantic entailment were not certified.',
        'Display uses accepted structured fields. Original stored result bytes and identity are unchanged.'))
    return '\n'.join(lines)


def original_carrier_ref(references, name):
    """Select the producer's already sealed reference, never enroll a later read."""
    matches=[row for row in references if type(row)is dict and row.get('path')==name]
    require(len(matches)==1 and set(matches[0])=={'path','sha256','size_bytes'},'pilot_trace_original_carrier_missing')
    return json.loads(canonical(matches[0]))


def checked_original_bytes(references, reference, read):
    """Bind current display bytes to the original transport publication."""
    require(original_carrier_ref(references,reference['path'])==reference,'pilot_trace_original_carrier_changed')
    raw=read(reference['path'])
    require(type(raw)is bytes and digest(raw)==reference['sha256']and len(raw)==reference['size_bytes'],
        'pilot_trace_original_bytes_changed')
    require(original_carrier_ref(references,reference['path'])==reference,'pilot_trace_original_carrier_changed')
    return raw


def trace_material(descriptor, reader):
    """Use explicit versioned public carriers, not a generic reference walker."""
    require(type(descriptor)is dict and set(descriptor)=={'schema','task_id','role','reservation_id',
        'context_sha256','product_sha256','observation_sha256','transport_ref','public_output_ref','consumer'},
        'pilot_trace_descriptor_shape')
    require(descriptor['schema']==SCHEMA and descriptor['role']in ROLES
        and re.fullmatch('radik-task:[0-9a-f]{32}',descriptor['task_id'])
        and re.fullmatch('radik-call:[0-9a-f]{32}',descriptor['reservation_id']), 'pilot_trace_identity')
    for field in ('context_sha256','product_sha256','observation_sha256'):
        require(type(descriptor[field])is str and re.fullmatch('[0-9a-f]{64}',descriptor[field]),'pilot_trace_digest')
    ref=descriptor['transport_ref'];public_ref=descriptor['public_output_ref']
    for item in (ref,public_ref):
        require(type(item)is dict and set(item)=={'path','sha256','size_bytes'}
            and type(item['path'])is str and item['path'].startswith(TRANSPORT)
            and '..'not in item['path'].split('/')and '\\'not in item['path']
            and re.fullmatch('[0-9a-f]{64}',item['sha256'])
            and type(item['size_bytes'])is int and 0<item['size_bytes'],'pilot_trace_public_reference')
    suffix=descriptor['reservation_id'].split(':')[1];folder=ref['path'].rsplit('/',1)[0]
    require(re.fullmatch(TRANSPORT+'[0-9]+/result_'+suffix+r'\.json',ref['path'])
        and public_ref['path']==folder+'/public_output_'+suffix+'.json','pilot_trace_reference_join')
    evidence=reader(ref);public=reader(public_ref)
    require(type(evidence)is dict and type(public)is dict,'pilot_trace_carrier_type')
    observation=evidence.get('proposal_observation')
    require(evidence.get('schema')=='radik.direct_plan_role_observation.v01'
        and evidence.get('reservation_id')==descriptor['reservation_id']and evidence.get('role')==descriptor['role']
        and evidence.get('context_sha256')==descriptor['context_sha256']
        and type(observation)is dict and digest(observation)==descriptor['observation_sha256']
        and observation.get('outcome')=='COMPLETED','pilot_trace_transport_binding')
    require(public.get('schema')=='radik.plan.public_model_text.v01'
        and public.get('classification')=='UNACCEPTED_MODEL_OUTPUT_NOT_AUTHORITY'
        and evidence.get('public_output_ref')==public_ref
        and all(public.get(key)==descriptor[key] for key in ('role','reservation_id','context_sha256'))
        and public.get('response_id')==observation.get('response_id')
        and public.get('source_identity_sha256')==evidence.get('source_identity_sha256')
        and public.get('schema_sha256')==evidence.get('schema_sha256')
        and type(public.get('text'))is str and digest(public['text'].encode('utf-8'))==public.get('text_sha256')
        and len(public['text'].encode('utf-8'))==public.get('text_size_bytes'),'pilot_trace_public_output_binding')
    body=evidence.get('request_body')
    from .mixed_wire import local_context
    context=local_context(body,descriptor,reader)
    require(type(body)is dict and digest(body)==public.get('wire_body_sha256')==observation.get('wire_body_sha256')
        and (digest(context) if json.loads(body['input'][0]['content'][0]['text']).get('schema') in ('green.preference.wire.1','green.preference.pair.1') else
             digest(body['input'][0]['content'][0]['text'].encode('utf-8')))==descriptor['context_sha256'],
        'pilot_trace_actual_request_binding')
    from .openai_plan_transport import station_evidence_context, station_response_value
    encoded_context = body['input'][0]['content'][0]['text']
    decode = station_response_value if station_evidence_context(encoded_context) else json.loads
    require(digest(decode(public['text'])) == digest(observation['value']), 'pilot_trace_public_output_binding')
    require(context.get('task_id')==descriptor['task_id']and context.get('role')==descriptor['role'],
        'pilot_trace_task_context_binding')
    consumer=descriptor['consumer']
    require(consumer is None or type(consumer)is dict and set(consumer)=={'stage','role','task_id','reservation_id','product_sha256'}
        and consumer['stage']=='DYNAMIC_ROLE_CONSUMED'
        and all(consumer[key]==descriptor[key]for key in ('role','task_id','reservation_id','product_sha256')),
        'pilot_trace_consumption_descriptor')
    return body,public['text'],consumer


class TerminalView:
    """Append-only readable snapshots: stable prompts and ordinary scrollback."""
    def __init__(self, reader, stream=None):
        self.reader=reader;self.stream=sys.stdout if stream is None else stream
        self.state='PREPARING';self.latest='Preparation started; child readiness not observed'
        self.consumers={};self.roles={};self.ready_displayed=False

    def say(self,text):
        print(inert(text),file=self.stream,flush=True)

    def columns(self):
        try:return min(180,os.get_terminal_size(self.stream.fileno()).columns)if self.stream.isatty()else 0
        except(OSError,AttributeError,ValueError):return 0

    def trace(self,descriptor):
        body,public_text,consumer=trace_material(descriptor,self.reader)
        key=(descriptor['task_id'],descriptor['role'],descriptor['reservation_id'],descriptor['product_sha256'])
        observed=self.consumers.get(key)
        if consumer is not None and any(candidate[:3]==key[:3]for candidate in self.consumers):
            require(observed is not None,'pilot_trace_observed_product_changed')
        use='not observed'
        if consumer is not None and observed is not None:
            use='app.dynamic_roles.DynamicRoleRun.consume; validated product '+descriptor['product_sha256']+'; child event #'+str(observed)
        lines=['Model input (exact sent JSON; reasoning.effort is configuration, not private reasoning):',
            json.dumps(body,ensure_ascii=False,indent=2),'',
            'Model output (exact public response text; proposed output is not action authority):',public_text,'',
            'Used by:',use,'', 'Consumption is distinct from final task/Root acceptance.']
        task=descriptor['task_id'];selected=descriptor['role'];left=['Work / role selection',task,
            *[(('> 'if role==selected else '  ')+role+(' [consumed]'if(task,role)in self.roles else' [not observed]'))for role in ROLES],
            'details [task number] [role]','Input state: '+self.state,'Latest observed:',self.latest]
        cols=self.columns()
        if cols<112:
            self.say('[Plain trace] '+task+' / '+selected+' / '+descriptor['reservation_id'])
            self.say('Latest observed: '+self.latest+' | input state: '+self.state)
            self.say('\n'.join(lines));return
        left_width=30;right_width=cols-left_width-3
        a=list(wrap('\n'.join(left),left_width));b=list(wrap('\n'.join(lines),right_width))
        self.say('[Wide trace — select another role with details <role>]')
        for i in range(max(len(a),len(b))):
            one=a[i]if i<len(a)else'';two=b[i]if i<len(b)else''
            self.say(one+' '*(left_width-width(one))+' | '+two)

    def __call__(self,value):
        kind=value.get('kind')
        if kind=='PREVIEW_MESSAGE':
            text=value['text']
            if value['message_type']=='DETAILS'and text.startswith('{'):
                descriptor=json.loads(text)
                if type(descriptor)is dict and descriptor.get('schema')==SCHEMA:
                    self.trace(descriptor);return
            self.say(text)
        elif kind=='ACTIVITY':
            self.latest=str(value['stage'])+' (child event #'+str(value['event_sequence'])+')'
            if value['stage']=='DYNAMIC_ROLE_CONSUMED':
                require(value.get('role')in ROLES and re.fullmatch('radik-task:[0-9a-f]{32}',value.get('task_id',''))
                    and re.fullmatch('radik-call:[0-9a-f]{32}',value.get('reservation_id',''))
                    and re.fullmatch('[0-9a-f]{64}',value.get('product_sha256','')),'pilot_trace_observed_consumer')
                key=(value['task_id'],value['role'],value['reservation_id'],value['product_sha256'])
                self.consumers[key]=value['event_sequence'];self.roles[(value['task_id'],value['role'])]=True
        elif kind=='START':self.say('Radik: preparing; child READY has not been observed yet.')
        elif kind=='INTERACTIVE_STATE':
            self.state=value['state'];self.latest='INTERACTIVE_STATE '+self.state+' (child event #'+str(value['event_sequence'])+')'
            if self.state=='READY':
                if not self.ready_displayed:self.say('Radik is ready. Enter a task or command.');self.ready_displayed=True
            elif self.state=='COMMAND_STARTED'and value['action']!='input':self.say('Running command: '+str(value['action']))
            elif self.state=='COMMAND_FINISHED'and value['action']!='input':self.say('Command completed: '+str(value['action']))
            elif self.state=='CLOSING':self.say('Closing the session and preserving its state.')
        elif kind=='STATUS':
            self.say('Waiting for your input; no task is being computed.'if value.get('state')=='WAITING_FOR_INPUT'
                else 'Working; elapsed '+str(round(value.get('wall_seconds',0),1))+' s. Last observed: '+self.latest)
        elif kind=='PHASE'and value.get('phase')=='PROVIDER':
            self.latest='PROVIDER '+value['transition']+' (child event #'+str(value['event_sequence'])+')'
            self.say('Waiting for provider data (HTTP/SSE).'if value['transition']=='PHASE_ENTER'
                else 'Provider wait ended; validating the returned data. Acceptance is not yet implied.')
        elif kind in('PRIMARY_FAILURE','SECONDARY_FAILURE'):
            self.say(('First failure: 'if kind=='PRIMARY_FAILURE'else 'Secondary diagnostic: ')+str(value.get('code'))+
                ' / '+str(value.get('error_class',''))+'. No automatic retry; consult the durable session receipt.')
        elif kind in('CHILD_CLOSED','CLOSED'):self.say('Closure: '+str(value.get('display_state',value.get('status','UNKNOWN'))))
