"""A one-source local research index. A blocked historical record is never an answer."""
import json
from datetime import datetime,timezone
import time
from hedgehog.drs import LocalDRS
from hedgehog import local_drs_resolver as resolver, time_model
from hedgehog import drs_semantic_address_v01 as address, drs_memory_resolution_v01 as resolution
from . import memory, public_documents as p
from .public_documents import digest,raw,require,shape
from .sampling_work import gate,shared

TAG='green.sampling.v01'
DOMAIN='RADIK_SAMPLING'
TERMS={'illumination':'light','brightness':'light','periodic':'cycle','repeating':'cycle',
       'sampling':'sample','instants':'sample','averaging':'mean'}
now=lambda:int(time.time())
stamp=lambda t:datetime.fromtimestamp(t,timezone.utc).isoformat()


def vocabulary(text):
    return sorted({TERMS[w] for w in p.words(text) if w in TERMS})


def signed(card,kind,doc):
    return p.verify(card,TAG+'.'+kind,doc)


def verify_span(card,span,op,data):
    msg=span['request']
    v=p.verify(card,'reply.'+op,span['reply'])
    require(span['operation']==op and span['signer']==card['signer'] and msg['operation']==op
            and msg['version']==p.VERSION and raw(msg['data'])==raw(data)
            and v['request_sha256']==digest(msg) and v['nonce']==msg['nonce']
            and span['started_ns']<=v['received_ns']<=v['finished_ns']<=span['ended_ns'],'reply_join')
    return v['result']


def pointer(ad,directory,t):
    v=ad['value']
    shape(v,'title issuer study proof issued until directory policy')
    p.label(v['title'],100)
    p.digest_format(v['proof'])
    p.digest_format(v['study'])
    require(signed(v['issuer'],'descriptor',ad)==v and v['directory']==digest(directory)
            and v['policy']=='one addressed historical proof' and v['issued']<=t<v['until']
            and v['until']-v['issued']<=3600 and vocabulary(v['title']),'descriptor_scope')
    return v


