"""Read-only typed replay of sealed captured evidence, never current authority."""
import hashlib
import json
import os
from pathlib import Path
import stat

from . import stage08_replay_contract as contract

require = contract.require


def replay(project, references, *, seal_ref, capture_context, require_complete=True):
    original_project=Path(project)
    project=original_project.resolve(strict=True)
    require(original_project.absolute()==project, 'stage08_replay_project_alias')
    require(type(require_complete) is bool and type(references) in (tuple,list)
        and 0<len(references)<=2048, 'stage08_replay_reference_bound')
    context=contract.context_value(capture_context)
    require(context['references']==list(references) and context['seal_ref']==seal_ref,
        'stage08_replay_context_scope')
    artifact_root=Path(context['artifact_root'])
    require(artifact_root.is_relative_to(project) and artifact_root.resolve(strict=True)==artifact_root,
        'stage08_replay_capture_root')
    checked,cache=[],{}
    def read(ref, *, unsized=False, raw_bytes=False):
        contract.reference(ref,sized=not unsized)
        spelling=ref['path'];parts=spelling.split('/')
        require('..' not in parts and '.' not in parts, 'stage08_replay_path')
        path=Path(spelling);path=path if path.is_absolute() else project/path
        require(path.is_relative_to(project) and not {'private','.git','.codex','.aws'}.intersection(path.parts),
            'stage08_replay_owned_public_path')
        cursor=project
        for part in path.relative_to(project).parts:
            cursor/=part
            require(not cursor.is_symlink(), 'stage08_replay_symlink')
        key=str(path)
        size=ref.get('size_bytes',ref.get('bytes'))
        if key in cache:
            raw,value=cache[key]
            require((unsized or len(raw)==size) and hashlib.sha256(raw).hexdigest()==ref['sha256'],
                'stage08_replay_exact_bytes')
            return raw if raw_bytes else value
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            before=os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
                and 0<=before.st_size<=contract.MAX_BYTES and (unsized or before.st_size==size),
                'stage08_replay_regular_file')
            raw=stream.read(before.st_size+1);after=os.fstat(stream.fileno())
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_nlink)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_nlink)
            and len(raw)==before.st_size and hashlib.sha256(raw).hexdigest()==ref['sha256'],
            'stage08_replay_exact_bytes')
        value=contract.decode(raw) if path.suffix=='.json' else None
        cache[key]=(raw,value)
        checked.append(dict(path=str(path.relative_to(project)),sha256=ref['sha256'],size_bytes=len(raw)))
        require(len(cache)<=8192,'stage08_replay_nested_bound')
        return raw if raw_bytes else value
    records=[read(ref) for ref in references]
    sealed=read(seal_ref)
    if type(sealed) is dict and sealed.get('classification')=='PORTABLE_EVIDENCE_NOT_LIVE_AUTHORITY':
        contract.shape(sealed,('body','classification','type'));sealed=sealed['body']
    require(type(sealed) is dict and sealed.get('schema') in ('radik.stage08.evidence_seal.v01',
        'radik.stage08.evidence_seal.v02') and sealed['references']==list(references), 'stage08_replay_seal_scope')
    # Pure frozen integrity API. No native execution, Root, Host or live validators.
    from hedgehog.kernel import integrity_replay_v01 as integrity
    plain=dict(sealed['manifest'])
    require(plain['transaction_id']==context['transaction_id'], 'stage08_replay_seal_transaction')
    require(all(row['owner_root_id']==context['owner_root_id'] for row in plain['artifacts'])
        and all(row['owner_root_id']==context['owner_root_id'] for row in plain['root_ownership_bindings']),
        'stage08_replay_seal_owner')
    payloads=tuple(('stage08:evidence:%04d:' % ordinal+ref['sha256'],record)
        for ordinal,(ref,record) in enumerate(zip(references,records,strict=True)))
    if sealed['schema']=='radik.stage08.evidence_seal.v02':
        body={k:v for k,v in context.items() if k!='seal_ref'}
        require(sealed.get('capture_context')==body,'stage08_replay_sealed_capture_context')
        payloads+=(( 'stage08:capture_context:'+contract.digest(body),body),)
    else:
        require(context['adapter_id'] in ('SOURCE50_PEER_SAVE_REGRESSION_03_V01','REVIEWED_SYNTHETIC_CAPTURE_V02'),
            'stage08_replay_historical_adapter_required')
    plain['seal_profile']=integrity.SealProfileV01(**plain['seal_profile'])
    for key,cls in (('artifacts',integrity.CanonicalArtifactRefV01),
            ('dependency_edges',integrity.ArtifactDependencyEdgeV01),
            ('root_ownership_bindings',integrity.RootOwnershipBindingV01),
            ('evidence_class_bindings',integrity.EvidenceClassBindingV01),
            ('authority_class_bindings',integrity.AuthorityClassBindingV01)):
        plain[key]=tuple(cls(**row) for row in plain[key])
    result=integrity.verify_artifact_replay_v01(manifest=integrity.ArtifactManifestV01(**plain),
        payload_rows=payloads,expected_manifest_hash=sealed['expected_manifest_hash'])
    require(result.replay_status=='PASS','stage08_replay_seal_or_payload_changed')
    # Only the verified seal plus qualified context now admits typed edge meaning.
    historical_inventory=contract._reviewed_source53_inventory_context(capture_context)
    graph=contract.CapturedGraph(context,read,historical_inventory_context=historical_inventory)
    for ref,row in zip(references,context['records'],strict=True):graph.node(ref,'TOP:'+row['role'])
    graph.full_owner_joins();graph.worker_joins();graph.worker_value_joins();graph.bundle_joins();graph.supplemental(records)
    causal,upstream,kinds=graph.causal(require_complete)
    counts={domain:sum(row['domain']==domain for row in graph.occurrences) for domain in (
        'OWNED_ARTIFACT_BYTES','CAPTURED_SOURCE_AND_RUNTIME_PROVENANCE',
        'HISTORICAL_DERIVATION_DECLARATION','GATE5_BUNDLE_LOCAL_PAYLOAD')}
    report=dict(schema='radik.stage08.offline_replay.v02',replay_profile=context['replay_profile'],
        status='PASS_TYPED_CAPTURED_REPLAY' if require_complete else 'PASS_TYPED_CAPTURED_PARTIAL_SCOPE',
        complete_scope=require_complete,records_checked=len(records),files_checked=len(checked),
        integrity_seal_replay=integrity.replay_verification_result_to_plain_dict_v01(result),
        checked_files=checked,reference_occurrences=graph.occurrences,reference_domain_counts=counts,
        provenance_bindings=graph.provenance_joins,bundle_local_integrity=graph.bundles,
        causal_edges_checked=causal,upstream_value_edges_checked=upstream,upstream_kinds=kinds,
        capture_context_binding=dict(raw_sha256=hashlib.sha256(capture_context[0]).hexdigest(),
            adapter_id=context['adapter_id'],operation_id=context['operation_id'],
            original_seal_ref=seal_ref,artifact_root=context['artifact_root'],
            historical_interpretation=sealed['schema']=='radik.stage08.evidence_seal.v01'),
        limits=dict(historical_executable_bodies_reread=False,current_environment_equality=False,
            live_memory_attestation=False,signature_evidence_preserved=True,signature_verification_executed=False,
            historical_derivation_reconstructed=False,ordinary_exit_witnessed=False),
        authority_restored=False,currentness_recreated=False,semantic_actual_acceptance=False,
        executed_Work=0,executed_E=0,model_calls=0,SAVE_calls=0)
    if graph.historical_inventory_joins:
        report['historical_inventory_compatibility']=dict(
            profile=contract.SOURCE53_ENGINEERING_INVENTORY['profile'],
            original_seal_ref=seal_ref,interpretations=graph.historical_inventory_joins,
            original_bytes_preserved=True,creates_authority=False)
    return report


