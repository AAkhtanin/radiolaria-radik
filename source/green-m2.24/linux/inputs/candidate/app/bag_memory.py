"""Owned packaging observations. The original is a kitchen disposition, never an instruction."""
import hashlib
import json
import os
import time

from hedgehog.drs import LocalDRS, assert_no_sensitive_drs_keys
from hedgehog import drs_semantic_address_v01 as address, drs_memory_resolution_v01 as resolution
from hedgehog import local_drs_resolver as resolver
from hedgehog.kernel import integrity_replay_v01 as integrity, root_decision_v01 as roots

from . import memory, native_authority, home_pickup_wire as wire, mill_contract, public_documents as p
from .public_documents import require, digest
from .home_handoff_window import kitchen

DOMAIN='RADIK_PACKAGING'
POLICY='radik.packaging.context.v01'
ACCESS='radik:owned_inspection'
COMPONENT='radik:bag_memory'
TAGS=('pickup','inspection')
sha=lambda data:hashlib.sha256(data).hexdigest()
canonical=integrity.canonical_json_bytes_v01
stamp=memory._stamp


def root(d):
    return 'root:green:installation:'+d.owner()['installation']


def context(d,seller,item,packing):
    return dict(installation=d.owner()['installation'],holder=d.card()['signer'],seller=seller,item=item,
                product='Wheat flour',unit='1 kg bag',package=packing,policy=POLICY)


def inspection(d,key,packing):
    pickup=d.pickup
    with pickup.stock.db() as db:
        db.execute('BEGIN')
        packet,t,card=pickup.read(db,key)
        total,rows=pickup.history(db)
        require(list(rows)==[key] and card==d.card(),'incomplete_sequence')
        item=rows[key]
        receipt=item['receipt']
        permit=pickup.step_value(db,key,'PERMIT',item['input']['permit'])
        observed=pickup.step_value(db,key,'OBSERVE',item['input']['observation'])
    r=mill_contract.disposition(packet,receipt,item['input']['choice'])
    require(t['product']=='Wheat flour' and t['unit']=='1 kg bag' and t['quantity']==1,'package_unit')
    m=kitchen(card,receipt,wire.RECEIPT,'decide_pickup',
        'verified_handoff current_cook recorded_observation explicit_choice','owner:pickup:'+digest(permit))
    require(m==r and t['recipient']==card['signer'] and total==m['after'],'inspection_owner')
    seen=p.verify(card,wire.OBSERVE,observed)
    scope=wire.reviewed(card,wire.PERMIT,permit)
    require(seen['at']>=scope['issued'] and seen['at']<=m['issued']<scope['until']
        and seen['permit']==digest(permit) and digest(observed)==m['observation'],'inspection_time')
    mapping={('The sack feels wet.','REFUSE','Moisture observed at pickup.'):'WET',
             ('Seal intact. Dry to the touch.','ACCEPT','Accepted after inspection.'):'DRY'}
    value=mapping.get((seen['text'],m['choice'],m['reason']))
    require(value is not None,'no_structured_observation')
    return dict(key=key,context=context(d,t['seller'],t['item'],packing),lot=t['lot'],transfer=t['transfer'],
        receipt=item['digest'],observation=digest(observed),accepted=receipt['review']['result']['decision_id'],
        observed=seen['at'],at=m['issued'],reported=value)


def private(d):
    path=d.home.folder/'bag-memory'
    require(path.resolve()==path,'memory_path')
    path.mkdir(mode=0o700,exist_ok=True)
    return path


