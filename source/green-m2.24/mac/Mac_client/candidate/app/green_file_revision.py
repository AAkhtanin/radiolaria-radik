"""Versioned file revision orchestration; released Work callbacks stay byte-exact.

A retained observation is selected by exact material and verified predecessor
consumption, independently of the old branch label. This module creates no
permission and delegates all fresh Root/Host/currentness checks to the released
Work driver. Unmarked historical trees retain their original interpretation.
"""
import json
from pathlib import PurePosixPath

from .contracts import canonical, digest, require
from . import green_file_work as work

CONTRACT = 'radik.green.file_revision_reuse.v02'
FileWorkRefusal = work.FileWorkRefusal


def prior_contribution(spec, selected, prior, read, source_bindings, valid_from, source_profile):
    if prior is None:
        return None
    ref = prior['proof_ref']
    path = PurePosixPath(ref['path'])
    require(not path.is_absolute() and '..' not in path.parts and len(path.parts)==5
        and path.parts[:2]==('review','pilot_sessions') and path.parts[3]=='child_evidence'
        and callable(read), 'green_prior_custody')
    raw=read(ref['path'])
    require(type(raw) is bytes and len(raw)==ref['size_bytes'] and digest(raw)==ref['sha256'], 'green_prior_bytes')
    wrapper=json.loads(raw);old=prior['tree']
    require(set(wrapper)=={'classification','type','body'} and wrapper['classification']=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY'
        and wrapper['type']=='builtins.dict' and wrapper['body']['tree']==old
        and wrapper['body']['task']==old['task'], 'green_prior_witness')
    require(spec.predecessor_task_id==old['task'] and old['profile']==work.PROFILE and not old['retained']
        and old['goal']==spec.goal and old['criterion']==spec.criterion
        and old['basis']['profile']==spec.profile and old['basis']['topic']==spec.topic
        and old['basis']['callback_pins']==source_profile
        and old['basis']['valid_from']<=valid_from<old['basis']['valid_to'], 'green_prior_lineage')
    matching=[key for key in ('left','right') if old['selected'][key]==selected['left']]
    require(len(matching)==1, 'green_prior_changed_dependencies')
    prior_fragment=old['selected'][matching[0]]
    changed=old['selected']['right' if matching[0]=='left' else 'left']
    require(changed['sha256']!=selected['right']['sha256'] and
        sorted([v for v in old['basis']['sources'] if v['source_ref']!=changed['source_ref']],key=lambda v:v['source_ref'])==
        sorted([v for v in source_bindings if v['source_ref']!=selected['right']['source_ref']],key=lambda v:v['source_ref']),
        'green_prior_changed_dependencies')
    root=old['nodes'][old['root_cell']]
    # Labels describe the old trace; receipt material and its consuming parent
    # establish applicability. Equal numbers alone never select a return.
    candidates=[n for n in old['nodes'].values() if n['parent']==root['cell']
        and n['mode']=='executed' and list(n['work'])==['observe'] and not n['children']
        and n['return_body']['value'].get('source')==prior_fragment['fragment_id']]
    require(len(candidates)==1, 'green_prior_contribution_origin')
    node,=candidates
    value=work._verified_value(node['work']['observe'],old['task'],node['owner'],node['cell']+'/observe',
        dict(operation='read_stock',fragment=prior_fragment),source_profile)
    terminal=dict(cell=node['cell'],parent=node['parent'],value=value,children=[],
        work=[node['work']['observe']['result']['result_id']])
    edge=dict(cell=node['cell'],parent=root['cell'],return_id=node['return_id'])
    require(node['return_body']==terminal and node['return_id']=='file-return:'+digest(terminal)
        and root['children'].count(edge)==1 and root['return_body']['children']==root['children']
        and root['return_body']['value']['contributors']==[e['return_id'] for e in root['children']]
        and root['return_id']=='file-return:'+digest(root['return_body']), 'green_prior_contribution_consumption')
    return dict(previous_task=old['task'],proof_ref=ref,cell=node['cell'],return_id=node['return_id'],body=terminal,
        source=prior_fragment['fragment_id'],previous_parent_consumption=edge,valid_to=old['basis']['valid_to'])


def execute_work(controller, sources, o, a, prior=None):
    from . import green_quote
    if green_quote.is_quote(sources):
        from .green_quote_work import execute_work as execute_quote_work
        return execute_quote_work(controller,sources,o,a,prior=prior)
    from config import pilot_layout
    from .dynamic_roles import DynamicRoleRun
    run=controller.role_run
    require(type(run) is DynamicRoleRun and run.controller is controller and run.stage==2 and run.pending is None
        and run.family is controller.family and run.family.product==o and run.candidate==a==controller.candidate,
        'green_role_origin')
    run.current();current=controller.current()
    require(work.sources_scope(current)==work.sources_scope(sources)
        and [s['text'] for s in current]==[s['text'] for s in sources], 'green_current_file_scope')
    selected=work.chosen(sources,o,a);codes=work._code_pins();spec=controller.spec
    binding=dict(profile=spec.profile,topic=spec.topic,sources=work.sources_scope(sources),orchestrator=digest(o),architect=digest(a),
        family_ref=run.family.family_ref,bsep=run.family.source_context.bsep_packet['packet_id'],
        valid_from=controller.now(),valid_to=run.family.scope['valid_to'],callback_pins=codes)
    keep=prior_contribution(spec,selected,prior,lambda p:pilot_layout.read(controller.client.project,p),
        binding['sources'],binding['valid_from'],codes)
    tree=work._machine(work._Live(controller),spec,controller.root_id,selected,binding,keep,codes)
    if prior is not None:
        tree['revision_contract']=CONTRACT
    return tree


def verify_tree(tree, sources, o, a, spec, root, read=None, prior=None):
    from . import green_quote
    if green_quote.is_quote(sources):
        from .green_quote_work import verify_tree as verify_quote_tree
        return verify_quote_tree(tree,sources,o,a,spec,root,prior=prior)
    if 'revision_contract' not in tree:
        return work.verify_tree(tree,sources,o,a,spec,root,read=read,prior=prior)
    require(tree['revision_contract']==CONTRACT and prior is not None, 'green_revision_contract')
    binding=tree['basis'];codes=work._code_pins()
    require(set(binding)=={'profile','topic','sources','orchestrator','architect','family_ref','bsep','valid_from','valid_to','callback_pins'}
        and binding['sources']==work.sources_scope(sources) and binding['orchestrator']==digest(o) and binding['architect']==digest(a)
        and binding['profile']==spec.profile and binding['topic']==spec.topic and binding['callback_pins']==codes
        and binding['valid_from']<binding['valid_to'] and tree['task']==spec.task_id and tree['root']==root, 'green_replay_basis')
    selected=work.chosen(sources,o,a)
    keep=prior_contribution(spec,selected,prior,read,binding['sources'],binding['valid_from'],codes)
    expected=work._machine(work._Historical(tree),spec,root,selected,binding,keep,codes)
    expected['revision_contract']=CONTRACT
    require(canonical(tree)==canonical(expected),'green_replay_body_or_order')
    return tree['value']
