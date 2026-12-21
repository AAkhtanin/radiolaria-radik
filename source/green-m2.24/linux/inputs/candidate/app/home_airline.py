"""Current preparation advice and owner-local decisions. The seat has no effect route."""
import json
from config import pilot_genesis
from hedgehog.kernel import root_decision_v01 as roots, semantic_work_v01 as semantic, trust_model_v01 as trust
from . import home_continuation as hc, native_authority as native, public_documents as p
from . import airline_domain as d, airline_work as aw
from . import airline_risk as risk
from .public_documents import require, digest, raw, shape


def decoded(records):
    result={r['parameter_name']:json.loads(r['value']) for r in records if r['value_type']=='TEXT'}
    require(len(result)==len(records),'native_record')
    return result


def authorized(build):
    pins,review=pilot_genesis.build_facts(build)
    require(review.get('airline')==d.SCOPE and review['r10_profile']=='ordinary'
            and review['execution_scope']=='R10_PRIVATE_LOOPBACK_ORDINARY'
            and review['reviewer']!=review['author'] and review['review_decision_sha256']
            and not review['model_or_effect_execution_allowed'] and review['source_inputs']==pins['pins'],'review')
    return review['airline_facts']


# Same semantic and post-validation contract as native_authority.root_review.
# A refusal changes the local policy decision, never the validation of sound mathematics.
def owner_review(actor, material, checks, allow, task_id, topology_ref, bsep_ref):
    now=hc.now()
    root_id='root:green:installation:'+actor['installation']
    transaction_id='transaction:'+digest(material)
    proposal=material['proposal']
    candidate_id='preparation:'+proposal
    subject='radik:airline:preparation'
    predicate='current_checked_advice'
    permission_ref=None
    temporal=True
    require(type(now) is int and checks and all(type(v) is bool for v in checks.values()), "root_adapter_checks")
    evidence_ref = "radik:evidence:" + digest(material)
    request = semantic.build_semantic_work_request_v01(request_id="radik:review:" + digest(dict(candidate=candidate_id, time=now)),
        transaction_id=transaction_id, target_root_id=root_id, runtime_topology_ref=topology_ref or "radik:local_review",
        bounded_context_refs=(evidence_ref,), permitted_actor_ids=("radik:independent_validator",),
        permitted_contribution_modes=("DETERMINISTIC",), requested_subjects=(subject,),
        required_evidence_classes=("DEPENDENCY_EVIDENCE",), forbidden_claims=("authority_creation",))
    evidence = semantic.build_evidence_binding_v01(evidence_id="binding:" + evidence_ref, evidence_ref=evidence_ref,
        evidence_class="DEPENDENCY_EVIDENCE", source_component_id="radik:independent_validator",
        provenance_ref="radik:trusted_current_adapter", evidence_state="PRESENT")
    claim = semantic.build_normalized_claim_v01(claim_id=candidate_id, subject=subject, predicate=predicate,
        object_or_value=material, time_envelope_ref="radik:time:" + str(now), provenance_refs=(evidence_ref,),
        evidence_refs=(evidence.evidence_id,), confidence_micros=1000000,
        source_role="deterministic_runtime", source_mode="DETERMINISTIC")
    contribution = semantic.build_actor_contribution_v01(contribution_id="contribution:" + request.request_id,
        request_id=request.request_id, actor_id="radik:independent_validator", actor_role="deterministic_runtime",
        contribution_mode="DETERMINISTIC", bsep_projection_ref=bsep_ref or "radik:local_validation",
        scope=task_id or subject, bounded_context_refs=(evidence_ref,), claims=(claim,), evidence_bindings=(evidence,),
        constraint_bindings=(), uncertainty_bindings=(), requested_validators=tuple(sorted(checks)), forbidden_claims_observed=())
    packet = semantic.build_root_review_packet_from_contributions_v01(request=request, contributions=(contribution,),
        trust_profiles=trust.build_default_component_trust_profiles_v01())
    passed = all(checks.values())
    kernel = roots.build_root_decision_kernel_v01()
    root_input = roots.build_root_decision_input_v01(transaction_id=transaction_id, target_root_id=root_id,
        root_review_packet=packet,
        post_vv_bundle=dict(bundle_id="checks:" + digest(checks), post_vv_passed=passed,
            validated_candidate_ids=[candidate_id] if passed else [], rejected_candidate_ids=[] if passed else [candidate_id],
            required_evidence_refs=[evidence_ref], provided_evidence_refs=[evidence_ref],
            hard_failure_reasons=[] if passed else ["candidate_validation_failed"]),
        gt_advisory=dict(advisory_id="radik:gt:" + digest(dict(candidate=candidate_id, checks=checks, field=material["field"])),
            candidate_ids=[candidate_id], selected_candidate_id=candidate_id,
            score_micros_by_candidate={candidate_id: 1000000 if passed else 0},
            source_artifact_type="GTAdvisoryReport", source_lifecycle_state="VALIDATED", actor_role="gt",
            attempted_effect="CREATE_ROOT_DECISION", target_artifact_type="RootDecision", advisory_only=True,
            creates_final_output=False, requests_effect=False),
        policy_state=dict(policy_id="radik.preparation.1", identity_passed=True, scope_passed=passed, hard_policy_passed=passed,
            allow_accept=allow and passed, conflict_policy="DEFER", no_candidate_policy="NO_UPDATE"),
        permission_state=dict(permission_required=permission_ref is not None, user_permission_present=permission_ref is not None,
            permission_scope_valid=passed, permission_ref=permission_ref),
        temporal_state=dict(temporal_valid=temporal, expired=not temporal, not_before_satisfied=True,
            time_envelope_ref="radik:time:" + str(now)),
        conflict_state=dict(material_unresolved_conflict=bool(packet.conflict_set_ids), conflict_set_ids=list(packet.conflict_set_ids)),
        prior_root_state=dict(prior_decision_id=None, prior_decision=None, prior_selected_candidate_id=None))
    result = roots.decide_root_v01(kernel=kernel, decision_input=root_input)
    require(not roots.validate_root_decision_result_v01(kernel=kernel, decision_input=root_input, result=result), "root_invalid_result")
    return native.root_plain((kernel,root_input,result))