def ticket(directory,reply,ad,reader,t):
    v=p.verify(directory,'reply.LAB_FIND',reply)
    result=v['result']
    require(result['reader']==reader and result['hits']==[ad] and result['directory']==digest(directory)
            and v['finished_ns']//10**9<=t<result['until'],'discovery_not_current')
    return pointer(ad,directory,t)


def archive(owner,folder,proof,review):
    """Use the original native deadend lifecycle and record the non-reuse decision."""
    t=now()
    r=proof['value']
    a=r['observed_at']
    h=digest(proof)
    ctx=digest(r['method'])
    sem=address.build_semantic_address_v01(namespace='radik',domain=DOMAIN,subject_class='sampling_observation',
        intent_class='context_lookup',meaning_schema_id=TAG,meaning_schema_version='v01')
    envelope=address.build_drs_time_envelope_v01(pt_created_at=a,kt_as_of=a,et_observed_at=a,
        ct_context_anchor=a,ttl_seconds=r['valid_to']-a,valid_from=a,valid_to=r['valid_to'],source_observed_at=a,
        source_reported_at=a,system_ingested_at=t,system_verified_at=t,freshness_policy_id='freshness:radik:grid')
    result=review['result']
    auth=address.build_drs_authority_envelope_v01(authority_class='ROOT_ACCEPTED_CONTEXT',
        owning_local_root_id='root:green:installation:'+owner['installation'],
        source_root_decision_input_id=result['decision_input_id'],source_root_decision_id=result['decision_id'],
        source_root_decision_hash=digest(result),authority_scope_fingerprint=ctx,
        root_acceptance_state='ACCEPTED_CONTEXT',recording_component='radik:sampling')
    ref=address.build_artifact_pointer_v01(storage_class='LOCAL_SEALED_EVIDENCE',object_reference=h,
        content_sha256=h,media_type='application/json',byte_length=len(raw(proof)),access_policy_id='radik:local_record',
        sensitivity_class='INTERNAL',allowed_use_classes=('OPEN_ONE_ARTIFACT',),forbidden_use_classes=(),
        summary_read_permitted=True,payload_read_permitted=True)
    rec=address.build_meaning_record_v01(semantic_address=sem,predecessor_record_id=None,supersession_reason=None,
        safe_summary='One tolerance failure. Historical proof only.',semantic_tags=('sampling','grid'),
        resonance_reason='Exact grid and signal only.',memory_pointers=(),artifact_pointers=(ref,),
        source_reference_ids=(h,r['work'],r['consumer']),lineage_edges=(),time_envelope=envelope,
        authority_envelope=auth,persistent_lifecycle_state='DEADEND',risk_hints=(),conflict_hints=(),
        reuse_policy_class='CONTEXT_ONLY',policy_version=TAG,schema_versions=(TAG,),
        content_fingerprint=h,recording_component='radik:sampling')
    store=LocalDRS(folder/'negative')
    doc=resolver.write_semantic_record(store,resolver.SemanticDRSRecordInput(record_id=rec.meaning_record_id,
        domain=DOMAIN,record_type='dead_end',layer='deadends',semantic_keys=('sampling','grid'),
        time_envelope=dict(pt_created_at=stamp(a),kt_asof=stamp(a),et_observed_at=stamp(a),ct_session_anchor=h,
            ttl_seconds=r['valid_to']-a,freshness_class='static',valid_from=stamp(a),valid_to=stamp(r['valid_to'])),
        content=dict(record=address.meaning_record_to_plain_data_v01(rec)),root_final_ref=result['decision_id']))
    require(store.read_record('deadends',rec.meaning_record_id)==doc,'negative_history')
    query=resolution.build_drs_temporal_query_v01(query_mode='CURRENT_DECISION',
        semantic_address_id=sem.semantic_address_id,scope_fingerprint=ctx,as_of=t,evaluation_time=t,
        evaluation_time_source='INJECTED_CURRENT_DECISION_TIME',time_range_start=t,time_range_end=t+1,
        required_time_axes=('PT','KT','ET','CT','TTL','VALIDITY'),freshness_policy_id=envelope.freshness_policy_id,
        max_age_seconds=envelope.ttl_seconds,domain=DOMAIN,risk_class='LOW',reuse_intent='CONTEXT',
        requested_reuse_classes=('CONTEXT_ONLY',),required_evidence_classes=('SOURCE_IDENTITY','SOURCE_INTEGRITY',
            'PROVENANCE_CHAIN','TIME_FITNESS','POLICY_COMPATIBILITY','SCHEMA_COMPATIBILITY','CONFLICT_CLEARANCE',
            'ROOT_DECISION','SOURCE_HISTORY'),forbidden_changes=('POLICY_CHANGED',),policy_version=TAG,
        schema_versions=(TAG,),owning_local_root_id=auth.owning_local_root_id)
    loaded=memory.reconstruct_meaning_record(doc['content']['record'])
    assessed=resolution.evaluate_drs_candidate_v01(semantic_address=sem,query=query,meaning_record=loaded)
    require(not assessed.eligible_for_ranking and not assessed.deadend_passed
            and 'drs_deadend_blocked' in assessed.reason_codes,'negative_reuse')
    return dict(document=doc,query=shared.plain(query),assessment=shared.plain(assessed))


class Directory:
    def __init__(self,seat):
        self.s=seat
        self.db=LocalDRS(seat.home.folder/'index')
        self.active=None
        self.terminal=None
        self.seen=set()
        self.registered=None
        require(not self.db.read_layer('deadends'),'fresh_index')

    def members(self,roster):
        shape(roster,'source readers')
        require(self.registered is None and len(set([roster['source']]+roster['readers']))==3,'roster')
        for key in [roster['source']]+roster['readers']:
            p.digest_format(key)
        self.registered=self.s.sign('roster',dict(roster,issuer=self.s.card['signer'],
            until=self.s.d.lease(),scope='synthetic local research index'))
        self.s.log('empty_index',dict(members=self.registered,records=self.db.read_layer('deadends')))

    def handle(self,op,msg):
        s=self.s
        require(self.registered and op in ('LAB_ADD','LAB_DROP','LAB_FIND'),'directory_operation')
        roster=signed(s.card,'roster',self.registered)
        who=msg['value']['caller']
        v=signed(who,op,msg)
        shape(v,'caller target case issued until nonce permission body')
        def check():
            end=min(roster['until'],v['until'],s.d.lease())
            require(v['target']==digest(s.card) and v['issued']<=now()<end
                    and v['until']<=v['issued']+3600,'index_right')
            return end
        check()
        require(digest(msg) not in self.seen,'duplicate_request')
        self.seen.add(digest(msg))
        if op=='LAB_FIND':
            require(who['signer'] in roster['readers'],'reader')
            shape(v['body'],'query')
            text=p.label(v['body']['query'],180)
            keys=vocabulary(text)
            require(keys,'unsupported_terms')
            q=resolver.SemanticResolveQuery(query_id='query:'+digest(msg),domain=DOMAIN,
                semantic_terms=tuple(keys),content_filters=dict(kind='scoped_description'),
                temporal_query=time_model.make_temporal_query(),require_root_review=True)
            report=resolver.resolve_semantic_candidates(self.db,q,layers=('deadends',))
            hits=[]
            for row in report.candidates:
                require(row.blocked and row.deadend_pressure and row.review_required and not row.direct_reuse_allowed
                        and not row.action_permission_granted,'negative_boundary')
                ad=self.db.read_record('deadends',row.record_id)['content']['descriptor']
                require(row.record_id==digest(ad),'index_reference')
                if self.active==ad and not row.stale and now()<ad['value']['until']:
                    pointer(ad,s.card,now())
                    hits.append(ad)
            transcript=shared.plain(report)
            for match in transcript['candidates']:
                # Preserve the resolver's display score without passing a float to Root.
                match['match_score']=repr(match['match_score'])
            evidence=dict(request=digest(msg),query=shared.plain(q),resolution=transcript,
                          current=[digest(x) for x in hits])
            review=gate(s.owner,evidence,registered=True,metadata_only=True)
            out=dict(reader=who['signer'],directory=digest(s.card),hits=hits,query=digest(msg),
                     resolution=digest(evidence),review=review['result']['decision_id'],until=check())
            s.log('search',dict(message=msg,evidence=evidence,review=review,response=out))
            return out
        require(who['signer']==roster['source'],'publisher')
        ad=v['body']
        record=digest(ad)
        meta=pointer(ad,s.card,now())
        require(meta['issuer']==who,'other_publisher')
        adding=op=='LAB_ADD'
        require((self.active is None and not self.terminal) if adding else self.active==ad,'wrong_listing')
        evidence=dict(request=digest(msg),reference=record,roster=digest(self.registered))
        review=gate(s.owner,evidence,issuer=True,scoped=True)
        def authorized():
            require(now()<meta['until'],'expired_reference')
            return min(meta['until'],check())
        def commit(data):
            if adding:
                saved=resolver.write_semantic_record(self.db,resolver.SemanticDRSRecordInput(
                    record_id=record,domain=DOMAIN,layer='deadends',record_type='dead_end',
                    content=dict(kind='scoped_description',descriptor=ad),semantic_keys=tuple(vocabulary(meta['title'])),
                    time_envelope=dict(pt_created_at=stamp(meta['issued']),kt_asof=stamp(meta['issued']),
                        et_observed_at=stamp(meta['issued']),ct_session_anchor=record,
                        ttl_seconds=meta['until']-meta['issued'],freshness_class='static',
                        valid_from=stamp(meta['issued']),valid_to=stamp(meta['until'])),
                    root_final_ref=review['result']['decision_id']))
                require(self.db.read_record('deadends',record)==saved,'publication_readback')
                self.active=ad
            else:
                saved=signed_record=s.sign('tombstone',dict(record=record,request=digest(msg),at=now()))
                p.ident.save(s.home.folder/'withdrawn.json',signed_record)
                self.terminal=record
                self.active=None
            return dict(event=op,record=record,stored=digest(saved),current=self.active is not None)
        action=s.dispatch('publish' if adding else 'withdraw',msg,self.registered,evidence,authorized,commit)
        out=dict(action['result'],decision=action['root']['result']['decision_id'],receipt=digest(action['receipt']))
        s.log('mutation',dict(message=msg,evidence=evidence,review=review,action=action,response=out,
            stored=self.db.read_record('deadends',record) if adding else
            json.loads(p.ident.read(s.home.folder/'withdrawn.json'))))
        return out
