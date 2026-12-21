"""Registered, non-paying bank assessment. No new scheduler or payment path."""
from contextvars import ContextVar
import json
import time

from config import pilot_genesis
from . import settlement_native as bank
from .settlement_native import common, n, tariff, ROOT, io

c = tariff.c
PROFILE = 'green.bank.fee.v01'
DOMAIN = c.sha(dict(version=PROFILE, use='TRAINING_ASSESSMENT_ONLY'))
OPERATION = 'radik.bank.tariff.checked_settlement_parent'
CHECK = ContextVar('current_bank_work')
UNIT = 'GAME_EUR_MINOR'


def integer_fee(gross):
    # 200 basis points is exactly one fiftieth. Ties go to the larger integer.
    n.require(type(gross) is int and 1 <= gross <= 8000, 'tariff_domain')
    return min(gross, 50, max(10, (gross + 25) // 50))


def checked_inputs(definition, inputs):
    ordinary = common.check_inputs(definition, inputs)
    if not ordinary.valid:
        return ordinary
    live = CHECK.get()
    try:
        live.check(definition, bank.amount(inputs))
    except ValueError as error:
        return common.firewall.build_capability_validation_evidence_v01(
            definition=definition, values=inputs, invocation_id=None, valid=False,
            reason_codes=(str(error),))
    return ordinary


def verify(envelope, keys, purpose):
    value = c.verify(envelope, keys, purpose, DOMAIN)
    n.require(envelope['commitment']['owner_root_id'] == ROOT, 'bank_signer')
    return value


class Assessment(bank.Machine):
    """A local bank instance, bound to one checked build and one current agreement."""

    @staticmethod
    def admit_parent():
        return common.admission('checked_settlement_parent',
            (('fee','INTEGER'),('gross','INTEGER'),('order_hash','TEXT')),
            (('net','INTEGER'),('order_hash','TEXT')), bank.parent, 'host:'+ROOT,
            validators=(checked_inputs, bank.checked_output))

    def __init__(self, routes, context, offer):
        self.pool, self.context = routes, context
        self.build = routes.build
        self.trust = context.config['peers']['bank']['public_keys']
        self.folder = routes.root.parent
        self.check_owner(offer)
        super().__init__(routes, offer, context.current, shared=True)

    def check_owner(self, offer):
        ctx = self.context
        grant = ctx.current()
        tariff.validate_offer(offer, ctx.config['run_id'], self.build.identity, int(time.time()))
        n.require(grant['root'] == offer['bank'] == ROOT and ctx.identity['role'] == 'bank'
                  and grant['source_build'] == self.build.identity == ctx.config['source_build']
                  and grant['run_id'] == self.pool.world == offer['world']
                  and offer['valid_until'] <= grant['valid_until']
                  and c.canonical(offer['terms']) == c.canonical(tariff.RULE)
                  and offer['terms']['rate_bps'] == 200, 'bank_assessment_only')

    def sign(self, purpose, value):
        self.check_owner(self.offer)
        return c.sign(self.context.cap, self.context.keys, purpose, value, DOMAIN)

    def policy(self):
        self.check_owner(self.offer)
        pilot_genesis.recheck_build(self.build)
        pins, review = pilot_genesis.build_facts(self.build)
        identity = n.hosts.observe_local_capability_code_v01(checked_inputs)
        verifier = dict(profile=PROFILE, operation=OPERATION, verifier=identity.public_symbol,
                        source_sha256=identity.source_sha256, module_sha256=tariff.MODULE)
        n.require(review['checked_tariff'] == verifier and review['reviewer'] != review['author']
                  and identity.source_sha256 == pins['pins']['app/checked_tariff.py']
                  and self.digest == verifier['module_sha256'], 'bank_checker_admission')
        applied = tariff.agreement(self.folder, self.context.config, int(time.time()))
        activation = tariff.get(self.folder, 'tariff_activation.json')
        n.require(c.sha(activation) == applied['activation_sha256'] and applied['offer'] == self.offer
                  and activation['value']['qualification'] == c.sha(self.qualification), 'bank_exam_binding')
        return dict(owner=ROOT, build=self.build.identity, task=self.task, unit=UNIT,
                    agreement=applied, qualification=c.sha(self.qualification),
                    verifier=verifier, reviewer=review['reviewer'],
                    review=review['review_decision_sha256'], purpose='ASSESS_ONLY')

    def register(self):
        self.registry = self.sign('BANK_CHECKED_PROFILE', self.policy())
        io.save(self.pool.root/'profile.json', self.registry)
        return self.registry

    def scope(self):
        policy = verify(self.registry, self.trust, 'BANK_CHECKED_PROFILE')
        n.require(c.canonical(self.policy()) == c.canonical(policy), 'bank_current_profile')
        return dict(task=policy['task'], unit=policy['unit'],
                    rate_revision=policy['agreement']['activation_sha256'],
                    module=policy['verifier']['module_sha256'], domain=self.offer['terms']['domain'],
                    verifier=c.sha(policy['verifier']))

    def assess(self, case, gross, requested, *, prior=None):
        """Requested dependency constraints are untrusted, never a source of authority."""
        self.scope()
        n.require(type(case) is str and case.startswith('assessment:') and len(case)==43
                  and all(t in '0123456789abcdef' for t in case[11:]), 'bank_case')
        n.require(type(gross) is int and 1 <= gross <= bank.cart.PRICE, 'bank_cart_range')
        order = dict(version=PROFILE, case_id=case, run_id=self.pool.world, unit=UNIT,
                     profile=c.sha(self.registry), amount_minor=gross, requested=requested,
                     prior_return=c.sha(prior) if prior is not None else None)
        self.request = self.sign('BANK_ASSESSMENT_INPUT', order)
        io.save(self.pool.root/(case[11:]+'.json'), self.request)
        self.prior = prior
        self.claim = self.refusal = None
        outcome = super().run(order, self.registry['value']['agreement'])
        use = tariff.get(self.routes.root, 'order_use.json')
        n.require(outcome == use['result'] and self.claim is not None, 'bank_assessment_outcome')
        self.scope()
        receipt = self.sign('BANK_ASSESSMENT_RESULT', dict(request=c.sha(self.request),
            claim=c.sha(self.claim), case=case, outcome=outcome, order_use=c.sha(use)))
        io.save(self.routes.root/'assessment.json', receipt)
        return receipt

    def advance(self, m, next_work, args):
        live = Verification(self, m, next_work.program.candidate)
        token = CHECK.set(live)
        try:
            final = super().advance(m, next_work, args)
            if final.status != 'COMPLETED':
                raise ValueError('bank_parent_not_completed')
            return final
        except ValueError:
            if self.refusal is not None:
                guest, = m.host.pure_guest_evidence
                self.routes.routes[1].observe((guest.worker_result,))
            raise
        finally:
            CHECK.reset(token)
            io.save(self.routes.root/'observed.json', dict(
                status=m.initial.status, need=m.need.need_id, permission=n.plain(m.need.permission),
                decisions=n.plain(m.root_decisions), candidate=n.plain(live.program),
                catalogue=m.catalogue(), check=live.record, events=n.plain(m.host.events),
                attempts=n.plain(m.host.work_attempts),
                accounting=n.plain(n.work.inspect_work_task_v01(m.host,task_id=m.task))))


class Verification:
    """Only active during the native continuation, before its parent executor starts."""
    def __init__(self, machine, m, program):
        self.machine, self.m, self.program = machine, m, program
        self.record = None

    def check(self, definition, values):
        bank_work, m = self.machine, self.m
        n.require(self.record is None, 'bank_duplicate_validation')
        self.record = dict(parent_inputs=values, observed_at=int(time.time()))
        try:
            self.validate(definition, values)
        except ValueError as error:
            bank_work.refusal = self.record['refusal'] = str(error)
            raise

    def validate(self, definition, values):
        a, m = self.machine, self.m
        m.check()
        required = a.scope()
        order = verify(a.request, a.trust, 'BANK_ASSESSMENT_INPUT')
        gross = order['amount_minor']
        n.require(order['profile']==c.sha(a.registry) and order['run_id']==a.pool.world
                  and order['unit']==UNIT and order['version']==PROFILE
                  and values['order_hash']==c.sha(order) and m.task==a.task==self.program.task_id
                  and values['gross']==m.need.input_value==gross, 'bank_input_origin')
        n.require(definition == m.consumer.definition and definition.operation_id==OPERATION
                  and definition.input_validator_ref==a.registry['value']['verifier']['verifier']
                  and dict(definition.code_sha256s)[definition.input_validator_ref]==required_verifier(a),
                  'bank_live_validator')
        guest, = m.host.pure_guest_evidence
        (invocation, result), = m.host.completed_work
        n.require(n.pure.validate_pure_guest_evidence_v01(guest,host=m.host)
                  and guest.invocation is invocation and invocation.task_id==a.task
                  and guest.guest_sha256==required['module'] and guest.worker_result.process_reaped
                  and guest.worker_result.wasm==a.module and guest.package_id==m.package.package_id
                  and bank.amount(invocation.inputs)['value']==gross
                  and guest.native_result_id==result.result_id and values['fee']==bank.amount(result.output)['value']
                  and values['fee']==integer_fee(gross), 'bank_native_child')
        exact = tariff.get(a.routes.root, 'exact_sale_qualification.json')
        n.require(exact['order_sha256']==c.sha(order) and exact['need']==m.need.need_id
                  and exact['observed_gross']==gross and exact['exam']['module_sha256']==required['module']
                  and exact['exam']['status']=='ACCEPTED' and exact['exam']['trials']==8000
                  and exact['exam']['trials_sha256']==n.inherited.digest(m.package.attempt.worker_result.trials)
                  and invocation.admission_id==m.package.native_admission.admission_id, 'bank_exact_exam')
        claim = dict(task=a.task, case=order['case_id'], request=c.sha(a.request),
                     revision=self.program.revision_id, profile=c.sha(a.registry), exam=c.sha(exact),
                     definition=definition.definition_id, checker=required['verifier'],
                     child=invocation.work_instance_id, admission=invocation.admission_id,
                     result=result.result_id, guest=c.sha(n.plain(guest)), field='value',
                     source='/amount_minor', gross=gross, unit=UNIT, fee=values['fee'], target='bank-settlement/fee')
        self.record.update(observed=claim, guest=n.plain(guest), required=required)
        requested = order['requested']
        n.require(type(requested) is dict and requested.keys()==required.keys(), 'bank_profile_shape')
        for key, expected in required.items():
            n.require(c.canonical(requested[key])==c.canonical(expected), 'bank_profile_'+key)
        if a.prior is not None:
            previous = verify(a.prior, a.trust, 'BANK_CHECKED_CHILD')
            self.record.update(authenticated_return=c.sha(a.prior))
            n.require(order['prior_return']==c.sha(a.prior) and c.canonical(previous)==c.canonical(claim),
                      'bank_foreign_return')
        else:
            n.require(order['prior_return'] is None, 'bank_missing_return')
        m.check()
        a.claim = a.sign('BANK_CHECKED_CHILD', claim)
        io.save(a.routes.root/'claim.json', a.claim)


def required_verifier(machine):
    return machine.registry['value']['verifier']['source_sha256']


def read_history(keys, request, claim, receipt, use):
    """Read evidence with retained public keys. Never create a Host or renew a grant."""
    order = verify(request, keys, 'BANK_ASSESSMENT_INPUT')
    child = verify(claim, keys, 'BANK_CHECKED_CHILD')
    answer = verify(receipt, keys, 'BANK_ASSESSMENT_RESULT')
    outcome = use['result']
    n.require(answer == dict(request=c.sha(request), claim=c.sha(claim), case=order['case_id'],
        outcome=outcome, order_use=c.sha(use)) and child['case']==order['case_id']
        and child['request']==c.sha(request) and child['profile']==order['profile']
        and child['result']==outcome['guest'] and child['fee']==outcome['fee']
        and child['gross']==order['amount_minor']==outcome['gross']
        and outcome['order_sha256']==c.sha(order) and outcome['net']==outcome['gross']-outcome['fee'],
        'bank_history_join')
    return answer