def decimal(n,places=9):
    if n is None:
        return 'unknown'
    return (str(n//10**places)+'.'+str(n%10**places).zfill(places)).rstrip('0').rstrip('.')


def describe(report,answers=None,actual=None):
    c=report['comparison']
    if not c['selection']:
        return c['status']+' '+raw(report['evidence']['blocked']).decode()+'. No approval or effect.'
    key=c['selection']
    t=report['evidence']
    def explain(title,v):
        parts=[title+' '+','.join(v['profile'])+' -> '+v['outcome']+' '+v['stability']]
        for role in d.ROLES:
            x=v['owners'][role]
            parts.append(role+' gain '+decimal(x['max_gain'])+' vs epsilon '+decimal(x['epsilon'])+
                ' via '+','.join(x['maximizing'])+' from {'+', '.join(sorted(x['legal']))+'} '+x['verdict'])
        return ' | '.join(parts)
    options=[k+' EUR '+str(t['calculations'][k]['amount'])+' product '+decimal(int(c['products'][k]),27)
             for k in c['ir']]
    lines=['Preparation only. Compare '+' / '.join(options)+' / OUT. Units: normalized owner utility.',
       'Winner '+key+' by G4-floor-v1. Pareto among rational deals: '+','.join(c['rational_deals']['front'])+'.',
       'Supplied: signed terms and preferences. Missing: no required deal facts. Real travel is out of scope.']
    if 'risk' in t:
        r=t['risk']
        summary=r['summary']
        ratio=lambda p: str(p[0])+'/'+str(p[1])
        lines.append('Subjective use only. Extra space delivered. '+r['profile']+' adverse '+ratio(summary['probability'])+
            ', alpha '+ratio(r['alpha'])+', tail weight '+ratio(r['weight'])+
            ', distinct observations '+str(summary['good']+summary['adverse'])+'.')
        if 'inquiry' in r:
            extra=r['inquiry']
            lines.append('One-slot assessment: '+str(extra['allocation']['selected'])+
                '. Conditional adverse use '+ratio(extra['conditional_adverse'])+
                ', connection inconvenience '+ratio(extra['conditional_delay'])+'. No new permission.')
        for k in c['ir']:
            m=r['losses'][k][0]
            lines.append(k+' client loss: mean '+ratio(m['E'])+', worst '+ratio(m['maximum'])+
                ', CVaR '+ratio(m['CVaR'])+', effective utility '+ratio(r['effective'][k][0])+'.')
        lines.append('Client minimax loss here '+ratio(report['minimax'][key]['client']['minimax'])+'.')
    else:
        lines.append('Deterministic. Tail model inapplicable.')
    lines.append(explain('Proposal',report['deviations'][key]))
    if actual is None:
        lines.append('Separate owner decisions pending. Actual outcome unknown.')
    else:
        lines.append('Decisions: '+', '.join(k+' '+answers[k] for k in d.ROLES)+'.')
        lines.append(('DECLINED' if actual['outcome']=='OUT' else 'PREPARED')+'. '+explain('Realized',actual))
        lines.append('Hypothetical gains cannot change these decisions.')
    lines.append('Field outcome unknown. General feedback unsupported. No hold, ticket or payment.')
    return '\n'.join(lines)


class AirlineHome(hc.LocalHome):
    """One explicit private seat, signed predecessor chain and an empty cold authority set."""
    def attach(self, fixtures, role):
        require(self.domains.profile=='ordinary' and role in d.ROLES+['learner'] and digest(fixtures)==authorized(self.domains.build),
                'wrong_profile')
        self.actor=self.domains.owner()
        self.card=self.domains.card()
        self.conversation=self.setting('conversation')
        self.scope_id=self.import_end=self.native=self.report=None
        self.role=role
        self.fixtures=fixtures
        self.version=0
        self.history()

    def issue(self,kind,body):
        return p.sign(self.folder/'domain-visitor',d.SCOPE+'.'+kind,body)

    def verify(self,role,kind,msg):
        return p.verify(self.roster[role],d.SCOPE+'.'+kind,msg)

    def enroll(self,card):
        require(not self.head and not hasattr(self,'learner'),'enrollment')
        p.endpoint(card)
        self.learner=card

    def begin(self,v):
        require(self.head is None,'case_exists')
        reading=v.get('reading')
        shape(v,'roster scenario choice limit'+(' reading' if reading else ''))
        roster=v['roster']
        shape(roster,'client airline bank')
        for card in roster.values():
            p.endpoint(card)
        require(len({x['signer'] for x in roster.values()})==3 and roster[self.role]==self.card,'identity')
        self.roster=roster
        scenario=v['scenario']
        require(scenario in self.fixtures and v['choice']=='DECLARE_PREPARATION_ONLY','undeclared')
        limit=v['limit']
        require(type(limit) is int and limit in (3,4),'units')
        self.case=digest([roster,scenario,limit])
        self.scenario=scenario
        self.reading=reading
        need=scenario['client'].get('risk',{}).get('history',False)
        require(need==bool(reading),'history_required')
        if need:
            require(reading['card']==getattr(self,'learner',None) and reading['card']['signer'] not in {x['signer'] for x in roster.values()},'measurement_owner')
            data=p.verify(reading['card'],d.SCOPE+'.history',reading['document'])
            risk.validate_reading(scenario,limit,reading['card'],self.case,data,scenario['tick'])
            self.import_end=data['valid_to']
            require(hc.now()<self.import_end,'expired_context')
        self.tick=scenario['tick']
        self.expiry=scenario['until']
        t=hc.now()
        self.contract=dict(owner=self.actor,signer=self.card['signer'],scope=d.SCOPE,role=self.role,
            conversation=self.conversation,case=self.case,choice=dict(kind='airline',**v),created=t,until=t+900)
        self.balance=dict(limit=limit if self.role=='client' else 0,spent=0,free=limit if self.role=='client' else 0,
            pending=0,released=0,questions_left=0,questions_used=0)
        self.declaration=self.issue('terms',self.terms(self.role))
        self.log('DECLARED','Synthetic declaration only. No preparation decision yet.',
                 dict(contract=self.contract,declaration=self.declaration))
        self.scope_id=digest(self.contract)
        return self.declaration

    def terms(self,role):
        s=self.scenario
        terms=d.terms(role,s[role],s['mode'],s['epsilon'][role],s['until'])
        if self.reading and role=='client':
            terms['reading']=self.reading
        return dict(**terms,case=self.case,issuer=self.roster[role]['signer'],revision=s['version'],
                    actions=d.actions(role,s['mode'],s['airline']['offers']))

    def packet(self,terms,ids,revision,prior,tick):
        shape(terms,'client bank airline')
        require(type(tick) is int and self.tick<=tick<self.expiry,'stale')
        require(terms[self.role]==self.declaration,'substituted')
        signed={r:self.verify(r,'terms',terms[r]) for r in d.ROLES}
        require(all(x==self.terms(r) for r,x in signed.items()),'mismatch')
        require(type(ids) is list and ids and sorted(set(ids))==ids,'selection_window')
        return dict(case=self.case,scope=d.SCOPE,basis=digest(terms),terms=signed,ids=ids,
                    revision=revision,prior=prior,tick=tick)

    def calculate(self,v):
        require(self.role=='client' and self.phase in ('DECLARED','BLOCKED') and self.version<2,'stage')
        shape(v,'terms ids tick')
        pkt=self.packet(v['terms'],v['ids'],self.version+1,digest(self.report),v['tick'])
        if self.version:
            require(pkt['basis']==self.report['evidence']['basis'] and pkt['ids']!=self.last_ids,'no_progress')
        policy=d.allocation(pkt)
        selected=policy['selected'] if policy else None
        graph=aw.plan('airline',bool(self.version),selected)
        cost=len(graph)
        pre=dict(packet=pkt,terms=v['terms'],operation=digest([self.head,pkt]),basis=self.head,
                 graph=graph,required=cost,free_before=self.balance['free'])
        if policy:
            pre['assessment']=policy
            pre['allocation_review']=hc.check_root(self.actor,dict(policy=policy,case=self.case,
                basis=self.head,allocation=graph),dict(no_pending=not self.balance['pending'],
                current=self.tick<=pkt['tick']<self.expiry,within=cost<=self.balance['free'],
                selected_allowed=not selected or selected in policy['eligible']))
        require(not self.balance['pending'],'unresolved')
        if self.balance['free']<cost:
            self.log('LIMIT','Need two Work starts. Prior charge retained. No new work started.',pre)
            self.scope_id=None
            return dict(status='LIMIT')
        self.tick=pkt['tick']
        self.log('RESERVED','Reserved '+str(cost)+' starts, including '+selected+'.' if selected else
                 'Reserved evidence screen and advisory parent.',pre,hold=cost)
        data=dict(screen=pkt,advice=digest(pkt))
        if selected:
            data[selected]=d.inquiry.source(pkt,selected)
        if not self.native:
            self.native=aw.Task(self.domains.build,self.contract,data,self.current)
        else:
            snap=self.native.context().snapshot
            require(snap.usage.compute_units==self.balance['spent'] and
                    snap.policy.max_compute_units-snap.usage.compute_units>=cost,'native_remaining')
        self.current()
        proof=self.native.run(data,graph)
        self.current()
        used=proof['account']['usage']
        require(used['compute_units']==self.balance['spent']+cost and used['revisions']==self.version and
            not any(used[k] for k in ('model_calls','children','reserved_children')),'usage')
        rows=proof['rows']
        report=proof['result']
        parent=rows['advice']
        leaf=rows['screen']['result']
        measurement=None
        if selected:
            verified=rows[selected]['result']
            measurement=decoded(verified['output'])['value']
            d.inquiry.confirm(selected,data[selected],measurement)
            require(decoded(rows['screen']['invocation']['inputs'])['right']==measurement and
                any(c['source_artifact_id']==verified['result_id'] and c['disposition']=='USED' and
                    c['output_field']=='/value' and c['downstream_artifact_id']==rows['screen']['invocation']['work_instance_id']
                    for c in rows['screen']['consumed_fields']),'assessment_consumption')
        expected=d.screen(pkt,measurement)
        require(decoded(leaf['output'])['value']==expected and
            decoded(parent['invocation']['inputs'])['left']==report['evidence']==expected
            and report==d.advise(report['evidence']),'post_check')
        self.report=report
        self.last_ids=pkt['ids']
        self.version+=1
        summary=report['comparison']
        key=summary['selection']
        root_data=dict(operation=pre['operation'],packet=digest(pkt),task=proof['task'],
            revision=proof['account']['current_revision_id'],result=parent['result']['result_id'],
            consumed=leaf['result_id'],report=digest(report),selected=key,proof=digest(proof))
        if 'risk' in report['evidence']:
            root_data['risk']=dict(value=report['evidence']['risk'],verdict=report['deviations'][key]['stability'] if key else None)
        post=hc.check_root(self.actor,root_data,dict(field=parent['consumed_fields'][0]['source_artifact_id']==leaf['result_id'],
            scope=pkt['case']==self.case,complete=cost==len(proof['attempts'])))
        packet=dict(material=root_data,native=proof,post=post)
        if key is None:
            self.log('BLOCKED',describe(report),packet,settle=cost)
            return dict(status=summary['status'])
        proposal=dict(scope=d.SCOPE,case=self.case,version=self.version,pk=pkt,terms=v['terms'],report=report,
            identity=root_data,post=post['result']['decision_id'],offer=key,until=self.expiry,
            topology=proof['program']['topology_artifact']['artifact_id'],bsep=proof['program']['candidate']['bsep_ref'],
            recipients={r:self.roster[r]['signer'] for r in d.ROLES})
        self.proposal=self.issue('proposal',proposal)
        self.log('PROPOSED',describe(report),dict(**packet,proposal=self.proposal),settle=cost)
        return self.proposal

    def decide(self,v):
        require(self.phase==('PROPOSED' if self.role=='client' else 'DECLARED'),'already_answered')
        shape(v,'proposal choice tick')
        doc=v['proposal']
        q=self.verify('client','proposal',doc)
        if self.role=='client':
            require(doc==self.proposal,'not_current')
        require(q['recipients']=={r:self.roster[r]['signer'] for r in d.ROLES} and q['scope']==d.SCOPE and
                q['case']==self.case and q['until']==self.expiry and q['version'] in (1,2),'recipient')
        pk=q['pk']
        require(pk==self.packet(q['terms'],pk['ids'],q['version'],pk['prior'],pk['tick']),'proposal_context')
        require(type(v['tick']) is int and pk['tick']<=v['tick']<self.expiry,'expired_decision')
        require(v['choice'] in ('PREPARE_ONLY','DECLINE'),'preparation_only')
        rep=q['report']
        inquiry=rep['evidence'].get('risk',{}).get('inquiry')
        observed=inquiry['measurement'] if inquiry else None
        require(d.advise(d.screen(pk,observed))==rep and rep['comparison']['selection']==q['offer'] and q['offer'] in pk['ids']
                and q['identity']['report']==digest(rep) and q['identity']['packet']==digest(pk),'report')
        self.tick=v['tick']
        field=dict(risk=risk.consumed(rep,q['offer'],self.role),parent=q['identity']['result'],path='/value',report=digest(rep),
            selection=q['offer'],product=rep['comparison']['products'][q['offer']],
            deviation=rep['deviations'][q['offer']]['owners'][self.role])
        if inquiry:
            field['inquiry']=inquiry
            require(inquiry['allocation']==d.allocation(pk),'allocation_reproduction')
        self.current()
        subject=dict(case=self.case,role=self.role,owner=self.actor,recipient=self.roster['client']['signer'],
            scope=d.SCOPE,version=q['version'],proposal=digest(doc),terms=digest(self.declaration),field=field,
            choice=v['choice'],tick=self.tick,until=self.expiry)
        review=owner_review(self.actor,subject,dict(current=self.tick<self.expiry,
            admissible=q['offer'] in rep['comparison']['ir'],exact=q['identity']['selected']==q['offer']),
            v['choice']=='PREPARE_ONLY',q['identity']['task'],q['topology'],q['bsep'])
        result=review['result']
        require(result['decision']==('ACCEPT' if v['choice']=='PREPARE_ONLY' else 'REJECT')
                and not result['permission_created'],'root')
        answer=self.issue('answer',dict(subject=subject,root=result['decision_id'],decision=result['decision'],review=digest(review)))
        self.log('ANSWERED',self.role+' · '+result['decision']+' · preparation only.',
                 dict(proposal=doc,review=review,answer=answer))
        self.answer=answer
        if self.role!='client':
            self.scope_id=None
        return answer

    def finish(self,v):
        require(self.role=='client' and self.phase=='ANSWERED','phase')
        shape(v,'answers tick')
        answers=v['answers']
        shape(answers,'client airline bank')
        require(type(v['tick']) is int and self.tick<=v['tick']<self.expiry,'expired_answers')
        require(answers['client']==self.answer,'client')
        result={}
        for r in d.ROLES:
            a=self.verify(r,'answer',answers[r])
            s=a['subject']
            require(s['proposal']==digest(self.proposal) and s['case']==self.case and s['role']==r and
                 s['recipient']==self.card['signer'] and s['version']==self.version and s['scope']==d.SCOPE and
                 s['terms']==digest(self.proposal['value']['terms'][r]) and
                 s['until']==self.expiry and self.proposal['value']['pk']['tick']<=s['tick']<=v['tick'] and
                 s['choice'] in ('PREPARE_ONLY','DECLINE') and a['decision']==('ACCEPT' if s['choice']=='PREPARE_ONLY' else 'REJECT'),'other_proposal')
            result[r]=s['choice']
        actual=d.after_choice(self.report,result)
        status='DECLINED' if actual['outcome']=='OUT' else 'PREPARED'
        self.log(status,describe(self.report,result,actual),
                 dict(answers=answers,proposal=digest(self.proposal),tick=v['tick'],actual=actual))
        self.scope_id=None

    def command(self,data,world):
        shape(data,'action value')
        require(world is None,'local_only')
        with self.commands:
            op,v=data['action'],data['value']
            if op=='enroll':
                return self.enroll(v)
            if op=='open':
                return self.begin(v)
            require(self.scope_id is not None,'no_restored_authority')
            self.current()
            require(op in ('calculate','decide','finish'),'no_effect_route')
            return getattr(self,op)(v)