def write(d,key,packing):
    value=inspection(d,key,packing)
    payload=canonical(value)
    assert_no_sensitive_drs_keys(value)
    fingerprint=sha(payload)
    path=private(d)
    now=int(time.time())
    at=value['at']
    until=min(at+3600,d.lease())
    require(at<=now<until,'memory_storage_time')
    scope=digest(value['context'])
    owner=root(d)
    review=memory._review(native_authority.root_review,root_id=owner,candidate_id='memory_write:'+fingerprint,
        material=value,checks=dict(signed_original=True,local_owner=True,complete_sequence=True),
        now=now,transaction_id='inspection:'+value['receipt'],predicate='store_local_inspection',subject=DOMAIN)
    result=roots.root_decision_result_to_plain_dict_v01(review[2])
    semantic=address.build_semantic_address_v01(namespace='radik',domain=DOMAIN,subject_class='pickup_observation',
        intent_class='context_lookup',meaning_schema_id=POLICY,meaning_schema_version='v01')
    envelope=address.build_drs_time_envelope_v01(pt_created_at=at,kt_as_of=at,et_observed_at=value['observed'],
        ct_context_anchor=at,ttl_seconds=until-at,valid_from=at,valid_to=until,source_observed_at=value['observed'],
        source_reported_at=at,system_ingested_at=now,system_verified_at=now,freshness_policy_id='freshness:radik:bag')
    auth=address.build_drs_authority_envelope_v01(authority_class='ROOT_ACCEPTED_CONTEXT',
        owning_local_root_id=owner,source_root_decision_input_id=review[1].decision_input_id,
        source_root_decision_id=review[2].decision_id,source_root_decision_hash=sha(canonical(result)),
        authority_scope_fingerprint=scope,root_acceptance_state='ACCEPTED_CONTEXT',recording_component=COMPONENT)
    pointer=address.build_artifact_pointer_v01(storage_class='LOCAL_SEALED_EVIDENCE',object_reference=fingerprint,
        content_sha256=fingerprint,media_type='application/json',byte_length=len(payload),access_policy_id=ACCESS,
        sensitivity_class='INTERNAL',allowed_use_classes=('OPEN_ONE_ARTIFACT',),forbidden_use_classes=(),
        summary_read_permitted=True,payload_read_permitted=True)
    rec=address.build_meaning_record_v01(semantic_address=semantic,predecessor_record_id=None,supersession_reason=None,
        safe_summary='An inspected local pickup. Fresh review required.',semantic_tags=TAGS,
        resonance_reason='Comparable inspected lot only.',memory_pointers=(),artifact_pointers=(pointer,),
        source_reference_ids=(value['receipt'],value['observation'],value['accepted']),lineage_edges=(),
        time_envelope=envelope,authority_envelope=auth,persistent_lifecycle_state='ACTIVE',risk_hints=(),conflict_hints=(),
        reuse_policy_class='CONTEXT_ONLY',policy_version=POLICY,schema_versions=(POLICY,),
        content_fingerprint=fingerprint,recording_component=COMPONENT)
    with (path/(fingerprint+'.json')).open('xb') as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    content=dict(kind='inspection',worldstate=value['context'],record=address.meaning_record_to_plain_data_v01(rec),
                 writeback_root=result)
    store=LocalDRS(path)
    saved=resolver.write_semantic_record(store,resolver.SemanticDRSRecordInput(record_id=rec.meaning_record_id,
        domain=DOMAIN,record_type='bag_observation_v01',content=content,semantic_keys=TAGS,
        time_envelope=dict(pt_created_at=stamp(at),kt_asof=stamp(at),et_observed_at=stamp(value['observed']),
            ct_session_anchor=key,ttl_seconds=until-at,freshness_class='static',valid_from=stamp(at),valid_to=stamp(until)),
        provenance=dict(request_id=key,created_by=COMPONENT,trace_refs=[dict(trace_id=value['receipt'])]),
        root_final_ref=result['decision_id'],worldstate_ref=scope))
    require(saved==store.read_record('work',rec.meaning_record_id),'storage_readback')
    return dict(write=native_authority.root_plain(review),saved=saved,payload=fingerprint)