def seal_records(project, references, *, transaction_id, owner_root_id, capture_context=None):
    """Seal evidence and, prospectively, its independently collected role context."""
    from hedgehog.kernel import integrity_replay_v01 as integrity
    profile=integrity.build_default_seal_profile_v01(timeline_order_required=False)
    payloads=[]
    for ordinal,reference in enumerate(references):
        path=Path(reference['path']);path=path if path.is_absolute() else Path(project)/path
        raw=path.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==reference['sha256'],'stage08_seal_evidence_changed')
        payloads.append(('stage08:evidence:%04d:' % ordinal+reference['sha256'],contract.decode(raw)))
    if capture_context is not None:
        require(type(capture_context) is dict and 'seal_ref' not in capture_context
            and capture_context['references']==list(references),'stage08_seal_context_scope')
        payloads.append(('stage08:capture_context:'+contract.digest(capture_context),capture_context))
    artifacts=tuple(integrity.build_canonical_artifact_ref_v01(artifact_id=identity,artifact_type='EvidenceReceipt',
        schema_version=profile.artifact_schema_version,transaction_id=transaction_id,owner_root_id=owner_root_id,
        authority_class='EVIDENCE_ONLY',lifecycle_state='RECEIPT_RECORDED',payload=payload,profile=profile)
        for identity,payload in payloads)
    manifest=integrity.build_artifact_manifest_v01(transaction_id=transaction_id,profile=profile,
        artifacts=artifacts,dependency_edges=(),
        root_ownership_bindings=tuple(integrity.RootOwnershipBindingV01(row.artifact_id,owner_root_id) for row in artifacts),
        evidence_class_bindings=tuple(integrity.EvidenceClassBindingV01(row.artifact_id,'DEPENDENCY_EVIDENCE') for row in artifacts),
        authority_class_bindings=tuple(integrity.AuthorityClassBindingV01(row.artifact_id,'EVIDENCE_ONLY') for row in artifacts))
    result=dict(schema='radik.stage08.evidence_seal.v01' if capture_context is None else 'radik.stage08.evidence_seal.v02',
        references=list(references),manifest=integrity.artifact_manifest_to_plain_dict_v01(manifest),
        expected_manifest_hash=manifest.manifest_hash,permission_created=False,currentness_created=False,authority_restored=False)
    if capture_context is not None:result['capture_context']=capture_context
    return result