def select(d,ctx,case,permission):
    path=private(d)
    now=int(time.time())
    owner=root(d)
    permit=p.verify(d.card(),'bag.context.v01',permission)
    require(permit['case']==case and permit['context']==ctx and permit['at']<=now<permit['until']
        and permit['purpose']=='READ_OWN_COMPLETE_SEQUENCE','memory_read_scope')
    scope_hash=digest(ctx)
    search=resolver.SemanticResolveQuery(query_id='memory_search:'+digest([case,permission]),domain=DOMAIN,
        semantic_terms=TAGS,content_filters=dict(kind='inspection'),temporal_query=dict(as_of=stamp(now)),
        worldstate=ctx,max_candidates=2,require_root_review=True)
    store=LocalDRS(path)
    found=resolver.resolve_semantic_candidates(store,search,layers=('work',))
    hits=[r.record_id for r in found.candidates]
    proof=dict(search=search.query_id,candidates=hits,permission=permission,at=now,restored=False)
    if not hits:
        require(not d.pickup.snapshot(),'unresolved_history')
        return dict(proof,observations=[])
    require(len(hits)==1 and not found.candidates[0].blocked,'memory_candidate')
    record_id=hits[0]
    saved=store.read_record('work',record_id)
    content=saved['content']
    record=memory.reconstruct_meaning_record(content['record'])
    a=record.authority_envelope
    historical=content['writeback_root']
    require(saved['record_id']==record_id and saved['layer']=='work' and saved['type']=='bag_observation_v01'
        and saved['status']=='active' and saved['domain']==DOMAIN and content['worldstate']==ctx
        and record.meaning_record_id==record_id and record.policy_version==POLICY
        and a.authority_scope_fingerprint==scope_hash and a.owning_local_root_id==owner
        and a.authority_class=='ROOT_ACCEPTED_CONTEXT' and historical['decision']=='ACCEPT'
        and a.source_root_decision_id==historical['decision_id']
        and a.source_root_decision_input_id==historical['decision_input_id']
        and a.source_root_decision_hash==sha(canonical(historical)),'memory_provenance')
    envelope=record.time_envelope
    query = resolution.build_drs_temporal_query_v01(query_mode="CURRENT_DECISION",
        semantic_address_id=record.semantic_address.semantic_address_id, scope_fingerprint=scope_hash,
        as_of=now, evaluation_time=now, evaluation_time_source="INJECTED_CURRENT_DECISION_TIME",
        time_range_start=now, time_range_end=now+1, required_time_axes=("PT", "KT", "ET", "CT", "TTL", "VALIDITY"),
        freshness_policy_id=envelope.freshness_policy_id,
        max_age_seconds=envelope.ttl_seconds, domain=DOMAIN,
        risk_class="LOW", reuse_intent="CONTEXT", requested_reuse_classes=("CONTEXT_ONLY",),
        required_evidence_classes=("SOURCE_IDENTITY", "SOURCE_INTEGRITY", "PROVENANCE_CHAIN", "TIME_FITNESS",
            "POLICY_COMPATIBILITY", "SCHEMA_COMPATIBILITY", "CONFLICT_CLEARANCE", "ROOT_DECISION", "SOURCE_HISTORY"),
        forbidden_changes=("POLICY_CHANGED",), policy_version=POLICY, schema_versions=(POLICY,),
        owning_local_root_id=owner)
    evaluated = resolution.evaluate_drs_candidate_v01(semantic_address=record.semantic_address,
        query=query, meaning_record=record)
    require(evaluated.eligible_for_ranking, "memory_typed_current_eligibility_refused")
    pointer = record.artifact_pointers[0]
    require(pointer.storage_class == "LOCAL_SEALED_EVIDENCE" and pointer.access_policy_id == ACCESS
        and pointer.object_reference == pointer.content_sha256
        and record.content_fingerprint == pointer.content_sha256 and p.digest_format(pointer.content_sha256)==pointer.content_sha256
        and type(pointer.byte_length) is int and 0 < pointer.byte_length <= 4096,
        "memory_closed_artifact_pointer")
    budget = resolution.build_memory_descent_budget_v01(max_depth=1, max_records_opened=1, max_pointers_opened=1,
        max_artifacts_opened=1, max_bytes_opened=pointer.byte_length, max_lineage_edges=0, max_conflict_records=0)
    plan = resolution.build_retrieval_plan_v01(query_id=query.query_id,
        semantic_address_id=record.semantic_address.semantic_address_id, proposed_record_ids=(record_id,),
        proposed_memory_pointer_ids=(), proposed_artifact_pointer_ids=(pointer.pointer_id,),
        requested_descent_class="OPEN_ONE_ARTIFACT", proposed_budget_id=budget.memory_descent_budget_id,
        required_access_policy_ids=(ACCESS,), reason_codes=())
    plan_plain = resolution.retrieval_plan_to_plain_data_v01(plan)
    current = memory._review(native_authority.root_review, root_id=owner, candidate_id=plan.retrieval_plan_id,
        material=plan_plain, checks=dict(typed_eligible=evaluated.eligible_for_ranking, current_sources=True, owned_payload=True),
        now=now, transaction_id=query.query_id, predicate="approve_controlled_memory_descent_plan_v01",
        subject=record.semantic_address.semantic_address_id)
    root_hash = integrity.domain_separated_sha256_hex_v01(domain="hedgehog:drs:memory_descent_root_result_binding:v01",
        payload=canonical(roots.root_decision_result_to_plain_dict_v01(current[2])))
    request = resolution.build_memory_descent_request_v01(retrieval_plan_id=plan.retrieval_plan_id,
        query_id=query.query_id, owning_local_root_id=owner, root_kernel_id=current[0].kernel_id,
        root_decision_input_id=current[1].decision_input_id, root_decision_id=current[2].decision_id,
        root_decision_hash=root_hash, requested_descent_class="OPEN_ONE_ARTIFACT", approved_descent_class="OPEN_ONE_ARTIFACT",
        proposed_budget_id=budget.memory_descent_budget_id, approved_budget=budget, approved_record_ids=(record_id,),
        approved_memory_pointer_ids=(), approved_artifact_pointer_ids=(pointer.pointer_id,))
    # Files are opened only by this trusted adapter after current Root approval.
    payload_path = path/(pointer.content_sha256 + ".json")
    require(not payload_path.is_symlink() and payload_path.stat().st_size == pointer.byte_length, "memory_persisted_payload_size")
    payload = payload_path.read_bytes()
    require(sha(payload) == pointer.content_sha256, "memory_persisted_payload_corrupt")
    descent = resolution.execute_local_memory_descent_v01(retrieval_plan=plan, proposed_budget=budget,
        descent_request=request, root_kernel=current[0], root_decision_input=current[1], root_decision_result=current[2],
        source_records=(record,), artifact_payloads=((pointer.pointer_id, payload),))
    require(descent.opened_record_ids == (record_id,) and descent.opened_artifact_pointer_ids == (pointer.pointer_id,)
        and descent.opened_payload_fingerprints == (pointer.content_sha256,) and descent.bytes_opened == len(payload)
        and descent.limits_respected and not descent.reason_codes, "memory_actual_descent_material_binding")
    value=json.loads(payload)
    require(value==inspection(d,value['key'],ctx['package']) and value['context']==ctx
            and record.source_reference_ids==(value['receipt'],value['observation'],value['accepted'])
            and record.time_envelope.pt_created_at==value['at'],'other_inspection')
    return dict(proof,observations=[value],stored=saved,
        temporal=resolution.drs_temporal_query_to_plain_data_v01(query),
        evaluation=resolution.query_evaluation_state_to_plain_data_v01(evaluated),
        plan=plan_plain,decision=native_authority.root_plain(current),
        request=resolution.memory_descent_request_to_plain_data_v01(request),
        descent=resolution.memory_descent_result_to_plain_data_v01(descent))
